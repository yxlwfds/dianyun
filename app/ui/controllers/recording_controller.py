from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Callable, Optional

from PyQt5.QtCore import QObject, QTimer, pyqtSignal
from PyQt5.QtGui import QPixmap


class RecordingController(QObject):
    log = pyqtSignal(str)

    def __init__(
        self,
        get_pixmap: Callable[[], Optional[QPixmap]],
        parent: Optional[QObject] = None,
    ) -> None:
        super().__init__(parent)
        self._get_pixmap = get_pixmap

        self._timer = QTimer(self)
        self._timer.setInterval(200)
        self._timer.timeout.connect(self._tick)

        self._is_recording = False
        self._record_dir: Optional[Path] = None
        self._frame_idx = 0

    def is_recording(self) -> bool:
        return self._is_recording

    def start(self) -> None:
        if self._is_recording:
            return
        ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        rec_dir = Path.cwd() / "recordings" / ts
        rec_dir.mkdir(parents=True, exist_ok=True)
        self._record_dir = rec_dir
        self._frame_idx = 0
        self._is_recording = True
        self._timer.start()
        self.log.emit(f"录像开始（模拟）：{rec_dir}")

    def stop(self) -> None:
        if not self._is_recording:
            return
        self._is_recording = False
        if self._timer.isActive():
            self._timer.stop()
        saved = self._frame_idx
        rec_dir = self._record_dir
        self._record_dir = None
        self.log.emit(f"录像停止（模拟）：已保存 {saved} 帧，目录={rec_dir}")

    def _tick(self) -> None:
        if not self._is_recording or self._record_dir is None:
            return
        pm = self._get_pixmap()
        if pm is None:
            return
        fn = self._record_dir / f"frame_{self._frame_idx:06d}.png"
        ok = pm.save(str(fn), "PNG")
        if ok:
            self._frame_idx += 1
