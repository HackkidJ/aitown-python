from django.core.management.base import BaseCommand
from agents.models import Agent

class Command(BaseCommand):
    help = '创建测试智能体'

    def handle(self, *args, **options):
        test_agent = [
            {'name': '小千', 'skin_name':'male_default', 'x': 100, 'y':100}
        ]

        for agent_data in test_agent:
            agent, created = Agent.objects.get_or_create(
                name = agent_data['name'],
                defaults={
                    'skin_name': agent_data['skin_name'],
                    'x': agent_data['x'],
                    'y': agent_data['y']
                }
            )
        if created:
            self.stdout.write(self.style.SUCCESS(f'创建智能体: {agent.name}'))
        else:
            self.stdout.write(f'智能体已存在: {agent.name}')