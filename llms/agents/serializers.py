from rest_framework import serializers
from .models import Agent, Map, GameSession, MapUpdateLog

class MapSerializer(serializers.ModelSerializer):
    class Meta:
        model = Map
        fields = '__all__'

class GameSessionSerializer(serializers.ModelSerializer):
    class Meta:
        model = GameSession
        fields = '__all__'

class MapUpdateLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MapUpdateLog
        fields = '__all__'

class AgentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Agent
        fields = '__all__'