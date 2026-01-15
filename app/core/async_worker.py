from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, Optional, Tuple

import time
import numpy as np
import os
import zmq
from PyQt5.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from app.core.types import DefectBox, DetectionResult, PointCloudFrame, SegmentationResult
from app.modules.acquisition import AcquisitionConfig, AcquisitionModule
from app.modules.detection import DetectionConfig, DetectionModule
from app.modules.preprocessing import PreprocessConfig, PreprocessModule
from app.modules.segmentation import SegmentationConfig, SegmentationModule


# Global cache for modules to prevent redundant loading in worker processes
_DETECTION_MODULE = None
_SEGMENTATION_MODULE = None

_REMOTE_CTX = None
_REMOTE_REQ = None
_REMOTE_REQ_ADDR = None
_REMOTE_REQ_ID = 0


def _remote_infer_detection_and_segmentation(
    points_xyz: np.ndarray,
    intensity: Optional[np.ndarray],
) -> Tuple[DetectionResult, SegmentationResult]:
    global _REMOTE_CTX, _REMOTE_REQ
    global _REMOTE_REQ_ADDR, _REMOTE_REQ_ID

    host = os.environ.get("DIANYUN_INFER_HOST", "127.0.0.1")
    port = int(os.environ.get("DIANYUN_INFER_PORT", "5566"))
    addr = f"tcp://{host}:{port}"

    def _reset_socket() -> None:
        nonlocal addr
        global _REMOTE_CTX, _REMOTE_REQ, _REMOTE_REQ_ADDR
        if _REMOTE_CTX is None:
            _REMOTE_CTX = zmq.Context.instance()
        if _REMOTE_REQ is not None:
            try:
                _REMOTE_REQ.close(linger=0)
            except Exception:
                pass
        _REMOTE_REQ = _REMOTE_CTX.socket(zmq.REQ)
        _REMOTE_REQ.setsockopt(zmq.RCVTIMEO, 5000)
        _REMOTE_REQ.setsockopt(zmq.SNDTIMEO, 5000)
        _REMOTE_REQ.connect(addr)
        _REMOTE_REQ_ADDR = addr
        print(f"[Worker] Remote infer enabled, connecting to {addr}...")

    if _REMOTE_CTX is None or _REMOTE_REQ is None or _REMOTE_REQ_ADDR != addr:
        _reset_socket()

    assert _REMOTE_REQ is not None

    pts = np.ascontiguousarray(points_xyz, dtype=np.float32)
    use_queue_proto = os.environ.get("DIANYUN_REMOTE_QUEUE_PROTO", "1") == "1"

    poll_wait_ms = int(os.environ.get("DIANYUN_REMOTE_POLL_WAIT_MS", "80"))
    poll_interval_ms = int(os.environ.get("DIANYUN_REMOTE_POLL_INTERVAL_MS", "15"))
    enqueue_retry = int(os.environ.get("DIANYUN_REMOTE_ENQUEUE_RETRY", "3"))
    poll_timeout_ms = int(os.environ.get("DIANYUN_REMOTE_TIMEOUT_MS", "30000"))

    def _poll_once() -> Dict[str, Any]:
        poll_header: Dict[str, Any] = {
            "op": "poll",
            "points_shape": (0, 3),
            "has_intensity": False,
        }
        _REMOTE_REQ.send_json(poll_header, flags=zmq.SNDMORE)
        _REMOTE_REQ.send(b"")
        r = _REMOTE_REQ.recv_json()
        return r if isinstance(r, dict) else {"status": "error", "error": "bad_resp"}

    try:
        if use_queue_proto:
            _REMOTE_REQ_ID += 1
            rid = int(_REMOTE_REQ_ID)
            # Try to enqueue; if queue full, poll to drain results then retry (bounded).
            last_ack: Any = None
            for attempt in range(max(enqueue_retry, 1)):
                header: Dict[str, Any] = {
                    "op": "enqueue",
                    "request_id": rid,
                    "timestamp_ms": int(time.time() * 1000),
                    "points_shape": pts.shape,
                    "has_intensity": intensity is not None,
                }
                _REMOTE_REQ.send_json(header, flags=zmq.SNDMORE)
                _REMOTE_REQ.send(pts.tobytes(), flags=zmq.SNDMORE if intensity is not None else 0)
                if intensity is not None:
                    inten = np.ascontiguousarray(intensity, dtype=np.float32)
                    _REMOTE_REQ.send(inten.tobytes())
                last_ack = _REMOTE_REQ.recv_json()
                if isinstance(last_ack, dict) and last_ack.get("status") == "rejected":
                    # Drain one result and retry.
                    _ = _poll_once()
                    continue
                break

            if isinstance(last_ack, dict) and last_ack.get("status") == "rejected":
                raise RuntimeError(
                    f"Remote enqueue rejected: reason={last_ack.get('reason')} queue_len={last_ack.get('queue_len')}"
                )

            if os.environ.get("DIANYUN_REMOTE_DEBUG", "1") == "1":
                if isinstance(last_ack, dict):
                    try:
                        print(
                            f"[Worker] Remote enqueue: status={last_ack.get('status')} queue_len={last_ack.get('queue_len')} dropped={last_ack.get('dropped')}"
                        )
                    except Exception:
                        pass

            # Poll until result is ready or timeout.
            # NOTE: server-side det/seg can take seconds; a too-small poll window
            # will make UI appear as "缺陷数量=0" even when server has boxes.
            t_end_fast = time.time() + (max(poll_wait_ms, 0) / 1000.0)
            t_end = time.time() + (max(poll_timeout_ms, 0) / 1000.0)
            resp: Any = {"status": "empty"}
            while time.time() <= t_end:
                resp = _poll_once()
                if isinstance(resp, dict) and resp.get("status") != "empty":
                    # If server includes request_id, prefer matching current rid.
                    resp_rid = int(resp.get("request_id") or 0) if isinstance(resp, dict) else 0
                    if resp_rid in (0, rid):
                        break
                    # Out-of-order result: keep polling for current rid.
                    # (In current UI implementation, requests are serialized so
                    # this should be rare.)
                    if os.environ.get("DIANYUN_REMOTE_DEBUG", "1") == "1":
                        try:
                            print(f"[Worker] Remote poll got other request_id={resp_rid}, waiting for rid={rid}")
                        except Exception:
                            pass
                if poll_interval_ms > 0:
                    time.sleep(poll_interval_ms / 1000.0)
                # Backward compatibility: keep original short-wait semantics when timeout is 0.
                if poll_timeout_ms <= 0 and time.time() > t_end_fast:
                    break

            if isinstance(resp, dict) and resp.get("status") == "empty":
                # Log timeout warning to help troubleshooting
                if poll_timeout_ms > 0 and time.time() > t_end:
                    print(f"[Worker] Remote poll TIMEOUT after {poll_timeout_ms}ms! Returning empty result.")
                    print("[Worker] Please check if 'wsl_infer_server.py' is running and healthy.")

                # IMPORTANT: return labels with the same length as input points.
                # UI will drop labels if shape mismatches point count.
                empty_labels = np.zeros((int(pts.shape[0]),), dtype=np.int32)
                return DetectionResult(boxes=[]), SegmentationResult(labels=empty_labels, classes=["背景", "缺陷"])
        else:
            header = {
                "points_shape": pts.shape,
                "has_intensity": intensity is not None,
            }
            _REMOTE_REQ.send_json(header, flags=zmq.SNDMORE)
            _REMOTE_REQ.send(pts.tobytes(), flags=zmq.SNDMORE if intensity is not None else 0)
            if intensity is not None:
                inten = np.ascontiguousarray(intensity, dtype=np.float32)
                _REMOTE_REQ.send(inten.tobytes())
            resp = _REMOTE_REQ.recv_json()
    except Exception as e:
        # REQ/REP can get stuck after a timeout; reset socket for stability.
        try:
            print(f"[Worker] Remote infer socket error, resetting: {e}")
        except Exception:
            pass
        _reset_socket()
        raise
    if isinstance(resp, dict) and resp.get("error"):
        raise RuntimeError(f"Remote inference error: {resp.get('error')}")

    if os.environ.get("DIANYUN_REMOTE_DEBUG", "1") == "1":
        try:
            boxes_len = len(resp.get("boxes", [])) if isinstance(resp, dict) else -1
            labels_len = len(resp.get("labels", [])) if isinstance(resp, dict) else -1
            print(f"[Worker] Remote resp summary: boxes={boxes_len}, labels={labels_len}, keys={list(resp.keys()) if isinstance(resp, dict) else type(resp)}")
        except Exception:
            pass

    boxes_in = resp.get("boxes", []) if isinstance(resp, dict) else []
    boxes: list[DefectBox] = []
    for b in boxes_in:
        boxes.append(
            DefectBox(
                defect_id=int(b["defect_id"]),
                defect_type=str(b["defect_type"]),
                confidence=float(b["confidence"]),
                center_xyz=(
                    float(b["center_xyz"][0]),
                    float(b["center_xyz"][1]),
                    float(b["center_xyz"][2]),
                ),
                size_xyz=(
                    float(b["size_xyz"][0]),
                    float(b["size_xyz"][1]),
                    float(b["size_xyz"][2]),
                ),
            )
        )

    det = DetectionResult(boxes=boxes)

    labels_in = resp.get("labels", []) if isinstance(resp, dict) else []
    classes_in = resp.get("classes", []) if isinstance(resp, dict) else []
    labels = np.asarray(labels_in, dtype=np.int32)
    if os.environ.get("DIANYUN_REMOTE_DEBUG", "1") == "1":
        try:
            nonzero = int(np.count_nonzero(labels)) if labels is not None else 0
            print(f"[Worker] Remote labels stats: len={int(labels.shape[0]) if labels is not None else 0} nonzero={nonzero}")
        except Exception:
            pass
    seg = SegmentationResult(labels=labels, classes=list(classes_in) if classes_in else [])
    return det, seg

def run_detection_and_segmentation(
    points_xyz: np.ndarray,
    intensity: Optional[np.ndarray],
    det_cfg: Dict[str, Any],
    seg_cfg: Dict[str, Any],
) -> Tuple[DetectionResult, SegmentationResult]:
    global _DETECTION_MODULE, _SEGMENTATION_MODULE
    
    # Debug print to terminal
    print(f"[Worker] Starting inference task for {len(points_xyz)} points...")
    
    frame = PointCloudFrame(
        points_xyz=points_xyz, intensity=intensity, timestamp_ms=None
    )

    remote_env = os.environ.get("DIANYUN_REMOTE_INFER")
    if remote_env is None:
        use_remote = os.name == "nt"
    else:
        use_remote = remote_env == "1"

    if use_remote:
        print("[Worker] Running remote detection+segmentation...")
        det, seg = _remote_infer_detection_and_segmentation(points_xyz, intensity)
        print("[Worker] Inference task completed.")
        return det, seg

    # Initialize or reuse DetectionModule (local)
    if _DETECTION_MODULE is None:
        print("[Worker] Initializing DetectionModule...")
        _DETECTION_MODULE = DetectionModule(DetectionConfig(**det_cfg))

    # Initialize or reuse SegmentationModule (local)
    if _SEGMENTATION_MODULE is None:
        print("[Worker] Initializing SegmentationModule...")
        _SEGMENTATION_MODULE = SegmentationModule(SegmentationConfig(**seg_cfg))

    print("[Worker] Running detection...")
    det = _DETECTION_MODULE.run(frame)
    print("[Worker] Running segmentation...")
    seg = _SEGMENTATION_MODULE.run(frame, det)

    print("[Worker] Inference task completed.")
    return det, seg


class AcquisitionPreprocessWorker(QObject):
    frameReady = pyqtSignal(object, object)
    log = pyqtSignal(str)
    stopped = pyqtSignal()

    def __init__(
        self,
        acq_cfg: AcquisitionConfig,
        pre_cfg: PreprocessConfig,
        interval_ms: int = 50,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._acq_cfg = acq_cfg
        self._pre_cfg = pre_cfg
        self._interval_ms = interval_ms
        self._is_running = False
        self._timer: Optional[QTimer] = None
        self._acq: Optional[AcquisitionModule] = None
        self._pre: Optional[PreprocessModule] = None
        self._frame_count = 0
        self._acq = AcquisitionModule(acq_cfg)
        self._pre = PreprocessModule(pre_cfg)
        self._source_logged = False

    @pyqtSlot()
    def start(self) -> None:
        if self._is_running:
            return
        self._is_running = True
        self._timer = QTimer(self)
        self._timer.setInterval(self._interval_ms)
        self._timer.timeout.connect(self._process_one_frame)
        self._timer.start()
        
        mode_str = "真实流" if not self._acq_cfg.use_mock else "模拟流"
        self.log.emit(f"采集线程启动 ({mode_str})")

    @pyqtSlot()
    def stop(self) -> None:
        self._is_running = False
        if self._timer is not None:
            self._timer.stop()
            self._timer.deleteLater()
            self._timer = None
        
        # 停止时主动断开 SDK
        self.disconnect_sdk()
        
        mode_str = "真实流" if not self._acq_cfg.use_mock else "模拟流"
        self.log.emit(f"采集线程停止 ({mode_str})")
        self.stopped.emit()

    def disconnect_sdk(self) -> None:
        """释放 SDK 资源"""
        if self._acq:
            # AcquisitionModule 的 cleanup 会调用 TiticSDKWrapper 的 disconnect
            self._acq.cleanup()

    def _process_one_frame(self) -> None:
        if not self._is_running or self._acq is None or self._pre is None:
            return

        try:
            if not hasattr(self, "_dbg_last_try_get"):
                self._dbg_last_try_get = 0.0
            now = time.time()
            if now - float(self._dbg_last_try_get) > 2.0:
                self._dbg_last_try_get = now
                print("[Worker] 正在尝试获取帧...")
            raw = self._acq.get_frame()
            if raw is None:
                # 没有任何数据返回，直接退出本次循环
                return
            
            print(f"[Worker] 获取到原始帧，点数: {raw.points_xyz.shape[0] if raw.points_xyz is not None else 0}")
            
            if raw.points_xyz is not None:
                if not self._source_logged:
                    if self._acq.is_sdk_connected():
                        self.log.emit(f"采集源：Titic SDK ({self._acq_cfg.camera_ip})")
                    elif self._acq.is_bridge_receiving():
                        self.log.emit(f"采集源：桥接 ({self._acq_cfg.bridge_ip}:{self._acq_cfg.bridge_port})")
                    elif self._acq.is_using_mock():
                        self.log.emit("采集源：模拟数据")
                    self._source_logged = True

                self._frame_count += 1
                print(f"[Worker] 开始预处理帧 {self._frame_count}...")
                pre = self._pre.run(raw)
                print(f"[Worker] 预处理完成，剩余点数: {pre.points_xyz.shape[0]}")
                
                if self._frame_count % 50 == 0:
                    print(f"[Worker] 采集并预处理帧 {self._frame_count}, 点数: {pre.points_xyz.shape[0]}")
                
                self.frameReady.emit(raw, pre)
            else:
                print("[Worker] raw.points_xyz 为 None")
        except Exception as e:
            import traceback
            print(f"[Worker] 采集处理异常: {e}")
            traceback.print_exc()
        finally:
            pass


def det_cfg_to_dict(cfg: DetectionConfig) -> Dict[str, Any]:
    return asdict(cfg)


def seg_cfg_to_dict(cfg: SegmentationConfig) -> Dict[str, Any]:
    return asdict(cfg)
