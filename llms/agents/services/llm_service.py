import json
import asyncio
from typing import Dict, Any, Optional, List
from tenacity import retry, stop_after_attempt, wait_exponential
from .llm_factory import LLMFactory
from .llm_schemas import LLMRequest, AgentAction, DailyPlan, Reflection
from .prompt_templates import PromptTemplates

class LLMService:
    """大模型服务（业务层封装）"""

    def __init__(self,model_type:Optional[str]) -> None:
        self.adapter = LLMFactory.get_adapter(model_type)

    def _extract_json(self,text:str) -> str:
        # 从响应中提取json
        text = text.strip()
                # 处理 markdown 代码块
        if '```json' in text:
            text = text.split('```json')[1].split('```')[0].strip()
        elif '```' in text:
            text = text.split('```')[1].split('```')[0].strip()
         # 找到第一个 { 和最后一个 }
        start = text.find('{')
        end = text.rfind('}')
        
        if start != -1 and end != -1 and end > start:
            return text[start:end+1]
        
        return text

    @retry(stop=stop_after_attempt(3),wait=wait_exponential(multiplier=1,min=2,max=10))
    async def generate_text(self,
                            prompt:str,
                            system_prompt:Optional[str] = None,
                            temperature:float = 0.7,
                            max_tokens: int = 500) -> str:
        """基础文本生成"""
        request = LLMRequest(
            prompt=prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens
        )
        response = await self.adapter.generate(request)
        return response.content
    
    async def generate_daily_plan(self,agent_info:Dict[str,Any]) -> DailyPlan:
        """生成每日计划"""
        prompt = PromptTemplates.daily_plan(agent_info)

        response = await self.generate_text(
            prompt=prompt,
            system_prompt="你是一个生活在模拟游戏中的AI角色，请生成合理的日常计划。",
            temperature=0.8
        )

        try:
            json_str = self._extract_json(response)
            activities = json.loads(json_str)
            return DailyPlan(
                activities=activities,
                summary=f"{agent_info['name']}的一天"
            )
        except Exception as e:
             # 解析失败时返回默认计划
            return DailyPlan(
                activities=[{"time": "08:00", "activity": "开始新的一天"}],
                summary="默认计划"
            )
    async def decide_next_action(self, 
                                agent_info: Dict[str, Any],
                                surroundings: Dict[str, Any],
                                memories: List[str]) -> AgentAction:
        """决定下一步行动"""
        prompt = PromptTemplates.next_action(agent_info, surroundings, memories)
        print(f"  提示词长度: {len(prompt)}")
        try:
            response = await self.generate_text(
                prompt=prompt,
                system_prompt="你是一个生活模拟游戏中的AI角色，请根据当前情况做出合理决策。",
                temperature=0.7
            )
            print(f"  LLM 响应: {response[:100]}...")

            # 解析JSON
            try:
                # json_str = response.strip()
                # if '```json' in json_str:
                #     json_str = json_str.split('```json')[1].split('```')[0].strip()
                # elif '```' in json_str:
                #     json_str = json_str.split('```')[1].split('```')[0].strip()
                json_str = self._extract_json(response)
                action_data = json.loads(json_str)
                return AgentAction(**action_data)
            except Exception as e:
                # 解析失败时返回等待动作
                print(f"json解析失败:{e}")
                return AgentAction(
                    action_type="wait",
                    duration_minutes=5,
                    reason="无法决定做什么"
                )
        except Exception as e:
            print(f"  LLM调用失败: {e}")
            import traceback
            traceback.print_exc()
            return AgentAction(
                action_type="wait",
                duration_minutes=5,
                reason="LLM调用失败"
            )
    
    async def generate_dialogue(self,
                               agent1: Dict[str, Any],
                               agent2: Dict[str, Any],
                               context: str) -> Dict[str, str]:
        """生成对话"""
        prompt = PromptTemplates.dialogue(agent1, agent2, context)
        
        response = await self.generate_text(
            prompt=prompt,
            system_prompt="你是一个生活模拟游戏中的AI角色，请生成符合人物性格的自然对话。",
            temperature=0.9  # 对话需要更多创意
        )
        
        try:
            json_str = response.strip()
            if '```json' in json_str:
                json_str = json_str.split('```json')[1].split('```')[0].strip()
            elif '```' in json_str:
                json_str = json_str.split('```')[1].split('```')[0].strip()
                
            return json.loads(json_str)
        except:
            # 解析失败时返回默认对话
            return {
                "speaker1": f"{agent1['name']}：你好啊",
                "speaker2": f"{agent2['name']}：你好"
            }
    
    async def generate_reflection(self,
                                 agent_info: Dict[str, Any],
                                 recent_memories: List[str]) -> Reflection:
        """生成反思"""
        prompt = PromptTemplates.reflection(agent_info, recent_memories)
        
        response = await self.generate_text(
            prompt=prompt,
            system_prompt="你是一个生活模拟游戏中的AI角色，请反思最近的经历。",
            temperature=0.6
        )
        
        try:
            json_str = response.strip()
            if '```json' in json_str:
                json_str = json_str.split('```json')[1].split('```')[0].strip()
            elif '```' in json_str:
                json_str = json_str.split('```')[1].split('```')[0].strip()
                
            reflection_data = json.loads(json_str)
            return Reflection(**reflection_data)
        except:
            return Reflection(
                insights=["今天过得还不错"],
                new_goals=["继续探索小镇"],
                mood_change="平静"
            )