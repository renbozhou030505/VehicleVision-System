# � VehicleVision_UI/communication/jetson_client.py

import logging
import socket
import struct
import time
from threading import Thread, Event
from PySide2.QtCore import QObject, Signal

logging.basicConfig(level=logging.INFO, format='%(asctime)s - [%(levelname)s] - (%(threadName)-10s) - %(message)s')

VMF_SOURCE_DISPLAY, VMF_TARGET_ENGINE = 0x01, 0x02
VIDEO_ON, VIDEO_OFF = 0x00, 0x01

class JetsonClient(QObject):
    connected = Signal(); disconnected = Signal(); status_updated = Signal(str)
    engine_status_decoded = Signal(dict); fatal_error = Signal(str)

    def __init__(self, config, parent=None):
        super().__init__(parent); self.config = config
        self.udp_socket = None; self.heartbeat_counter = 0
        self._stop_event = Event(); self._sender_thread = None; self._listener_thread = None
        self.command_state = {'video_switch': VIDEO_ON, 'view_mode': 0x00, 'bitrate_mode': 0x04}

    def start(self):
        if not self._init_network(): return
        self._stop_event.clear()
        self._sender_thread = Thread(target=self._udp_sender_loop, name="UDPSenderThread", daemon=True)
        self._listener_thread = Thread(target=self._udp_listener_loop, name="UDPListenerThread", daemon=True)
        self._sender_thread.start(); self._listener_thread.start()
        self.connected.emit(); self.status_updated.emit("通信服务已启动。")

    def stop(self):
        if not self._stop_event.is_set():
            self._stop_event.set()
            if self._sender_thread and self._sender_thread.is_alive(): self._sender_thread.join()
            if self._listener_thread and self._listener_thread.is_alive(): self._listener_thread.join()
            if self.udp_socket: self.udp_socket.close()
            self.disconnected.emit(); logging.info("通信服务已停止。")

    def _init_network(self):
        try:
            self.udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.udp_socket.bind(("", self.config['jetson']['feedback_port']))
            self.udp_socket.settimeout(1.0); return True
        except Exception as e:
            self.fatal_error.emit(f"网络初始化失败: {e}"); return False

    def _build_control_packet(self):
        self.heartbeat_counter = (self.heartbeat_counter + 1) % 256
        return struct.pack('>IIBBBB2s', VMF_SOURCE_DISPLAY, VMF_TARGET_ENGINE, self.heartbeat_counter,
                           self.command_state['video_switch'], self.command_state['view_mode'],
                           self.command_state['bitrate_mode'], b'\x00\x00')

    def _parse_feedback_packet(self, data):
        if len(data) != 14: return
        try:
            _, _, cam_status, trans_status, view_fb, bitrate_fb, _ = struct.unpack('>IIBBBB2s', data)
            self.engine_status_decoded.emit({'camera_status': cam_status, 'transmission_status': trans_status,
                                            'view_feedback': view_fb, 'bitrate_feedback': bitrate_fb})
        except struct.error as e: logging.error(f"解析UDP反馈包失败: {e}")

    def _udp_sender_loop(self):
        target = (self.config['jetson']['ip'], self.config['jetson']['control_port'])
        while not self._stop_event.is_set():
            try:
                self.udp_socket.sendto(self._build_control_packet(), target)
                time.sleep(0.05)
            except Exception as e: logging.error(f"发送UDP控制包时出错: {e}"); time.sleep(1)

    def _udp_listener_loop(self):
        target_ip = self.config['jetson']['ip']
        while not self._stop_event.is_set():
            try:
                data, addr = self.udp_socket.recvfrom(1024)
                if addr[0] == target_ip: self._parse_feedback_packet(data)
            except socket.timeout: continue
            except Exception as e: logging.error(f"接收UDP反馈时出错: {e}")

    def set_view_mode(self, view_mode_value: int):
        self.command_state['view_mode'] = view_mode_value
        # 这个日志现在由 main_window 打印，以避免重复
        # self.status_updated.emit(f"命令更新 -> 视角/功能: {hex(view_mode_value)}")

    def set_video_switch(self, enabled):
        self.command_state['video_switch'] = VIDEO_ON if enabled else VIDEO_OFF

    def set_bitrate(self, bitrate_mode_str: str):
        bitrate_map = {'high': 0x00, 'medium': 0x02, 'low': 0x03, 'auto': 0x04}
        self.command_state['bitrate_mode'] = bitrate_map.get(bitrate_mode_str, 0x04)