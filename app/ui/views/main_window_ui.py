# -*- coding: utf-8 -*-
from __future__ import annotations

from typing import Callable

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont
from PyQt5.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QGroupBox,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QSlider,
    QSplitter,
    QTabBar,
    QTableWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.modules.preprocessing import PreprocessConfig
from app.ui.pointcloud_view import PointCloudView


class MainWindowUI:
    def __init__(self, pre_cfg: PreprocessConfig) -> None:
        self._pre_cfg = pre_cfg

        self.tabbar: QTabBar
        self.conn_status: QLabel
        self.camera_combo: QComboBox
        self.btn_connect: QPushButton
        self.btn_start: QPushButton
        self.btn_record: QPushButton
        self.btn_sim_scan: QPushButton
        self.replay_path: QLabel
        self.preview: QLabel
        self.exposure: QSlider
        self.sampling: QSlider
        self.downsample: QSlider
        self.denoise: QSlider
        self.stats_points: QLabel
        self.stats_density: QLabel

        self.pc_view: PointCloudView
        self.table: QTableWidget
        self.metric_points: QLabel
        self.metric_defects: QLabel
        self.log: QTextEdit

    def build(
        self,
        window: QMainWindow,
        *,
        on_module_changed: Callable[[int], None],
        on_connect: Callable[[], None],
        on_toggle_stream: Callable[[], None],
        on_toggle_record: Callable[[], None],
        on_toggle_sim_scan: Callable[[], None],
        on_exposure_changed: Callable[[int], None],
        on_sampling_changed: Callable[[int], None],
        on_downsample_changed: Callable[[int], None],
        on_denoise_changed: Callable[[int], None],
    ) -> None:
        self._build_menu(window)
        self._build_ui(
            window,
            on_module_changed=on_module_changed,
            on_connect=on_connect,
            on_toggle_stream=on_toggle_stream,
            on_toggle_record=on_toggle_record,
            on_toggle_sim_scan=on_toggle_sim_scan,
            on_exposure_changed=on_exposure_changed,
            on_sampling_changed=on_sampling_changed,
            on_downsample_changed=on_downsample_changed,
            on_denoise_changed=on_denoise_changed,
        )

    def _build_menu(self, window: QMainWindow) -> None:
        mb = window.menuBar()
        mb.addMenu("文件")
        mb.addMenu("设置")
        mb.addMenu("帮助")

    def _build_ui(
        self,
        window: QMainWindow,
        *,
        on_module_changed: Callable[[int], None],
        on_connect: Callable[[], None],
        on_toggle_stream: Callable[[], None],
        on_toggle_record: Callable[[], None],
        on_toggle_sim_scan: Callable[[], None],
        on_exposure_changed: Callable[[int], None],
        on_sampling_changed: Callable[[int], None],
        on_downsample_changed: Callable[[int], None],
        on_denoise_changed: Callable[[int], None],
    ) -> None:
        root = QWidget()
        window.setCentralWidget(root)

        self.tabbar = QTabBar()
        self.tabbar.addTab("预处理")
        self.tabbar.addTab("缺陷检测")
        self.tabbar.addTab("缺陷分割")
        self.tabbar.setExpanding(False)
        self.tabbar.currentChanged.connect(on_module_changed)

        splitter = QSplitter(Qt.Horizontal)

        left = self._build_left_panel(
            on_connect=on_connect,
            on_toggle_stream=on_toggle_stream,
            on_toggle_record=on_toggle_record,
            on_toggle_sim_scan=on_toggle_sim_scan,
            on_exposure_changed=on_exposure_changed,
            on_sampling_changed=on_sampling_changed,
            on_downsample_changed=on_downsample_changed,
            on_denoise_changed=on_denoise_changed,
        )
        mid = self._build_mid_panel()
        right = self._build_right_panel()

        splitter.addWidget(left)
        splitter.addWidget(mid)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([320, 760, 320])

        layout = QVBoxLayout()
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self.tabbar)
        layout.addWidget(splitter)
        root.setLayout(layout)

    def _build_left_panel(
        self,
        *,
        on_connect: Callable[[], None],
        on_toggle_stream: Callable[[], None],
        on_toggle_record: Callable[[], None],
        on_toggle_sim_scan: Callable[[], None],
        on_exposure_changed: Callable[[int], None],
        on_sampling_changed: Callable[[int], None],
        on_downsample_changed: Callable[[int], None],
        on_denoise_changed: Callable[[int], None],
    ) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(6, 6, 6, 6)

        gb = QGroupBox("数据采集与预处理")
        gl = QGridLayout()

        self.conn_status = QLabel("连接状态：离线")
        self.conn_status.setStyleSheet("color: #d9534f;")
        gl.addWidget(self.conn_status, 0, 0, 1, 2)

        gl.addWidget(QLabel("3D 激光相机："), 1, 0)
        self.camera_combo = QComboBox()
        self.camera_combo.addItems([
            "3D 激光相机#1 (192.168.72.188)",
            "3D 激光相机#2 (192.168.72.189)",
            "桥接模式 (Windows -> WSL 推理)",
            "模拟相机#1",
            "模拟相机#2"
        ])
        self.camera_combo.setCurrentIndex(0)
        gl.addWidget(self.camera_combo, 1, 1)

        self.btn_connect = QPushButton("连接")
        self.btn_connect.clicked.connect(on_connect)
        gl.addWidget(self.btn_connect, 2, 0)

        self.btn_start = QPushButton("开始/停止采集")
        self.btn_start.clicked.connect(on_toggle_stream)
        gl.addWidget(self.btn_start, 2, 1)

        self.btn_record = QPushButton("开始/停止录像")
        self.btn_record.clicked.connect(on_toggle_record)
        gl.addWidget(self.btn_record, 3, 0, 1, 2)

        self.btn_sim_scan = QPushButton("回放扫描")
        self.btn_sim_scan.clicked.connect(on_toggle_sim_scan)
        gl.addWidget(self.btn_sim_scan, 4, 0, 1, 2)

        self.replay_path = QLabel("回放目录：-")
        self.replay_path.setWordWrap(True)
        sp = self.replay_path.sizePolicy()
        sp.setHorizontalPolicy(QSizePolicy.Expanding)
        self.replay_path.setSizePolicy(sp)
        gl.addWidget(self.replay_path, 5, 0, 1, 2)

        self.preview = QLabel()
        self.preview.setFixedHeight(160)
        self.preview.setAlignment(Qt.AlignCenter)
        self.preview.setStyleSheet("background-color:#222; border:1px solid #444;")
        gl.addWidget(self.preview, 6, 0, 1, 2)

        gl.addWidget(QLabel("曝光："), 7, 0)
        self.exposure = QSlider(Qt.Horizontal)
        self.exposure.setRange(0, 100)
        self.exposure.setValue(0)
        self.exposure.valueChanged.connect(on_exposure_changed)
        gl.addWidget(self.exposure, 7, 1)

        gl.addWidget(QLabel("采样率："), 8, 0)
        self.sampling = QSlider(Qt.Horizontal)
        self.sampling.setRange(10, 200)
        self.sampling.setValue(100)
        self.sampling.valueChanged.connect(on_sampling_changed)
        gl.addWidget(self.sampling, 8, 1)

        gl.addWidget(QLabel("降采样："), 9, 0)
        self.downsample = QSlider(Qt.Horizontal)
        self.downsample.setRange(10, 100)
        self.downsample.setValue(int(self._pre_cfg.voxel_downsample_ratio * 100))
        self.downsample.valueChanged.connect(on_downsample_changed)
        gl.addWidget(self.downsample, 9, 1)

        gl.addWidget(QLabel("去噪强度："), 10, 0)
        self.denoise = QSlider(Qt.Horizontal)
        self.denoise.setRange(1, 30)
        self.denoise.setValue(int(self._pre_cfg.denoise_strength * 10))
        self.denoise.valueChanged.connect(on_denoise_changed)
        gl.addWidget(self.denoise, 10, 1)

        self.stats_points = QLabel("点云点数：-")
        self.stats_density = QLabel("点云密度：-")
        gl.addWidget(self.stats_points, 11, 0, 1, 2)
        gl.addWidget(self.stats_density, 12, 0, 1, 2)

        gb.setLayout(gl)
        layout.addWidget(gb)
        layout.addStretch(1)
        w.setLayout(layout)
        return w

    def _build_mid_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(6, 6, 6, 6)

        title = QLabel("Visualization")
        title.setFont(QFont("Microsoft YaHei", 11))
        layout.addWidget(title)

        self.pc_view = PointCloudView()
        frame = QFrame()
        frame.setFrameShape(QFrame.StyledPanel)
        fl = QVBoxLayout()
        fl.setContentsMargins(0, 0, 0, 0)
        fl.addWidget(self.pc_view)
        frame.setLayout(fl)

        layout.addWidget(frame, 1)
        w.setLayout(layout)
        return w

    def _build_right_panel(self) -> QWidget:
        w = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(6, 6, 6, 6)

        gb_res = QGroupBox("分析与结果")
        gl = QVBoxLayout()

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            ["缺陷ID", "类型", "置信度", "位置(x,y,z)"]
        )
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        gl.addWidget(self.table, 1)

        gb_stats = QGroupBox("统计")
        stats_l = QVBoxLayout()
        self.metric_points = QLabel("总点数：-")
        self.metric_defects = QLabel("缺陷数量：-")
        stats_l.addWidget(self.metric_points)
        stats_l.addWidget(self.metric_defects)
        gb_stats.setLayout(stats_l)

        gl.addWidget(gb_stats)
        gb_res.setLayout(gl)
        layout.addWidget(gb_res, 3)

        gb_log = QGroupBox("系统日志")
        log_l = QVBoxLayout()
        self.log = QTextEdit()
        self.log.setReadOnly(True)
        log_l.addWidget(self.log)
        gb_log.setLayout(log_l)
        layout.addWidget(gb_log, 2)

        w.setLayout(layout)
        return w
