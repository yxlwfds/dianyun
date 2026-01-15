# -*- coding: utf-8 -*-
from __future__ import annotations
from typing import Optional

import numpy as np
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QFont, QImage, QPixmap
from PyQt5.QtWidgets import QMainWindow, QTableWidgetItem, QWidget

from app.modules.acquisition import AcquisitionConfig
from app.modules.preprocessing import PreprocessConfig
from app.modules.detection import DetectionConfig
from app.modules.segmentation import SegmentationConfig
from app.ui.controllers.recording_controller import RecordingController
from app.ui.controllers.stream_controller import StreamController
from app.ui.views.main_window_ui import MainWindowUI

class MainWindow(QMainWindow):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setFont(QFont("Microsoft YaHei")) # 使用微软雅黑以支持中文显示
        self.setWindowTitle("钢丝绳点云缺陷检测与分割系统 - 实验室版本 v1.0".encode('utf-8').decode('utf-8'))
        self.resize(1400, 820)

        self._last_out = None
        self._is_recording = False
        self._module_index = 0
        self._preview_buf: np.ndarray = np.zeros((140, 260), dtype=np.uint8)

        self._latest_pre = None
        self._latest_raw = None
        self._latest_det = None
        self._latest_seg = None

        self._replay_dir: str = ""
        self._sim_scan_running = False

        self._stream: Optional[StreamController] = None
        self._recording: Optional[RecordingController] = None

        self._acq_cfg = AcquisitionConfig()
        self._pre_cfg = PreprocessConfig()
        self._det_cfg = DetectionConfig()
        self._seg_cfg = SegmentationConfig()

        self._ui = MainWindowUI(self._pre_cfg)

        self._ui_timer = QTimer(self)
        self._ui_timer.setInterval(100)
        self._ui_timer.timeout.connect(self._on_ui_tick)

        self._ui.build(
            self,
            on_module_changed=self._on_module_changed,
            on_connect=self._on_connect,
            on_toggle_stream=self._on_toggle_stream,
            on_toggle_record=self._on_toggle_record,
            on_toggle_sim_scan=self._on_toggle_sim_scan,
            on_exposure_changed=self._on_exposure_changed,
            on_sampling_changed=self._on_sampling_changed,
            on_downsample_changed=self._on_downsample_changed,
            on_denoise_changed=self._on_denoise_changed,
        )

        self._stream = StreamController(
            self._acq_cfg,
            self._pre_cfg,
            self._det_cfg,
            self._seg_cfg,
            parent=self,
        )
        self._stream.frameUpdated.connect(self._on_stream_frame_updated)
        self._stream.log.connect(self._append_log)

        self._recording = RecordingController(self._get_preview_pixmap, parent=self)
        self._recording.log.connect(self._append_log)

    def _on_connect(self) -> None:
        if self._ui.conn_status.text().endswith("在线"):
            self._ui.conn_status.setText("连接状态：离线")
            self._ui.conn_status.setStyleSheet("color: #d9534f;")
            self._ui.btn_connect.setText("连接")
            self._append_log("已断开相机")
            self._stop_streaming()
            # 显式断开 SDK 连接
            if self._stream:
                self._stream.disconnect_sdk()
            return

        # Update config based on UI
        selected_text = self._ui.camera_combo.currentText()
        self._acq_cfg.use_mock = "模拟" in selected_text
        self._acq_cfg.use_bridge = "桥接" in selected_text
        
        # 提取 IP 地址（如果存在）
        import re
        ip_match = re.search(r'(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})', selected_text)
        if ip_match:
            self._acq_cfg.camera_ip = ip_match.group(1)
        
        if self._acq_cfg.use_bridge:
            # 在 WSL 中，自动检测宿主机 IP 的几种策略
            import os
            host_ip = "127.0.0.1"
            
            # 策略 1: 从 /etc/resolv.conf 获取 nameserver (WSL 默认网关)
            try:
                if os.path.exists("/etc/resolv.conf"):
                    with open("/etc/resolv.conf", "r") as f:
                        for line in f:
                            if "nameserver" in line:
                                host_ip = line.split()[1]
                                break
            except Exception:
                pass
            
            # 策略 2: 检查常用的 WSL 宿主机 IP 段 (172.x.x.x)
            # 用户 ipconfig 显示 vEthernet (WSL) 是 172.25.32.1
            self._acq_cfg.bridge_ip = host_ip
            
            # 如果自动检测结果看起来不对（比如是 127.0.0.1），可以提供备选
            # 根据用户 ipconfig，172.25.32.1 是最可能的 WSL 宿主机地址
            if host_ip == "127.0.0.1":
                self._acq_cfg.bridge_ip = "172.25.32.1" 

        self._ui.conn_status.setText("连接状态：在线")
        self._ui.conn_status.setStyleSheet("color: #5cb85c;")
        self._ui.btn_connect.setText("断开")
        self._append_log(f"已连接：{selected_text}")
        if self._acq_cfg.use_bridge:
             self._append_log(f"桥接模式：正在连接 Windows 宿主机 {self._acq_cfg.bridge_ip}:5555")
        elif not self._acq_cfg.use_mock:
            self._append_log(f"Titic SDK 已加载，准备连接 IP: {self._acq_cfg.camera_ip}")
        else:
            self._append_log("使用模拟数据源")

    def _on_toggle_record(self) -> None:
        if not self._ui.conn_status.text().endswith("在线"):
            self._append_log("请先连接相机")
            return
        if self._recording is None:
            return
        if self._recording.is_recording():
            self._recording.stop()
            self._is_recording = False
        else:
            self._recording.start()
            self._is_recording = True

    def _auto_select_latest_replay_dir(self) -> str:
        import os
        from pathlib import Path

        # Prefer explicit env override
        env_root = str(os.environ.get("DIANYUN_REPLAY_ROOT", "")).strip()
        candidates = []
        if env_root:
            candidates.append(Path(env_root))

        # Default to repo-root relative recordings_scan
        repo_root = Path(__file__).resolve().parents[2]
        candidates.append(repo_root / "recordings_scan")
        candidates.append(repo_root / "recordings")

        best_dir: Path | None = None
        best_mtime = -1.0
        for root in candidates:
            try:
                if not root.exists() or not root.is_dir():
                    continue
                for d in root.iterdir():
                    if not d.is_dir():
                        continue
                    # must contain at least one frame_*.npz
                    if not any(d.glob("frame_*.npz")):
                        continue
                    m = float(d.stat().st_mtime)
                    if m > best_mtime:
                        best_mtime = m
                        best_dir = d
            except Exception:
                continue

        if best_dir is None:
            return ""
        return str(best_dir)

    def _on_toggle_sim_scan(self) -> None:
        if self._stream is None:
            return

        if self._sim_scan_running:
            self._sim_scan_running = False
            self._stream.stop()
            self._ui_timer.stop()
            self._append_log("模拟扫描停止")
            return

        latest = self._auto_select_latest_replay_dir()
        if not latest:
            self._append_log("未找到可回放的扫描数据（frame_*.npz）。请先保存一次完整扫描到 recordings_scan/<时间戳>/")
            return

        self._replay_dir = latest
        self._ui.replay_path.setText(f"回放目录：{self._replay_dir}")

        # Stop any existing live/bridge stream first.
        if self._stream.is_running():
            self._stream.stop()

        # Switch acquisition source to replay.
        self._acq_cfg.use_replay = True
        self._acq_cfg.replay_dir = self._replay_dir
        self._acq_cfg.replay_loop = False
        self._acq_cfg.use_bridge = False
        self._acq_cfg.use_mock = False

        # Mark UI as online/simulated.
        self._ui.conn_status.setText("连接状态：模拟")
        self._ui.conn_status.setStyleSheet("color: #f0ad4e;")

        self._sim_scan_running = True
        self._stream.start()
        self._ui_timer.start()
        self._append_log(f"回放扫描开始：{self._replay_dir}")

    def _on_module_changed(self, idx: int) -> None:
        self._module_index = int(idx)

        if self._module_index == 2:
            self._ui.table.setHorizontalHeaderLabels(
                ["类别ID", "类别", "点数", "占比"]
            )
        else:
            self._ui.table.setHorizontalHeaderLabels(
                ["缺陷ID", "类型", "置信度", "位置(x,y,z)"]
            )

    def _on_exposure_changed(self, v: int) -> None:
        _ = v

    def _on_sampling_changed(self, v: int) -> None:
        ratio = float(v) / 100.0
        self._acq_cfg.points_per_frame = int(max(10_000, min(300_000, 120_000 * ratio)))

    def _on_toggle_stream(self) -> None:
        if not self._ui.conn_status.text().endswith("在线"):
            self._append_log("请先连接相机")
            return

        if self._stream is None:
            return

        if self._stream.is_running():
            self._stream.stop()
            self._ui_timer.stop() # Stop UI timer when streaming stops
            self._ui.btn_start.setText("开始采集")
            self._append_log("采集停止")
        else:
            # 重新实例化采集模块以应用最新的 IP 配置
            self._stream.start()
            self._ui_timer.start() # Ensure UI timer is running
            self._ui.btn_start.setText("停止采集")
            mode_str = "真实流" if not self._acq_cfg.use_mock else "模拟流"
            self._append_log(f"采集开始 ({mode_str})")

    def _on_downsample_changed(self, v: int) -> None:
        self._pre_cfg.voxel_downsample_ratio = float(v) / 100.0

    def _on_denoise_changed(self, v: int) -> None:
        self._pre_cfg.denoise_strength = float(v) / 10.0

    def closeEvent(self, event) -> None:
        """关闭窗口时释放资源"""
        self._append_log("正在关闭系统并释放资源...")
        self._stop_streaming()
        if self._stream:
            self._stream.disconnect_sdk()
            self._stream.shutdown()
        super().closeEvent(event)

    def _on_ui_tick(self) -> None:
        self._update_preview_image()

        if self._latest_pre is None:
            return

        # Tab 0: show raw point cloud in real-world units.
        # Other tabs: show preprocessed (normalized) point cloud for model/overlays.
        if self._module_index == 0 and self._latest_raw is not None:
            pts = self._latest_raw.points_xyz
        else:
            pts = self._latest_pre.points_xyz

        labels = self._latest_seg.labels if self._latest_seg is not None else None
        if labels is not None and int(labels.shape[0]) != int(pts.shape[0]):
            labels = None
        boxes = self._latest_det.boxes if self._latest_det is not None else None

        self._ui.pc_view.set_pointcloud(pts, labels=labels, boxes=boxes)

        self._ui.stats_points.setText(f"点云点数：{pts.shape[0]:,}")
        density = pts.shape[0] / max(
            1e-6, float(np.ptp(pts[:, 0]) * np.ptp(pts[:, 1]) * np.ptp(pts[:, 2]))
        )
        self._ui.stats_density.setText(f"点云密度：{density:,.2f} pts/单位体积")

        self._ui.metric_points.setText(f"总点数：{pts.shape[0]:,}")

        if self._module_index == 2:
            defect_points = 0
            if labels is not None:
                defect_points = int(np.sum(np.asarray(labels, dtype=np.int32) > 0))
            self._ui.metric_defects.setText(f"缺陷点数：{defect_points:,}")
        else:
            self._ui.metric_defects.setText(
                f"缺陷数量：{len(boxes) if boxes is not None else 0}"
            )

        self._refresh_table()
        self._append_log_once_per_second()

    def _refresh_table(self) -> None:
        if self._module_index == 2:
            if self._latest_seg is None or self._latest_pre is None:
                self._ui.table.setRowCount(0)
                return

            pts = self._latest_pre.points_xyz
            labels = self._latest_seg.labels
            if labels is None or int(labels.shape[0]) != int(pts.shape[0]):
                self._ui.table.setRowCount(0)
                return

            classes = getattr(self._latest_seg, "classes", None)
            if not classes:
                classes = ["背景", "缺陷"]

            labels_i = np.asarray(labels, dtype=np.int32)
            total = int(labels_i.shape[0])
            rows = len(classes)
            self._ui.table.setRowCount(rows)
            for cid, cname in enumerate(classes):
                cnt = int(np.sum(labels_i == cid))
                ratio = (float(cnt) / float(total)) if total > 0 else 0.0
                self._ui.table.setItem(cid, 0, QTableWidgetItem(str(cid)))
                self._ui.table.setItem(cid, 1, QTableWidgetItem(str(cname)))
                self._ui.table.setItem(cid, 2, QTableWidgetItem(f"{cnt:,}"))
                self._ui.table.setItem(cid, 3, QTableWidgetItem(f"{ratio:.2%}"))
            return

        if self._latest_det is None:
            self._ui.table.setRowCount(0)
            return
        boxes = self._latest_det.boxes
        self._ui.table.setRowCount(len(boxes))
        for r, b in enumerate(boxes):
            self._ui.table.setItem(r, 0, QTableWidgetItem(str(b.defect_id)))
            self._ui.table.setItem(r, 1, QTableWidgetItem(b.defect_type))
            self._ui.table.setItem(r, 2, QTableWidgetItem(f"{b.confidence:.4f}"))
            cx, cy, cz = b.center_xyz
            self._ui.table.setItem(
                r, 3, QTableWidgetItem(f"({cx:.3f},{cy:.3f},{cz:.3f})")
            )

    def _start_streaming(self) -> None:
        if self._stream is not None:
            self._stream.start()
        if not self._ui_timer.isActive():
            self._ui_timer.start()

    def _stop_streaming(self) -> None:
        if self._recording is not None and self._recording.is_recording():
            self._recording.stop()
            self._is_recording = False

        if self._ui_timer.isActive():
            self._ui_timer.stop()

        if self._stream is not None:
            self._stream.stop()

    def _on_stream_frame_updated(self, raw, pre, det, seg) -> None:
        self._latest_raw = raw
        self._latest_pre = pre
        self._latest_det = det
        self._latest_seg = seg
        
        if not hasattr(self, "_frame_recv_count"):
            self._frame_recv_count = 0
        self._frame_recv_count += 1
        
        if self._frame_recv_count % 50 == 0:
            print(f"[MainWindow] 收到更新帧 {self._frame_recv_count}, 点数: {pre.points_xyz.shape[0]}")

    def _get_preview_pixmap(self) -> Optional[QPixmap]:
        pm = self._ui.preview.pixmap()
        if pm is not None:
            return pm
        self._update_preview_image()
        return self._ui.preview.pixmap()

    def _append_log(self, msg: str) -> None:
        self._ui.log.append(msg)

        if msg.startswith("采集源：Titic SDK"):
            self._ui.conn_status.setText("连接状态：在线")
            self._ui.conn_status.setStyleSheet("color: #5cb85c;")
        elif msg.startswith("采集源：桥接"):
            self._ui.conn_status.setText("连接状态：在线")
            self._ui.conn_status.setStyleSheet("color: #5cb85c;")
        elif msg.startswith("采集源：模拟数据"):
            self._ui.conn_status.setText("连接状态：模拟")
            self._ui.conn_status.setStyleSheet("color: #f0ad4e;")

    def _append_log_once_per_second(self) -> None:
        if not hasattr(self, "_log_tick"):
            self._log_tick = 0
        self._log_tick += 1
        if self._log_tick % 10 == 0:
            status = "模拟" if self._acq_cfg.use_mock else "实时"
            if self._acq_cfg.use_bridge:
                status = "桥接"
            self._append_log(f"系统运行中...（{status}）")

    def _update_preview_image(self) -> None:
        h, w = 140, 260
        x = np.linspace(0, 1, w, dtype=np.float32)[None, :]
        y = np.linspace(0, 1, h, dtype=np.float32)[:, None]
        base = 0.35 + 0.25 * np.sin(
            2 * np.pi * (6 * x + 1.5 * y + 0.03 * getattr(self, "_log_tick", 0))
        )
        strand = 0.25 * np.sin(2 * np.pi * (12 * x - 2.2 * y))
        img = base + strand
        img = np.clip(img, 0.0, 1.0)
        gray = (img * 255.0).astype(np.uint8)
        qimg = QImage(gray.data, w, h, w, QImage.Format_Grayscale8)
        self._preview_buf = gray
        pm = QPixmap.fromImage(qimg)
        self._ui.preview.setPixmap(
            pm.scaled(
                self._ui.preview.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation
            )
        )
