import os
import sys
import time
import socket
import json
import numpy as np
import zmq
import argparse
import datetime as _dt
from pathlib import Path

# 将当前目录加入路径以便导入 app.modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.modules.acquisition import AcquisitionModule, AcquisitionConfig
from app.utils.admin_utils import is_admin, run_as_admin, setup_firewall_rules

def _ensure_dir(p: Path) -> None:
    p.mkdir(parents=True, exist_ok=True)


def _now_ts_dir() -> str:
    return _dt.datetime.now().strftime("%Y%m%d_%H%M%S")


def _save_frame_npz(*, out_dir: Path, frame_id: int, frame) -> None:
    pts = frame.points_xyz
    inten = frame.intensity
    ts = frame.timestamp_ms
    if ts is None:
        ts = int(time.time() * 1000)
    fn = out_dir / f"frame_{frame_id:06d}.npz"
    if inten is None:
        np.savez_compressed(fn, points_xyz=np.asarray(pts, dtype=np.float32), timestamp_ms=int(ts))
        return
    np.savez_compressed(
        fn,
        points_xyz=np.asarray(pts, dtype=np.float32),
        intensity=np.asarray(inten, dtype=np.float32),
        timestamp_ms=int(ts),
    )


def _send_frame(*, pub, frame_id: int, frame) -> None:
    if frame is None or frame.points_xyz is None:
        return

    pts = np.asarray(frame.points_xyz, dtype=np.float32)
    pts_bytes = pts.tobytes()
    intensity_bytes = frame.intensity.tobytes() if frame.intensity is not None else b""
    ts = frame.timestamp_ms
    if ts is None:
        ts = int(time.time() * 1000)

    header = {
        "timestamp": int(ts),
        "points_shape": pts.shape,
        "has_intensity": frame.intensity is not None,
        "frame_id": int(frame_id),
    }
    pub.send_json(header, flags=zmq.SNDMORE)
    pub.send(pts_bytes, flags=zmq.SNDMORE if frame.intensity is not None else 0)
    if frame.intensity is not None:
        pub.send(intensity_bytes)


def run_bridge(*, record_dir: str | None = None):
    # 检查并获取管理员权限
    if not is_admin():
        if run_as_admin():
            return

    # 设置防火墙
    if is_admin():
        setup_firewall_rules()

    # 1. 初始化 SDK 采集模块 (Windows 侧)
    config = AcquisitionConfig(use_mock=False, camera_ip="192.168.72.188")
    acq = AcquisitionModule(config)
    
    # 2. 建立 ZMQ 服务器 (发布者模式)
    context = zmq.Context()
    pub = context.socket(zmq.PUB)
    # 绑定到所有接口，端口 5555
    pub.bind("tcp://0.0.0.0:5555")
    
    # 获取本机 IP
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    print("Windows Data Bridge 已启动...")
    print(f"本机名称: {hostname}")
    print(f"本机 IP (建议在调试机中使用此 IP): {local_ip}")
    print("正在监听端口: 5555")
    print("请在调试机侧启动主程序并在 UI 中选择桥接模式。")

    rec_dir: Path | None = None
    if record_dir:
        rec_dir = Path(record_dir)
    else:
        rec_dir = None

    if rec_dir is not None:
        _ensure_dir(rec_dir)
        meta = {
            "created_at": _dt.datetime.now().isoformat(),
            "source": "windows_bridge",
            "camera_ip": config.camera_ip,
            "port": 5555,
        }
        (rec_dir / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[Bridge] recording enabled: {rec_dir}")

    try:
        frame_count = 0
        while True:
            # 采集一帧
            frame = acq.get_frame()
            
            if frame and frame.points_xyz is not None:
                frame_count += 1
                _send_frame(pub=pub, frame_id=frame_count, frame=frame)
                if rec_dir is not None:
                    _save_frame_npz(out_dir=rec_dir, frame_id=frame_count, frame=frame)
                
                if frame_count % 50 == 0:
                    print(f"[Bridge] 已发送 {frame_count} 帧, 当前点数: {frame.points_xyz.shape[0]}")
                
            time.sleep(0.02) # 提高到约 50FPS，减少延迟
    except KeyboardInterrupt:
        print("Bridge 已停止。")
    finally:
        pub.close()
        context.term()


def run_replay(*, input_dir: str, speed: float = 1.0, loop: bool = False) -> None:
    in_dir = Path(input_dir)
    if not in_dir.exists() or not in_dir.is_dir():
        raise FileNotFoundError(f"replay input_dir not found: {in_dir}")

    npz_files = sorted(in_dir.glob("frame_*.npz"))
    if not npz_files:
        raise FileNotFoundError(f"no frame_*.npz found in: {in_dir}")

    speed = float(speed)
    if speed <= 0:
        speed = 1.0

    context = zmq.Context()
    pub = context.socket(zmq.PUB)
    pub.bind("tcp://0.0.0.0:5555")
    print(f"[Replay] publishing on tcp://0.0.0.0:5555, input_dir={in_dir}, frames={len(npz_files)}, speed={speed}")
    time.sleep(0.5)

    try:
        while True:
            last_ts: int | None = None
            frame_id = 0
            for fp in npz_files:
                frame_id += 1
                data = np.load(fp, allow_pickle=False)
                pts = np.asarray(data["points_xyz"], dtype=np.float32)
                inten = None
                if "intensity" in data.files:
                    inten = np.asarray(data["intensity"], dtype=np.float32)
                ts = int(data.get("timestamp_ms", 0))
                if ts <= 0:
                    ts = int(time.time() * 1000)

                if last_ts is not None:
                    dt_ms = max(0, ts - last_ts)
                    time.sleep((dt_ms / 1000.0) / speed)
                last_ts = ts

                class _F:
                    pass

                f = _F()
                f.points_xyz = pts
                f.intensity = inten
                f.timestamp_ms = ts
                _send_frame(pub=pub, frame_id=frame_id, frame=f)

                if frame_id % 50 == 0:
                    print(f"[Replay] sent {frame_id}/{len(npz_files)}")

            if not loop:
                break
    except KeyboardInterrupt:
        print("[Replay] stopped")
    finally:
        pub.close()
        context.term()

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["bridge", "record", "replay"], default="bridge")
    ap.add_argument("--record-dir", default="")
    ap.add_argument("--replay-dir", default="")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--loop", action="store_true")
    args = ap.parse_args()

    if args.mode in {"bridge", "record"}:
        rd = str(args.record_dir or "").strip()
        if args.mode == "record" and not rd:
            rd = str(Path.cwd() / "recordings_scan" / _now_ts_dir())
        run_bridge(record_dir=rd or None)
    else:
        rp = str(args.replay_dir or "").strip()
        if not rp:
            raise SystemExit("--replay-dir is required in replay mode")
        run_replay(input_dir=rp, speed=float(args.speed), loop=bool(args.loop))
