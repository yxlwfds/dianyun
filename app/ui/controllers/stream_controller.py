from __future__ import annotations

import concurrent.futures
import weakref
from typing import Optional

import numpy as np
from PyQt5.QtCore import QMetaObject, QObject, QThread, QTimer, Qt, pyqtSignal

from app.core.async_worker import (
    AcquisitionPreprocessWorker,
    det_cfg_to_dict,
    run_detection_and_segmentation,
    seg_cfg_to_dict,
)
from app.modules.acquisition import AcquisitionConfig
from app.modules.detection import DetectionConfig
from app.modules.preprocessing import PreprocessConfig
from app.modules.segmentation import SegmentationConfig

class StreamController(QObject):
    frameUpdated = pyqtSignal(object, object, object, object)
    log = pyqtSignal(str)

    def __init__(
        self,
        acq_cfg: AcquisitionConfig,
        pre_cfg: PreprocessConfig,
        det_cfg: DetectionConfig,
        seg_cfg: SegmentationConfig,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._acq_cfg = acq_cfg
        self._pre_cfg = pre_cfg
        self._det_cfg = det_cfg
        self._seg_cfg = seg_cfg
        
        self._log_frame_count = 0
        self._infer_count = 0

        # Use ThreadPoolExecutor to keep everything in the same process.
        # ProcessPoolExecutor often fails in WSL with complex CUDA/OpenGL types.
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        self._infer_future: Optional[concurrent.futures.Future] = None
        self._pending_infer_input: Optional[tuple[np.ndarray, Optional[np.ndarray]]] = (
            None
        )

        self._acq_thread = QThread(self)
        self._acq_worker: Optional[AcquisitionPreprocessWorker] = None

        self._latest_pre = None
        self._latest_raw = None
        self._latest_det = None
        self._latest_seg = None

    def is_running(self) -> bool:
        return self._acq_thread.isRunning()

    def start(self) -> None:
        # 始终重新创建 worker 以确保使用最新的配置（如 IP 或 use_mock 状态）
        if self._acq_worker is not None:
            self.stop()

        self._acq_worker = AcquisitionPreprocessWorker(
            self._acq_cfg,
            self._pre_cfg,
            interval_ms=80,
        )
        self._acq_worker.moveToThread(self._acq_thread)
        self._acq_thread.started.connect(self._acq_worker.start)
        self._acq_worker.frameReady.connect(self._on_frame_ready)
        self._acq_worker.log.connect(self.log)

        if not self._acq_thread.isRunning():
            self._acq_thread.start()
        else:
            # 如果线程已经在运行，直接调用 worker 的 start
            self._acq_worker.start()

    def stop(self) -> None:
        if self._acq_worker is not None and self._acq_thread.isRunning():
            try:
                QMetaObject.invokeMethod(
                    self._acq_worker,
                    "stop",
                    Qt.BlockingQueuedConnection,
                )
            except Exception:
                pass

        if self._acq_thread.isRunning():
            self._acq_thread.quit()
            self._acq_thread.wait(2000)

        if self._acq_worker is not None:
            # 显式断开 SDK 连接
            self._acq_worker.disconnect_sdk()
            self._acq_worker.deleteLater()
            self._acq_worker = None

        self._pending_infer_input = None

    def disconnect_sdk(self) -> None:
        """断开 SDK 连接接口"""
        if self._acq_worker:
            self._acq_worker.disconnect_sdk()

    def shutdown(self) -> None:
        self.stop()
        try:
            self._executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            self._executor.shutdown(wait=False)

    def _on_frame_ready(self, raw, pre) -> None:
        self._latest_raw = raw
        self._latest_pre = pre
        self._log_frame_count += 1
            
        if self._log_frame_count % 50 == 0:
            print(f"[Controller] 收到帧 {self._log_frame_count}, 点数: {pre.points_xyz.shape[0]}")
            
        self.frameUpdated.emit(raw, pre, self._latest_det, self._latest_seg)
        self._submit_inference_if_needed(pre)

    def _submit_inference_if_needed(self, pre) -> None:
        if self._infer_future is not None and not self._infer_future.done():
            pts = np.asarray(pre.points_xyz, dtype=np.float32)
            inten = np.asarray(pre.intensity, dtype=np.float32) if pre.intensity is not None else None
            self._pending_infer_input = (pts, inten)
            return

        self._pending_infer_input = None
        pts = np.asarray(pre.points_xyz, dtype=np.float32)
        inten = np.asarray(pre.intensity, dtype=np.float32) if pre.intensity is not None else None
        
        # Ensure config objects are converted to dict for process pickling
        det_cfg = det_cfg_to_dict(self._det_cfg)
        seg_cfg = seg_cfg_to_dict(self._seg_cfg)

        self._infer_future = self._executor.submit(
            run_detection_and_segmentation, pts, inten, det_cfg, seg_cfg
        )
        
        self_ref = weakref.ref(self)
        def _done_callback(f: concurrent.futures.Future) -> None:
            self_obj = self_ref()
            if self_obj is None:
                return
            
            try:
                det, seg = f.result()
                self_obj._infer_count += 1
                if self_obj._infer_count % 10 == 0:
                    print(f"[Controller] 推理任务 {self_obj._infer_count} 已完成")
                
                def _emit():
                    # CRITICAL: Reset future state in the UI thread before emitting result
                    self_obj._infer_future = None
                    self_obj._latest_det = det
                    self_obj._latest_seg = seg
                    self_obj.log.emit(f"推理完成：检测到 {len(det.boxes)} 个目标")
                    self_obj.frameUpdated.emit(self_obj._latest_raw, self_obj._latest_pre, det, seg)
                    
                    # Check if there is a pending frame that was skipped
                    if self_obj._pending_infer_input is not None and self_obj._latest_pre is not None:
                        # Recursively submit the pending frame
                        self_obj._submit_inference_if_needed(self_obj._latest_pre)
                QTimer.singleShot(0, _emit)
            except Exception as e:
                error_msg = str(e)
                def _error_cleanup():
                    self_obj._infer_future = None
                    msg = f"推理异常：{error_msg}"
                    self_obj.log.emit(msg)
                QTimer.singleShot(0, _error_cleanup)

        self._infer_future.add_done_callback(_done_callback)
