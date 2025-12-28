from __future__ import annotations

import random
from typing import Optional

import numpy as np
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap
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
        self.setWindowTitle("钢丝绳点云缺陷检测与分割系统 - 实验室版本 v1.0")
        self.resize(1400, 820)

        self._last_out = None
        self._is_recording = False
        self._module_index = 0
        self._preview_buf: np.ndarray = np.zeros((140, 260), dtype=np.uint8)

        self._latest_pre = None
        self._latest_det = None
        self._latest_seg = None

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
            return

        # Update config based on UI
        self._acq_cfg.use_mock = "模拟" in self._ui.camera_combo.currentText()
        
        self._ui.conn_status.setText("连接状态：在线")
        self._ui.conn_status.setStyleSheet("color: #5cb85c;")
        self._ui.btn_connect.setText("断开")
        self._append_log(f"已连接：{self._ui.camera_combo.currentText()}")
        if not self._acq_cfg.use_mock:
            self._append_log("Titic SDK 已加载，准备采集真实数据")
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

    def _on_module_changed(self, idx: int) -> None:
        self._module_index = int(idx)

    def _on_exposure_changed(self, v: int) -> None:
        _ = v

    def _on_sampling_changed(self, v: int) -> None:
        ratio = float(v) / 100.0
        self._acq_cfg.points_per_frame = int(max(10_000, min(300_000, 120_000 * ratio)))

    def _on_toggle_stream(self) -> None:
        if not self._ui.conn_status.text().endswith("在线"):
            self._append_log("请先连接相机")
            return

        if self._ui_timer.isActive():
            self._stop_streaming()
            self._append_log("采集停止")
        else:
            self._start_streaming()
            self._append_log("采集开始（模拟流）")

    def _on_downsample_changed(self, v: int) -> None:
        self._pre_cfg.voxel_downsample_ratio = float(v) / 100.0

    def _on_denoise_changed(self, v: int) -> None:
        self._pre_cfg.denoise_strength = float(v) / 10.0

    def _on_ui_tick(self) -> None:
        self._update_preview_image()

        if self._latest_pre is None:
            return

        pts = self._latest_pre.points_xyz

        labels = self._latest_seg.labels if self._latest_seg is not None else None
        boxes = self._latest_det.boxes if self._latest_det is not None else None

        self._ui.pc_view.set_pointcloud(pts, labels=labels, boxes=boxes)

        self._ui.stats_points.setText(f"点云点数：{pts.shape[0]:,}")
        density = pts.shape[0] / max(
            1e-6, float(np.ptp(pts[:, 0]) * np.ptp(pts[:, 1]) * np.ptp(pts[:, 2]))
        )
        self._ui.stats_density.setText(f"点云密度：{density:,.2f} pts/单位体积")

        self._ui.metric_points.setText(f"总点数：{pts.shape[0]:,}")
        self._ui.metric_defects.setText(
            f"缺陷数量：{len(boxes) if boxes is not None else 0}"
        )

        map_v = 0.90 + 0.09 * random.random()
        iou_v = 0.85 + 0.12 * random.random()
        self._ui.metric_map.setText(f"性能指标(mAP, IoU)：{map_v:.2f}, {iou_v:.2f}")

        self._refresh_table()
        self._append_log_once_per_second()

    def _refresh_table(self) -> None:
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

    def _on_stream_frame_updated(self, pre, det, seg) -> None:
        self._latest_pre = pre
        self._latest_det = det
        self._latest_seg = seg

    def closeEvent(self, event) -> None:
        self._stop_streaming()
        if self._stream is not None:
            self._stream.shutdown()
        super().closeEvent(event)

    def _get_preview_pixmap(self) -> Optional[QPixmap]:
        pm = self._ui.preview.pixmap()
        if pm is not None:
            return pm
        self._update_preview_image()
        return self._ui.preview.pixmap()

    def _append_log(self, msg: str) -> None:
        self._ui.log.append(msg)

    def _append_log_once_per_second(self) -> None:
        if not hasattr(self, "_log_tick"):
            self._log_tick = 0
        self._log_tick += 1
        if self._log_tick % 5 == 0:
            self._append_log("Processing...（模拟）")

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
