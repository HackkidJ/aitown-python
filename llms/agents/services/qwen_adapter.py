"""
通义千问模型适配器
使用OpenAI兼容模式调用阿里云DashScope API
参考文档：https://help.aliyun.com/zh/dashscope/developer-reference/compatibility-of-openai-with-dashscope
"""

import time
from typing import Any, Dict
import json
from typing import Dict, Any, AsyncIterator, Optional
from openai import AsyncOpenAI
from .base_adapter import LLMRequest, LLMResponse
from .base_adapter import BaseLLMAdapter

class QwenAdapter(BaseLLMAdapter):
    """千问模型适配器"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__(config)
        self.base_url = config.get('BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
        self.model = config.get('DEFAULT_MODEL','qwen-flash')
        self.api_key = config.get('API_KEY')
        if not self.api_key:
            raise ValueError("qwen api key is required")
        self.client = AsyncOpenAI(api_key=self.api_key,base_url=self.base_url,timeout=60.0)

    async def generate(self, request: LLMRequest) -> LLMResponse:
        start_time = time.time()
        """构建响应"""
        try:
            messages = []
            if request.system_prompt:
                messages.append({"role":"system","content":request.system_prompt})
            messages.append({"role": "user","content":request.prompt})

            model_name = self.model

            completion = await self.client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                stream=False
            )

            latency = int((time.time() - start_time) * 1000)

            return LLMResponse(
                content=completion.choices[0].message.content,
                model_used=model_name,
                tokens_used=completion.usage.total_tokens if completion.usage else None,
                finish_reason=completion.choices[0].finish_reason,
                latency_ms=latency
            )
        
        except Exception as e:
            latency = int((time.time() - start_time)*1000)
            raise Exception(f"千问api调用失败：{str(e)}")
    
    async def generate_stream(self, request: LLMRequest) -> AsyncIterator[str]:
        """
        流式生成
        逐token返回，(实时对话场景)
        """
        try:
            messages = []
            if request.system_prompt:
                messages.append({"role":"system","content":request.system_prompt})
            messages.append({"role":"user","content":request.prompt})

            model_name = self.model

            stream = await self.client.chat.completions.create(
                model = model_name,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                stream=True
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        
        except Exception as e:
            yield f"[错误] {str(e)}"
    
    async def generate_with_extra_params(self,request:LLMRequest,**extra_params) -> LLMResponse:
        start_time = time.time()
        """
        高级调用
        - enable_thinking: 启用深度思考
        - enable_search: 启用联网搜索
        - reasoning_effort: 推理强度（low/medium/high）
        - response_format: 指定输出格式（如json_object）
        """
        try:
            messages = []
            if request.system_prompt:
                messages.append({"role": "system", "content": request.system_prompt})
            messages.append({"role":"user","content":request.prompt})

            model_name = self.model

            extra_body = {}

            if 'enable_thinking' in extra_params:
                extra_body['enable_thinking'] = extra_params['enable_thinking']
            if 'enable_search' in extra_params:
                extra_body['enable_search'] = extra_params['enable_search']
            if 'reasoning_effort' in extra_params:
                extra_body['reasoning_effort'] = extra_params['reasoning_effort']
            if 'response_format' in extra_params:
                extra_body['response_format'] = extra_params['response_format']
            
            completion = await self.client.chat.completions.create(
                model=model_name,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                extra_body=extra_body if extra_body else None,
                stream=False
            )
            latency = int((time.time() - start_time) * 1000)

            if not completion or not completion.choices:
                raise Exception("API 返回空响应")
            
            return LLMResponse(
                content=completion.choices[0].message.content,
                model_used=model_name,
                tokens_used=completion.usage.total_tokens if completion.usage else None,
                finish_reason=completion.choices[0].finish_reason,
                latency_ms=latency
            )
        except Exception as e:
            latency = int((time.time() - start_time) * 1000)
            error_msg = f"通义千问高级调用失败: {str(e)}"
            print(f"❌ {error_msg}")
            
            return LLMResponse(
                content=f"错误: {str(e)}",
                model_used="error",
                latency_ms=latency
            )
            
    async def generate_with_extra_params_stream(self, request: LLMRequest,**extra_params) -> AsyncIterator[str]:
        """
        流式生成
        逐token返回，(实时对话场景)
        """
        try:
            messages = []
            if request.system_prompt:
                messages.append({"role":"system","content":request.system_prompt})
            messages.append({"role":"user","content":request.prompt})

            model_name = self.model
            extra_body = {}

            if 'enable_thinking' in extra_params:
                extra_body['enable_thinking'] = extra_params['enable_thinking']
            if 'enable_search' in extra_params:
                extra_body['enable_search'] = extra_params['enable_search']
            if 'reasoning_effort' in extra_params:
                extra_body['reasoning_effort'] = extra_params['reasoning_effort']
            if 'response_format' in extra_params:
                extra_body['response_format'] = extra_params['response_format']

            stream = await self.client.chat.completions.create(
                model = model_name,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                extra_body=extra_body if extra_body else None,
                stream=True
            )

            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        
        except Exception as e:
            yield f"[错误] {str(e)}"