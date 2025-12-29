import os
import sys
import ctypes
import subprocess

def is_admin():
    """检查当前是否具有管理员权限"""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin() != 0
    except Exception:
        return False

def run_as_admin():
    """以管理员权限重新启动当前脚本"""
    if is_admin():
        return True
    
    # 获取当前执行的 Python 解释器和脚本路径
    script = os.path.abspath(sys.argv[0])
    params = ' '.join([f'"{arg}"' for arg in sys.argv[1:]])
    
    print("正在尝试获取管理员权限...")
    # ShellExecuteExW 弹出 UAC 提示
    ret = ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, f'"{script}" {params}', None, 1)
    
    if ret > 32:
        sys.exit(0)  # 成功启动新进程，关闭当前进程
    else:
        print(f"获取管理员权限失败，错误代码: {ret}")
        return False

def setup_firewall_rules():
    """自动设置防火墙规则（需要管理员权限）"""
    if not is_admin():
        print("警告: 需要管理员权限来配置防火墙。")
        return False

    ports = [10061, 10062, 10063, 5555, 5566]
    app_name = "DianYunDetection"
    
    print("正在配置防火墙规则...")
    
    for port in ports:
        rule_name = f"{app_name}_Port_{port}"
        # 先尝试删除旧规则
        subprocess.run(
            f'netsh advfirewall firewall delete rule name="{rule_name}"',
            shell=True, capture_output=True
        )
        # 添加新规则 (允许 TCP 入站)
        cmd = f'netsh advfirewall firewall add rule name="{rule_name}" dir=in action=allow protocol=TCP localport={port}'
        res = subprocess.run(cmd, shell=True, capture_output=True, text=True)
        
        if res.returncode == 0:
            print(f"已放行端口: {port}")
        else:
            print(f"放行端口 {port} 失败: {res.stderr}")
            
    return True
