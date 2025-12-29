from __future__ import annotations

import os
import threading
from typing import Any, Dict, Optional

import numpy as np
import zmq

from app.core.types import DetectionResult, PointCloudFrame
from app.modules.detection import DetectionConfig, DetectionModule


_DET: Optional[DetectionModule] = None
_DET_LOCK = threading.Lock()


def _ensure_det() -> DetectionModule:
    global _DET
    with _DET_LOCK:
        if _DET is None:
            cfg = DetectionConfig()
            _DET = DetectionModule(cfg)
        return _DET


def _det_to_payload(det: DetectionResult) -> Dict[str, Any]:
    boxes = []
    for b in det.boxes:
        boxes.append(
            {
                "defect_id": int(b.defect_id),
                "defect_type": str(b.defect_type),
                "confidence": float(b.confidence),
                "center_xyz": [float(b.center_xyz[0]), float(b.center_xyz[1]), float(b.center_xyz[2])],
                "size_xyz": [float(b.size_xyz[0]), float(b.size_xyz[1]), float(b.size_xyz[2])],
            }
        )
    return {"boxes": boxes}


def main() -> int:
    host = os.environ.get("DIANYUN_INFER_BIND", "0.0.0.0")
    port = int(os.environ.get("DIANYUN_INFER_PORT", "5566"))
    addr = f"tcp://{host}:{port}"

    ctx = zmq.Context.instance()
    sock = ctx.socket(zmq.REP)
    sock.bind(addr)

    print(f"[InferServer] Listening on {addr}")
    print("[InferServer] WSL side: uses CUDA/torch here. Windows should connect via tcp.")

    det_mod = _ensure_det()
    _ = det_mod

    while True:
        header = sock.recv_json()
        pts_bytes = sock.recv()

        pts_shape = tuple(header["points_shape"])
        points_xyz = np.frombuffer(pts_bytes, dtype=np.float32).reshape(pts_shape)

        intensity = None
        if header.get("has_intensity"):
            inten_bytes = sock.recv()
            intensity = np.frombuffer(inten_bytes, dtype=np.float32)

        frame = PointCloudFrame(points_xyz=points_xyz, intensity=intensity, timestamp_ms=None)

        try:
            det = _ensure_det().run(frame)
            sock.send_json(_det_to_payload(det))
        except Exception as e:
            sock.send_json({"error": str(e), "boxes": []})


if __name__ == "__main__":
    raise SystemExit(main())
