import os
import sys

def get_app_base_dir():
    """
    返回应用程序的根目录：
    - 打包后 (frozen): 返回 .exe 文件所在目录
    - 开发时: 返回当前脚本所在目录
    """
    if getattr(sys, 'frozen', False):
        # PyInstaller 打包后，sys.executable 就是 .exe 的完整路径
        return os.path.dirname(os.path.abspath(sys.executable))
    else:
        # 未打包的开发环境
        return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

ROOT_PATH = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
USER_DATA_PATH = get_app_base_dir()