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
    frameUpdated = pyqtSignal(object, object, object)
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

        self._executor = concurrent.futures.ProcessPoolExecutor(max_workers=1)
        self._infer_future: Optional[concurrent.futures.Future] = None
        self._pending_infer_input: Optional[tuple[np.ndarray, Optional[np.ndarray]]] = (
            None
        )

        self._acq_thread = QThread(self)
        self._acq_worker: Optional[AcquisitionPreprocessWorker] = None

        self._latest_pre = None
        self._latest_det = None
        self._latest_seg = None

    def is_running(self) -> bool:
        return self._acq_thread.isRunning()

    def start(self) -> None:
        if self._acq_worker is None:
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
            self._acq_worker.deleteLater()
            self._acq_worker = None

        self._pending_infer_input = None

    def shutdown(self) -> None:
        self.stop()
        try:
            self._executor.shutdown(wait=False, cancel_futures=True)
        except TypeError:
            self._executor.shutdown(wait=False)

    def _on_frame_ready(self, raw, pre) -> None:
        self._latest_pre = pre
        self.frameUpdated.emit(pre, self._latest_det, self._latest_seg)
        self._submit_inference_if_needed(pre)

    def _submit_inference_if_needed(self, pre) -> None:
        pts = np.asarray(pre.points_xyz, dtype=np.float32)
        inten = (
            np.asarray(pre.intensity, dtype=np.float32)
            if pre.intensity is not None
            else None
        )

        if self._infer_future is not None and not self._infer_future.done():
            self._pending_infer_input = (pts, inten)
            self.log.emit("推理忙：已丢弃旧帧，等待最新帧")
            return

        self._pending_infer_input = None
        det_cfg = det_cfg_to_dict(self._det_cfg)
        seg_cfg = seg_cfg_to_dict(self._seg_cfg)

        future = self._executor.submit(
            run_detection_and_segmentation, pts, inten, det_cfg, seg_cfg
        )
        self._infer_future = future
        self.log.emit("推理提交（进程池）")

        self_ref = weakref.ref(self)

        def _done_callback(f: concurrent.futures.Future) -> None:
            self_obj = self_ref()
            if self_obj is None:
                return
            try:
                det, seg = f.result()
            except Exception as e:
                msg = f"推理异常：{e}"
                QTimer.singleShot(0, lambda m=msg: self_obj.log.emit(m))
                return

            def _emit() -> None:
                self_obj._latest_det = det
                self_obj._latest_seg = seg
                self_obj.log.emit("推理完成：结果已更新")
                self_obj.frameUpdated.emit(self_obj._latest_pre, det, seg)
                if (
                    self_obj._pending_infer_input is not None
                    and self_obj._latest_pre is not None
                ):
                    pts2, inten2 = self_obj._pending_infer_input
                    self_obj._pending_infer_input = None
                    det_cfg2 = det_cfg_to_dict(self_obj._det_cfg)
                    seg_cfg2 = seg_cfg_to_dict(self_obj._seg_cfg)
                    future2 = self_obj._executor.submit(
                        run_detection_and_segmentation, pts2, inten2, det_cfg2, seg_cfg2
                    )
                    self_obj._infer_future = future2
                    future2.add_done_callback(_done_callback)

            QTimer.singleShot(0, _emit)

        future.add_done_callback(_done_callback)
