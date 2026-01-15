from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

import numpy as np

from pathlib import Path

from app.core.types import PointCloudFrame
from app.modules.titic_sdk_wrapper import TiticSDKWrapper


import zmq

@dataclass
class AcquisitionConfig:
    use_mock: bool = False
    camera_ip: str = "192.168.72.188"
    points_per_frame: int = 120_000
    rope_length: float = 1.2
    rope_radius: float = 0.06
    noise_sigma: float = 0.002
    # 桥接模式配置 (默认为 True)
    use_bridge: bool = False
    bridge_ip: str = "127.0.0.1" # WSL 访问 Windows 的 IP 通常是宿主机 IP
    bridge_port: int = 5555

    use_replay: bool = False
    replay_dir: str = ""
    replay_loop: bool = False


class AcquisitionModule:
    def __init__(self, config: AcquisitionConfig | None = None) -> None:
        self._cfg = config or AcquisitionConfig()
        self._phase = 0.0
        self._sdk: Optional[TiticSDKWrapper] = None
        self._sdk_connected = False
        self._bridge_receiving = False
        self._using_mock_fallback = False

        self._replay_files: list[Path] = []
        self._replay_idx = 0
        self._replay_done_logged = False
        
        # 桥接模式相关
        self._zmq_context = None
        self._zmq_socket = None
        self._latest_bridge_frame = None
        
        if self._cfg.use_replay and str(self._cfg.replay_dir or "").strip():
            self._setup_replay()
        elif self._cfg.use_bridge:
            self._setup_bridge()
        elif not self._cfg.use_mock and os.name == 'nt':
            sdk_dll = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../TiticProfileSDK_v2.6.0.1/bin/titic-profilometer_sdk.dll"))
            try:
                self._sdk = TiticSDKWrapper(sdk_dll)
                if self._sdk.connect(self._cfg.camera_ip):
                    if self._sdk.start_capture():
                        self._sdk_connected = True
                    else:
                        print(f"Failed to start capture at {self._cfg.camera_ip}, falling back to mock.")
                        self._sdk = None
                        self._using_mock_fallback = True
                else:
                    print(f"Failed to connect to camera at {self._cfg.camera_ip}, falling back to mock.")
                    self._sdk = None
                    self._using_mock_fallback = True
            except Exception as e:
                print(f"Failed to load SDK: {e}, falling back to mock.")
                self._sdk = None
                self._using_mock_fallback = True

    def is_using_mock(self) -> bool:
        return bool(self._cfg.use_mock or self._using_mock_fallback)

    def is_sdk_connected(self) -> bool:
        return bool(self._sdk is not None and self._sdk_connected)

    def cleanup(self) -> None:
        """显式释放资源，关闭 SDK 连接或 ZMQ 套接字"""
        if self._sdk:
            self._sdk.disconnect()
            self._sdk = None
            self._sdk_connected = False
        
        if self._zmq_socket:
            self._zmq_socket.close()
            self._zmq_socket = None
        if self._zmq_context:
            self._zmq_context.term()
            self._zmq_context = None
        print("[AcquisitionModule] 资源已释放。")

    def _setup_replay(self) -> None:
        try:
            d = Path(str(self._cfg.replay_dir)).expanduser()
            self._replay_files = sorted(d.glob("frame_*.npz"))
            self._replay_idx = 0
            self._replay_done_logged = False
            print(f"[AcquisitionModule] Replay enabled: dir={d}, frames={len(self._replay_files)}")
        except Exception as e:
            print(f"[AcquisitionModule] Failed to setup replay: {e}")
            self._replay_files = []
            self._replay_idx = 0

    def is_replay(self) -> bool:
        return bool(self._cfg.use_replay and str(self._cfg.replay_dir or "").strip())

    def _get_replay_frame(self) -> Optional[PointCloudFrame]:
        if not self._replay_files:
            if not self._replay_done_logged:
                self._replay_done_logged = True
                print("[AcquisitionModule] Replay has no frames")
            return None

        if self._replay_idx >= len(self._replay_files):
            if self._cfg.replay_loop:
                self._replay_idx = 0
            else:
                if not self._replay_done_logged:
                    self._replay_done_logged = True
                    print("[AcquisitionModule] Replay finished")
                return None

        fp = self._replay_files[self._replay_idx]
        self._replay_idx += 1

        data = np.load(fp, allow_pickle=False)
        pts = np.asarray(data["points_xyz"], dtype=np.float32)
        inten = None
        if "intensity" in data.files:
            inten = np.asarray(data["intensity"], dtype=np.float32)
        ts = data.get("timestamp_ms", None)
        timestamp_ms = int(ts) if ts is not None else None
        return PointCloudFrame(points_xyz=pts, intensity=inten, timestamp_ms=timestamp_ms)

    def _setup_bridge(self):
        try:
            self._zmq_context = zmq.Context()
            self._zmq_socket = self._zmq_context.socket(zmq.SUB)
            # 订阅模式需要设置过滤器，"" 表示订阅所有消息
            self._zmq_socket.setsockopt_string(zmq.SUBSCRIBE, "")
            # 给予一点超时，防止阻塞
            self._zmq_socket.setsockopt(zmq.RCVTIMEO, 100)
            
            # 连接到 Windows 宿主机的 IP
            addr = f"tcp://{self._cfg.bridge_ip}:{self._cfg.bridge_port}"
            self._zmq_socket.connect(addr)
            print(f"Connecting to data bridge at {addr}...")
        except Exception as e:
            print(f"Failed to setup bridge: {e}")

    def get_frame(self) -> Optional[PointCloudFrame]:
        if self.is_replay():
            return self._get_replay_frame()

        if self._cfg.use_bridge and self._zmq_socket:
            try:
                # 尝试接收 multipart 消息: [header_json, points_bin, intensity_bin]
                header = self._zmq_socket.recv_json()
                if header:
                    self._bridge_receiving = True
                    if not hasattr(self, "_bridge_connected_logged"):
                        self._bridge_connected_logged = True
                        # 使用 print 会输出到终端，如果需要 UI 日志，采集线程通常通过回调或队列处理
                        # 这里先在终端确认连接
                        print(f"DEBUG: Bridge connection active, receiving data from {self._cfg.bridge_ip}")
                        
                    pts_bytes = self._zmq_socket.recv()
                    points = np.frombuffer(pts_bytes, dtype=np.float32).reshape(header["points_shape"])
                    
                    if header.get("frame_id", 0) % 50 == 0:
                        print(f"DEBUG: Bridge received frame {header.get('frame_id')}, points: {points.shape[0]}")
                    
                    intensity = None
                    if header.get("has_intensity"):
                        intensity_bytes = self._zmq_socket.recv()
                        intensity = np.frombuffer(intensity_bytes, dtype=np.float32)
                        
                    return PointCloudFrame(
                        points_xyz=points,
                        intensity=intensity,
                        timestamp_ms=header["timestamp"]
                    )
            except zmq.Again:
                # 超时，如果没有数据则返回之前的帧或 mock
                pass
            except Exception as e:
                print(f"Bridge recv error: {e}")

        if self._sdk:
            frame = self._sdk.get_frame()
            if frame:
                return frame

        # Fallback to None if no data is available from bridge or SDK
        return None
