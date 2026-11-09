from django.core.management.base import BaseCommand
import asyncio
from agents.services.agent_action_service import AgentActionService

class Command(BaseCommand):
    help = '启动智能体行动循环'

    def handle(self,*args,**options):
        self.stdout.write("启动智能体行动服务...")
        
        async def run():
            service = AgentActionService()

            # 调试信息 打印智能体数量

            agents = await service.get_active_agents()
            self.stdout.write(f"找到{len(agents)}个智能体")
            for agent in agents:
                self.stdout.write(f" - {agent.name}")

            await service.run_agent_loop()            

        try:
            asyncio.run(run())
        except KeyboardInterrupt:
            self.stdout.write('\n⏹️ 服务已停止')
                