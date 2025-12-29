from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.types import DetectionResult, PointCloudFrame, SegmentationResult


import sys
import os

try:
    import torch
except Exception:  # pragma: no cover
    torch = None

# seg_model content has been moved to root
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../")))

@dataclass
class SegmentationConfig:
    defect_influence_scale: float = 1.0
    model_config: str = "configs/s3dis/semseg-spunet-v1m1-0-base.py"
    model_path: str = "exp/s3dis/semseg-spunet-v1m1-0-base/model/model_best.pth"
    device: str = "cuda" if (torch is not None and torch.cuda.is_available()) else "cpu"


class SegmentationModule:
    def __init__(self, config: SegmentationConfig | None = None) -> None:
        self._cfg = config or SegmentationConfig()
        self._classes = ["背景", "缺陷"]
        self._model = None
        if torch is not None:
            self._device = torch.device(self._cfg.device)
        else:
            self._device = None
        self._load_model()

    def _load_model(self):
        try:
            # Pointcept model loading logic would go here
            # Since Pointcept uses a complex config system, this is a placeholder
            pass
        except Exception as e:
            print(f"Failed to load seg_model: {e}")

    def run(
        self, frame: PointCloudFrame, detection: DetectionResult
    ) -> SegmentationResult:
        if self._model is not None:
            # Implement real inference here
            pass
        
        pts = frame.points_xyz
        labels = np.zeros((pts.shape[0],), dtype=np.int32)

        scale = float(self._cfg.defect_influence_scale)
        for b in detection.boxes:
            cx, cy, cz = b.center_xyz
            sx, sy, sz = b.size_xyz
            sx *= scale
            sy *= scale
            sz *= scale

            in_box = (
                (np.abs(pts[:, 0] - cx) <= sx / 2.0)
                & (np.abs(pts[:, 1] - cy) <= sy / 2.0)
                & (np.abs(pts[:, 2] - cz) <= sz / 2.0)
            )
            labels[in_box] = 1

        return SegmentationResult(labels=labels, classes=list(self._classes))
