from django.contrib import admin
from .models import Dialogue, Map,GameSession,MapUpdateLog,Agent,Memory,Location, PublicKnowledge
from django.utils.html import format_html
import json
# Register your models here.

@admin.register(Map)
class MapAdmin(admin.ModelAdmin):
    list_display = ('name', 'version', 'width', 'height', 'created_at', 'objects_count', 'areas_count')
    list_filter = ('is_active', 'created_at')
    search_fields = ('name', 'version')
    readonly_fields = ('created_at', 'updated_at', 'display_scene_objects', 'display_interactable_areas')
    
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'version', 'width', 'height', 'is_active')
        }),
        ('地图数据', {
            'fields': ('display_scene_objects', 'display_interactable_areas'),
            'classes': ('wide',),
        }),
        ('时间信息', {
            'fields': ('created_at', 'updated_at'),
        }),
    )
    
    def objects_count(self, obj):
        return len(obj.scene_objects)
    objects_count.short_description = '场景对象数'
    
    def areas_count(self, obj):
        return len(obj.interactable_areas)
    areas_count.short_description = '交互区域数'
    
    def display_scene_objects(self, obj):
        """格式化显示场景对象"""
        if not obj.scene_objects:
            return "暂无场景对象"
        
        html = "<div style='max-height:400px; overflow:auto; background:#f8f9fa; padding:10px;'>"
        for i, obj_data in enumerate(obj.scene_objects):
            html += f"<div style='border-bottom:1px solid #dee2e6; padding:10px; margin-bottom:5px;'>"
            html += f"<strong>对象 {i+1}:</strong><br>"
            html += f"ID: {obj_data.get('id', 'N/A')}<br>"
            html += f"类型: {obj_data.get('type', 'N/A')}<br>"
            html += f"位置: {obj_data.get('position', 'N/A')}<br>"
            html += f"缩放: {obj_data.get('scale', 'N/A')}<br>"
            if 'properties' in obj_data:
                html += f"属性: <pre>{json.dumps(obj_data['properties'], indent=2, ensure_ascii=False)}</pre>"
            html += "</div>"
        html += "</div>"
        return format_html(html)
    display_scene_objects.short_description = '场景对象列表'
    
    def display_interactable_areas(self, obj):
        """格式化显示交互区域"""
        if not obj.interactable_areas:
            return "暂无交互区域"
        
        html = "<div style='max-height:400px; overflow:auto; background:#f8f9fa; padding:10px;'>"
        for i, area_data in enumerate(obj.interactable_areas):
            html += f"<div style='border-bottom:1px solid #dee2e6; padding:10px; margin-bottom:5px;'>"
            html += f"<strong>区域 {i+1}:</strong><br>"
            html += f"ID: {area_data.get('id', 'N/A')}<br>"
            html += f"名称: {area_data.get('name', 'N/A')}<br>"
            html += f"类型: {area_data.get('type', 'N/A')}<br>"
            html += f"中心: {area_data.get('center', 'N/A')}<br>"
            html += f"尺寸: {area_data.get('size', 'N/A')}<br>"
            if 'properties' in area_data:
                html += f"属性: <pre>{json.dumps(area_data['properties'], indent=2, ensure_ascii=False)}</pre>"
            html += "</div>"
        html += "</div>"
        return format_html(html)
    display_interactable_areas.short_description = '交互区域列表'

@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    list_display = ('session_id','map','start_time','last_update','game_time','is_active')
    list_filter = ('is_active', 'platform', 'start_time')
    search_fields = ('session_id',)
    readonly_fields = ('start_time', 'last_update')

@admin.register(MapUpdateLog)
class MapUpdateLogAdmin(admin.ModelAdmin):
    list_display = ('session', 'update_type', 'object_id', 'timestamp')
    list_filter = ('update_type', 'timestamp')
    search_fields = ('object_id',)

@admin.register(Agent)
class AgentAdmin(admin.ModelAdmin):
    list_display = ('id','name', 'skin_name','current_action' , 'current_location', 'energy', 'happiness','created_at')
    list_filter = ('skin_name',)
    search_fields = ('name', 'personality', 'background')
    readonly_fields = ('id', 'created_at', 'updated_at')
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'skin_name')
        }),
        ('个性与背景', {
            'fields': ('personality', 'background', 'goals'),
            'classes': ('wide',)
        }),
        ('状态', {
            'fields': ('energy', 'happiness', 'current_location', 'current_action')
        }),
        ('位置', {
            'fields': ('x', 'y')
        }),
        ('当前目标', {
            'fields': ('current_goal', 'current_destination_x', 'current_destination_y','destination_name','is_moving_to_destination')
        }),
         ('决策历史', {
            'fields': ('last_decision_goal', 'last_decision_destination', 'last_decision_outcome'),
            'classes': ('collapse',)
        }),
                ('冷却与时间', {
            'fields': ('last_decision_time', 'decision_cooldown_until', 'last_arrival_time', 'last_arrival_location'),
            'classes': ('collapse',)
        }),
        ('时间信息', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
@admin.register(PublicKnowledge)
class PublicKnowledgeAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'created_at', 'is_active')
    list_filter = ('category', 'is_active')
    search_fields = ('title', 'content')
    fieldsets = (
        ('基本信息', {
            'fields': ('title', 'category', 'content')
        }),
        ('状态', {
            'fields': ('is_active',)
        }),
    )
    
@admin.register(Memory)
class MemoryAdmin(admin.ModelAdmin):
    list_display = ('agent', 'memory_type', 'content_preview', 'importance', 'is_long_term', 'timestamp')
    list_filter = ('memory_type','importance','is_long_term','timestamp')
    search_fields = ('content','agent_name')
    readonly_fields = ('id', 'timestamp', 'content_preview')
    
    fieldsets = (
        ('基本信息', {
            'fields': ('id', 'agent', 'memory_type')
        }),
        ('记忆内容', {
            'fields': ('content', 'importance', 'emotion', 'emotion_score')
        }),
        ('关联信息', {
            'fields': ('related_agent_id', 'related_location')
        }),
        ('时间信息', {
            'fields': ('timestamp', 'expire_time')
        }),
        ('向量检索', {
            'fields': ('embedding',),
            'classes': ('collapse',)
        }),
    )
    def content_preview(self, obj):
        return obj.content[:50] + '...' if len(obj.content) > 50 else obj.content
    content_preview.short_description = '内容预览'

@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ('name', 'center_x', 'center_y', 'is_public')
    list_filter = ('is_public',)
    search_fields = ('name', 'description')
    readonly_fields = ('id',)
    
    fieldsets = (
        ('基本信息', {
            'fields': ('name', 'description', 'is_public')
        }),
        ('坐标范围', {
            'fields': ('center_x', 'center_y', 'x_min', 'x_max', 'y_min', 'y_max')
        }),
        ('场景设置', {
            'fields': ('scene_objects', 'available_activities')
        }),
    )

@admin.register(Dialogue)
class DialogueAdmin(admin.ModelAdmin):
    list_display = ('speaker', 'listener', 'content_preview', 'location', 'timestamp')
    list_filter = ('timestamp', 'location')
    search_fields = ('speaker__name', 'listener__name', 'content')
    readonly_fields = ('id', 'timestamp')
    
    fieldsets = (
        ('对话双方', {
            'fields': ('speaker', 'listener')
        }),
        ('对话内容', {
            'fields': ('content', 'topic')
        }),
        ('上下文', {
            'fields': ('location',)
        }),
        ('时间信息', {
            'fields': ('timestamp',)
        }),
    )
    
    def content_preview(self, obj):
        return obj.content[:100] + '...' if len(obj.content) > 100 else obj.content
    content_preview.short_description = '对话内容预览'