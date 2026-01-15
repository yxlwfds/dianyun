from __future__ import annotations

from dataclasses import dataclass

import os
import numpy as np

from app.core.types import PointCloudFrame


@dataclass
class PreprocessConfig:
    voxel_downsample_ratio: float = 0.45
    denoise_strength: float = 1.0


class PreprocessModule:
    def __init__(self, config: PreprocessConfig | None = None) -> None:
        self._cfg = config or PreprocessConfig()

    def run(self, frame: PointCloudFrame) -> PointCloudFrame:
        pts = frame.points_xyz

        ratio = float(self._cfg.voxel_downsample_ratio)
        if 0.05 < ratio < 1.0:
            keep = np.random.rand(pts.shape[0]) < ratio
            pts = pts[keep]
            inten = frame.intensity[keep] if frame.intensity is not None else None
        else:
            inten = frame.intensity

        zscore = os.environ.get("DIANYUN_PREPROCESS_ZSCORE", "0") == "1"
        if zscore and pts.size > 0:
            mean = pts.mean(axis=0, keepdims=True)
            std = pts.std(axis=0, keepdims=True) + 1e-6
            pts = (pts - mean) / std

        if self._cfg.denoise_strength > 0:
            pts = pts + np.random.normal(
                scale=0.002 / float(self._cfg.denoise_strength), size=pts.shape
            ).astype(np.float32)

        return PointCloudFrame(
            points_xyz=pts.astype(np.float32),
            intensity=inten,
            timestamp_ms=frame.timestamp_ms,
        )
