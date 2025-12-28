from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Tuple

import numpy as np


Vec3 = Tuple[float, float, float]


@dataclass(frozen=True)
class PointCloudFrame:
    points_xyz: np.ndarray
    intensity: Optional[np.ndarray] = None
    timestamp_ms: Optional[int] = None


@dataclass(frozen=True)
class DefectBox:
    defect_id: int
    defect_type: str
    confidence: float
    center_xyz: Vec3
    size_xyz: Vec3


@dataclass(frozen=True)
class DetectionResult:
    boxes: List[DefectBox]


@dataclass(frozen=True)
class SegmentationResult:
    labels: np.ndarray
    classes: List[str]
