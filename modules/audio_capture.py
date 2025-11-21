"""
音频捕获模块 - Windows Loopback设备支持
"""
import soundcard as sc
import numpy as np
import threading
import queue
import logging
from config import AUDIO_CONFIG

logger = logging.getLogger(__name__)


class AudioCapture:
    """实时音频捕获类（系统内部声音）"""
    
    def __init__(self):
        self.sample_rate = AUDIO_CONFIG["sample_rate"]
        self.channels = AUDIO_CONFIG["channels"]
        self.chunk_duration = AUDIO_CONFIG["chunk_duration"]
        self.loopback_name = AUDIO_CONFIG.get("loopback_device_name")
        keywords = AUDIO_CONFIG.get("loopback_device_keywords", [])
        self.loopback_keywords = [
            kw.lower() for kw in keywords if isinstance(kw, str) and kw.strip()
        ]
        if isinstance(self.loopback_name, str) and self.loopback_name.strip():
            name_kw = self.loopback_name.strip().lower()
            if name_kw not in self.loopback_keywords:
                self.loopback_keywords.append(name_kw)
        
        self.audio_queue = queue.Queue(maxsize=20)
        self.is_running = False
        self.capture_thread = None
        self.loopback_device = None
        
    def list_loopback_devices(self):
        """列出所有可用的loopback设备"""
        try:
            loopbacks = sc.all_microphones(include_loopback=True)
            logger.info("可用音频设备:")
            for i, mic in enumerate(loopbacks):
                logger.info(f"  [{i}] {mic.name} (Loopback: {mic.isloopback})")
            return loopbacks
        except Exception as e:
            logger.error(f"获取音频设备列表失败: {e}")
            return []
    
    def find_loopback_device(self):
        """查找loopback设备（立体声混音）"""
        try:
            loopbacks = sc.all_microphones(include_loopback=True)
            if not loopbacks:
                raise RuntimeError("未发现任何音频输入/loopback设备")

            # 1. 优先使用当前系统默认播放设备的 loopback
            try:
                default_speaker = sc.default_speaker()
            except Exception as e:
                default_speaker = None
                logger.warning(f"获取默认输出设备失败: {e}")

            if default_speaker is not None:
                target_name = default_speaker.name.lower()
                for mic in loopbacks:
                    if mic.isloopback and mic.name.lower() == target_name:
                        logger.info(f"使用当前默认输出设备的loopback: {mic.name}")
                        return mic
            
            # 尝试通过名称匹配
            for mic in loopbacks:
                if not mic.isloopback:
                    continue
                name_lower = mic.name.lower()
                if any(keyword in name_lower for keyword in self.loopback_keywords):
                    logger.info(f"根据关键字匹配loopback设备: {mic.name}")
                    return mic
            
            # 如果没找到，返回第一个loopback设备
            for mic in loopbacks:
                if mic.isloopback:
                    logger.warning(f"未匹配到指定设备，使用首个loopback: {mic.name}")
                    return mic
            
            raise Exception("未找到loopback设备，请在Windows声音设置中启用'立体声混音'")
        
        except Exception as e:
            logger.error(f"查找loopback设备失败: {e}")
            raise
    
    def start(self):
        """启动音频捕获"""
        if self.is_running:
            logger.warning("音频捕获已在运行中")
            return
        
        try:
            self.loopback_device = self.find_loopback_device()
            self.is_running = True
            self.capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
            self.capture_thread.start()
            logger.info("音频捕获已启动")
        except Exception as e:
            logger.error(f"启动音频捕获失败: {e}")
            raise
    
    def stop(self):
        """停止音频捕获"""
        self.is_running = False
        if self.capture_thread:
            self.capture_thread.join(timeout=2)
        logger.info("音频捕获已停止")
    
    def _capture_loop(self):
        """音频捕获循环（后台线程）"""
        try:
            with self.loopback_device.recorder(
                samplerate=self.sample_rate,
                channels=self.channels
            ) as recorder:
                logger.info(f"开始录制系统音频 ({self.sample_rate}Hz, {self.channels}ch)")
                
                chunk_samples = int(self.sample_rate * self.chunk_duration)
                
                while self.is_running:
                    # 录制音频片段
                    audio_chunk = recorder.record(numframes=chunk_samples)
                    
                    # 转换为float32并归一化
                    if audio_chunk.ndim > 1:
                        audio_chunk = audio_chunk.mean(axis=1)  # 转单声道
                    audio_chunk = audio_chunk.astype(np.float32)
                    
                    # 检测音频能量（避免静音片段）
                    energy = np.abs(audio_chunk).mean()
                    if energy > 0.001:  # 能量阈值
                        try:
                            self.audio_queue.put(audio_chunk, block=False)
                        except queue.Full:
                            logger.warning("音频队列已满，丢弃旧数据")
                            try:
                                self.audio_queue.get_nowait()
                                self.audio_queue.put(audio_chunk, block=False)
                            except:
                                pass
        
        except Exception as e:
            logger.error(f"音频捕获循环错误: {e}")
            self.is_running = False
    
    def get_audio(self, timeout=1.0):
        """从队列获取音频数据"""
        try:
            return self.audio_queue.get(timeout=timeout)
        except queue.Empty:
            return None


# 测试代码
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    capture = AudioCapture()
    capture.list_loopback_devices()
    
    try:
        capture.start()
        print("正在捕获音频5秒...")
        import time
        time.sleep(5)
        
        audio_data = capture.get_audio()
        if audio_data is not None:
            print(f"捕获音频片段: {audio_data.shape}, 能量: {np.abs(audio_data).mean():.4f}")
    finally:
        capture.stop()
