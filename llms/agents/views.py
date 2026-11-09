from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
import json
from rest_framework.decorators import api_view
from rest_framework.response import Response
from rest_framework import status 
from django.utils import timezone
import datetime
import uuid
from .models import Agent, Map, GameSession, MapUpdateLog
from .serializers import MapSerializer, GameSessionSerializer, MapUpdateLogSerializer
import traceback

@api_view(['POST'])
def sync_map_info(request):
    """
    接收Unity发送的地图信息
    """
    try:
        data = request.data
        walls = data.get('walls',[])
        print(f"收到地图同步请求，数据: {data}\n"+f"收到墙壁数据 共{len(walls)}个")  # 打印接收到的数据

        # 检查必要字段
        required_fields = ['map_name', 'version', 'width', 'height']
        for field in required_fields:
            if field not in data:
                return Response({
                    'status': 'error',
                    'message': f'缺少必要字段: {field}'
                }, status=status.HTTP_400_BAD_REQUEST)
        
        # 检查是否存在相同版本地图
        existing_map = Map.objects.filter(
            name = data.get('map_name'),
            version = data.get('version')
        ).first()

        if existing_map:
            # 更新现有地图
            serializer = MapSerializer(existing_map, data={
                'width': data.get('width'),
                'height': data.get('height'),
                'grid_data': data.get('grid_data',{}),
                'scene_objects': data.get('scene_objects',[]),
                'interactable_areas': data.get('interactable_areas'),
                'walls':walls,
            },partial = True)
        #否则就创建新地图
        else:
            serializer = MapSerializer(data = {
                'name': data.get('map_name'),
                'version': data.get('version'),
                'width': data.get('width'),
                'height': data.get('height'),
                'grid_data': data.get('grid_data',{}),
                'scene_objects': data.get('scene_objects',[]),
                'interactable_areas': data.get('interactable_areas',[]),
                'walls':walls,
            })
        if serializer.is_valid():
            map_instance = serializer.save()
            return Response({
                'status': 'success',
                'message': '地图信息同步成功',
                'map_id': str(map_instance.id),
                'map_version': map_instance.version
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                'status': 'error',
                'errors': serializer.errors
            },status=status.HTTP_400_BAD_REQUEST)
    
    except Exception as e:

        print(f"错误详情: {str(e)}")
        print(traceback.format_exc())

        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
def start_game_session(request):
    """
    开始新的游戏会话
    """
    try:
        data = request.data
        print(f"收到开始会话请求，数据: {data}")
        
        session_id = data.get('session_id', str(uuid.uuid4()))
        
        # 获取或创建地图
        map_name = data.get('map_name')
        map_version = data.get('map_version')
        
        map_instance = None
        if map_name and map_version:
            map_instance = Map.objects.filter(
                name=map_name,
                version=map_version
            ).first()
        active_session = GameSession.objects.filter(is_active=True).order_by('-start_time').first()
        if active_session:
            # 复用会话
            active_session.session_id = session_id
            active_session.last_update = timezone.now()
            active_session.save()
            session = active_session
            created = False
        else:
            print("创建新session")
            start_game_time = datetime.datetime(2026, 4, 20, 0, 0, 0)
            session = GameSession.objects.create(
                session_id=session_id,
                map=map_instance,
                game_time=start_game_time,
                time_scale=data.get('time_scale', 1.0),
                client_version=data.get('client_version', '1.0.0'),
                platform=data.get('platform', 'unknown'),
                is_active=True
            )
            created = True
        
        # 使用序列化器返回数据
        from .serializers import GameSessionSerializer
        serializer = GameSessionSerializer(session)
        
        return Response({
            'status': 'success',
            'message': '游戏会话已创建' if created else '游戏会话已复用',
            'session': serializer.data
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        import traceback
        print(f"创建会话出错: {str(e)}")
        print(traceback.format_exc())
        
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['POST'])
def update_game_time(request):
    """
    更新游戏内时间
    """
    print("=== 收到时间更新请求 ===")
    print(f"请求数据: {request.data}")
    try:
        session_id = request.data.get('session_id')
        new_game_time = request.data.get('game_time')
        if not session_id:
            return Response({
                'status': 'error',
                'message': '缺少 session_id 参数'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            session = GameSession.objects.get(session_id=session_id)
            print(f"找到会话: {session.id}, 当前 game_time: {session.game_time}")
        except GameSession.DoesNotExist:
            print(f"会话不存在: {session_id}")
            return Response({
                'status': 'error',
                'message': f'会话不存在: {session_id}'
            }, status=status.HTTP_404_NOT_FOUND)
        
        if new_game_time:
            # 如果提供了新时间，使用提供的时间
            try:
                parsed = datetime.datetime.strptime(new_game_time.strip(), "%Y-%m-%dT%H:%M:%S")
                # 尝试解析ISO格式的时间
                session.game_time = parsed
                session.save()
                print(f"✅ 游戏时间已更新为: {session.game_time}")
            except Exception as parse_err:
                return Response({'error': f'Invalid time format: {parse_err}'}, status=400)
        else:
            # 如果没有提供新时间，按时间流速推进
            elapsed = (timezone.now() - session.last_update).total_seconds()
            session.game_time = session.game_time + timezone.timedelta(seconds=elapsed * session.time_scale)
        
        session.save()
        
        return Response({
            'status': 'success',
            'game_time': session.game_time.isoformat(),
            'session_id': session.session_id
        }, status=status.HTTP_200_OK)
        
    except Exception as e:
        import traceback
        print(f"更新游戏时间出错: {str(e)}")
        print(traceback.format_exc())
        
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
    
@api_view(['POST'])
def log_map_update(request):
    """
    记录地图更新
    """
    try:
        session_id = request.data.get('session_id')
        session = GameSession.objects.get(session_id=session_id)
        
        log = MapUpdateLog.objects.create(
            session=session,
            update_type=request.data.get('update_type'),
            object_id=request.data.get('object_id'),
            object_data=request.data.get('object_data', {})
        )
        
        serializer = MapUpdateLogSerializer(log)
        
        return Response({
            'status': 'success',
            'log': serializer.data
        })
        
    except Exception as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

@api_view(['GET'])
def get_latest_map(request):
    """
    获取最新的地图信息
    """
    try:
        map_instance = Map.objects.filter(is_active=True).order_by('-updated_at').first()
        
        if map_instance:
            serializer = MapSerializer(map_instance)
            return Response({
                'status': 'success',
                'map': serializer.data
            })
        else:
            return Response({
                'status': 'error',
                'message': '暂无地图数据'
            }, status=status.HTTP_404_NOT_FOUND)
            
    except Exception as e:
        return Response({
            'status': 'error',
            'message': str(e)
        }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@csrf_exempt
def update_agent_position(request):
    """
    HTTP接口：用于模拟AI智能体位置更新
    通过调用这个接口来触发WebSocket广播
    """
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            agent_id = data.get('agent_id')
            position = data.get('position')
            room_name = data.get('room_name', 'global')
            
            # 获取通道层
            channel_layer = get_channel_layer()
            
            # 广播到对应的房间组
            async_to_sync(channel_layer.group_send)(
                f'agent_updates_{room_name}',
                {
                    'type': 'agent_update',
                    'message': {
                        'agent_id': agent_id,
                        'position': position,
                        'timestamp': str(datetime.now()),
                        'action': data.get('action', 'moving')
                    }
                }
            )
            
            return JsonResponse({'status': 'success', 'message': '更新已广播'})
        except Exception as e:
            return JsonResponse({'status': 'error', 'message': str(e)}, status=400)
    
    return JsonResponse({'status': 'error', 'message': '只支持POST方法'}, status=405)

@api_view(['POST'])
def update_agent_status(request):
    """接收unity发来的智能体状态更新"""
    try:
        agent_id = request.data.get('agent_id')
        energy = request.data.get('energy')
        happiness = request.data.get('happiness')
        
        agent = Agent.objects.get(id=agent_id)
        
        if energy is not None:
            agent.energy = energy
        if happiness is not None:
            agent.happiness = happiness
        
        agent.save()
        
        return Response({'status': 'success'})
    except Agent.DoesNotExist:
        return Response({'error': 'Agent not found'}, status=404)
    except Exception as e:
        return Response({'error': str(e)}, status=500)

def get_agents(request):
    """
    获取智能体列表
    """
    agents = list(Agent.objects.all())

    return JsonResponse({'agents': agents})