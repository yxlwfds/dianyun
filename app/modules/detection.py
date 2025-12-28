from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.core.types import DefectBox, DetectionResult, PointCloudFrame


import torch
import sys
import os

# Add DGT-wire-code to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "../../DGT-wire-code")))
from model import DGCNN_partseg

@dataclass
class DetectionConfig:
    max_defects: int = 6
    model_path: str = "DGT-wire-code/pretrained/model.partseg.t7"
    device: str = "cuda" if torch.cuda.is_available() else "cpu"


class DetectionModule:
    def __init__(self, config: DetectionConfig | None = None) -> None:
        self._cfg = config or DetectionConfig()
        self._next_id = 1
        self._model = None
        self._device = torch.device(self._cfg.device)
        self._load_model()

    def _load_model(self):
        try:
            # Note: DGCNN_partseg needs seg_num and class_choice
            # For defect detection, we might need a specific configuration
            self._model = DGCNN_partseg(args=None, num_classes=50).to(self._device)
            if os.path.exists(self._cfg.model_path):
                self._model.load_state_dict(torch.load(self._cfg.model_path, map_location=self._device))
                self._model.eval()
        except Exception as e:
            print(f"Failed to load DGT-wire-code model: {e}")
            self._model = None

    def run(self, frame: PointCloudFrame) -> DetectionResult:
        if self._model is not None:
            # Implement real inference here
            # For now, still use mock logic but with real model placeholder
            pass
        
        pts = frame.points_xyz
        x = pts[:, 0]

        n = np.random.randint(2, max(3, self._cfg.max_defects + 1))
        boxes: list[DefectBox] = []
        for _ in range(n):
            center_x = float(np.random.uniform(x.min() * 0.7, x.max() * 0.7))
            center_y = float(np.random.uniform(-0.6, 0.6))
            center_z = float(np.random.uniform(-0.6, 0.6))

            size_x = float(np.random.uniform(0.18, 0.32))
            size_y = float(np.random.uniform(0.18, 0.30))
            size_z = float(np.random.uniform(0.18, 0.30))

            defect_type = np.random.choice(["断丝", "磨损", "锈蚀", "异物"])
            conf = float(np.random.uniform(0.85, 0.99))

            boxes.append(
                DefectBox(
                    defect_id=self._next_id,
                    defect_type=str(defect_type),
                    confidence=conf,
                    center_xyz=(center_x, center_y, center_z),
                    size_xyz=(size_x, size_y, size_z),
                )
            )
            self._next_id += 1

        boxes.sort(key=lambda b: -b.confidence)
        return DetectionResult(boxes=boxes)
