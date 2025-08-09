# � vision_modules/front_view/__init__.py (鱼眼模型重构版)

import cv2
import numpy as np
import yaml
import logging
import os
from typing import Tuple

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')

class FrontViewModule:
    """
    一个纯粹的前视图像处理模块 (已适配鱼眼相机模型)。
    - 职责：只负责接收左右两帧图像，并根据自己的算法参数进行拼接。
    - 使用 cv2.fisheye 模块进行畸变矫正。
    """
    def __init__(self, config_path: str = 'vision_modules/front_view/params.yaml'):
        logging.info("正在初始化 FrontViewModule ...")
        
        self.latest_calibrated_left = None
        self.latest_calibrated_right = None
        
        try:
            self._load_algorithm_params(config_path)
            self._precompute_maps()
            logging.info("FrontViewModule 初始化成功。")
        except Exception as e:
            logging.critical(f"FrontViewModule 初始化失败: {e}", exc_info=True)
            raise

    def _load_algorithm_params(self, config_path: str):
        """只从模块自己的params.yaml加载算法参数。"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(f"算法配置文件未找到: {config_path}")
            
        with open(config_path, 'r', encoding='utf-8') as f:
            params = yaml.safe_load(f)

        output_cfg = params['output_size']
        self.output_size = (output_cfg['width'], output_cfg['height'])
        
        cam_left_cfg = params['camera_left']
        self.K_left = np.array(cam_left_cfg['K'], dtype=np.float32)
        self.D_left = np.array(cam_left_cfg['D'], dtype=np.float32)
        
        cam_right_cfg = params['camera_right']
        self.K_right = np.array(cam_right_cfg['K'], dtype=np.float32)
        self.D_right = np.array(cam_right_cfg['D'], dtype=np.float32)
        
        stitching_cfg = params['stitching']
        self.H_right_to_left = np.array(stitching_cfg['homography_right_to_left'], dtype=np.float32)
        self.overlap_width = stitching_cfg['overlap_width']
        logging.info(f"成功从 {config_path} 加载鱼眼模型算法参数。")

    def _precompute_maps(self):
        """
        【核心修正】
        使用 cv2.fisheye.initUndistortRectifyMap 来为鱼眼相机预计算映射表。
        """
        # 鱼眼矫正需要知道原始图像的尺寸
        # 我们可以从内参矩阵K中推断一个合理的尺寸
        original_width = int(self.K_left[0, 2] * 2)
        original_height = int(self.K_left[1, 2] * 2)
        original_size = (original_width, original_height)
        
        # 为矫正后的图像计算一个新的、"理想"的内参矩阵
        # R=np.eye(3) 表示不进行旋转
        # P=K_new 表示我们希望矫正后的图像遵循这个新的内参
        # balance=1.0 会保留所有原始像素，可能会在图像边缘留下黑色区域
        # balance=0.0 会裁剪掉所有因矫正而产生的无效像素区域
        balance = 0.8
        K_new_left = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(self.K_left, self.D_left, original_size, np.eye(3), balance=balance)
        
        # 使用鱼眼模型的函数来计算映射表
        self.remap_map_left = cv2.fisheye.initUndistortRectifyMap(
            self.K_left, self.D_left, np.eye(3), K_new_left, self.output_size, cv2.CV_32FC1
        )
        
        # 对右摄像头重复同样的操作
        K_new_right = cv2.fisheye.estimateNewCameraMatrixForUndistortRectify(self.K_right, self.D_right, original_size, np.eye(3), balance=balance)
        self.remap_map_right = cv2.fisheye.initUndistortRectifyMap(
            self.K_right, self.D_right, np.eye(3), K_new_right, self.output_size, cv2.CV_32FC1
        )
        
        # 预计算融合掩码 (这部分逻辑保持不变)
        width, height = self.output_size
        alpha_mask = np.zeros((height, width), dtype=np.float32)
        start_x = width // 2 - self.overlap_width // 2
        end_x = start_x + self.overlap_width
        gradient = np.linspace(1.0, 0.0, max(1, end_x - start_x))
        alpha_mask[:, start_x:end_x] = np.tile(gradient, (height, 1))
        alpha_mask[:, :start_x] = 1.0
        self.blending_mask = cv2.cvtColor(alpha_mask, cv2.COLOR_GRAY2BGR)

    def process(self, frame_left: np.ndarray, frame_right: np.ndarray) -> np.ndarray:
        """
        核心处理函数：接收原始鱼眼图像帧，返回拼接后的宽视场图像。
        这部分代码完全不需要修改，因为它只依赖于预计算好的映射表。
        """
        if frame_left is None or frame_right is None:
            logging.warning("FrontViewModule 收到空帧，返回黑屏。")
            return np.zeros((self.output_size[1], self.output_size[0], 3), dtype=np.uint8)

        # 1. 畸变矫正 (使用我们为鱼眼模型计算好的新映射表)
        undistorted_left = cv2.remap(frame_left, self.remap_map_left[0], self.remap_map_left[1], cv2.INTER_LINEAR)
        undistorted_right = cv2.remap(frame_right, self.remap_map_right[0], self.remap_map_right[1], cv2.INTER_LINEAR)

        # 2. 缓存已矫正的帧
        self.latest_calibrated_left = undistorted_left.copy()
        self.latest_calibrated_right = undistorted_right.copy()

        # 3. 图像变换
        warped_right = cv2.warpPerspective(undistorted_right, self.H_right_to_left, self.output_size)
        
        # 4. 图像融合
        left_float = undistorted_left.astype(np.float32)
        warped_right_float = warped_right.astype(np.float32)
        fused_image_float = left_float * self.blending_mask + warped_right_float * (1.0 - self.blending_mask)
        fused_image = np.clip(fused_image_float, 0, 255).astype(np.uint8)
        
        return fused_image

    def get_latest_calibrated_left_frame(self):
        return self.latest_calibrated_left

    def get_latest_calibrated_right_frame(self):
        return self.latest_calibrated_right