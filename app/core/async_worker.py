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


def _remote_infer_detection(
    points_xyz: np.ndarray,
    intensity: Optional[np.ndarray],
) -> DetectionResult:
    global _REMOTE_CTX, _REMOTE_REQ

    host = os.environ.get("DIANYUN_INFER_HOST", "127.0.0.1")
    port = int(os.environ.get("DIANYUN_INFER_PORT", "5566"))
    addr = f"tcp://{host}:{port}"

    if _REMOTE_CTX is None:
        _REMOTE_CTX = zmq.Context.instance()
    if _REMOTE_REQ is None:
        _REMOTE_REQ = _REMOTE_CTX.socket(zmq.REQ)
        _REMOTE_REQ.setsockopt(zmq.RCVTIMEO, 5000)
        _REMOTE_REQ.setsockopt(zmq.SNDTIMEO, 5000)
        _REMOTE_REQ.connect(addr)
        print(f"[Worker] Remote infer enabled, connecting to {addr}...")

    pts = np.ascontiguousarray(points_xyz, dtype=np.float32)
    header: Dict[str, Any] = {
        "points_shape": pts.shape,
        "has_intensity": intensity is not None,
    }
    _REMOTE_REQ.send_json(header, flags=zmq.SNDMORE)
    _REMOTE_REQ.send(pts.tobytes(), flags=zmq.SNDMORE if intensity is not None else 0)
    if intensity is not None:
        inten = np.ascontiguousarray(intensity, dtype=np.float32)
        _REMOTE_REQ.send(inten.tobytes())

    resp = _REMOTE_REQ.recv_json()
    if isinstance(resp, dict) and resp.get("error"):
        raise RuntimeError(f"Remote inference error: {resp.get('error')}")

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
    return DetectionResult(boxes=boxes)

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

    # Initialize or reuse DetectionModule (local) unless remote is enabled
    if not use_remote and _DETECTION_MODULE is None:
        print("[Worker] Initializing DetectionModule...")
        _DETECTION_MODULE = DetectionModule(DetectionConfig(**det_cfg))
    
    # Initialize or reuse SegmentationModule
    if _SEGMENTATION_MODULE is None:
        print("[Worker] Initializing SegmentationModule...")
        _SEGMENTATION_MODULE = SegmentationModule(SegmentationConfig(**seg_cfg))

    print("[Worker] Running detection...")
    if use_remote:
        det = _remote_infer_detection(points_xyz, intensity)
    else:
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
