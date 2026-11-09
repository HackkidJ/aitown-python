from django.urls import path
from . import views

urlpatterns = [
    path('agents/', views.get_agents, name='get_agents'),
    path('agents/update-position/', views.update_agent_position, name='update_agent_position'),
    path('map/sync/', views.sync_map_info, name='sync_map'),
    path('session/start/', views.start_game_session, name='start_session'),
    path('session/update-time/', views.update_game_time, name='update_time'),
    path('map/update-log/', views.log_map_update, name='map_update_log'),
    path('map/latest/', views.get_latest_map, name='latest_map'),
    path('agent/status/', views.update_agent_status, name='update_status'),
]