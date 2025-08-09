# � VehicleVision_Engine/ai_modules/yolo_detector.py

import cv2
import logging
import numpy as np
from .base_detector import BaseDetector # 假设 base_detector.py 在同目录下

try:
    from ultralytics import YOLO
except ImportError:
    YOLO = None
    logging.error("无法导入 ultralytics！请运行 'pip install ultralytics'。")

class YoloDetector(BaseDetector):
    """使用YOLOv8进行物体检测的检测器，并手动绘制结果以确保可见性。"""

    def load_model(self):
        """加载YOLOv8模型。"""
        if YOLO is None:
            return None
        try:
            model = YOLO(self.model_path)
            logging.info(f"YOLOv8模型从 '{self.model_path}' 加载成功。")
            return model
        except Exception as e:
            logging.error(f"YOLOv8模型加载失败 - {e}")
            return None

    def detect(self, image: np.ndarray) -> np.ndarray:
        """使用YOLOv8进行检测，并手动绘制边界框和标签。"""
        if self.model is None:
            cv2.putText(image, "YOLO Model Not Loaded", (50, 50), cv2.FONT_HERSHEY_SIMPLEX, 1, (0, 0, 255), 2)
            return image

        # 执行推理，verbose=False关闭冗余输出
        results = self.model(image, verbose=False, conf=self.confidence_threshold)
        
        # --- 手动绘制，而不是使用 .plot() ---
        
        # results[0].boxes 包含了所有检测到的边界框
        for box in results[0].boxes:
            # 获取边界框坐标 (xyxy格式)
            x1, y1, x2, y2 = [int(i) for i in box.xyxy[0]]
            # 获取置信度
            conf = float(box.conf[0])
            # 获取类别ID
            cls_id = int(box.cls[0])
            # 获取类别名称
            cls_name = self.model.names[cls_id]

            # 绘制一个鲜艳的（亮绿色）、粗壮的边界框
            cv2.rectangle(image, (x1, y1), (x2, y2), (0, 255, 0), 3)
            
            # 准备标签文本
            label = f"{cls_name} {conf:.2f}"
            
            # 计算标签文本的大小
            (w, h), _ = cv2.getTextSize(label, cv.FONT_HERSHEY_SIMPLEX, 0.8, 2)
            
            # 绘制标签背景
            cv2.rectangle(image, (x1, y1 - h - 10), (x1 + w, y1), (0, 255, 0), -1)
            # 绘制标签文字（黑色）
            cv2.putText(image, label, (x1, y1 - 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 2)
            
        return image