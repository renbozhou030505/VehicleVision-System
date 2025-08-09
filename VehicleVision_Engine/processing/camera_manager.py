# � VehicleVision_Engine/processing/camera_manager.py

import cv2
import logging
import time
from services.status_manager import status_manager

class CameraManager:
    """
    负责所有物理摄像头的初始化、抓帧和资源释放。
    使用与顶层config.yaml中唯一的键名相匹配的映射。
    """
    def __init__(self, config):
        self.config = config
        self.captures = {}
        
        # 【核心修正】更新 camera_map 以匹配 config.yaml 中的唯一键名
        # 键: 我们在代码中使用的逻辑名称
        # 值: config.yaml -> jetson_ids 中对应的键名
        self.camera_map = {
            "front_left": "front_left",
            "front_right": "front_right",
            "rear_center": "center_rear",
            "left_front_side": "left_front", # 左视模块的前置摄像头
            "left_rear_side": "left_rear",   # 左视模块的后置摄像头
            "right_front_side": "right_front",# 右视模块的前置摄像头
            "right_rear_side": "right_rear",  # 右视模块的后置摄像头
        }

    def _get_pipeline(self, device_path: str) -> str:
        """根据配置为指定设备构建GStreamer抓帧管线"""
        return self.config['gstreamer_pipeline'].format(
            device=device_path,
            format=self.config['capture_format'],
            width=self.config['capture_width'],
            height=self.config['capture_height'],
            fps=self.config['capture_fps']
        )

    def initialize_cameras(self):
        """
        初始化所有在配置中定义的摄像头。
        返回一个布尔值表示是否所有摄像头都成功初始化。
        """
        all_success = True
        cam_ids = self.config.get('jetson_ids', {})
        
        initialized_cameras = []

        for logical_name, id_key in self.camera_map.items():
            if id_key not in cam_ids:
                continue # 如果config里没有这个key，就跳过

            cam_id = cam_ids[id_key]
            # 防止重复初始化同一个物理摄像头
            if cam_id in initialized_cameras:
                logging.info(f"摄像头 /dev/video{cam_id} 已被 '{id_key}' 初始化，跳过重复初始化。")
                # 我们需要将逻辑名称映射到已存在的 capture 对象
                # 找到哪个 key 已经初始化了这个 cam_id
                for name, cap in self.captures.items():
                    if cam_ids[self.camera_map[name]] == cam_id:
                        self.captures[logical_name] = cap
                        break
                continue

            device_path = f"/dev/video{cam_id}"
            pipeline = self._get_pipeline(device_path)
            
            logging.info(f"正在初始化摄像头 '{logical_name}' (ID key: {id_key}, 设备: {device_path})...")
            cap = cv2.VideoCapture(pipeline, cv2.CAP_GSTREAMER)
            
            # 增加一点延时，给摄像头驱动和GStreamer管线一点反应时间
            time.sleep(0.2) 

            if not cap.isOpened():
                logging.error(f"无法打开摄像头 '{logical_name}' (设备: {device_path})。")
                # 使用位掩码记录哪个物理摄像头ID出错了
                status_manager.set("camera_status", status_manager.get("camera_status", 0) | (1 << cam_id))
                all_success = False
            else:
                self.captures[logical_name] = cap
                initialized_cameras.append(cam_id)
                logging.info(f"=> 摄像头 '{logical_name}' 初始化成功。")
        
        if all_success:
            status_manager.set("camera_status", 0x00)
        
        return all_success

    def grab_frame(self, name: str):
        """从指定逻辑名称的摄像头抓取一帧图像"""
        cap = self.captures.get(name)
        if cap and cap.isOpened():
            ret, frame = cap.read()
            if ret:
                return frame
        # 减少不必要的日志刷屏
        # logging.warning(f"从摄像头 '{name}' 抓取帧失败。")
        return None

    def grab_front_view_frames(self):
        """为前视模式抓取左右两帧图像"""
        frame_left = self.grab_frame("front_left")
        frame_right = self.grab_frame("front_right")
        return frame_left, frame_right

    def grab_rear_view_frame(self):
        """为后视模式抓取中央后置摄像头的一帧图像"""
        return self.grab_frame("rear_center")
        
    def grab_left_view_frames(self):
        """为左视模式抓取左前和左后两帧图像"""
        frame_front = self.grab_frame("left_front_side")
        frame_rear = self.grab_frame("left_rear_side")
        return frame_front, frame_rear

    def grab_right_view_frames(self):
        """为右视模式抓取右前和右后两帧图像"""
        frame_front = self.grab_frame("right_front_side")
        frame_rear = self.grab_frame("right_rear_side")
        return frame_front, frame_rear

    def release_cameras(self):
        """释放所有已打开的摄像头资源"""
        # 使用 set 来处理重复的 capture 对象
        unique_caps = set(self.captures.values())
        for cap in unique_caps:
            if cap:
                cap.release()
        logging.info(f"所有 ({len(unique_caps)}) 个独立的摄像头已释放。")
        self.captures.clear()