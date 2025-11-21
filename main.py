"""
实时语音转写翻译系统 - 主程序
集成音频捕获、语音识别、翻译和GUI
"""
import sys
import os
import logging
import threading
import queue
import tkinter as tk
from pathlib import Path

# 添加项目根目录到路径
sys.path.insert(0, str(Path(__file__).parent))

from config import LOG_CONFIG, PERFORMANCE_CONFIG
from modules.audio_capture import AudioCapture
from modules.speech_recognition import SpeechRecognizer
from modules.translator import Translator
from modules.gui import TranslatorGUI

# 配置日志
logging.basicConfig(
    level=getattr(logging, LOG_CONFIG["level"]),
    format=LOG_CONFIG["format"],
    handlers=[
        logging.FileHandler(LOG_CONFIG["file"], encoding='utf-8'),
        logging.StreamHandler()
    ]
)

logger = logging.getLogger(__name__)


class RealtimeTranslatorApp:
    """实时语音转写翻译应用主类"""
    
    def __init__(self):
        self.audio_capture = None
        self.recognizer = None
        self.translator = None
        self.gui = None
        
        self.is_running = False
        self.processing_thread = None
        
    def initialize_models(self):
        """初始化所有模型（耗时操作）"""
        logger.info("="*50)
        logger.info("正在初始化系统...")
        logger.info("="*50)
        
        try:
            # 初始化音频捕获
            logger.info("1/3 初始化音频捕获模块...")
            self.audio_capture = AudioCapture()
            self.audio_capture.list_loopback_devices()
            
            # 初始化语音识别
            logger.info("2/3 初始化Whisper语音识别模型（首次运行会下载模型，约3GB）...")
            self.recognizer = SpeechRecognizer()
            
            # 初始化翻译模型
            logger.info("3/3 初始化翻译模型（首次运行会下载模型）...")
            self.translator = Translator()
            
            logger.info("="*50)
            logger.info("系统初始化完成！")
            logger.info("="*50)
            
            return True
        
        except Exception as e:
            logger.error(f"系统初始化失败: {e}")
            import traceback
            traceback.print_exc()
            return False
    
    def start_capture(self):
        """启动音频捕获和处理"""
        if self.is_running:
            logger.warning("系统已在运行中")
            return
        
        logger.info("启动实时转写翻译...")
        self.is_running = True
        
        # 启动音频捕获
        self.audio_capture.start()
        
        # 启动处理线程
        self.processing_thread = threading.Thread(target=self._processing_loop, daemon=True)
        self.processing_thread.start()
        
        logger.info("系统已启动，正在监听系统音频...")
    
    def stop_capture(self):
        """停止音频捕获和处理"""
        if not self.is_running:
            return
        
        logger.info("停止实时转写翻译...")
        self.is_running = False
        
        # 停止音频捕获
        if self.audio_capture:
            self.audio_capture.stop()
        
        # 等待处理线程结束
        if self.processing_thread:
            self.processing_thread.join(timeout=2)
        
        logger.info("系统已停止")
    
    def _processing_loop(self):
        """后台处理循环：音频 -> 识别 -> 翻译 -> 显示"""
        logger.info("处理线程已启动")
        
        while self.is_running:
            try:
                # 1. 获取音频数据
                audio_data = self.audio_capture.get_audio(timeout=0.5)
                if audio_data is None:
                    continue
                
                # 2. 语音识别（英文）
                logger.debug("开始语音识别...")
                asr_result = self.recognizer.transcribe(audio_data)
                
                english_text = asr_result.get("text", "").strip()
                if not english_text:
                    logger.debug("未识别到有效语音")
                    continue
                
                logger.info(f"识别结果: {english_text}")
                
                # 3. 翻译为中文
                logger.debug("开始翻译...")
                chinese_text = self.translator.translate(english_text)
                logger.info(f"翻译结果: {chinese_text}")
                
                # 4. 显示中英对照（一句英文，一句中文）
                if self.gui:
                    self.gui.update_pair(english_text, chinese_text)
            
            except Exception as e:
                logger.error(f"处理循环错误: {e}")
                import traceback
                traceback.print_exc()
        
        logger.info("处理线程已退出")
    
    def clear_display(self):
        """清空显示区域"""
        logger.info("清空显示内容")
    
    def run(self):
        """运行应用程序"""
        # 初始化模型
        if not self.initialize_models():
            logger.error("系统初始化失败，程序退出")
            return
        
        # 创建GUI
        root = tk.Tk()
        self.gui = TranslatorGUI(root)
        
        # 设置回调函数
        self.gui.set_callbacks(
            on_start=self.start_capture,
            on_stop=self.stop_capture,
            on_clear=self.clear_display
        )
        
        # 窗口关闭时清理
        def on_closing():
            self.stop_capture()
            root.destroy()
        
        root.protocol("WM_DELETE_WINDOW", on_closing)
        
        # 启动GUI主循环
        logger.info("启动GUI界面...")
        self.gui.run()


def main():
    """主入口函数"""
    logger.info("实时语音转写翻译系统启动")
    
    try:
        app = RealtimeTranslatorApp()
        app.run()
    except KeyboardInterrupt:
        logger.info("用户中断程序")
    except Exception as e:
        logger.error(f"程序异常退出: {e}")
        import traceback
        traceback.print_exc()
    finally:
        logger.info("程序已退出")


if __name__ == "__main__":
    main()
