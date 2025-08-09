# � VehicleVision_Engine/ai_modules/base_detector.py
from abc import ABC, abstractmethod
import numpy as np

class BaseDetector(ABC):
    def __init__(self, model_path: str, confidence_threshold: float = 0.5):
        self.model_path = model_path
        self.confidence_threshold = confidence_threshold
        self.model = self.load_model()
    @abstractmethod
    def load_model(self): pass
    @abstractmethod
    def detect(self, image: np.ndarray) -> np.ndarray: pass