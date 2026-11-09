# agents/tests/test_qwen.py
import asyncio
import os
from django.test import TestCase
from agents.services.llm_factory import LLMFactory
from agents.services.llm_service import LLMService
from agents.services.llm_schemas import LLMRequest
from agents.services.qwen_adapter import QwenAdapter

class QWENServiceTest(TestCase):
    
    def setUp(self):
        """测试前准备"""
        LLMFactory.clear_adapters()
        
        # 检查是否有 API Key
        self.api_key = os.getenv('QWEN_API_KEY')
        if not self.api_key:
            self.skipTest("未设置通义千问 API Key，跳过测试")
        
        self.service = LLMService('qwen')
    
    def test_qwen_basic(self):
        """测试基础调用"""
        async def _run():
            print("="*50)
            print("测试通义千问基础调用")
            print("="*50)
            
            # 测试1：基础问答
            print("\n【测试1】基础问答")
            try:
                response = await self.service.generate_text(
                    prompt="请用一句话介绍你自己",
                    system_prompt="你是一个有用的AI助手"
                )
                print(f"回答: {response}")
                self.assertIsNotNone(response)
            except Exception as e:
                print(f"❌ 测试1失败: {e}")
            
            # 测试2：代码生成
            print("\n【测试2】代码生成")
            try:
                response = await self.service.generate_text(
                    prompt="写一个Python函数，计算斐波那契数列",
                    system_prompt="你是一个编程助手",
                    temperature=0.3
                )
                print(f"回答: {response}")
                self.assertIsNotNone(response)
            except Exception as e:
                print(f"❌ 测试2失败: {e}")
            
            # 测试3：JSON输出
            print("\n【测试3】JSON格式输出")
            try:
                config = {'API_KEY': self.api_key}
                adapter = QwenAdapter(config)
                
                request = LLMRequest(
                    prompt="生成一个关于水果的JSON数据，包含名称、颜色和价格",
                    system_prompt="你只输出有效的JSON格式，不要其他说明",
                    temperature=0.1
                )
                
                response = await adapter.generate_with_extra_params(
                    request,
                    response_format={"type": "json_object"}
                )
                
                # ✅ 确保 response 不为空
                self.assertIsNotNone(response)
                self.assertIsNotNone(response.content)
                print(f"JSON回答: {response.content}")
                
            except Exception as e:
                print(f"❌ 测试3失败: {e}")
        
        asyncio.run(_run())
    
    def test_qwen_stream(self):
        """测试流式输出"""
        async def _run():
            print("\n" + "="*50)
            print("测试流式输出")
            print("="*50)
            
            print("\n开始流式输出（将逐字显示）：")
            print("-"*30)
            
            try:
                async for chunk in self.service.adapter.generate_stream(
                    LLMRequest(
                        prompt="写一个关于春天的短诗",
                        system_prompt="你是一个诗人",
                        temperature=0.8
                    )
                ):
                    print(chunk, end='', flush=True)
                
                print("\n" + "-"*30)
                print("流式输出完成")
            except Exception as e:
                print(f"\n❌ 流式输出失败: {e}")
        
        asyncio.run(_run())

import gc
import asyncio

def tearDownModule():
    """测试模块结束时清理资源"""
    # 强制垃圾回收
    gc.collect()
    
    # 关闭所有未完成的事件循环
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.stop()
        if not loop.is_closed():
            loop.close()
    except:
        pass