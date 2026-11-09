from django.urls import re_path
from . import consumers

# WebSocket URL模式
websocket_urlpatterns = [
    # 匹配 ws://your-domain/ws/agents/ 或者 ws://your-domain/ws/agents/downtown/
    re_path(r'ws/agents/(?P<room_name>\w+)/$', consumers.AgentStatusConsumer.as_asgi()),
    # 默认房间
    re_path(r'ws/agents/$', consumers.AgentStatusConsumer.as_asgi(), {'room_name': 'global'}),
]