from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict, Optional, Tuple

import numpy as np
from PyQt5.QtCore import QObject, QTimer, pyqtSignal, pyqtSlot

from app.core.types import DetectionResult, PointCloudFrame, SegmentationResult
from app.modules.acquisition import AcquisitionConfig, AcquisitionModule
from app.modules.detection import DetectionConfig, DetectionModule
from app.modules.preprocessing import PreprocessConfig, PreprocessModule
from app.modules.segmentation import SegmentationConfig, SegmentationModule


def run_detection_and_segmentation(
    points_xyz: np.ndarray,
    intensity: Optional[np.ndarray],
    det_cfg: Dict[str, Any],
    seg_cfg: Dict[str, Any],
) -> Tuple[DetectionResult, SegmentationResult]:
    frame = PointCloudFrame(
        points_xyz=points_xyz, intensity=intensity, timestamp_ms=None
    )

    det = DetectionModule(DetectionConfig(**det_cfg)).run(frame)
    seg = SegmentationModule(SegmentationConfig(**seg_cfg)).run(frame, det)

    return det, seg


class AcquisitionPreprocessWorker(QObject):
    frameReady = pyqtSignal(object, object)
    log = pyqtSignal(str)
    stopped = pyqtSignal()

    def __init__(
        self,
        acq_cfg: AcquisitionConfig,
        pre_cfg: PreprocessConfig,
        interval_ms: int = 100,
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._acq = AcquisitionModule(acq_cfg)
        self._pre = PreprocessModule(pre_cfg)
        self._interval_ms = int(interval_ms)

        self._timer: Optional[QTimer] = None
        self._running = False

    @pyqtSlot()
    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._timer = QTimer(self)
        self._timer.setInterval(self._interval_ms)
        self._timer.timeout.connect(self._tick)
        self._timer.start()
        self.log.emit("采集线程启动（模拟）")

    @pyqtSlot()
    def stop(self) -> None:
        self._running = False
        if self._timer is not None:
            self._timer.stop()
            self._timer.deleteLater()
            self._timer = None
        self.log.emit("采集线程停止（模拟）")
        self.stopped.emit()

    def _tick(self) -> None:
        if not self._running:
            return
        raw = self._acq.get_frame()
        pre = self._pre.run(raw)
        self.frameReady.emit(raw, pre)


def det_cfg_to_dict(cfg: DetectionConfig) -> Dict[str, Any]:
    return asdict(cfg)


def seg_cfg_to_dict(cfg: SegmentationConfig) -> Dict[str, Any]:
    return asdict(cfg)
