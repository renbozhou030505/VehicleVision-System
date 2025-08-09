
import threading

class StatusManager:
    """
    一个线程安全的状态管理器，用于在引擎的各个模块之间同步状态。
    """
    _instance = None
    _lock = threading.Lock()

    def __new__(cls, *args, **kwargs):
        # 实现单例模式，确保整个应用只有一个状态管理器实例
        if not cls._instance:
            with cls._lock:
                if not cls._instance:
                    cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        # 使用线程锁来保护状态字典的读写
        self.lock = threading.Lock()
        
        # 定义所有系统状态的初始值
        self.state = {
            # --- 控制状态 (由UI指令更新) ---
            "view_mode": 0x00, # 当前请求的视角模式
            "bitrate_mode": 0x04, # 当前请求的码率模式 (默认自动)
            "video_switch": 0x00, # 视频开关 (默认开)
            
            # --- 反馈状态 (由引擎内部模块更新) ---
            "camera_status": 0x00, # 摄像头状态 (0为正常)
            "transmission_status": 0, # 视频传输状态
            "current_view": 0x00, # 引擎当前实际运行的视角
            "current_bitrate_kbps": 2000, # 引擎当前实际使用的码率值
            
            # --- 内部运行状态 ---
            "engine_running": True,
        }

    def get(self, key, default=None): # 【核心修正】添加一个 default 参数
        """线程安全地获取一个状态值，支持提供默认值。"""
        with self.lock:
            return self.state.get(key, default) # 将 default 参数传递给字典的get方法


    def set(self, key, value):
        """线程安全地设置一个状态值"""
        with self.lock:
            self.state[key] = value

    def get_all_states(self):
        """线程安全地获取所有状态的副本"""
        with self.lock:
            return self.state.copy()

# 创建一个全局唯一的实例，方便其他模块直接导入和使用
status_manager = StatusManager()