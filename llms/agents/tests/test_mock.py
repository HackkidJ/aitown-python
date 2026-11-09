from django.test import TestCase

from agents.services.llm_factory import LLMFactory
from agents.services.llm_service import LLMService

# Create your tests here.
class LLMServiceTest(TestCase):

    def setUp(self) -> None:
        LLMFactory.clear_adapters()
        self.service = LLMService('mock')

    
    async def test_generate_text(self):
        response = await self.service.generate_text("测试提示")
        self.assertIsNotNone(response)
        print(f"响应：{response}")

    async def test_daily_plan(self):
        agent_info = {
            'name': '张三',
            'age': 25,
            'occupation': '农民',
            'personality': '勤劳朴实'
        }
        plan = await self.service.generate_daily_plan(agent_info)
        self.assertTrue(hasattr(plan,'activities'))
        print(f"计划：{plan}")

    async def test_next_action(self):
        agent_info = {
            'name': '张三',
            'current_location': '小镇广场',
            'energy': 80,
            'happiness': 70,
            'current_time': '10:30'
        }
        surroundings = {
            'nearby_agents': ['李四'],
            'objects': ['长椅', '喷泉']
        }
        memories = ['昨天和王五聊天很开心']

        action = await self.service.decide_next_action(agent_info, surroundings, memories)
        self.assertTrue(hasattr(action, 'action_type'))
        print(f"行动: {action}")