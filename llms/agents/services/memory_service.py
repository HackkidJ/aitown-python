from typing import List,Dict,Optional
from django.conf import settings
from django.utils import timezone
from channels.db import database_sync_to_async
from ..models import Agent,Memory,PublicKnowledge
import re
import redis
import time
from .llm_service import LLMService

class MemoryService:
    """记忆管理服务"""
    #重要性阈值(>=)
    LONG_TERM_THRESHOLD = 8
    def __init__(self,llm_service = None) -> None:
        self.llm_service = llm_service
        self._redis_client = None

    @property
    def redis_client(self):
        """懒加载 Redis 客户端"""
        if self._redis_client is None:
            try:
                self._redis_client = redis.Redis(
                    host=getattr(settings, 'REDIS_HOST', 'localhost'),
                    port=getattr(settings, 'REDIS_PORT', 6379),
                    db=getattr(settings, 'REDIS_MEMORY_DB', 1),
                    decode_responses=True,
                    socket_connect_timeout=1
                )
                self._redis_client.ping()
            except:
                self._redis_client = None
        return self._redis_client
    
    def _use_redis(self) -> bool:
        return self.redis_client is not None

    @database_sync_to_async
    def add_memory(self, agent: Agent, content: str, 
                   memory_type: str = 'action', 
                   importance: int = 3,
                   emotion: str = None,
                   related_agent_id: str = None,
                   related_location: str = None) -> Memory:
        """添加记忆，判断是否转为长期记忆"""
        
        # 判断是否应该成为长期记忆
        is_long_term = importance >= self.LONG_TERM_THRESHOLD
        
        memory = Memory.objects.create(
            agent=agent,
            memory_type=memory_type,
            content=content,
            importance=importance,
            emotion=emotion,
            related_agent_id=related_agent_id,
            related_location=related_location,
            is_long_term=is_long_term
        )
        
        if not is_long_term and self._use_redis():
            try:
                key = f"memory:short:{agent.id}"
                score = time.time()
                self.redis_client.zadd(key, {content: score})
                # 根据重要性设置不同 TTL
                ttl = 60 if importance < 6 else 300
                self.redis_client.expire(key, ttl)
            except Exception as e:
                pass

        memory_type_name = "长期记忆" if is_long_term else "短期记忆"
        print(f" {agent.name} 添加{memory_type_name}: {content[:50]}... (重要性={importance})")
        return memory
    
    @database_sync_to_async
    def add_long_term_memory(self, agent: Agent, content: str, 
                              importance: int = 5,
                              source: str = None) -> Memory:
        """强制添加长期记忆（用于公共知识等）"""
        return Memory.objects.create(
            agent=agent,
            memory_type='long_term',  # 新增类型或直接用 observation
            content=content,
            importance=importance,
            is_long_term=True,
            source=source
        )
    
    @database_sync_to_async
    def get_long_term_memories(self, agent: Agent) -> List[str]:
        """获取智能体的所有长期记忆"""
        memories = Memory.objects.filter(
            agent=agent,
            is_long_term=True
        ).order_by('-importance', '-timestamp')
        return [m.content for m in memories]
    
    async def get_short_term_memories(self, agent: Agent, limit: int = 5) -> List[str]:
        """获取短期记忆（最近N条，非长期记忆）"""
        agent_id = str(agent.id)
        
        if self._use_redis():
            try:
                import asyncio
                loop = asyncio.get_event_loop()
                key = f"memory:short:{agent_id}"
                memories = await loop.run_in_executor(
                    None, 
                    lambda: self.redis_client.zrevrange(key, 0, limit - 1)
                )
                if memories:
                    return memories
            except Exception as e:
                print(f"Redis 读取失败（降级到数据库）: {e}")
        return await self._get_short_term_memories_from_db(agent, limit)

    @database_sync_to_async
    def _get_short_term_memories_from_db(self,agent:Agent,limit:int) -> List[str]:
        """从数据库获取短期记忆"""
        memories = Memory.objects.filter(
            agent=agent,
            is_long_term=False
        ).order_by('-timestamp')[:limit]
        return [m.content for m in memories]
    
    @database_sync_to_async
    def get_public_knowledge(self) -> List[str]:
        """获取所有公共知识"""
        knowledge = PublicKnowledge.objects.filter(is_active=True)
        return [f"{k.title}: {k.content}" for k in knowledge]
    
    @database_sync_to_async
    def add_public_knowledge(self, title: str, content: str, category: str = None):
        """添加公共知识"""
        return PublicKnowledge.objects.create(
            title=title,
            content=content,
            category=category
        )
    
    async def evaluate_importance(self, agent: Agent, event_content: str, event_type: str = 'action') -> int:
            """
            让 LLM 评估事件的重要性
            返回 1-10 的重要性分数
            """
    
            prompt = f"""
        你是{agent.name}，{agent.personality if hasattr(agent, 'personality') else '一个普通人'}。

        请评估以下事件对你的重要程度，分数从1到10：
        - 1-2：微不足道，很快会忘记
        - 3-4：普通日常，有点印象
        - 5-6：比较重要，会记住一段时间
        - 7-8：非常重要，可能会改变你的想法
        - 9-10：人生转折点，刻骨铭心
        注：你的记忆很宝贵 请不要过于拔高一些琐事或是日常的评分
        事件内容：{event_content}

        请只返回一个数字分数，不要有其他内容。
        """
            
            try:
                response = await self.llm_service.generate_text(
                    prompt=prompt,
                    temperature=0.3,  # 低温度，让评估更稳定
                    max_tokens=10
                )
                
                # 提取数字
                match = re.search(r'\d+', response)
                if match:
                    score = int(match.group())
                    return min(max(score, 1), 10)  # 限制在1-10之间
                
                return 3  # 默认普通重要性
            
            except Exception as e:
                print(f"重要性评估失败: {e}")
                return 3  # 默认值