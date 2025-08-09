# � vision_modules/right_view/__init__.py
# 这个模块的逻辑与 left_view 模块完全对称

import cv2
import numpy as np
import yaml
import logging
import os

class RightViewModule:
    """右视拼接模块，负责融合右前和右后摄像头。"""
    def __init__(self, config_path: str = 'vision_modules/right_view/params.yaml'):
        logging.info("正在初始化 RightViewModule...")
        self.latest_calibrated_front = None
        self.latest_calibrated_rear = None
        
        try:
            self._load_algorithm_params(config_path)
            self._precompute_maps()
            logging.info("RightViewModule 初始化成功。")
        except Exception as e:
            logging.critical(f"RightViewModule 初始化失败: {e}", exc_info=True)
            raise

    def _load_algorithm_params(self, config_path: str):
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"算法配置文件未找到: {config_path}")
        with open(config_path, 'r', encoding='utf-8') as f:
            params = yaml.safe_load(f)
        output_cfg = params['output_size']
        self.output_size = (output_cfg['width'], output_cfg['height'])
        cam_front_cfg = params['camera_front']
        self.K_front = np.array(cam_front_cfg['K'], dtype=np.float32)
        self.D_front = np.array(cam_front_cfg['D'], dtype=np.float32)
        cam_rear_cfg = params['camera_rear']
        self.K_rear = np.array(cam_rear_cfg['K'], dtype=np.float32)
        self.D_rear = np.array(cam_rear_cfg['D'], dtype=np.float32)
        stitching_cfg = params['stitching']
        self.H_rear_to_front = np.array(stitching_cfg['homography_rear_to_front'], dtype=np.float32)
        self.overlap_width = stitching_cfg['overlap_width']

    def _precompute_maps(self):
        # 假设两个摄像头都是标准针孔模型
        original_size_front = (int(self.K_front[0, 2] * 2), int(self.K_front[1, 2] * 2))
        original_size_rear = (int(self.K_rear[0, 2] * 2), int(self.K_rear[1, 2] * 2))
        
        new_K_front, _ = cv2.getOptimalNewCameraMatrix(self.K_front, self.D_front, original_size_front, 1, self.output_size)
        self.remap_map_front = cv2.initUndistortRectifyMap(self.K_front, self.D_front, None, new_K_front, self.output_size, cv2.CV_32FC1)
        
        new_K_rear, _ = cv2.getOptimalNewCameraMatrix(self.K_rear, self.D_rear, original_size_rear, 1, self.output_size)
        self.remap_map_rear = cv2.initUndistortRectifyMap(self.K_rear, self.D_rear, None, new_K_rear, self.output_size, cv2.CV_32FC1)
        
        # 融合掩码 (假设前图在左，后图在右进行拼接)
        width, height = self.output_size
        alpha_mask = np.zeros((height, width), dtype=np.float32)
        start_x = width // 2 - self.overlap_width // 2
        end_x = start_x + self.overlap_width
        gradient = np.linspace(1.0, 0.0, max(1, end_x - start_x))
        alpha_mask[:, start_x:end_x] = np.tile(gradient, (height, 1))
        alpha_mask[:, :start_x] = 1.0
        self.blending_mask = cv2.cvtColor(alpha_mask, cv2.COLOR_GRAY2BGR)

    def process(self, frame_front: np.ndarray, frame_rear: np.ndarray) -> np.ndarray:
        if frame_front is None or frame_rear is None:
            return np.zeros((self.output_size[1], self.output_size[0], 3), dtype=np.uint8)

        undistorted_front = cv2.remap(frame_front, self.remap_map_front[0], self.remap_map_front[1], cv2.INTER_LINEAR)
        undistorted_rear = cv2.remap(frame_rear, self.remap_map_rear[0], self.remap_map_rear[1], cv2.INTER_LINEAR)

        self.latest_calibrated_front = undistorted_front.copy()
        self.latest_calibrated_rear = undistorted_rear.copy()

        warped_rear = cv2.warpPerspective(undistorted_rear, self.H_rear_to_front, self.output_size)
        
        front_float = undistorted_front.astype(np.float32)
        warped_rear_float = warped_rear.astype(np.float32)
        fused_image_float = front_float * self.blending_mask + warped_rear_float * (1.0 - self.blending_mask)
        
        return np.clip(fused_image_float, 0, 255).astype(np.uint8)