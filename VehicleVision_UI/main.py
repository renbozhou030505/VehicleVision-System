# � VehicleVision_UI/main.py (最终路径修正版)

import sys
import yaml
import os # 需要导入 os
from PySide2.QtWidgets import QApplication, QMessageBox
from PySide2.QtCore import QTimer

from ui.main_window import MainWindow
from communication.jetson_client import JetsonClient

def resource_path(relative_path):
    """ 获取资源的绝对路径，兼容源码模式和PyInstaller打包模式 """
    try:
        # PyInstaller 会创建一个临时文件夹 _MEIPASS，并将资源放在这里
        base_path = sys._MEIPASS
    except Exception:
        # 如果不是在打包模式下运行，就使用当前文件的路径
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

if __name__ == "__main__":
    app = QApplication(sys.argv)

    # 1. 加载配置 (使用我们新的 resource_path 函数)
    config_path = resource_path('config.yaml')
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
    except Exception as e:
        QMessageBox.critical(None, "错误", f"加载 {config_path} 失败: {e}")
        sys.exit(1)

    # 2. 创建核心对象
    client = JetsonClient(config)
    
    # 3. 创建主窗口，并将核心对象传递进去
    window = MainWindow(client=client, config=config)
    
    # 4. 显示窗口
    window.show()
    
    # 5. 延迟启动通信客户端
    QTimer.singleShot(100, client.start)

    sys.exit(app.exec_())