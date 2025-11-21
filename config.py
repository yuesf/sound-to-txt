"""
实时语音转写翻译系统配置文件
"""
import os
import torch

# ====== 项目路径配置 ======
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")

# ====== 语音识别配置 ======
# 使用 ModelScope 社区模型（不使用 Hugging Face）
ASR_ENGINE = "funasr"  # 使用 FunASR 加载 ModelScope 上的模型

# FunASR 配置（通过 ModelScope 加载，支持 Paraformer 和 Whisper）
FUNASR_CONFIG = {
    # 主模型：ModelScope 上的 Whisper 模型（高准确率英文识别）
    # 可选模型：
    # "iic/Whisper-large-v3" - Whisper Large V3（最高准确率，需要GPU或高性能CPU）
    # "iic/speech_paraformer-large-vad-punc_asr_nat-en-16k-common-vocab10020" - Paraformer英文（轻量快速）
    "model": "iic/Whisper-large-v3",  # 使用轻量级Paraformer模型
    "model_revision": None,  # 使用最新版本
    
    # VAD 和标点模型（Whisper 模型通常内置，设为 None）
    "vad_model": None,
    "vad_model_revision": None,
    "punc_model": None,
    "punc_model_revision": None,
    
    # 设备配置
    "device": "cpu",  # 使用CPU运行
    "ncpu": 4,  # CPU 线程数
    "force_fp32_on_cpu": True,  # CPU模式下强制使用float32，避免slow_conv2d错误
    
    # 识别参数
    "batch_size_s": 300,
    "hotword": "",  # 热词（提高特定词汇识别率）
    "decoding_options": {
        "language": "en",
        "task": "transcribe",
        "fp16": False,  # CPU下禁用半精度
        "temperature": 0.0,
        "beam_size": 5,
    },
}

# ====== 翻译模型配置（使用 ModelScope 社区，不使用 Hugging Face） ======
TRANSLATION_CONFIG = {
    # 翻译引擎选择: "helsinki" (轻量快速) 或 "qwen" (高质量)
    "engine": "helsinki",  
    
    # Helsinki模型配置（英译中专用，约300MB，从 ModelScope 下载）
    "helsinki": {
        "model_name": "Helsinki-NLP/opus-mt-en-zh",
        "modelscope_id": "Helsinki-NLP/opus-mt-en-zh",  # ModelScope 模型ID
        "model_revision": None,
        "cache_dir": MODELS_DIR,
        "max_length": 512,
    },
    
    # Qwen2.5配置（高质量翻译，约4GB，从 ModelScope 下载）
    "qwen": {
        "model_name": "Qwen/Qwen2.5-7B-Instruct",
        "modelscope_id": "Qwen/Qwen2.5-7B-Instruct",  # ModelScope 模型ID
        "model_revision": None,
        "cache_dir": MODELS_DIR,
        "load_in_8bit": True,  # 8bit量化节省显存
        "max_new_tokens": 512,
        "temperature": 0.3,
        "device_map": "auto",
    }
}

# ====== 针对低显存显卡的优化建议 ======
# T500/T400/T600 系列显卡优化指南：
# 1. 优先使用 CPU 模式进行语音识别（FunASR 在 CPU 上也很快）
# 2. GPU 显存留给翻译模型使用（Helsinki 仅需 ~1GB）
# 3. 如需使用 Qwen 翻译，必须启用 8bit 量化
# 4. 避免同时在 GPU 上运行识别+翻译模型

# ====== 音频捕获配置 ======
AUDIO_CONFIG = {
    "sample_rate": 16000,  # Whisper要求16kHz
    "channels": 1,  # 单声道
    "chunk_duration": 3.0,  # 每个音频片段时长（秒）
    "overlap_duration": 0.5,  # 重叠时长（秒）避免切断单词
    # loopback 自动匹配策略：优先使用当前系统默认播放设备的loopback
    # 如需指定关键字，可在此填入常用名称列表
    "loopback_device_name": "立体声混音",  # 兼容旧配置
    "loopback_device_keywords": ["立体声混音", "Stereo Mix", "扬声器", "耳机"],
    # 可选名称: "Stereo Mix", "立体声混音", "What U Hear"
}

# ====== GUI配置 ======
GUI_CONFIG = {
    "title": "实时语音转写翻译系统",
    "window_size": "1200x700",
    "font_family": "Microsoft YaHei UI",
    "font_size_title": 12,
    "font_size_content": 11,
    "bg_color": "#f0f0f0",
    "text_bg_color": "#ffffff",
    "max_display_chars": 5000,  # 最大显示字符数
    "pane_min_width": 360,
    "accent_color": "#2563eb",
    "accent_color_secondary": "#22c55e",
}

# ====== 性能优化配置 ======
PERFORMANCE_CONFIG = {
    "use_gpu": True,
    "num_workers": 2,  # 线程数
    "queue_size": 10,  # 队列大小
    "batch_processing": False,  # 是否批处理（实时场景建议False）
}

# ====== 日志配置 ======
LOG_CONFIG = {
    "level": "INFO",  # DEBUG, INFO, WARNING, ERROR
    "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    "file": os.path.join(BASE_DIR, "app.log"),
}

# 创建models目录
os.makedirs(MODELS_DIR, exist_ok=True)