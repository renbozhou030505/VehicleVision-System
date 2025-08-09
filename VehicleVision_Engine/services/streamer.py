# � VehicleVision_Engine/services/streamer.py (终极权威最终版)

import logging
import gi
gi.require_version('Gst', '1.0')
gi.require_version('GstRtspServer', '1.0')
from gi.repository import Gst, GstRtspServer, GLib
import numpy as np
import threading
import time

from services.status_manager import status_manager

class SensorFactory(GstRtspServer.RTSPMediaFactory):
    def __init__(self, config, **properties):
        super(SensorFactory, self).__init__(**properties)
        self.config = config; self.frame_buffer = None; self.lock = threading.Lock()
        self.number_frames = 0; self.fps = config['camera']['capture_fps']
        self.duration = 1 / self.fps * Gst.SECOND; self.appsrc = None
        self.set_shared(True)

    def set_frame(self, frame: np.ndarray):
        with self.lock:
            self.frame_buffer = frame

    def do_create_element(self, url):
        width = self.config['camera']['output_width']; height = self.config['camera']['output_height']
        fps = self.config['camera']['capture_fps']; encoder_name = 'nvv4l2h264enc'
        
        # 【核心修正】构建一个最明确、最不容易出错的管线
        # 我们明确指定 videoconvert 之后的格式，以及 nvvidconv 之后的格式
        pipeline_str = (
            f'appsrc name=source is-live=true do-timestamp=true format=GST_FORMAT_TIME '
            f'caps=video/x-raw,format=BGR,width={width},height={height},framerate={fps}/1 ! '
            f'videoconvert ! '
            f'video/x-raw,format=I420 ! ' # 明确指定中间格式为I420
            f'nvvidconv ! '
            f'video/x-raw(memory:NVMM),format=NV12 ! ' # 明确指定硬件编码器需要的输入格式
            f'{encoder_name} name=encoder insert-sps-pps=true ! '
            f'h264parse ! '
            f'rtph264pay name=pay0 pt=96'
        )
        logging.info(f"为新客户端创建GStreamer管线 (最稳妥版): {pipeline_str}")
        return Gst.parse_launch(pipeline_str)

    def do_configure(self, rtsp_media):
        self.number_frames = 0
        self.appsrc = rtsp_media.get_element().get_child_by_name('source')
        self.appsrc.connect('need-data', self.on_need_data)
        logging.info("RTSP媒体已配置，appsrc 'need-data' 信号已连接。")

    def on_need_data(self, src, length):
        frame = None
        with self.lock:
            if self.frame_buffer is not None:
                frame = self.frame_buffer
        
        if frame is not None:
            encoder = src.get_parent().get_child_by_name('encoder')
            if encoder:
                bitrate_kbps = status_manager.get("current_bitrate_kbps", 8000)
                bitrate_bps = bitrate_kbps * 1000
                # get_property 和 set_property 必须在同一个线程中，这里是安全的
                if encoder.get_property('bitrate') != bitrate_bps:
                    logging.info(f"正在动态更新编码器码率 -> {bitrate_kbps} kbps")
                    encoder.set_property('bitrate', bitrate_bps)

            data = frame.tobytes()
            buf = Gst.Buffer.new_allocate(None, len(data), None)
            buf.fill(0, data)
            buf.duration = self.duration
            buf.pts = self.number_frames * self.duration
            buf.dts = buf.pts
            self.number_frames += 1
            retval = src.emit('push-buffer', buf)
            if retval != Gst.FlowReturn.OK and retval != Gst.FlowReturn.FLUSHING:
                logging.warning(f"推送buffer时返回非OK状态: {retval}")
        return

class Streamer:
    def __init__(self, config):
        self.config = config; self.server = None; self.factory = None
        self.main_loop = None; self.loop_thread = None
        Gst.init(None)

    def start(self):
        self.loop_thread = threading.Thread(target=self._run_server, name="GstMainLoop")
        self.loop_thread.daemon = True; self.loop_thread.start()

    def _run_server(self):
        try:
            self.main_loop = GLib.MainLoop()
            self.server = GstRtspServer.RTSPServer(); port = str(self.config['streamer']['rtsp_port'])
            self.server.set_service(port); self.factory = SensorFactory(self.config)
            mount_points = self.server.get_mount_points(); path = self.config['streamer']['rtsp_path']
            mount_points.add_factory(path, self.factory); self.server.attach(None)
            logging.info(f"RTSP服务器已启动，正在监听 rtsp://<ip>:{port}{path}")
            self.main_loop.run()
        except Exception as e:
            logging.critical(f"启动GStreamer RTSP服务器时发生错误: {e}", exc_info=True)
            status_manager.set("engine_running", False)

    def push_frame(self, frame: np.ndarray):
        if self.factory:
            self.factory.set_frame(frame)

    def stop(self):
        if self.main_loop and self.main_loop.is_running():
            self.main_loop.quit()
        if self.loop_thread and self.loop_thread.is_alive():
            self.loop_thread.join()
        logging.info("RTSP推流器已停止。")