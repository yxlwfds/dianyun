import os
import sys
import time
import socket
import json
import numpy as np
import zmq

# 将当前目录加入路径以便导入 app.modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.modules.acquisition import AcquisitionModule, AcquisitionConfig
from app.utils.admin_utils import is_admin, run_as_admin, setup_firewall_rules

def run_bridge():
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
    socket = context.socket(zmq.PUB)
    # 绑定到所有接口，端口 5555
    socket.bind("tcp://0.0.0.0:5555")
    
    # 获取本机 IP
    hostname = socket.gethostname()
    local_ip = socket.gethostbyname(hostname)
    
    print("Windows Data Bridge 已启动...")
    print(f"本机名称: {hostname}")
    print(f"本机 IP (建议在调试机中使用此 IP): {local_ip}")
    print("正在监听端口: 5555")
    print("请在调试机侧启动主程序并在 UI 中选择桥接模式。")

    try:
        frame_count = 0
        while True:
            # 采集一帧
            frame = acq.get_frame()
            
            if frame and frame.points_xyz is not None:
                frame_count += 1
                # 优化数据传输：使用二进制格式
                pts_bytes = frame.points_xyz.tobytes()
                intensity_bytes = frame.intensity.tobytes() if frame.intensity is not None else b''
                
                # 发送 multipart 消息: [header_json, points_bin, intensity_bin]
                header = {
                    "timestamp": frame.timestamp_ms,
                    "points_shape": frame.points_xyz.shape,
                    "has_intensity": frame.intensity is not None,
                    "frame_id": frame_count
                }
                socket.send_json(header, flags=zmq.SNDMORE)
                socket.send(pts_bytes, flags=zmq.SNDMORE if frame.intensity is not None else 0)
                if frame.intensity is not None:
                    socket.send(intensity_bytes)
                
                if frame_count % 50 == 0:
                    print(f"[Bridge] 已发送 {frame_count} 帧, 当前点数: {frame.points_xyz.shape[0]}")
                
            time.sleep(0.02) # 提高到约 50FPS，减少延迟
    except KeyboardInterrupt:
        print("Bridge 已停止。")
    finally:
        socket.close()
        context.term()

if __name__ == "__main__":
    run_bridge()
