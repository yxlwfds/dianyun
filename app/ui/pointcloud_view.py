from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np
import pyqtgraph as pg
import pyqtgraph.opengl as gl
from PyQt5.QtWidgets import QWidget, QVBoxLayout
from PyQt5.QtCore import pyqtSignal, QObject, Qt

from app.core.types import DefectBox


class PointCloudUpdateSignal(QObject):
    update_requested = pyqtSignal()


class PointCloudView(QWidget):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)

        self._view = gl.GLViewWidget()
        self._view.setBackgroundColor(pg.mkColor(25, 25, 25))
        self._view.opts["distance"] = 3.0
        self._view.opts["elevation"] = 20
        self._view.opts["azimuth"] = 45

        self._grid = gl.GLGridItem()
        self._grid.setSize(4, 4)
        self._grid.setSpacing(0.5, 0.5)
        self._grid.translate(0, 0, -1.0)
        self._view.addItem(self._grid)

        self._scatter = gl.GLScatterPlotItem()
        self._scatter.setGLOptions("opaque") 
        self._view.addItem(self._scatter)

        self._box_items: List[gl.GLLinePlotItem] = []
        self._render_count = 0
        self._initialized_view = False
        self._printed_gl_info = False
        self._last_max_span: Optional[float] = None
        
        self._pending_pts: Optional[np.ndarray] = None
        self._pending_color: Optional[np.ndarray] = None
        self._pending_boxes: List[DefectBox] = []
        
        self._update_signal = PointCloudUpdateSignal()
        self._update_signal.update_requested.connect(
            self._do_update_pointcloud, type=Qt.QueuedConnection
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self._view)
        self.setLayout(layout)

    def set_pointcloud(
        self,
        points_xyz: np.ndarray,
        labels: Optional[np.ndarray] = None,
        boxes: Optional[List[DefectBox]] = None,
    ) -> None:
        try:
            if points_xyz is None or points_xyz.size == 0:
                self._pending_pts = np.empty((0, 3), dtype=np.float32)
                self._pending_color = np.empty((0, 4), dtype=np.float32)
                self._pending_boxes = []
                self._last_max_span = None
                self._initialized_view = False
                self._update_signal.update_requested.emit()
                return

            if not self._view.isVisible():
                return

            pts = np.ascontiguousarray(points_xyz, dtype=np.float32)
            self._render_count += 1

            p_min = pts.min(axis=0)
            p_max = pts.max(axis=0)
            span = np.maximum(1e-6, (p_max - p_min))
            max_span = float(np.max(span))

            if self._last_max_span is not None:
                ratio = max(self._last_max_span, max_span) / max(1e-6, min(self._last_max_span, max_span))
                if ratio >= 4.0:
                    self._initialized_view = False
            self._last_max_span = max_span
            
            if self._render_count % 50 == 0:
                print(f"[PCView] 渲染帧 {self._render_count}, 点数: {pts.shape[0]}, 范围: {p_min} to {p_max}")
                if boxes:
                    print(f"[PCView] 绘制缺陷框数量: {len(boxes)}")

            if labels is None or labels.size == 0:
                z = pts[:, 2]
                z_min = float(np.nanmin(z))
                z_max = float(np.nanmax(z))
                t = (z - z_min) / max(1e-6, (z_max - z_min))
                t = np.clip(t, 0.0, 1.0)
                try:
                    cmap = pg.colormap.get("viridis")
                    color = cmap.map(t, mode="float")
                    if color.shape[1] == 3:
                        alpha = np.full((color.shape[0], 1), 0.9, dtype=np.float32)
                        color = np.concatenate([color.astype(np.float32), alpha], axis=1)
                    else:
                        color = color.astype(np.float32)
                        color[:, 3] = 0.9
                except Exception:
                    color = np.zeros((pts.shape[0], 4), dtype=np.float32)
                    color[:, 0] = 0.2 + 0.8 * t
                    color[:, 1] = 0.4 + 0.6 * (1.0 - t)
                    color[:, 2] = 0.9 - 0.5 * t
                    color[:, 3] = 0.9
            else:
                labels = np.asarray(labels, dtype=np.int32)
                color = np.zeros((pts.shape[0], 4), dtype=np.float32)
                color[:] = np.array([0.75, 0.75, 0.75, 0.8], dtype=np.float32)
                
                defect_mask = (labels > 0)
                if np.any(defect_mask):
                    color[defect_mask] = np.array([1.0, 0.2, 0.2, 0.95], dtype=np.float32)

            self._pending_pts = pts
            self._pending_color = color
            self._pending_boxes = boxes if boxes else []
            self._update_signal.update_requested.emit()
        except Exception as e:
            if self._render_count % 50 == 0:
                print(f"[PCView] 准备更新异常 (帧 {self._render_count}): {e}")

    def _do_update_pointcloud(self) -> None:
        try:
            if not self._view.isVisible():
                return

            ctx = self._view.context()
            if ctx is None or not ctx.isValid():
                if self._render_count % 50 == 0:
                    print("[PCView] OpenGL 上下文无效：无法渲染（可能是 WSL/X11 或 OpenGL profile 不兼容）")
                return

            if not self._printed_gl_info:
                fmt = ctx.format()
                print(
                    f"[PCView] OpenGL Context OK: version={fmt.majorVersion()}.{fmt.minorVersion()} profile={int(fmt.profile())} renderableType={int(fmt.renderableType())}"
                )
                self._printed_gl_info = True

            pts = self._pending_pts
            color = self._pending_color
            boxes = self._pending_boxes

            if pts is None or color is None:
                return

            self._scatter.setData(pos=pts, color=color, size=2.0)

            if not self._initialized_view and pts.size > 0:
                p_min = pts.min(axis=0)
                p_max = pts.max(axis=0)
                center = (p_min + p_max) / 2.0
                span = np.maximum(1e-6, (p_max - p_min))
                max_span = float(np.max(span))
                dist = max(1.0, 2.2 * max_span)
                
                order = np.argsort(span)
                dominant = int(order[-1])
                
                self._view.opts["distance"] = dist
                if dominant == 0:
                    self._view.opts["azimuth"] = 45
                    self._view.opts["elevation"] = 15
                elif dominant == 1:
                    self._view.opts["azimuth"] = 135
                    self._view.opts["elevation"] = 15
                else:
                    self._view.opts["azimuth"] = 45
                    self._view.opts["elevation"] = 60

                print(f"[PCView] 初始化视角中心: {center}")
                self._view.opts['center'] = pg.Vector(float(center[0]), float(center[1]), float(center[2]))
                self._initialized_view = True

            self._clear_boxes()
            if boxes:
                for b in boxes:
                    self._add_box(b)
            
            self._view.update()
        except Exception as e:
            if self._render_count % 50 == 0:
                print(f"[PCView] GL 渲染异常 (帧 {self._render_count}): {e}")

    def _clear_boxes(self) -> None:
        for it in self._box_items:
            self._view.removeItem(it)
        self._box_items = []

    def _add_box(self, box: DefectBox) -> None:
        cx, cy, cz = box.center_xyz
        sx, sy, sz = box.size_xyz

        hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
        corners = np.array(
            [
                [cx - hx, cy - hy, cz - hz],
                [cx + hx, cy - hy, cz - hz],
                [cx + hx, cy + hy, cz - hz],
                [cx - hx, cy + hy, cz - hz],
                [cx - hx, cy - hy, cz + hz],
                [cx + hx, cy - hy, cz + hz],
                [cx + hx, cy + hy, cz + hz],
                [cx - hx, cy + hy, cz + hz],
            ],
            dtype=np.float32,
        )

        edges: Tuple[Tuple[int, int], ...] = (
            (0, 1),
            (1, 2),
            (2, 3),
            (3, 0),
            (4, 5),
            (5, 6),
            (6, 7),
            (7, 4),
            (0, 4),
            (1, 5),
            (2, 6),
            (3, 7),
        )

        pts = []
        for a, b in edges:
            pts.append(corners[a])
            pts.append(corners[b])

        pts_arr = np.asarray(pts, dtype=np.float32)
        line = gl.GLLinePlotItem(
            pos=pts_arr, color=pg.mkColor(255, 255, 0, 180), width=2, mode="lines"
        )
        self._view.addItem(line)
        self._box_items.append(line)
