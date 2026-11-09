from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from .llm_schemas import LLMRequest,LLMResponse

class BaseLLMAdapter(ABC):
    """大模型适配器抽象基类"""

    def __init__(self,config:Dict[str,Any]):
        self.config = config
        self.model_name = config.get('DEFAULT_MODEL','unknown')

    @abstractmethod
    async def generate(self, request: LLMRequest) -> LLMResponse:
        """生成文本"""
        pass

    @abstractmethod
    async def generate_stream(self, request: LLMRequest):
        """流式生成"""
        pass

    def _count_tokens(self, text: str) -> int:
        """估算token数"""
        return int(len(text)*1.3)
    
    def _build_messages(self, request:LLMRequest) -> list:
        """构建消息格式"""
        messages = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role":"user","content":request.prompt})
        return messages