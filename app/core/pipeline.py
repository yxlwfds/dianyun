from __future__ import annotations

from dataclasses import dataclass

from app.core.types import DetectionResult, PointCloudFrame, SegmentationResult
from app.modules.acquisition import AcquisitionModule
from app.modules.preprocessing import PreprocessModule
from app.modules.detection import DetectionModule
from app.modules.segmentation import SegmentationModule


@dataclass
class PipelineOutput:
    raw_frame: PointCloudFrame
    preprocessed_frame: PointCloudFrame
    detection: DetectionResult
    segmentation: SegmentationResult


class Pipeline:
    def __init__(
        self,
        acquisition: AcquisitionModule,
        preprocess: PreprocessModule,
        detection: DetectionModule,
        segmentation: SegmentationModule,
    ) -> None:
        self._acq = acquisition
        self._pre = preprocess
        self._det = detection
        self._seg = segmentation

    def step(self) -> PipelineOutput:
        raw = self._acq.get_frame()
        pre = self._pre.run(raw)
        det = self._det.run(pre)
        seg = self._seg.run(pre, det)
        return PipelineOutput(
            raw_frame=raw,
            preprocessed_frame=pre,
            detection=det,
            segmentation=seg,
        )
