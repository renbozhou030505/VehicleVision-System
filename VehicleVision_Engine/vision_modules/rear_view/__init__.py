# � vision_modules/rear_view/__init__.py

import cv2
import numpy as np
import yaml
import logging
import os

class RearViewModule:
    """后视处理模块，负责单个后置摄像头的图像校正。"""
    def __init__(self, config_path: str = 'vision_modules/rear_view/params.yaml'):
        logging.info("正在初始化 RearViewModule...")
        self.latest_calibrated_frame = None
        
        try:
            self._load_algorithm_params(config_path)
            self._precompute_maps()
            logging.info("RearViewModule 初始化成功。")
        except Exception as e:
            logging.critical(f"RearViewModule 初始化失败: {e}", exc_info=True)
            raise

    def _load_algorithm_params(self, config_path: str):
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"算法配置文件未找到: {config_path}")
        with open(config_path, 'r', encoding='utf-8') as f:
            params = yaml.safe_load(f)
        output_cfg = params['output_size']
        self.output_size = (output_cfg['width'], output_cfg['height'])
        cam_cfg = params['camera_rear']
        self.K = np.array(cam_cfg['K'], dtype=np.float32)
        self.D = np.array(cam_cfg['D'], dtype=np.float32)
        logging.info(f"成功从 {config_path} 加载后视模块算法参数。")

    def _precompute_maps(self):
        # 推断原始尺寸
        original_width = int(self.K[0, 2] * 2)
        original_height = int(self.K[1, 2] * 2)
        original_size = (original_width, original_height)
        
        # 使用鱼眼模型进行矫正
        # balance=0.0 会裁剪掉所有无效像素，balance=1.0会保留所有像素
        balance = 0.5 
        K_new = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(
            self.K, self.D, original_size, np.eye(3), balance=balance
        )
        self.remap_map = cv2.fisheye.initUndistortRectifyMap(
            self.K, self.D, np.eye(3), K_new, self.output_size, cv2.CV_32FC1
        )

    def process(self, frame: np.ndarray) -> np.ndarray:
        if frame is None:
            return np.zeros((self.output_size[1], self.output_size[0], 3), dtype=np.uint8)

        # 使用预计算的映射表进行高效的畸变矫正
        undistorted_frame = cv2.remap(frame, self.remap_map[0], self.remap_map[1], cv2.INTER_LINEAR)
        self.latest_calibrated_frame = undistorted_frame.copy()
        
        return undistorted_frame

    def get_latest_calibrated_frame(self):
        return self.latest_calibrated_frame