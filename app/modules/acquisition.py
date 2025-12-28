from __future__ import annotations

import time
import os
from dataclasses import dataclass
from typing import Optional

import numpy as np

from app.core.types import PointCloudFrame
from app.modules.titic_sdk_wrapper import TiticSDKWrapper


@dataclass
class AcquisitionConfig:
    use_mock: bool = True
    camera_ip: str = "192.168.1.10"
    points_per_frame: int = 120_000
    rope_length: float = 1.2
    rope_radius: float = 0.06
    noise_sigma: float = 0.002


class AcquisitionModule:
    def __init__(self, config: AcquisitionConfig | None = None) -> None:
        self._cfg = config or AcquisitionConfig()
        self._phase = 0.0
        self._sdk: Optional[TiticSDKWrapper] = None
        
        if not self._cfg.use_mock:
            sdk_dll = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../TiticProfileSDK_v2.6.0.1/bin/titic-profilometer_sdk.dll"))
            try:
                self._sdk = TiticSDKWrapper(sdk_dll)
                if self._sdk.connect(self._cfg.camera_ip):
                    self._sdk.start_capture()
                else:
                    print(f"Failed to connect to camera at {self._cfg.camera_ip}, falling back to mock.")
                    self._sdk = None
            except Exception as e:
                print(f"Failed to load SDK: {e}, falling back to mock.")
                self._sdk = None

    def get_frame(self) -> PointCloudFrame:
        if self._sdk:
            frame = self._sdk.get_frame()
            if frame:
                return frame

        # Fallback to mock data
        cfg = self._cfg
        n = int(cfg.points_per_frame)

        t = np.random.uniform(0.0, cfg.rope_length, size=(n,))
        angle = np.random.uniform(0.0, 2.0 * np.pi, size=(n,))
        r = cfg.rope_radius * (0.85 + 0.15 * np.random.rand(n))

        twist = 8.0
        phi = angle + twist * (t / cfg.rope_length) + self._phase

        x = t - cfg.rope_length / 2.0
        y = r * np.cos(phi)
        z = r * np.sin(phi)

        points = np.stack([x, y, z], axis=1).astype(np.float32)
        points += np.random.normal(scale=cfg.noise_sigma, size=points.shape).astype(
            np.float32
        )

        intensity = (0.5 + 0.5 * np.sin(phi)).astype(np.float32)

        self._phase += 0.08
        ts = int(time.time() * 1000)
        return PointCloudFrame(points_xyz=points, intensity=intensity, timestamp_ms=ts)
