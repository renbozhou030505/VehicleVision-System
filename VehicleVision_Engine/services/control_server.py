# � VehicleVision_Engine/services/control_server.py

import socket
import struct
import threading
import logging
from .status_manager import status_manager

class ControlServer:
    def __init__(self, host, port, bitrate_config):
        self.host = host; self.port = port; self.bitrate_config = bitrate_config
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.settimeout(1.0)
        self.thread = threading.Thread(target=self._run, name="ControlServerThread", daemon=True)

    def start(self):
        try:
            self.socket.bind((self.host, self.port))
            logging.info(f"控制服务器已在 {self.host}:{self.port} 启动监听...")
            self.thread.start()
        except Exception as e:
            logging.critical(f"控制服务器启动失败: {e}"); status_manager.set("engine_running", False)

    def _run(self):
        while status_manager.get("engine_running"):
            try:
                data, addr = self.socket.recvfrom(1024)
                if len(data) == 14:
                    self._parse_packet(data)
            except socket.timeout:
                continue
            except Exception as e:
                if status_manager.get("engine_running"):
                    logging.error(f"控制服务器接收数据时出错: {e}")

    def _parse_packet(self, data):
        try:
            _, _, _, video_switch, view_mode, bitrate_mode, _ = struct.unpack('>IIBBBB2s', data)
            
            status_manager.set("video_switch", video_switch)
            status_manager.set("view_mode", view_mode)
            
            # 【核心修正】在这里同时更新码率模式和码率值
            status_manager.set("bitrate_mode", bitrate_mode)
            
            bitrate_map = {0x00: 'high', 0x02: 'medium', 0x03: 'low', 0x04: 'auto'}
            bitrate_key = bitrate_map.get(bitrate_mode, 'auto')
            status_manager.set("current_bitrate_kbps", self.bitrate_config[bitrate_key])
            
        except (struct.error, KeyError) as e:
            logging.warning(f"解析控制指令失败: {e}")

    def stop(self):
        self.socket.close(); logging.info("控制服务器已停止。")