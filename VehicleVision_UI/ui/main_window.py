# � VehicleVision_UI/ui/main_window.py (最终布局和逻辑完整版)
import os
import sys
from PySide2.QtWidgets import (QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, 
                               QPushButton, QCheckBox, QGroupBox, QLabel, 
                               QMessageBox, QFrame, QGridLayout, QFormLayout,
                               QSizePolicy, QButtonGroup)
from PySide2.QtCore import Slot, Qt, QSize, QTimer
from PySide2.QtGui import QIcon

from .video_display_widget import VideoDisplayWidget
from communication.jetson_client import JetsonClient

# 协议常量
VIEW_FRONT = (1 << 0); VIEW_REAR = (1 << 1); VIEW_LEFT = (1 << 3); VIEW_RIGHT = (1 << 4);
VIEW_SURROUND = (1 << 2)
FEATURE_YOLO = (1 << 5); FEATURE_TRANSPARENT_CHASSIS = (1 << 6)

# 样式表
APP_STYLESHEET_HORIZONTAL = """
#MainWindow { 
    background-color: #21252b;
}
#ControlPanel {
    background-color: #282c34;
    border-top: 1px solid #21252b;
    color: #abb2bf;
    font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
    font-size: 14px;
}
QGroupBox {
    font-weight: bold;
    color: #61afef;
    border: 1px solid #3b4049;
    border-radius: 4px;
    margin-top: 10px;
    padding: 15px 10px 10px 10px;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 5px;
    margin-left: 10px;
}
QPushButton { 
    background-color: #3b4049; border: none; padding: 8px; border-radius: 4px; color: #f0f0f0;
}
QPushButton:hover { background-color: #454c57; }
QPushButton:pressed { background-color: #31363f; }
QPushButton[checkable="true"]:checked { 
    background-color: #61afef; color: #282c34; font-weight: bold; 
}
QCheckBox, QLabel { color: #abb2bf; }
#HeartbeatLight {
    min-width: 16px; max-width: 16px; min-height: 16px; max-height: 16px;
    border-radius: 8px; border: 1px solid #21252b;
}
#HeartbeatLight[state="ok"] { background-color: #98c379; } /* Green */
#HeartbeatLight[state="error"] { background-color: #e06c75; } /* Red */
#FeedbackValueLabel { font-weight: bold; color: #98c379; }
#FeedbackValueLabel[error="true"] { color: #e06c75; }
"""
def resource_path(relative_path):
    try:
        # PyInstaller 会创建一个临时文件夹 _MEIPASS，并将资源放在这里
        base_path = sys._MEIPASS
    except Exception:
        # 如果不是在打包模式下运行，就使用当前文件的路径
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)
class MainWindow(QMainWindow):
    def __init__(self, client: JetsonClient, config: dict):
        super().__init__()
        self.client = client
        self.config = config
        self.setObjectName("MainWindow")
        
        self.setWindowTitle("VehicleVision 控制中心")
        self.resize(1600, 900)
        self.setStyleSheet(APP_STYLESHEET_HORIZONTAL)
        
        self.view_button_group = QButtonGroup(self)
        self.view_button_group.setExclusive(True)
        
        self.bitrate_button_group = QButtonGroup(self)
        self.bitrate_button_group.setExclusive(True)
        
        self._init_ui_horizontal()
        self._setup_connections()
        self._set_controls_enabled(False)
        
        self.heartbeat_timer = QTimer(self)
        self.heartbeat_timer.setInterval(2000)
        self.heartbeat_timer.timeout.connect(self.on_heartbeat_timeout)
    
    def _init_ui_horizontal(self):
        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        self.video_widget = VideoDisplayWidget(self)
        main_layout.addWidget(self.video_widget, 1)

        control_panel = self._create_control_panel_horizontal()
        main_layout.addWidget(control_panel)

        self.setCentralWidget(main_widget)

    def _create_control_panel_horizontal(self):
        panel_widget = QWidget()
        panel_widget.setObjectName("ControlPanel")
        panel_widget.setFixedHeight(200) # 稍微增加一点高度以容纳新布局
        panel_layout = QHBoxLayout(panel_widget)
        panel_layout.setContentsMargins(15, 5, 15, 10)
        panel_layout.setSpacing(15)

        # --- 显示模式组 ---
        view_group = QGroupBox("显示模式")
        view_layout = QGridLayout(view_group)
        view_buttons_map = {
            'btnViewFront': ('前视', VIEW_FRONT), 'btnViewRear': ('后视', VIEW_REAR),
            'btnViewFrontLeft': ('前视+左视', VIEW_FRONT | VIEW_LEFT), 'btnViewFrontRight': ('前视+右视', VIEW_FRONT | VIEW_RIGHT),
            'btnView3rdFront': ('第三视角+前视', VIEW_SURROUND | VIEW_FRONT), 'btnView3rdRear': ('第三视角+后视', VIEW_SURROUND | VIEW_REAR),
        }
        positions = [(i, j) for i in range(3) for j in range(2)]
        for (pos, (name, (text, mode))) in zip(positions, view_buttons_map.items()):
            button = QPushButton(text); button.setObjectName(name); button.setProperty("view_mode", mode)
            button.setCheckable(True); view_layout.addWidget(button, pos[0], pos[1]); self.view_button_group.addButton(button)
        panel_layout.addWidget(view_group, 2)
        
        # --- 【核心布局修正】将功能与设置分为两列 ---
        settings_container = QWidget()
        settings_layout = QHBoxLayout(settings_container)
        settings_layout.setContentsMargins(0,0,0,0)
        
        # --- 码率设置组 (单独一列) ---
        bitrate_group = QGroupBox("视频码率")
        bitrate_layout = QVBoxLayout(bitrate_group) # 改为垂直布局更紧凑
        bitrate_buttons_map = {
            'btnBitrateAuto': ('自动', 'auto'), 'btnBitrateHigh': ('高', 'high'),
            'btnBitrateMedium': ('中', 'medium'), 'btnBitrateLow': ('低', 'low'),
        }
        for name, (text, mode) in bitrate_buttons_map.items():
            button = QPushButton(text); button.setObjectName(name); button.setProperty("bitrate_mode", mode)
            button.setCheckable(True); bitrate_layout.addWidget(button); self.bitrate_button_group.addButton(button)
        
        # --- 高级功能组 (单独一列) ---
        adv_group = QGroupBox("高级功能")
        adv_layout = QVBoxLayout(adv_group)
        self.chkVideoSwitch = QCheckBox("开启视频流")
        self.chkTransparentChassis = QCheckBox("开启透明底盘")
        self.chkTargetDetection = QCheckBox("开启目标检测")
        adv_layout.addWidget(self.chkVideoSwitch)
        adv_layout.addWidget(self.chkTransparentChassis)
        adv_layout.addWidget(self.chkTargetDetection)
        adv_layout.addStretch(1)

        settings_layout.addWidget(bitrate_group)
        settings_layout.addWidget(adv_group)
        panel_layout.addWidget(settings_container, 2)

        # --- 实时状态组 ---
        status_group = QGroupBox("实时状态")
        status_layout = QFormLayout(status_group)
        self.status_heartbeat_light = QLabel(); self.status_heartbeat_light.setObjectName("HeartbeatLight")
        self.status_transmission_label = QLabel("未知"); self.status_transmission_label.setObjectName("FeedbackValueLabel")
        self.status_camera_label = QLabel("未知"); self.status_camera_label.setObjectName("FeedbackValueLabel")
        self.status_view_label = QLabel("未知"); self.status_view_label.setObjectName("FeedbackValueLabel")
        self.status_bitrate_label = QLabel("未知"); self.status_bitrate_label.setObjectName("FeedbackValueLabel")
        status_layout.addRow("心跳状态:", self.status_heartbeat_light); status_layout.addRow("传输状态:", self.status_transmission_label)
        status_layout.addRow("摄像头状态:", self.status_camera_label); status_layout.addRow("当前视角:", self.status_view_label)
        status_layout.addRow("当前码率:", self.status_bitrate_label)
        panel_layout.addWidget(status_group, 2)

        return panel_widget

    def _setup_connections(self):
        self.client.connected.connect(self.on_client_connected)
        self.client.disconnected.connect(self.on_client_disconnected)
        self.client.status_updated.connect(lambda msg: self.statusBar().showMessage(msg, 3000))
        self.client.engine_status_decoded.connect(self.on_engine_status_received)
        self.client.fatal_error.connect(self.handle_fatal_error)
        
        self.chkVideoSwitch.stateChanged.connect(self.on_settings_changed)
        self.view_button_group.buttonClicked.connect(self.on_settings_changed)
        self.bitrate_button_group.buttonClicked.connect(self.on_settings_changed)
        self.chkTargetDetection.stateChanged.connect(self.on_settings_changed)
        self.chkTransparentChassis.stateChanged.connect(self.on_settings_changed)

    def on_settings_changed(self):
        checked_view_button = self.view_button_group.checkedButton()
        if not checked_view_button: return
        view_mode = checked_view_button.property("view_mode")
        
        checked_bitrate_button = self.bitrate_button_group.checkedButton()
        if not checked_bitrate_button: return
        bitrate_mode_str = checked_bitrate_button.property("bitrate_mode")
        
        if self.chkTargetDetection.isChecked(): view_mode |= FEATURE_YOLO
        if self.chkTransparentChassis.isChecked(): view_mode |= FEATURE_TRANSPARENT_CHASSIS
            
        self.client.set_view_mode(view_mode)
        self.client.set_video_switch(self.chkVideoSwitch.isChecked())
        self.client.set_bitrate(bitrate_mode_str)
        self.statusBar().showMessage(f"命令更新 -> 视角/功能: {hex(view_mode)}, 码率: {bitrate_mode_str}", 5000)

    @Slot()
    def on_client_connected(self):
        self._set_controls_enabled(True)
        self.chkVideoSwitch.setChecked(True)
        if self.view_button_group.buttons(): self.view_button_group.buttons()[0].setChecked(True)
        if self.bitrate_button_group.buttons(): self.bitrate_button_group.buttons()[0].setChecked(True)
        self.on_settings_changed()
        rtsp_url = self.config['rtsp']['url_template'].format(ip=self.config['jetson']['ip'])
        self.video_widget.start_stream(rtsp_url)
        self.heartbeat_timer.start()

    @Slot(dict)
    def on_engine_status_received(self, status: dict):
        self.heartbeat_timer.start(); self.status_heartbeat_light.setProperty("state", "ok")
        self.status_heartbeat_light.style().polish(self.status_heartbeat_light)
        
        trans_status_text = "正常" if status.get('transmission_status', 1) == 0 else "关闭"
        self.status_transmission_label.setText(trans_status_text)
        
        cam_status, has_error = self._parse_camera_status(status.get('camera_status', -1))
        self.status_camera_label.setText(cam_status); self.status_camera_label.setProperty("error", has_error)
        self.status_camera_label.style().polish(self.status_camera_label)
        
        self.status_view_label.setText(self._parse_view_feedback(status.get('view_feedback', 0)))
        
        bitrate_map = {0x00: "高", 0x02: "中", 0x03: "低", 0x04: "自动"}
        self.status_bitrate_label.setText(bitrate_map.get(status.get('bitrate_feedback', -1), "未知"))
        
    @Slot()
    def on_heartbeat_timeout(self):
        self.status_heartbeat_light.setProperty("state", "error")
        self.status_heartbeat_light.style().polish(self.status_heartbeat_light)

    def _set_controls_enabled(self, enabled: bool):
        for button in self.findChildren(QPushButton): button.setEnabled(enabled)
        for check in self.findChildren(QCheckBox): check.setEnabled(enabled)

    def _parse_camera_status(self, status_byte):
        if status_byte == 0: return "全部正常", False
        if status_byte == 0xFF: return "初始化失败", True
        return f"异常 ({hex(status_byte)})", True

    def _parse_view_feedback(self, view_byte):
        # 移除AI功能位，只解析视角
        pure_view = view_byte & 0x1F # (00011111)
        
        if pure_view == 0: return "无"
        if pure_view == (VIEW_SURROUND | VIEW_FRONT): return "第三视角+前视"
        if pure_view == (VIEW_SURROUND | VIEW_REAR): return "第三视角+后视"
        if pure_view == (VIEW_FRONT | VIEW_LEFT): return "前视+左视"
        if pure_view == (VIEW_FRONT | VIEW_RIGHT): return "前视+右视"
        if pure_view & VIEW_FRONT: return "前视"
        if pure_view & VIEW_REAR: return "后视"
        return f"复合视图 ({hex(pure_view)})"

    @Slot()
    def on_client_disconnected(self):
        self._set_controls_enabled(False); self.video_widget.stop_stream(); self.heartbeat_timer.stop()
        self.on_heartbeat_timeout(); self.statusBar().showMessage("通信已断开", 0)

    @Slot(str)
    def handle_fatal_error(self, message):
        QMessageBox.critical(self, "致命错误", "通信客户端遇到严重问题。", message)
        self._set_controls_enabled(False)

    def closeEvent(self, event):
        self.client.stop(); self.video_widget.stop_stream(); event.accept()