from typing import Dict,Any
import json

class PromptTemplates:
    """提示词模板管理"""

    @staticmethod
    def daily_plan(agent_info: Dict[str,Any]) -> str:
        """每日计划模板"""

        return f"""
        你是一个名叫{agent_info["name"]}的AI智能体，{agent_info['age']}岁，职业是{agent_info['occupation']}。性格特点:{agent_info['personality']}
        请为今天生成一个合理的日常计划，包含6-8个活动。
        每个活动应该包含时间和具体行为描述。
        返回格式必须是json数组，例如：
        [
            {{"time": "08:00", "activity": "起床洗漱"}},
            {{"time": "09:00", "activity": "去公园散步"}}
        ]
        只返回json，不要加有其他说明。
    """

    @staticmethod
    def next_action(agent_info: Dict[str,Any],surroundings: Dict[str,Any],memories:list) -> str:
        """下一步行动模板"""

        return f"""当前时间：{agent_info["current_time"]} 你正在{agent_info['current_location']},精力值{agent_info['energy']},快乐值{agent_info['happiness']}
        周围环境：
        - 附近的人：{', '.join(surroundings.get('nearby_agents', ['无']))}
        - 场景物品：{', '.join(surroundings.get('objects', ['无']))}

        最近的记忆：
        {chr(10).join([f'- {mem}' for mem in memories[:3]])}

        请根据你的性格、当前状态和环境，决定下一步要做什么。
        返回JSON格式：
        {{
        "action_type": "move/talk/interact/wait/think",
        "target_location": [x, y] (如果是移动),
        "target_agent_id": "id" (如果是对话),
        "dialogue": "要说的内容" (如果是对话),
        "duration_minutes": 5,
        "reason": "简短说明为什么这么做"
        }}

        只返回json，不要加有其他说明
    """
    
    @staticmethod
    def dialogue(agent1: Dict[str,Any],agent2:Dict[str,Any],context: str) -> str:
        """"对话生成模板"""
        return f"""{agent1['name']} ({agent1['personality']}) 和 {agent2['name']} ({agent2['personality']})在{context}相遇。
        请生成他们之间的一段自然对话，各自说2-3句话。
        考虑他们的性格特点，让对话符合人物设定。

        返回JSON格式：
        {{
        "speaker1": "{agent1['name']}说的第一句话",
        "speaker2": "{agent2['name']}的回应",
        "speaker1_next": "如果需要继续对话"
        }}
        只返回json，不要加有其他说明
        """
    
    @staticmethod
    def reflection(agent_info:Dict[str,Any],recent_memories:list) -> str:
        """反思模板"""
        return f"""回顾过去几个小时的经历：
        {chr(10).join([f'-{mem}' for mem in recent_memories])}
        请用第一人称反思这些经历，总结出一些感悟或新的想法。
        考虑你的性格{agent_info['personality']}。
        返回JSON格式：
        {{
        "insights": ["感悟1", "感悟2"],
        "new_goals": ["新目标1", "新目标2"],
        "mood_change": "情绪变化描述"
        }}
        只返回json，不要加有其他说明
        """