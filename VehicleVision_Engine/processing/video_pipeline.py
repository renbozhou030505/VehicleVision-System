# � VehicleVision_Engine/processing/video_pipeline.py

import cv2
import logging
import threading
import time
import numpy as np

# 从项目模块中导入
from services.status_manager import status_manager
from processing.camera_manager import CameraManager
from services.streamer import Streamer

# --- 协议常量，用于解析view_mode ---
VIEW_FRONT = (1 << 0)
VIEW_REAR = (1 << 1)
VIEW_SURROUND = (1 << 2)
VIEW_LEFT = (1 << 3)
VIEW_RIGHT = (1 << 4)

# 高级功能开关 (使用预留位)
FEATURE_YOLO = (1 << 5)
FEATURE_TRANSPARENT_CHASSIS = (1 << 6)


# --- 动态导入所有视觉和AI模块 ---
try: from vision_modules.front_view import FrontViewModule
except ImportError: FrontViewModule = None; logging.warning("FrontViewModule 未找到。")
try: from vision_modules.rear_view import RearViewModule
except ImportError: RearViewModule = None; logging.warning("RearViewModule 未找到。")
try: from vision_modules.left_view import LeftViewModule
except ImportError: LeftViewModule = None; logging.warning("LeftViewModule 未找到。")
try: from vision_modules.right_view import RightViewModule
except ImportError: RightViewModule = None; logging.warning("RightViewModule 未找到。")
try: from ai_modules.yolo_detector import YoloDetector
except ImportError: YoloDetector = None; logging.warning("YoloDetector 未找到。")


class VideoPipeline:
    """
    核心视频处理管线。
    - 调度摄像头、视觉模块和AI模块。
    - 根据状态管理器中的指令执行不同的处理流程。
    """
    def __init__(self, camera_manager: CameraManager, streamer: Streamer, config: dict):
        self.camera_manager = camera_manager
        self.streamer = streamer
        self.config = config
        self.thread = threading.Thread(target=self._run, name="VideoPipelineThread")
        self.thread.daemon = True
        
        self.vision_processors = {}
        self.ai_processors = {}
        
        self.output_w = self.config['camera']['output_width']
        self.output_h = self.config['camera']['output_height']
        
        self._initialize_processors()

    def _initialize_processors(self):
        """根据可用性，初始化所有视觉和AI处理模块。"""
        logging.info("--- 初始化所有视觉和AI模块 ---")
        if FrontViewModule:
            try: self.vision_processors['front'] = FrontViewModule()
            except Exception as e: logging.error(f"FrontViewModule加载失败: {e}")
        if RearViewModule:
            try: self.vision_processors['rear'] = RearViewModule()
            except Exception as e: logging.error(f"RearViewModule加载失败: {e}")
        if LeftViewModule:
            try: self.vision_processors['left'] = LeftViewModule()
            except Exception as e: logging.error(f"LeftViewModule加载失败: {e}")
        if RightViewModule:
            try: self.vision_processors['right'] = RightViewModule()
            except Exception as e: logging.error(f"RightViewModule加载失败: {e}")
        
        if YoloDetector:
            try: self.ai_processors['yolo'] = YoloDetector(model_path='yolov8n.pt')
            except Exception as e: logging.error(f"YoloDetector加载失败: {e}")

    def start(self):
        """启动视频处理管线的后台线程。"""
        if not self.vision_processors:
            logging.error("无可用视觉模块，管线无法启动。"); status_manager.set("engine_running", False); return
        self.thread.start()

    def _run(self):
        """主处理循环，持续运行直到引擎停止。"""
        logging.info("视频处理管线已启动...")
        black_frame = np.zeros((self.output_h, self.output_w, 3), dtype=np.uint8)

        while status_manager.get("engine_running"):
            start_time = time.time()
            
            requested_view_with_features = status_manager.get("view_mode", VIEW_FRONT)
            final_frame = None

            # --- 【核心修正】先剥离功能位，再判断纯粹的视角 ---
            pure_view = requested_view_with_features & 0x1F # (二进制 00011111)，只保留最低5位

            # 根据协议的位掩码进行精确匹配
            if pure_view == (VIEW_FRONT | VIEW_LEFT):
                final_frame = self._process_front_plus_side_view('left')
            elif pure_view == (VIEW_FRONT | VIEW_RIGHT):
                final_frame = self._process_front_plus_side_view('right')
            # ... (未来可以添加其他复合视图) ...
            elif pure_view & VIEW_FRONT:
                final_frame = self._process_single_view('front')
            elif pure_view & VIEW_REAR:
                final_frame = self._process_single_view('rear')

            if final_frame is None:
                final_frame = black_frame
                status_manager.set("current_view", 0x00)
            else:
                # 反馈时，我们反馈包含了功能位的完整指令
                status_manager.set("current_view", requested_view_with_features)
            
            # --- AI 处理叠加逻辑 ---
            yolo_processor = self.ai_processors.get('yolo')
            # 使用包含了功能位的完整指令来判断
            if yolo_processor and (requested_view_with_features & FEATURE_YOLO):
                logging.info(f"正在对视角 {hex(pure_view)} 调用YOLO目标检测...")
                if final_frame is not None:
                    final_frame = yolo_processor.detect(final_frame)
            
            if status_manager.get("video_switch") != 0x00:
                final_frame = black_frame
            
            self.streamer.push_frame(final_frame)
            
            elapsed = time.time() - start_time
            sleep_time = (1.0 / self.config['camera']['capture_fps']) - elapsed
            if sleep_time > 0: time.sleep(sleep_time)

    def _process_single_view(self, view_name: str):
        """处理单一视角的通用方法。"""
        proc = self.vision_processors.get(view_name)
        if not proc: return None

        frame = None
        if view_name == 'front':
            f_left, f_right = self.camera_manager.grab_front_view_frames()
            frame = proc.process(f_left, f_right)
        elif view_name == 'rear':
            frame = self.camera_manager.grab_rear_view_frame()
            frame = proc.process(frame)
        
        if frame is not None:
            return cv2.resize(frame, (self.output_w, self.output_h))
        return None

    def _process_front_plus_side_view(self, side: str):
        """处理“前视+侧视”并排画面的通用方法。"""
        front_proc = self.vision_processors.get('front')
        side_proc = self.vision_processors.get(side)
        if not front_proc or not side_proc: return None

        f_left, f_right = self.camera_manager.grab_front_view_frames()
        front_image = front_proc.process(f_left, f_right)
        
        side_image = None
        if side == 'left':
            s_front, s_rear = self.camera_manager.grab_left_view_frames()
            side_image = side_proc.process(s_front, s_rear)
        elif side == 'right':
            s_front, s_rear = self.camera_manager.grab_right_view_frames()
            side_image = side_proc.process(s_front, s_rear)
        
        if front_image is None or side_image is None: return None

        half_width = self.output_w // 2
        front_h = int(front_image.shape[0] * half_width / front_image.shape[1])
        side_h = int(side_image.shape[0] * half_width / side_image.shape[1])
        front_h = min(front_h, self.output_h)
        side_h = min(side_h, self.output_h)
        
        front_resized = cv2.resize(front_image, (half_width, front_h))
        side_resized = cv2.resize(side_image, (half_width, side_h))
        
        combined_frame = np.zeros((self.output_h, self.output_w, 3), dtype=np.uint8)

        y_offset_front = (self.output_h - front_h) // 2
        y_offset_side = (self.output_h - side_h) // 2
        
        combined_frame[y_offset_front : y_offset_front + front_h, 0 : half_width] = front_resized
        combined_frame[y_offset_side : y_offset_side + side_h, half_width : self.output_w] = side_resized

        return combined_frame

    def stop(self):
        logging.info("视频处理管线已停止。")