import cv2
import logging
from PySide2.QtWidgets import QLabel
from PySide2.QtCore import Qt, QThread, Signal, Slot
from PySide2.QtGui import QImage, QPixmap

class VideoStreamThread(QThread):
    new_frame = Signal(QImage)
    stream_status_changed = Signal(str)

    def __init__(self, rtsp_url, parent=None):
        super().__init__(parent)
        self.rtsp_url = rtsp_url
        self._run_flag = True

    def run(self):
        self.stream_status_changed.emit(f"正在连接: {self.rtsp_url}")
        cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_GSTREAMER)
        
        if not cap.isOpened():
            self.stream_status_changed.emit("GStreamer后端失败, 尝试默认后端...")
            cap = cv2.VideoCapture(self.rtsp_url)

        if not cap.isOpened():
            self.stream_status_changed.emit("错误: 无法打开RTSP流!")
            return

        self.stream_status_changed.emit("RTSP流连接成功！")
        while self._run_flag:
            ret, frame = cap.read()
            if not ret:
                self.stream_status_changed.emit("RTSP流已断开, 尝试重连...")
                cap.release()
                self.msleep(2000)
                cap = cv2.VideoCapture(self.rtsp_url, cv2.CAP_GSTREAMER)
                if not cap.isOpened(): cap = cv2.VideoCapture(self.rtsp_url)
                continue

            rgb_image = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            h, w, ch = rgb_image.shape
            qt_image = QImage(rgb_image.data, w, h, ch * w, QImage.Format_RGB888)
            self.new_frame.emit(qt_image)
        
        cap.release()

    def stop(self):
        self._run_flag = False
        self.wait()

class VideoDisplayWidget(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.thread = None
        self.setAlignment(Qt.AlignCenter)
        self.setText("视频流未连接")
        self.setStyleSheet("background-color: black; color: white; font-size: 20px;")

    def start_stream(self, rtsp_url):
        if self.thread and self.thread.isRunning():
            self.stop_stream()
        
        self.thread = VideoStreamThread(rtsp_url, self)
        self.thread.new_frame.connect(self.update_image)
        if hasattr(self.parent(), 'update_status_label'):
             self.thread.stream_status_changed.connect(self.parent().update_status_label)
        
        self.thread.start()

    def stop_stream(self):
        if self.thread:
            self.thread.stop()
            self.thread = None
        self.setText("视频流已停止")
        self.setPixmap(QPixmap()) # 清空图像

    @Slot(QImage)
    def update_image(self, qt_image):
        pixmap = QPixmap.fromImage(qt_image)
        self.setPixmap(pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))