# -*- coding: utf-8 -*-
import os
import sys
import io
import multiprocessing

if os.name != "nt":
    os.environ["LIBGL_ALWAYS_SOFTWARE"] = "1"
    os.environ["GALLIUM_DRIVER"] = "llvmpipe"
    os.environ["QT_X11_NO_MITSHM"] = "1"
    os.environ["QT_OPENGL"] = "software"
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

# 强制标准输出和输入使用 UTF-8
if sys.stdout.encoding != 'utf-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# 必须在任何 CUDA 初始化之前设置，解决多进程 CUDA 冲突
if __name__ == "__main__":
    from app.utils.admin_utils import is_admin, run_as_admin, setup_firewall_rules
    
    # 检查权限
    if not is_admin():
        if run_as_admin():
            sys.exit(0)
    
    # 如果是管理员，则尝试设置防火墙
    if is_admin():
        setup_firewall_rules()

    try:
        multiprocessing.set_start_method('spawn', force=True)
    except RuntimeError:
        pass

from PyQt5.QtWidgets import QApplication
from PyQt5.QtGui import QFont
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QSurfaceFormat

from app.ui.main_window import MainWindow


import signal

def main() -> int:
    if os.name != "nt":
        QApplication.setAttribute(Qt.AA_UseSoftwareOpenGL)
        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)

        fmt = QSurfaceFormat()
        fmt.setRenderableType(QSurfaceFormat.OpenGL)
        fmt.setProfile(QSurfaceFormat.CompatibilityProfile)
        fmt.setVersion(2, 1)
        fmt.setDepthBufferSize(24)
        fmt.setStencilBufferSize(8)
        QSurfaceFormat.setDefaultFormat(fmt)
    else:
        QApplication.setAttribute(Qt.AA_UseDesktopOpenGL)
        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    
    app = QApplication(sys.argv)
    
    # 设置全局字体以支持中文
    font = QFont("Microsoft YaHei")
    if not font.exactMatch():
        font = QFont("SimSun") # 备选宋体
    app.setFont(font)
    
    w = MainWindow()
    
    # 注册信号处理，确保 CTRL+C 或异常退出时能清理 SDK
    def signal_handler(sig, frame):
        print(f"\n[Main] 接收到信号 {sig}，正在紧急释放资源...")
        w.close()
        sys.exit(0)
    
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    w.show()
    return app.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
