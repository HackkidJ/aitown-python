import json
import random
from typing import Dict,List,Optional
from django.utils import timezone
from channels.db import database_sync_to_async
from .llm_service import LLMService
from .memory_service import MemoryService
from ..models import Agent,Memory,Dialogue
from channels.layers import get_channel_layer

class DialogueService:
    """对话服务"""
    def __init__(self):
        self.llm_service = LLMService('qwen')

    async def should_initiate_dialogue(self,agent:Agent,nearby_agent:Agent) -> tuple[bool,str]:
        """判断是否应该对话"""
        if hasattr(agent,'_last_dialogue_time'):
            time_since_last = (timezone.now() - agent.last_decision_time).total_seconds()
            if time_since_last < 60:
                return (False,"对话冷却中")

        recent_memories = await self.get_recent_memories(agent,limit = 5)
        for memory in recent_memories:
            if nearby_agent.name in memory and any(keyword in memory for keyword in ['遇见','遇到','看见','碰到']):
                return (True,"刚才遇见对方，适合打招呼")
            
        if random.random() < 0.3:
            return (True,"随机社交")
        
        return (False,"无触发条件")
    
    async def generate_dialogue(self,speaker:Agent,listener:Agent,context:str = "")->Dict[str,str]:
        """生成对话内容"""

        # 获取双方性格背景
        speaker_info = {
            'name':speaker.name,
            'personality':speaker.personality if hasattr(speaker,'personality') else '普通',
            'background':speaker.background if hasattr(speaker,'background') else '',
            'current_goal':speaker.current_goal or '闲逛'
        }

        listener_info = {
            'name':listener.name,
            'personality':listener.personality if hasattr(listener,'personality') else '普通',
            'background':listener.background if hasattr(listener,'background') else '',
        }

        # 获取共同记忆
        recent_events = await self.get_recent_events(speaker,listener)

        prompt = f""""
            {speaker_info['name']} ({speaker_info['personality']}) 遇到了{listener_info['name']} ({listener_info['personality']})。
        背景：
        - {speaker_info['name']}:{speaker_info['background']}
        - {listener_info['name']}:{listener_info['background']}
          最近发生的事情：
          {chr(10).join([f'- {e}' for e in recent_events[:3]])}
        请生成一段自然对话。{speaker_info['name']} 先说几句，然后{listener_info['name']}回应对话。
        对话要符合双方的性格，内容可以涉及：问候、近况、小镇见闻、水果店等。
        返回JSON格式：
        {{
            "speaker_lines": ["第一句话", "第二句话"],
            "listener_lines": ["回应1", "回应2"]
        }}
        """
        try:
            response = await self.llm_service.generate_text(
                prompt=prompt,
                system_prompt="你是一个生活模拟游戏中的AI角色，请给人物生成符合性格的自然对话。",
                temperature=0.8
            )
            #解析json
            import re
            json_match = re.search(r'\{.*\}',response,re.DOTALL)
            if json_match:
                data = json.loads(json_match.group())
                return data
            else:
                return self._get_default_dialogue(speaker,listener)
        
        except Exception as e:
            print(f"对话生成失败: {e}")
            return self._get_default_dialogue(speaker, listener)

    def _get_default_dialogue(self,speaker:Agent,listener:Agent) -> Dict[str,List[str]]:
        """默认对话"""
        return {
            "speaker_lines":[f"你好啊，{listener.name}!","今天天气真不错。"],
            "listener_lines":[f"你好啊，{speaker.name}!","是啊，很适合出来走走。"]
        }
    
    async def record_dialogue(self,speaker:Agent,listener:Agent,dialogue_data:Dict[str,List[str]]):
        """记录对话到数据库"""
        full_dialogue = ""
        memory_service = MemoryService()
        # 记录完整对话
        for line in dialogue_data.get('speaker_lines',[]):
            if line:
                full_dialogue += f"{speaker.name}:{line}\n"
        for line in dialogue_data.get('listener_lines',[]):
            if line:
                full_dialogue += f"{listener.name}:{line}\n"

        await self.create_dialogue_record(
            speaker=speaker,
            listener=listener,
            content=full_dialogue
        )

        dialogue_summary = f"我和{listener.name}进行了对话：{full_dialogue[:100]}"
        importance = await memory_service.evaluate_importance(speaker, dialogue_summary, 'dialogue')

        await memory_service.add_memory(
            speaker,
            dialogue_summary,
            memory_type = 'dialogue',
            importance=importance
        )

        importance_listener = await memory_service.evaluate_importance(listener, dialogue_summary, 'dialogue')

        await memory_service.add_memory(
            listener,
            f"我和{speaker.name}进行了对话：{full_dialogue[:100]}",
            memory_type='dialogue',
            importance=importance_listener
        )

        speaker._last_dialogue_time = timezone.now()
        listener._last_dialogue_time = timezone.now()

        await self.save_agent(speaker)
        await self.save_agent(listener)
        print(f"💾 对话已记录: {speaker.name} ↔ {listener.name} (重要性: {importance}/{importance_listener})")
    async def broadcast_dialogue(self,speaker:Agent,listener:Agent,dialogue_data:Dict[str,List[str]],stop_walking=False):
        """广播对话"""
        channel_layer = get_channel_layer()

        await channel_layer.group_send(
            "agent_update_global",
            {
                'type': 'dialogue_event',
                'message': {
                    'speaker_id': str(speaker.id),
                    'speaker_name': speaker.name,
                    'listener_id': str(listener.id),
                    'listener_name': listener.name,
                    'speaker_lines': dialogue_data.get('speaker_lines', []),
                    'listener_lines': dialogue_data.get('listener_lines', []),
                    'timestamp': timezone.now().isoformat(),
                    'stop_walking':stop_walking
                }
            }
        )
        print("📡 [广播] 发送对话事件: {}")  

    @database_sync_to_async
    def get_recent_memories(self,agent:Agent,limit:int = 5):
        return [m.content for m in Memory.objects.filter(agent=agent).order_by('-timestamp')[:limit]]
    
    @database_sync_to_async
    def get_recent_events(self,agent1:Agent,agent2:Agent):
        """获取双方相关近期事件"""
        memories1 = Memory.objects.filter(agent=agent1).order_by('-timestamp')[:3]
        memories2 = Memory.objects.filter(agent=agent2).order_by('-timestamp')[:3]
        return [m.content for m in memories1] + [m.content for m in memories2]
    
    @database_sync_to_async
    def create_dialogue_record(self,speaker:Agent,listener:Agent,content:str):
        Dialogue.objects.create(
            speaker=speaker,
            listener=listener,
            content=content,
            location=speaker.current_location
        )
    
    @database_sync_to_async
    def add_memory(self,agent:Agent,content:str,importance: int = 3):
        Memory.objects.create(
            agent=agent,
            memory_type='dialogue',
            content=content,
            importance=importance
        )

    @database_sync_to_async
    def save_agent(self,agent:Agent):
        agent.save()
