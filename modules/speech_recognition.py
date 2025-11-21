"""
语音识别模块 - 使用 ModelScope 社区模型（FunASR + Whisper）
"""
import logging
import os
from dataclasses import dataclass, field
from typing import Any, ClassVar, Optional

import numpy as np
import torch

# 一些旧版本的modelscope依赖datasets中的LargeList特性；
# 新版datasets已移除此类型，这里在导入modelscope之前补齐兼容
def _ensure_datasets_large_list():
    try:
        import datasets
        from datasets.features import Sequence as SequenceHf
        from datasets.features.features import _FEATURE_TYPES

        if hasattr(datasets, "LargeList"):
            return

        @dataclass(repr=False)
        class LargeList(SequenceHf):
            """兼容modelscope所需的LargeList占位实现"""

            feature: Any
            length: int = -1
            id: Optional[str] = None
            pa_type: ClassVar[Any] = None
            _type: str = field(default="LargeList", init=False, repr=False)

        datasets.LargeList = LargeList
        setattr(datasets.features, "LargeList", LargeList)
        _FEATURE_TYPES["LargeList"] = LargeList
    except Exception:
        pass

_ensure_datasets_large_list()

from funasr import AutoModel
from config import FUNASR_CONFIG

logger = logging.getLogger(__name__)


class SpeechRecognizer:
    """语音识别类 - 使用 ModelScope 社区模型（FunASR + Whisper）"""
    
    def __init__(self):
        self.config = FUNASR_CONFIG
        self.model = None
        self._load_model()
    
    def _load_model(self):
        """加载 ModelScope 上的语音识别模型（FunASR 或 Whisper）"""
        try:
            config = self.config
            model_id = config["model"]
            if config.get("device", "cpu") == "cpu" and "whisper" in model_id.lower():
                logger.info("在 CPU 上运行 Whisper，已强制禁用 fp16 并启用 float32，以提升准确率")
            logger.info(f"正在从 ModelScope 加载模型: {model_id}")
            logger.info(f"设备: {config['device']}, CPU线程数: {config.get('ncpu', 4)}")

            model_kwargs = {
                "model": model_id,
                "model_revision": config.get("model_revision"),
                "vad_model": config.get("vad_model"),
                "vad_model_revision": config.get("vad_model_revision"),
                "punc_model": config.get("punc_model"),
                "punc_model_revision": config.get("punc_model_revision"),
                "device": config["device"],
                "ncpu": config.get("ncpu", 4),
                "hub": "ms",  # 强制使用 ModelScope
            }
            if config.get("device", "cpu") == "cpu" and config.get("force_fp32_on_cpu", True):
                model_kwargs["fp16"] = False
                model_kwargs["bf16"] = False

            # 移除值为None的参数，避免AutoModel解析失败
            model_kwargs = {k: v for k, v in model_kwargs.items() if v not in (None, "", [])}

            self.model = AutoModel(**model_kwargs)
            self._ensure_cpu_precision()

            logger.info(f"ModelScope 模型加载成功: {model_id}")

        except Exception as e:
            logger.error(f"加载 ModelScope 模型失败: {e}")
            logger.error("请确保已安装: pip install modelscope funasr")
            raise
    
    def _ensure_cpu_precision(self):
        """CPU模式下将模型转换为float32，避免slow_conv2d的Half精度错误"""
        if self.config.get("device", "cpu") != "cpu":
            return
        if not self.config.get("force_fp32_on_cpu", True):
            return
        try:
            torch_model = getattr(self.model, "model", None)
            if torch_model is not None:
                torch_model.to(dtype=torch.float32)
                inner_model = getattr(torch_model, "model", None)
                if inner_model is not None and hasattr(inner_model, "to"):
                    inner_model.to(dtype=torch.float32)
                sample_param = None
                for param in torch_model.parameters():
                    sample_param = param
                    break
                if sample_param is not None:
                    logger.info("CPU模式下强制使用float32，当前模型参数dtype: %s", sample_param.dtype)
                else:
                    logger.info("CPU模式下强制使用float32")
        except Exception as err:
            logger.warning(f"转换模型为float32失败: {err}")
    
    def transcribe(self, audio_data, language=None):
        """
        语音转文本（使用 ModelScope 模型）
        
        Args:
            audio_data: numpy array, float32格式音频数据（16kHz采样率）
            language: 语言代码（某些模型支持）
        
        Returns:
            dict: {
                'text': str, 转写文本
                'language': str, 检测到的语言
                'segments': list, 详细分段信息
            }
        """
        if self.model is None:
            raise Exception("模型未加载")
        
        try:
            # 确保音频是float32格式
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32)
            
            # 使用 FunASR AutoModel 识别（支持 ModelScope 上的 Whisper 和 Paraformer）
            hotword = self.config.get("hotword", "")
            generate_kwargs = {}
            decoding_options = self.config.get("decoding_options")
            if decoding_options:
                generate_kwargs["DecodingOptions"] = decoding_options

            result_list = self.model.generate(
                input=audio_data,
                hotword=hotword if hotword else None,
                **generate_kwargs,
            )

            # 解析结果
            text = ""
            segments = []
            detected_language = "en"

            if isinstance(result_list, dict):
                text = result_list.get("text", "")
                detected_language = result_list.get("language", "en")
            elif isinstance(result_list, list) and len(result_list) > 0:
                first = result_list[0]
                if isinstance(first, dict):
                    text = first.get("text", "")
                    detected_language = first.get("language", "en")
                else:
                    text = str(first)
            
            # 构建分段信息
            if text:
                segments = [{
                    "start": 0.0,
                    "end": len(audio_data) / 16000.0,
                    "text": text,
                }]
            
            result = {
                "text": text.strip(),
                "language": detected_language,
                "language_probability": 1.0,
                "segments": segments,
            }
            
            if text:
                logger.debug(f"识别结果: {text[:50]}...")
            
            return result
        
        except Exception as e:
            logger.error(f"语音识别失败: {e}")
            import traceback
            traceback.print_exc()
            return {
                "text": "",
                "language": "en",
                "language_probability": 0.0,
                "segments": [],
            }
    
    def transcribe_batch(self, audio_batch):
        """批量转写（当前faster-whisper不支持真正的批处理，这里是顺序处理）"""
        results = []
        for audio in audio_batch:
            result = self.transcribe(audio)
            results.append(result)
        return results


# 测试代码
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # 创建测试音频（1秒静音）
    sample_rate = 16000
    duration = 1.0
    test_audio = np.zeros(int(sample_rate * duration), dtype=np.float32)
    
    recognizer = SpeechRecognizer()
    result = recognizer.transcribe(test_audio)
    
    print("识别结果:")
    print(f"  文本: {result['text']}")
    print(f"  语言: {result['language']}")
    print(f"  置信度: {result['language_probability']:.2f}")
    test_audio = np.zeros(int(sample_rate * duration), dtype=np.float32)
    
    recognizer = SpeechRecognizer()
    result = recognizer.transcribe(test_audio)
    
    print("识别结果:")
    print(f"  文本: {result['text']}")
    print(f"  语言: {result['language']}")
    print(f"  置信度: {result['language_probability']:.2f}")