import logging
import time
import yaml
import socket
import struct
from services.status_manager import status_manager
from services.control_server import ControlServer
from services.streamer import Streamer
from processing.camera_manager import CameraManager
from processing.video_pipeline import VideoPipeline

# --- 日志配置 ---
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - [%(levelname)s] - (%(threadName)-10s) - %(message)s'
)

def load_config(path='config.yaml'):
    """加载YAML配置文件"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f)
    except FileNotFoundError:
        logging.critical(f"配置文件 {path} 未找到！")
        return None
    except yaml.YAMLError as e:
        logging.critical(f"解析配置文件 {path} 失败: {e}")
        return None

def feedback_sender(config):
    """一个独立的线程函数，用于定期向UI发送状态反馈"""
    ui_ip = config['network']['ui_ip']
    ui_port = config['network']['ui_feedback_port']
    interval = config['network']['feedback_interval_ms'] / 1000.0
    
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    
    logging.info(f"状态反馈服务已启动，将发送到 {ui_ip}:{ui_port}")
    
    while status_manager.get("engine_running"):
        states = status_manager.get_all_states()
        packet = struct.pack(
            '>IIBBBB2s',
            0x02, 0x01,
            states.get('camera_status', 0xFF),
            states.get('transmission_status', 1),
            states.get('current_view', 0x00),
            states.get('bitrate_mode', 0x04), 
            b'\x00\x00'
        )
        
        try:
            sock.sendto(packet, (ui_ip, ui_port))
        except Exception as e:
            logging.error(f"发送状态反馈失败: {e}")
            
        time.sleep(interval)
        
    sock.close()
    logging.info("状态反馈服务已停止。")


def main():
    logging.info("--- VehicleVision 引擎启动 ---")
    
    config = load_config()
    if not config:
        return

    # 1. 初始化核心服务和模块
    control_server = ControlServer('0.0.0.0', config['network']['control_port'], config['bitrates'])
    streamer = Streamer(config)
    camera_manager = CameraManager(config['camera'])
    video_pipeline = VideoPipeline(camera_manager, streamer, config)

    # 2. 初始化硬件 (摄像头)
    if not camera_manager.initialize_cameras():
        logging.critical("摄像头初始化失败，引擎退出。")
        return

    # 3. 启动所有服务和线程
    control_server.start()
    streamer.start()
    video_pipeline.start()
    
    # 启动状态反馈线程
    import threading
    feedback_thread = threading.Thread(target=feedback_sender, args=(config,), name="FeedbackThread")
    feedback_thread.daemon = True
    feedback_thread.start()

    logging.info("--- 所有服务已启动，引擎正在运行 ---")

    try:
        # 主线程阻塞，等待退出信号
        while status_manager.get("engine_running"):
            time.sleep(1)
    except KeyboardInterrupt:
        logging.info("接收到 Ctrl+C，开始关闭引擎...")
    
    # 4. 优雅地关闭所有服务
    status_manager.set("engine_running", False)
    
    control_server.stop()
    video_pipeline.stop() # 确保在释放摄像头之前停止使用它们
    streamer.stop()
    camera_manager.release_cameras()
    
    feedback_thread.join() # 等待反馈线程结束
    
    logging.info("--- VehicleVision 引擎已成功关闭 ---")


if __name__ == "__main__":
    main()