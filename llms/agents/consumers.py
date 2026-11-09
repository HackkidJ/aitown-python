import asyncio
import json
from channels.generic.websocket import AsyncWebsocketConsumer
from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async

from agents.services.llm_service import LLMService
from .models import Agent,GameSession

class AgentStatusConsumer(AsyncWebsocketConsumer):
    """
    处理AI智能体状态更新的websocket消费者
    Unity前端通过这个接口实时接收智能体的位置和行为更新
    """

    async def connect(self):
        """
        建立ws连接时调用
        """

        # 从url 中获取房间组名
        self.room_name = self.scope['url_route']['kwargs'].get('room_name','global')
        self.room_group_name = f'agent_update_{self.room_name}'
        print(f"WebSocket 连接: room_name={self.room_name}, group={self.room_group_name}")
        # 加入房间组
        await self.channel_layer.group_add(
            self.room_group_name,
            self.channel_name
        )

        await self.accept()

        await self.send(text_data=json.dumps({
            'type': 'connection_established',
            'message': f'成功连接到AI小镇智能体更新频道，区域：{self.room_name}'
        }))
        print(f"WebSocket 连接建立完成，已加入组 {self.room_group_name}")
        # 同步游戏内时间
        await self.send_game_time()
    
    async def send_game_time(self):
        """发送当前游戏时间给Unity端"""
        # 获取时间
        session = await self.get_active_session()
        print(f"sessionid{session.session_id}")
        print(f"发送时间{session.game_time}")
        if session:
            game_time = session.game_time
            await self.send(text_data = json.dumps({
                'type':'game_time',
                'data':{
                    'year': game_time.year,
                    'month': game_time.month,
                    'day': game_time.day,
                    'hour': game_time.hour,
                    'minute': game_time.minute,
                    'second': game_time.second,
                    'weekday': game_time.strftime('%A'),
                    'timestamp': game_time.isoformat()
                }
            }))
        
    @database_sync_to_async
    def get_active_session(self):
        """获取当前活跃的游戏会话"""
        return GameSession.objects.filter(is_active=True).order_by('-start_time').first()

    async def disconnect(self, code):
        """
        断开ws连接时调用
        """

        await self.channel_layer.group_discard(
            self.room_group_name,
            self.channel_name
        )
    
    async def receive(self,text_data):
        """
        收到unity发来的消息时调用
        """
        # data = json.loads(self,text_data)

        # if data.get('type') == 'generate_action':
        #     agent_id = data.get('agent_id')
        #     agent = await self.get_agent(agent_id)
            
        #     # 调用大模型
        #     service = LLMService('ollama')  # 或 'deepseek'
        #     action = await service.decide_next_action(
        #         agent_info={
        #             'name': agent.name,
        #             'current_location': agent.current_location,
        #             'energy': agent.energy,
        #             'happiness': agent.happiness,
        #             'current_time': '14:30'
        #         },
        #         surroundings={
        #             'nearby_agents': ['李四'],
        #             'objects': ['长椅']
        #         },
        #         memories=['今天天气很好']
        #     )
            
        #     # 返回结果
        #     await self.send(text_data=json.dumps({
        #         'type': 'action_result',
        #         'action': action.dict()
        #     }))
        try:
            data = json.loads(text_data)
            message_type = data.get('type','unknown')

            if message_type == 'request_agent_list':
                # 处理请求智能体列表
                await self.send_agent_list()
            elif message_type == 'trigger_action':
                agent_id = data.get('agent_id')
                if agent_id:
                    await self.trigger_single_action(agent_id)
            elif message_type == 'subscribe_agent':
                # 处理订阅特定智能体的更新
                agent_id = data.get('agent_id')
                await self.subscribe_to_agent(agent_id)
            #测试对话
            elif message_type == 'test_dialogue':
                # 手动触发对话测试
                agent_id = data.get('agent_id')
                other_id = data.get('other_id')
                
                agent = await self.get_agent_by_id(agent_id)
                other = await self.get_agent_by_id(other_id)
                
                if agent and other:
                    from agents.services.dialogue_service import DialogueService
                    service = DialogueService()
                    
                    dialogue = await service.generate_dialogue(agent, other)
                    await service.record_dialogue(agent, other, dialogue)
                    await service.broadcast_dialogue(agent, other, dialogue)
                    
                    await self.send(text_data=json.dumps({
                        'type': 'dialogue_test',
                        'message': f'已触发 {agent.name} 和 {other.name} 的对话'
                    }))
            else:
                # 广播到组内所有客户端
                await self.channel_layer.group_send(
                    self.room_group_name,
                    {
                        'type': 'agent_update',
                        'message': data
                    }
                )
        
        except json.JSONDecodeError:
            await self.send(text_data=json.dumps({
                'type':'error',
                'message':'无效的json格式'
            }))

    async def dialogue_event(self, event):
        """处理对话事件"""
        print(f"📨 [Consumer] 收到对话事件: {event}")
        
        # 将对话事件转发给 WebSocket 客户端
        await self.send(text_data=json.dumps({
            'type': 'dialogue_event',
            'data': event['message']
        }))

    async def trigger_single_action(self,agent_id):
        from .services.agent_action_service import AgentActionService
        service = AgentActionService()

        agent = await self.get_agent_by_id(agent_id)
        if agent:
            action = await service.generate_single_action(agent)
            await service.execute_actions({str(agent_id):action})

    async def agent_update(self,event):
        """
        处理来自通道层的智能体更新消息
        该方法名对应group_send中的'type': 'agent_update'
        """
        print(f"收到广播事件：{event}")
        await self.send(text_data=json.dumps({
            'type': 'agent_update',
            'data': event['message']
        }))
    
    async def send_agent_list(self):
        """
        发送当前区域的所有智能体列表
        """
        # 应该从数据库查询智能体列表
        # 暂时返回模拟数据
        agents = await self.get_all_agents()
        agent_list = []
        for agent in agents:
            agent_dict = {
                'id': str(agent.id),
                'name': agent.name,
                'skin_name': agent.skin_name,
                'position': [float(agent.x),float(agent.y)],
                'action': agent.current_action if agent.current_action else "idle",
                'energy': agent.energy,
                'happiness': agent.happiness
            }
            agent_list.append(agent_dict)
            print(f"发送智能体: {agent.name}, energy={agent.energy}, happiness={agent.happiness}")   # 调试输出
        await self.send(text_data=json.dumps({
            'type': 'agent_list',
            'agents': agent_list
        }))

    # 父类为异步消费者 该类所有方法都是异步方法 但该方法要求同步操作 用sync_to_async装饰器可以安全调用
    @database_sync_to_async
    def get_all_agents(self):
        """同步方式获取所有智能体"""
        return list(Agent.objects.all())

    @database_sync_to_async
    def get_agent_by_id(self,agent_id:str):
        """根据ID获取智能体"""
        try:
            return Agent.objects.get(id=agent_id)
        except Agent.DoesNotExist:
            return None
    


    async def subscribe_to_agent(self, agent_id):
        """
        订阅特定智能体的详细更新
        """

        personal_group = f'agent_personal_{agent_id}'
        await self.channel_layer.group_add(
            personal_group,
            self.channel_name
        )
        await self.send(text_data=json.dumps({
            'type': 'subscription_success',
            'agent_id':agent_id,
            'message':f'成功订阅智能体{agent_id}的更新'
        }))