"""
翻译模块 - 支持Helsinki和Qwen双引擎
"""
import logging
import os
from typing import Optional

import torch
from modelscope.hub.snapshot_download import snapshot_download
from transformers import (AutoModelForCausalLM, AutoTokenizer, MarianMTModel,
                          MarianTokenizer)

from config import TRANSLATION_CONFIG

logger = logging.getLogger(__name__)


class Translator:
    """翻译引擎类（英译中）"""
    
    def __init__(self, engine=None):
        """
        初始化翻译器
        
        Args:
            engine: 'helsinki' 或 'qwen'，默认读取配置
        """
        self.engine = engine or TRANSLATION_CONFIG["engine"]
        self.model = None
        self.tokenizer = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        
        self._load_model()

    def _download_from_modelscope(self, model_id: str, cache_dir: str, revision: Optional[str] = None) -> str:
        """使用ModelScope社区下载模型"""
        os.makedirs(cache_dir, exist_ok=True)
        logger.info(f"通过ModelScope下载模型: {model_id} (revision={revision or 'latest'})")
        local_dir = snapshot_download(
            model_id,
            cache_dir=cache_dir,
            revision=revision,
        )
        logger.info(f"ModelScope模型缓存路径: {local_dir}")
        return local_dir
    
    def _load_model(self):
        """加载翻译模型"""
        if self.engine == "helsinki":
            self._load_helsinki()
        elif self.engine == "qwen":
            self._load_qwen()
        else:
            raise ValueError(f"不支持的翻译引擎: {self.engine}")
    
    def _load_helsinki(self):
        """加载Helsinki轻量级翻译模型"""
        try:
            config = TRANSLATION_CONFIG["helsinki"]
            logger.info(f"正在加载Helsinki模型: {config['model_name']}")

            local_dir = self._download_from_modelscope(
                config.get("modelscope_id", config["model_name"]),
                config["cache_dir"],
                config.get("model_revision"),
            )
            
            self.tokenizer = MarianTokenizer.from_pretrained(local_dir)
            
            self.model = MarianMTModel.from_pretrained(local_dir).to(self.device)
            
            self.model.eval()
            logger.info(f"Helsinki模型加载成功 (设备: {self.device})")
        
        except Exception as e:
            logger.error(f"加载Helsinki模型失败: {e}")
            raise
    
    def _load_qwen(self):
        """加载Qwen2.5大语言模型（8bit量化）"""
        try:
            config = TRANSLATION_CONFIG["qwen"]
            logger.info(f"正在加载Qwen模型: {config['model_name']}")

            local_dir = self._download_from_modelscope(
                config.get("modelscope_id", config["model_name"]),
                config["cache_dir"],
                config.get("model_revision"),
            )
            
            self.tokenizer = AutoTokenizer.from_pretrained(
                local_dir,
                cache_dir=config["cache_dir"],
                trust_remote_code=True
            )
            
            # 8bit量化加载
            self.model = AutoModelForCausalLM.from_pretrained(
                local_dir,
                cache_dir=config["cache_dir"],
                device_map=config.get("device_map", "auto"),
                load_in_8bit=config.get("load_in_8bit", True),
                trust_remote_code=True
            )
            
            self.model.eval()
            logger.info("Qwen模型加载成功（8bit量化）")
        
        except Exception as e:
            logger.error(f"加载Qwen模型失败: {e}")
            raise
    
    def translate(self, text):
        """
        翻译文本（英文 -> 中文）
        
        Args:
            text: 英文文本
        
        Returns:
            str: 中文译文
        """
        if not text or not text.strip():
            return ""
        
        try:
            if self.engine == "helsinki":
                return self._translate_helsinki(text)
            elif self.engine == "qwen":
                return self._translate_qwen(text)
        except Exception as e:
            logger.error(f"翻译失败: {e}")
            return f"[翻译错误: {str(e)}]"
    
    def _translate_helsinki(self, text):
        """使用Helsinki模型翻译"""
        try:
            # 分句处理（避免超长文本）
            max_length = TRANSLATION_CONFIG["helsinki"]["max_length"]
            
            inputs = self.tokenizer(
                text,
                return_tensors="pt",
                padding=True,
                truncation=True,
                max_length=max_length
            ).to(self.device)
            
            with torch.no_grad():
                translated = self.model.generate(
                    **inputs,
                    max_length=max_length,
                    num_beams=4,
                    early_stopping=True
                )
            
            result = self.tokenizer.decode(translated[0], skip_special_tokens=True)
            logger.debug(f"翻译完成: {text[:30]}... -> {result[:30]}...")
            return result
        
        except Exception as e:
            logger.error(f"Helsinki翻译失败: {e}")
            return text
    
    def _translate_qwen(self, text):
        """使用Qwen模型翻译"""
        try:
            config = TRANSLATION_CONFIG["qwen"]
            
            # 构造翻译prompt
            prompt = f"""请将以下英文翻译成简体中文，只输出译文，不要解释：

{text}

中文翻译："""
            
            messages = [
                {"role": "system", "content": "你是一个专业的英中翻译助手。"},
                {"role": "user", "content": prompt}
            ]
            
            text_input = self.tokenizer.apply_chat_template(
                messages,
                tokenize=False,
                add_generation_prompt=True
            )
            
            model_inputs = self.tokenizer([text_input], return_tensors="pt").to(self.device)
            
            with torch.no_grad():
                generated_ids = self.model.generate(
                    model_inputs.input_ids,
                    max_new_tokens=config.get("max_new_tokens", 512),
                    temperature=config.get("temperature", 0.3),
                    do_sample=True,
                )
            
            generated_ids = [
                output_ids[len(input_ids):] 
                for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
            ]
            
            result = self.tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]
            result = result.strip()
            
            logger.debug(f"Qwen翻译完成: {text[:30]}... -> {result[:30]}...")
            return result
        
        except Exception as e:
            logger.error(f"Qwen翻译失败: {e}")
            return text
    
    def translate_batch(self, texts):
        """批量翻译"""
        return [self.translate(text) for text in texts]


# 测试代码
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    
    # 测试Helsinki
    print("=== 测试Helsinki模型 ===")
    translator_helsinki = Translator(engine="helsinki")
    test_en = "Hello, how are you today?"
    result = translator_helsinki.translate(test_en)
    print(f"英文: {test_en}")
    print(f"中文: {result}")
    
    # 如果需要测试Qwen（需要更多显存）
    # print("\n=== 测试Qwen模型 ===")
    # translator_qwen = Translator(engine="qwen")
    # result = translator_qwen.translate(test_en)
    # print(f"英文: {test_en}")
    # print(f"中文: {result}")
