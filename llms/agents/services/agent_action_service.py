# agents/services/agent_action_service.py
import asyncio
import math
import random
import time
from typing import Dict, List, Any

from .pathfinding_service import PathfindingService
from .dialogue_service import DialogueService
from .memory_service import MemoryService
from datetime import datetime
from django.utils import timezone
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from channels.db import database_sync_to_async
from .llm_service import LLMService
from ..models import Agent, Map , Memory, Location,GameSession
import json
import re

class AgentActionService:
    """智能体行动服务"""
    
    def __init__(self):
        self.llm_service = LLMService('qwen')
        self.channel_layer = get_channel_layer()
        self.move_speed = 5.0
        self.running = True
        self.dialogue_service = DialogueService()
        self.memory_service = MemoryService(llm_service=self.llm_service)
        # 同步Map表中的地点信息
        asyncio.create_task(self._sync_locations_from_map())

    async def _sync_locations_from_map(self):
        """从 Map 表同步数据到 Location 表（强制同步）"""
        try:
            # 获取最新的激活地图
            map_instance = await self.get_active_map()
            if not map_instance:
                print("没有找到地图数据")
                return
            
            # ✅ 先清空现有的 Location 表
            await self.clear_locations()
            
            interactable_areas = map_instance.interactable_areas
            print(f"从地图同步 {len(interactable_areas)} 个区域到 Location 表...")
            
            for area in interactable_areas:
                name = area.get('name', '未知区域')
                center = area.get('center', [0, 0])
                size = area.get('size', [10, 10])
                properties = area.get('properties', {})
                
                await self.create_location(
                    name=name,
                    description=properties.get('description', '一个地点'),
                    center_x=round(center[0]),  # 取整
                    center_y=round(center[1]),  # 取整
                    x_min=round(center[0] - size[0]/2),
                    x_max=round(center[0] + size[0]/2),
                    y_min=round(center[1] - size[1]/2),
                    y_max=round(center[1] + size[1]/2),
                    is_public=properties.get('canEnter', True)
                )
                print(f"  ✅ 添加位置: {name}")
            
            print(f"🎉 同步完成，共 {len(interactable_areas)} 个位置")
            
        except Exception as e:
            print(f"❌ 同步位置数据失败: {e}")
    
    async def run_agent_loop(self):
        """主循环：每10秒更新所有智能体"""
        print("🤖 智能体行动服务已启动")
        last_reflect_day = None
        session = await self.get_active_session()
        await self._update_agents()

        while self.running:
            start_time = time.time()
            await self._update_agents()
            if session:
                game_time = session.game_time
                current_game_day = game_time.day
                current_game_hour = game_time.hour
                    # 游戏内每天凌晨0或1点执行一次反思
                if (last_reflect_day != current_game_day) and (current_game_hour == 0 or current_game_hour == 1):
                    agents = await self.get_active_agents()
                    for agent in agents:
                        await self._daily_reflection(agent)
                    last_reflect_day = current_game_day
                    print(f" 游戏时间 {game_time.strftime('%Y-%m-%d %H:%M')} 触发每日反思")
            elapsed = time.time() - start_time
            sleep_time = max(0,10.0 - elapsed)
            await asyncio.sleep(sleep_time)
            

    async def _update_agents(self):
        """单次更新所有智能体"""
        try:
            agents = await self.get_active_agents()
            print(f"当前有{len(agents)}个智能体")

            for agent in agents:
                await self._process_agent(agent)
        except Exception as e:
            print(f"更新错误：{e}")
            import traceback
            traceback.print_exc()

    async def _process_agent(self,agent:Agent):
        """处理单个智能体"""
        # 移动中 最高优先
        if agent.current_destination_x is not None:
            agent.is_moving_to_destination = True
            await self.save_agent(agent)
            await self._handle_movement(agent)
            return
        # 是否跳过决策
        should_skip,skip_reason = await self._should_skip_decision(agent)
        if should_skip:
            if agent.current_destination_x is not None:
                await self._handle_movement(agent)
                print(f"⏭️ {agent.name} {skip_reason}，继续移动")
                return
            else:
                print(f"⏭️ {agent.name} {skip_reason}，无目标")
                return
        # 没有目标 决策新目标
        if not agent.current_goal:
            await self._decide_new_goal(agent)
            await self._check_and_initiate_dialogue(agent)
            return
        # 有却无效目标 解析目标
        if agent.current_destination_x is None and agent.destination_name:
            await self._resolve_destination_coordinates(agent)
            return
        # 有且有效目标
        if agent.current_goal and agent.current_destination_x is not None:
            agent.is_moving_to_destination = True
            await self.save_agent(agent)
            print(f"🚶 {agent.name} 开始向 {agent.destination_name} 移动")

    async def _handle_movement(self,agent:Agent):
        """移动逻辑"""
        dx = agent.current_destination_x - agent.x
        dy = agent.current_destination_y - agent.y
        distance = math.sqrt(dx*dx + dy*dy)

        if distance <= 0.5:
            await self._on_arrival(agent)
        else:
            # 在移动过程中检查环境是否变化
            # environment_changed = await self._check_environment_change(agent)
            # if environment_changed:
            #     print(f"{agent.name}环境变化，重新决策")
            #     await self._interrupt_movement_and_reevaluate(agent)
            #     return

            step = min(self.move_speed * 2,distance)
            ratio = step / distance
            new_x = agent.x + dx * ratio
            new_y = agent.y + dy * ratio
            agent.x = new_x
            agent.y = new_y
            await self.save_agent(agent)
           # await self.broadcast_agent_update(agent,{'agent_type':'move'})

    async def _check_environment_change(self,agent:Agent)->bool:
        """检查环境是否变化(带冷却)"""
        # 检查是否在冷却期
        if agent.decision_cooldown_until and timezone.now() < agent.decision_cooldown_until:
            return False
        #检查是否进入新区域
        current_area = await self.get_location_name(agent.x,agent.y)
        if current_area != agent.current_location:
            agent.current_location = current_area
            await self.save_agent(agent)
            print(f"{agent.name}进入新区域{current_area}")
            return True
        
        #检查附近是否有其他智能体（之前没有，现在有）
        nearby_agents = await self.get_nearby_agents_count(agent,radius=10)
        last_nearby = getattr(agent,'_last_nearby_count',0)
        if nearby_agents > 0 and last_nearby == 0:
            # 遇见新的智能体
            agent._last_nearby_count = nearby_agents
            agent.decision_cooldown_until = timezone.now() + timezone.timedelta(seconds = 30)
            await self.save_agent(agent)
            print(f"{agent.name}遇见了{nearby_agents}个其他智能体,进入30s冷却")
            await self._check_and_initiate_dialogue(agent)
            return True
        # 如果之前附近有的智能体现在没有了则重制冷却
        if nearby_agents == 0 and last_nearby > 0:
            agent._last_nearby_count = 0
            agent.decision_cooldown_until = None
            await self.save_agent(agent)
        #检查是否有新的事件记忆
        return False
    
    async def _interrupt_movement_and_reevaluate(self,agent:Agent):
        """中断当前移动，重新决策"""
        # 记录终端原因
        # await self.add_memory(
        #     agent,
        #     f"在前往{agent.destination_name}的路上遇上新情况，重新考虑",
        #     importance = 4
        # )

        # 清除当前目标
        agent.current_goal = None
        agent.destination_name = None
        agent.current_destination_x = None
        agent.current_destination_y = None
        agent.is_moving_to_destination = False
        agent.last_decision_outcome = 'interrupted'
        await self.save_agent(agent)
    
    async def _check_and_initiate_dialogue(self, agent: Agent):
        """检查并发起对话"""
        # 获取附近的智能体
        nearby_agents = await self.get_nearby_agents(str(agent.id), agent.x, agent.y, radius=2)
        
        if not nearby_agents:
            return
        
        for other in nearby_agents:
            # 判断是否应该发起对话
            should_talk, reason = await self.dialogue_service.should_initiate_dialogue(agent, other)
            
            if should_talk:
                print(f"💬 {agent.name} 想要和 {other.name} 对话: {reason}")
                
                # 生成对话
                dialogue = await self.dialogue_service.generate_dialogue(agent, other)
                
                # 记录到数据库
                await self.dialogue_service.record_dialogue(agent, other, dialogue)
                
                # 广播到 Unity
                await self.dialogue_service.broadcast_dialogue(agent, other, dialogue,stop_walking=True)
                
                # 添加行动记忆
                await self.memory_service.add_memory(agent, f"我和{other.name}进行了对话", importance=4)
                
                # 只和一个人对话
                break
    
    async def _daily_reflection(self,agent:Agent):
        """反思机制"""
        short_memories = await self.memory_service.get_short_term_memories(agent,limit = 30)
        if len(short_memories) < 3:
            return
        prompt = f"""
                你是{agent.name}，{agent.personality}。

                回顾今天的经历：
                {chr(10).join([f'- {m}' for m in short_memories])}

                请总结2-3条感悟或教训。
                """
        response = await self.llm_service.generate_text(prompt)

        await self.memory_service.add_memory(
            agent,content=f"反思：{response}",memory_type="reflection",
            importance = 10
        )

    @database_sync_to_async
    def get_nearby_agents_count(self,agent:Agent,radius:float=10):
        from ..models import Agent
        return Agent.objects.exclude(id=agent.id).filter(
            x__range=(agent.x - radius,agent.x + radius),
            y__range=(agent.y - radius,agent.y + radius)
        ).count()

    async def _on_arrival(self,agent:Agent):
        print(f"📍 {agent.name} 到达 {agent.destination_name}")
        if agent.last_arrival_time and agent.last_arrival_location == agent.destination_name:
            time_since_last = (timezone.now() - agent.last_arrival_time).total_seconds()
            if time_since_last < 60:
                print(f"{agent.name}刚刚到达过,跳过重复记忆")
                agent.current_goal = None
                agent.destination_name = None
                agent.current_destination_x = None
                agent.current_destination_y = None
                agent.is_moving_to_destination = False
                agent.last_decision_outcome = 'success'
                await self.save_agent(agent)
                return
        print(f"{agent.name}到达{agent.destination_name}")
        agent.last_arrival_time = timezone.now()
        agent.last_arrival_location = agent.destination_name
        agent.last_decision_outcome = 'success'
        await self.save_agent(agent)
        arrival_content = f"我到达了{agent.destination_name}，{agent.current_goal}"
        importance = await self.memory_service.evaluate_importance(agent, arrival_content, 'arrival')
        await self.memory_service.add_memory(
            agent,
            arrival_content,
            memory_type='action',
            importance = importance
        )
        await self._check_arrival_interaction(agent)
        agent.current_goal = None
        agent.destination_name = None
        agent.current_destination_x = None
        agent.current_destination_y = None
        agent.is_moving_to_destination = False
        await self.save_agent(agent)
        print(f"{agent.name}已完成目标 等待新决策")

    async def _decide_new_goal(self,agent:Agent):
        # 检测是否已在前往该目标
        if agent.current_destination_x is not None:
            return
        # 含有去重功能的决策
        should_skip, skip_reason = await self._should_skip_decision(agent)
        if should_skip:
            print(f"{agent.name} {skip_reason}")
            return
        print(f"为{agent.name}决策新目标..")
        # 构建上次决策prompt
        last_decision_info = ""
        if agent.last_decision_destination:
            outcome_text = {
                'success': '成功到达',
                'in_progress': '正在途中',
                'interrupted': '被中断'
            }.get(agent.last_decision_outcome, '已完成')
            
            last_decision_info = f"""
                【上次决策回顾】
                你上次决定去 {agent.last_decision_destination}，目的是 {agent.last_decision_goal or '未知'}。
                该决策的结果是：{outcome_text}。
                请尽量避免做出相同的决策，除非有充分的理由。
                """
        try:
            surroundings = await self.get_surroundings(agent)
            # memories = await self.get_recent_memories(agent)
            locations = await self.get_all_locations()
            locations_desc = "\n".join([
                f"- {loc.name}: {loc.description or '一个地点'} (坐标: {loc.center_x}, {loc.center_y})" 
                for loc in locations[:10]
            ])
            # 获取记忆
            long_term_memories = await self.memory_service.get_long_term_memories(agent)
            short_term_memories = await self.memory_service.get_short_term_memories(agent,limit = 5)
            public_knowledge = await self.memory_service.get_public_knowledge()
            # 构建Prompt
            agent_info = {
                'name':agent.name,
                'personality':agent.personality if hasattr(agent, 'personality') and agent.personality else '一个普通居民',
                'current_location':await self.get_location_name(agent.x,agent.y),
                'energy':getattr(agent,'energy',80),
                'happiness':getattr(agent,'happiness',70),
                'current_time':timezone.now().strftime('%H:%M')
            }

            prompt = f"""
                你是{agent_info['name']},{agent_info['personality']}。
                {last_decision_info}
                【公共知识】（小镇所有居民都知道的事情）
                {chr(10).join([f'- {k}' for k in public_knowledge]) if public_knowledge else '暂无'}

                【你的长期记忆】（你人生中的重要经历）
                {chr(10).join([f'- {m}' for m in long_term_memories]) if long_term_memories else '暂无'}

                【近期记忆】（最近发生的事情）
                {chr(10).join([f'- {m}' for m in short_term_memories]) if short_term_memories else '暂无'}
                当前时间:{agent_info['current_time']}。
                当前位置：{agent_info['current_location']}。
                精力值：{agent_info['energy']},快乐值：{agent_info['happiness']}
                附近的人：{','.join(surroundings.get('nearby_agents',['无']))}
                请决定你接下来要去哪里，做什么。
                以Json格式返回：
                {{
                    "goal": "想要做什么（一句话描述）",
                    "destination": "要去的地点名称"(只能从{locations_desc}中选择一个然后下方填写该地点对应的坐标),
                    "destination_coordinates": [x, y],
                    "reason": "为什么去那里",
                }}
            """
            response = await self.llm_service.generate_text(
                prompt=prompt,
                system_prompt="你是一个生活模拟游戏中的AI角色，请根据你的性格和当前状态做出合理决策。",
                temperature=0.7
            )
            print(f"原始消息response{response}")
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            print(f"json_match:{json_match}")
            if json_match:
                data = json.loads(json_match.group())
                # 获取目标坐标
                coords = data.get('destination_coordinates')
                if coords and len(coords) >= 2:
                    last_x = agent.last_destination_x
                    last_y = agent.last_destination_y
                    if(last_x is not None and last_y is not None and abs(last_x - coords[0]) < 0.1 and abs(last_y - coords[1]) < 0.1):
                        print(f"{agent.name}目标未变化，不进行记忆添加")
                        if agent.current_destination_x is None:
                            agent.current_goal = data.get('goal', '')
                            agent.destination_name = data.get('destination', '')
                            agent.current_destination_x = coords[0]
                            agent.current_destination_y = coords[1]
                            agent.is_moving_to_destination = True
                            
                            # 保存上次目标
                            agent.last_destination_x = coords[0]
                            agent.last_destination_y = coords[1]
                            agent.last_decision_goal = agent.current_goal
                            agent.last_decision_destination = agent.destination_name
                            agent.last_decision_outcome = 'in_progress'
                    agent.current_goal = data.get('goal', '')
                    agent.destination_name = data.get('destination', '')
                    agent.current_destination_x = coords[0]
                    agent.current_destination_y = coords[1]
                    agent.is_moving_to_destination = True
                    
                    # 保存上次目标
                    agent.last_destination_x = coords[0]
                    agent.last_destination_y = coords[1]
                    agent.last_decision_goal = agent.current_goal
                    agent.last_decision_destination = agent.destination_name
                    agent.last_decision_outcome = 'in_progress'
                    await self.save_agent(agent)
                    print("智能体保存成功")
                     # 获取墙壁区域 重试机制
                    # walls = await self.get_walls()
                    # walls_desc  = self.format_walls_desc(walls)
                    # walls_desc = f"\n【地图障碍物】（不可通过的区域）\n{walls_desc}\n"
                    # print(f"walls_desc:{walls_desc}")
                    # 路径规划(未采用 实现复杂 响应慢 重点不在这里)
                    # walls = await self.get_walls()
                    # pathfinder = PathfindingService(walls)
                    # path = pathfinder.find_path(
                    #     int(agent.x),int(agent.y),
                    #     target_x=coords[0],target_y=coords[1]
                    # )
                    # if path:
                    #     path = pathfinder.simplify_path(path)
                    # else:
                    #     path = []
                    # print(path)
                    # if agent.last_decision_time:
                    #     time_since_last = timezone.now() - agent.last_decision_time
                    #     if time_since_last.total_seconds() < 60:
                    #         print(f"{agent.name}决策频繁跳过记忆添加")
                    #         return
                    # 广播带路径的更新
                    action = {'action_type': 'move'}
                    await self.broadcast_agent_update(agent, action)
                    decision_content = f"我决定去{agent.destination_name}，因为{data.get('reason', '想去看看')}"
                    importance = await self.memory_service.evaluate_importance(agent, decision_content, 'decision')
                    await self.memory_service.add_memory(
                        agent,
                        decision_content,
                        memory_type='plan',
                        importance = importance
                    )
                    agent.last_decision_time = timezone.now()
                    await self.save_agent(agent)
                    print(f"✅ {agent.name} 决定去 {agent.destination_name} 坐标({agent.current_destination_x}, {agent.current_destination_y})")

                else:
                    await self._resolve_destination_coordinates(agent)

        except Exception as e:
            print(f"❌ LLM决策失败 for {agent.name}: {e}")
            import traceback
            traceback.print_exc()
            # 失败时随机移动
            await self._random_move(agent)
    
    async def _should_skip_decision(self,agent:Agent) -> tuple[bool,str]:
        # 如果有目标且正在移动，始终跳过决策（直到到达
        if agent.is_moving_to_destination and agent.current_destination_x is not None:
            return True, "正在移动中，到达后再决策"
        
        return False, ""
        
        #冷却期检查
        # if agent.decision_cooldown_until and timezone.now() < agent.decision_cooldown_until:
        #     remaining = (agent.decision_cooldown_until - timezone.now()).seconds
        #     return True,f"在决策冷却中({remaining})秒"
        
        # if agent.last_decision_time:
        #     time_since_last = (timezone.now() - agent.last_decision_time).total_seconds()
        #     if time_since_last < 15:
        #         return True,f"决策频繁({time_since_last:.0f}秒前)"
        return False,""

    async def _resolve_destination_coordinates(self,agent:Agent):
        """根据目的地名称解析坐标"""
        if agent.destination_name:
            location = await self.get_location_by_name(agent.destination_name)
            if location:
                agent.current_destination_x = location.center_x
                agent.current_destination_y = location.center_y
                agent.is_moving_to_destination = True

                await self.save_agent(agent)
                print(f"📍 {agent.name} 找到 {agent.destination_name} 坐标: ({location.center_x}, {location.center_y})")
            else:
                print(f"未找到{agent.destination_name}")
                await self._random_move(agent)
        else:
            await self._random_move(agent)
    
    async def _random_move(self,agent:Agent):
        import random
        agent.current_destination_x = agent.x + random.uniform(-30,30)
        agent.current_destination_y = agent.y + random.uniform(-30,30)
        agent.destination_name = "随机探索"
        agent.current_goal = "到处走走"
        agent.is_moving_to_destination = True
        await self.save_agent(agent)
        print(f"🚶 {agent.name} 随机移动")

    async def _check_arrival_interaction(self, agent: Agent):
        """检查到达后的交互"""
        nearby_areas = await self.get_interactable_areas(agent.x, agent.y)
        if nearby_areas:
            for area in nearby_areas:
                interaction_content = f"我来到了{area.get('name', '某地')}"
                importance = await self.memory_service.evaluate_importance(agent,interaction_content,'interaction')
                await self.memory_service.add_memory(
                    agent,
                    interaction_content,
                    memory_type = 'observation',
                    importance=importance
                )

    async def generate_actions(self, agents: List[Agent]) -> Dict[str, Dict]:
        """为智能体生成行动"""
        actions = {}
        
        # 为每个智能体生成行动
        for agent in agents:
            print(f"🎯 正在为 {agent.name} 生成行动...")
        try:
            action = await self.generate_single_action(agent)
            actions[str(agent.id)] = action
            print(f"✅ {agent.name} 行动生成成功: {action.get('action_type')}")
        except Exception as e:
            print(f"❌ {agent.name} 行动生成失败: {e}")
            import traceback
            traceback.print_exc()
            actions[str(agent.id)] = self._get_default_action(agent)
        return actions
    
    async def generate_single_action(self, agent: Agent) -> Dict:
        """单个智能体决策"""
        print(f"🔍 开始为 {agent.name} 决策...")
        try:
        # 获取环境信息
            surroundings = await self.get_surroundings(agent)
            print(f"  环境信息: {surroundings}")
            memories = await self.get_recent_memories(agent)
            print(f"  记忆数量: {len(memories)}")
            agent_info = {
                'name': agent.name,
                'current_location': await self.get_location_name(agent.x, agent.y),
                'energy': 80,  # 暂时用默认值
                'happiness': 70,
                'current_time': timezone.now().strftime('%H:%M')
            }
            print(f"  智能体信息: {agent_info}")
            # 调用LLM决策
            print(f"📡 调用 LLM 决策...")
        # 调用LLM决策
            action = await self.llm_service.decide_next_action(
                agent_info, surroundings, memories
            )
            print(f"🤖 LLM 返回: {action}")
            return {
                'agent_id': str(agent.id),
                'action_type': action.action_type,
                'target_location': action.target_location,
                'dialogue': action.dialogue,
                'duration_minutes': action.duration_minutes,
                'reason': action.reason
            }
        except Exception as e:
            print(f"❌ LLM决策失败 for {agent.name}: {e}")
            import traceback
            traceback.print_exc()
            return self._get_default_action(agent)
    
    async def execute_actions(self, actions: Dict[str, Dict]):
        """执行行动并广播"""
        for agent_id, action in actions.items():
            try:
                agent = await self.get_agent_by_id(agent_id)
                if not agent:
                    continue
                
                # 根据行动类型执行
                action_type = action.get('action_type', 'wait')
                
                if action_type == 'move':
                    # 移动：更新位置
                    target = action.get('target_location', 
                                       [agent.x + random.uniform(-5, 5), 
                                        agent.y + random.uniform(-5, 5)])
                    agent.x = target[0]
                    agent.y = target[1]
                    await self.save_agent(agent)
                    
                    # 记录记忆
                    await self.memory_service.add_memory(agent, f"我移动到位置 ({agent.x:.1f}, {agent.y:.1f})，因为{action.get('reason', '想散步')}")
                
                elif action_type == 'talk':
                    # 对话
                    dialogue = action.get('dialogue', '你好')
                    nearby_agent = await self.find_nearby_agent(agent)
                    if nearby_agent:
                        await self.memory_service.add_memory(agent, f"我对{nearby_agent.name}说：{dialogue}")
                        await self.memory_service.add_memory(nearby_agent, f"{agent.name}对我说：{dialogue}")
                
                elif action_type == 'wait':
                    # 等待
                    await self.memory_service.add_memory(agent, f"我选择等待一下，因为{action.get('reason', '想休息')}")
                
                # 更新行动状态
                agent.current_action = action_type
                await self.save_agent(agent)
                
                # 广播更新
                await self.broadcast_agent_update(agent, action)
                
            except Exception as e:
                print(f"❌ 执行行动失败 {agent_id}: {e}")
    
    async def broadcast_agent_update(self, agent: Agent, action: Dict,path:List = None):
        """广播智能体更新到Unity"""
        message = {
            'type': 'agent_update',
            'message': {
                'agent_id': str(agent.id),
                'name': agent.name,
                'position': [agent.x, agent.y],
                'action': agent.current_action,
                'energy': agent.energy,
                'happiness': agent.happiness,
                'destination':[agent.current_destination_x,agent.current_destination_y],
                'timestamp': timezone.now().isoformat()
            }
        }
        print(f"广播更新: {message}")
        try:
            await self.channel_layer.group_send(
                f"agent_update_global",
                message
            )
            print(f"广播成功")
        except Exception as e:
            print(f"广播失败 {e}")
    
    # ========== 异步数据库方法 ==========
    @database_sync_to_async
    def get_active_session(self):
        try:
            session = GameSession.objects.filter(is_active=True).order_by('-start_time').first()
            return session
        except Exception as e:
            print(f"获取游戏会话失败：{e}")
            return None
        
    @database_sync_to_async
    def get_walls(self):
        try:
            # 获取当前激活的地图
            current_map = Map.objects.filter(is_active=True).order_by('-created_at').first()
            if current_map and current_map.walls:
                print(f"✅ 获取到 {len(current_map.walls)} 个墙壁区域")
                return current_map.walls
            else:
                print(f"⚠️ 地图墙壁数据为空，current_map存在: {current_map is not None}")
            return []
        except Exception as e:
            print(f"获取墙壁数据失败: {e}")
            return []

    @database_sync_to_async
    def get_active_agents(self):
        """获取所有智能体"""
        return list(Agent.objects.all())
    
    @database_sync_to_async
    def get_agent_by_id(self, agent_id: str):
        """根据ID获取智能体"""
        try:
            return Agent.objects.get(id=agent_id)
        except Agent.DoesNotExist:
            return None
    
    @database_sync_to_async
    def get_location_by_name(self,name:str):
        try:
            return Location.objects.get(name = name)
        except Location.DoesNotExist:
            return None

    @database_sync_to_async
    def save_agent(self, agent):
        """保存智能体"""
        agent.save()
    
    @database_sync_to_async
    def get_all_locations(self):
        return list(Location.objects.all())
    
    @database_sync_to_async
    def get_interactable_areas(self,x:float,y:float):
        areas = Location.objects.filter(
            x_min__lte=x,x_max__gte=x,
            y_min__lte=y,y_max__gte=y
        )
        return [{'name':a.name,'description':a.description} for a in areas]

    @database_sync_to_async
    def add_memory(self, agent: Agent, content: str,importance:int = 3):
        """添加记忆"""
        Memory.objects.create(
            agent=agent,
            memory_type='action',
            content=content,
            importance=importance
        )
    
    @database_sync_to_async
    def get_recent_memories(self, agent: Agent) -> List[str]:
        """获取最近的记忆"""
        memories = Memory.objects.filter(agent=agent).order_by('-timestamp')[:5]
        return [m.content for m in memories]
    
    @database_sync_to_async
    def get_location_name(self, x: float, y: float) -> str:
        """根据坐标获取位置名称"""
        # 尝试从 Location 表中查找
        try:
            location = Location.objects.filter(
                x_min__lte=x, x_max__gte=x,
                y_min__lte=y, y_max__gte=y
            ).first()
            if location:
                return location.name
        except:
            pass
        return f"({x:.0f}, {y:.0f})"
    
    async def get_surroundings(self, agent: Agent) -> Dict:
        """获取周围环境"""
        nearby_agents = await self.get_nearby_agents(
            str(agent.id), agent.x, agent.y, 5
        )
        
        location_name = await self.get_location_name(agent.x, agent.y)
        
        return {
            'location': location_name,
            'nearby_agents': [a.name for a in nearby_agents],
            'objects': []
        }
    
    @database_sync_to_async
    def find_nearby_agent(self, agent: Agent):
        """找到附近的智能体"""
        nearby = Agent.objects.exclude(id=agent.id).filter(
            x__range=(agent.x - 5, agent.x + 5),
            y__range=(agent.y - 5, agent.y + 5)
        ).first()
        return nearby
    
    @database_sync_to_async
    def get_nearby_agents(self, agent_id: str, x: float, y: float, radius: float = 5):
        """获取附近的智能体"""
        return list(Agent.objects.exclude(id=agent_id).filter(
            x__range=(x - radius, x + radius),
            y__range=(y - radius, y + radius)
        )[:5])
    
    @database_sync_to_async
    def clear_locations(self):
        """清空 Location 表"""
        from ..models import Location
        Location.objects.all().delete()
        print("🗑️ 已清空 Location 表")
    
    @database_sync_to_async
    def get_active_map(self):
        """获取当前激活的地图"""
        from ..models import Map
        return Map.objects.filter(is_active=True).order_by('-created_at').first()
    
    @database_sync_to_async
    def create_location(self, name, description, center_x, center_y, x_min, x_max, y_min, y_max, is_public=True):
        """创建位置记录"""
        from ..models import Location
        Location.objects.create(
            name=name,
            description=description,
            center_x=center_x,
            center_y=center_y,
            x_min=x_min,
            x_max=x_max,
            y_min=y_min,
            y_max=y_max,
            is_public=is_public,
            scene_objects=[],      # 默认空列表
            available_activities=[] # 默认空列表
        )



    def _get_default_action(self, agent) -> Dict:
        """获取默认行动"""
        # 随机移动
        return {
            # 'action_type': 'move',
            # 'target_location': [agent.x + random.uniform(-3, 3), 
            #                     agent.y + random.uniform(-3, 3)],
            # 'duration_minutes': 5,
            # 'reason': '随便走走'

            'action_type':'move',
            'target_location':[50,50],
            'duration_minutes': 5,
            'reason':'移动测试'
        }
    
    def stop(self):
        self.running = False
    