from typing import Dict,Any,Optional
from django.conf import settings

from .llm_schemas import LLMRequest, LLMResponse
from .base_adapter import BaseLLMAdapter
from .qwen_adapter import QwenAdapter

class LLMFactory:
    """大模型工厂类"""

    _adapters: Dict[str, BaseLLMAdapter] = {}

    @classmethod
    def get_adapter(cls,model_type:Optional[str] = None) -> BaseLLMAdapter:
        """获取适配器实例（单例）"""
        if not model_type:
            model_type = settings.LLM_CONFIG['DEFAULT_MODEL_TYPE']
        
        if model_type not in cls._adapters:
            cls._adapters[model_type] = cls._create_adapter(model_type)

        return cls._adapters[model_type]
    
    @classmethod
    def _create_adapter(cls,model_type:str) -> BaseLLMAdapter:
        """创建适配器实例"""

        config = settings.LLM_CONFIG.get(model_type.upper(),{})

        if model_type == 'qwen':
            return QwenAdapter(config)
        elif model_type == 'mock':
            return MockAdapter(config)  # 工厂模式 单元测试模型
        else:
            raise ValueError(f"Unknown model：{model_type}")
        
    @classmethod
    def clear_adapters(cls):
        """清理适配器实例"""
        cls._adapters.clear()

#测试适配器类

class MockAdapter(BaseLLMAdapter):
    async def generate(self,request):
        return LLMResponse(
            content=f"[MOCK RESPONSE] {request.prompt[:50]}...",
            model_used="mock",
            latency_ms=10
        )

    async def generate_stream(self, request: LLMRequest):
        yield "一"
        yield "个"
        yield "模"
        yield "拟"
        yield "响"
        yield "应"