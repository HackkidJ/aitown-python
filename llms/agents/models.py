from django.db import models
import uuid
import json

# Create your models here.
class Map(models.Model):
    """
    地图模型
    """
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    name = models.CharField(max_length=100,verbose_name="地图名称")
    version = models.CharField(max_length=20,verbose_name="版本号")
    width = models.IntegerField(default=100,verbose_name="地图宽度")
    height = models.IntegerField(default=100,verbose_name="地图高度")

    # 以Json格式保存网格信息
    grid_data = models.JSONField(default=dict, verbose_name="网格数据")

    # 场景对象
    scene_objects = models.JSONField(default=list, verbose_name="场景对象")

    # 墙壁数据
    walls = models.JSONField(default=list,verbose_name="墙壁数据")
    # 可交互区域
    interactable_areas = models.JSONField(default=list, verbose_name="可交互区域")

    # 元数据
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True,verbose_name="是否使用当前地图")

    class Meta:
        verbose_name = "地图"
        verbose_name_plural = "地图"

    def __str__(self):
        return f"{self.name} v{self.version}"

class GameSession(models.Model):
    """游戏会话记录"""
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    session_id = models.CharField(max_length=100,unique=True,verbose_name="会话ID")
    map = models.ForeignKey(Map, on_delete=models.SET_NULL, null=True, verbose_name="使用的地图")

    # 时间信息
    start_time = models.DateTimeField(auto_now_add=True, verbose_name="开始时间")
    last_update = models.DateTimeField(auto_now=True,verbose_name="最后更新时间")
    game_time = models.DateTimeField(verbose_name="游戏内时间")
    time_scale = models.FloatField(default=1.0, verbose_name="时间流速")

    # 客户端信息
    client_version = models.CharField(max_length=20, verbose_name="客户端版本")
    platform = models.CharField(max_length=50, verbose_name="运行平台")

    # 状态
    is_active = models.BooleanField(default=True, verbose_name="是否活跃")

    class Meta:
        verbose_name = "游戏会话"
        verbose_name_plural = "游戏会话"

    def __str__(self):
        return f"Session{self.session_id} - {self.start_time}"

class MapUpdateLog(models.Model):
    """地图更新日志"""
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE)
    update_type = models.CharField(max_length=50, verbose_name="更新类型")
    object_id = models.CharField(max_length=100, verbose_name="对象ID")
    object_data = models.JSONField(verbose_name="更新数据")
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "地图更新日志"
        verbose_name_plural = "地图更新日志"

class Agent(models.Model):

    """AI智能体模型"""
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    name = models.CharField(max_length=50, verbose_name="智能体名称")
    # 同一个智能体可能多套服装的姿态
    skin_name = models.CharField(max_length=50, verbose_name="皮肤名称",help_text="对应unity中预制体名称")

    # 状态信息
    current_action = models.CharField(max_length=200, default="idle", verbose_name="当前动作")
   
    # 位置信息
    x = models.FloatField(default=50, verbose_name="x坐标")
    y = models.FloatField(default=50, verbose_name="y坐标")

    # 决策冷却
    last_decision_time = models.DateTimeField(null=True,blank=True,verbose_name="上次决策时间")
    decision_cooldown_until = models.DateTimeField(null=True,blank=True,verbose_name="冷却结束时间")
    last_destination_x = models.FloatField(null=True,blank=True,verbose_name="上次目的地x")
    last_destination_y = models.FloatField(null=True,blank=True,verbose_name="上次目的地y")
    last_arrival_time = models.DateTimeField(null=True,blank=True,verbose_name="上次到达时间")
    last_arrival_location = models.CharField(max_length=100,blank=True,null=True,verbose_name="上次到达地点")
    # 时间
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

     # 决策历史反馈
    last_decision_goal = models.CharField(max_length=200, blank=True, null=True, verbose_name="上次决策目标")
    last_decision_destination = models.CharField(max_length=100, blank=True, null=True, verbose_name="上次决策地点")
    last_decision_outcome = models.CharField(
        max_length=20, 
        blank=True, 
        null=True, 
        choices=[
            ('success', '成功'),
            ('in_progress', '进行中'),
            ('interrupted', '中断'),
        ],
        verbose_name="上次决策结果"
    )

    # 人物个性
    personality = models.TextField(
        default="一个普通居民",
        verbose_name="性格描述",
        help_text="用自然语言描述人物性别个性即可"
    )

    # 人物背景
    background = models.TextField(
        default="无",
        verbose_name="背景故事",
        help_text="从小在这个小镇长大"
    )

    # 目标 
    goals = models.JSONField(
        default=list,
        verbose_name="目标",
        help_text="""例:{"长期目标":"学会手工","短期目标":"学会骑车"}"""
    ) 

    # 状态属性
    energy = models.IntegerField(default=100,verbose_name="精力值")
    happiness = models.IntegerField(default=80,verbose_name="快乐值")
    current_location = models.CharField(
        max_length=100,
        default="小镇广场",
        verbose_name="当前位置名称"
    )
    current_goal = models.CharField(
        max_length=200, 
        blank=True, 
        null=True,
        verbose_name="当前目标",
        help_text="例：去水果店买水果"
    )
    current_destination_x = models.FloatField(
        blank=True, 
        null=True,
        verbose_name="目的地X坐标"
    )
    current_destination_y = models.FloatField(
        blank=True, 
        null=True,
        verbose_name="目的地Y坐标"
    )
    destination_name = models.CharField(
        max_length=100, 
        blank=True, 
        null=True,
        verbose_name="目的地名称"
    )
    is_moving_to_destination = models.BooleanField(
        default=False,
        verbose_name="是否在移动中"
    )


    class Meta:
        verbose_name = "智能体"
        verbose_name_plural = "智能体"
    
    def __str__(self):
        return f"{self.name} ({self.skin_name})"

class PublicKnowledge(models.Model):
    """公共知识（所有智能体共享的长期记忆）"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=100, verbose_name="标题")
    content = models.TextField(verbose_name="内容")
    category = models.CharField(max_length=50, blank=True, null=True, verbose_name="类别")
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, verbose_name="是否生效")
    
    class Meta:
        verbose_name = "公共知识"
        verbose_name_plural = "公共知识"
    
    def __str__(self):
        return self.title
    
class Memory(models.Model):
    """智能体记忆系统"""
    
    # 记忆类型枚举
    MEMORY_TYPES = [
        ('observation', '观察'),      # 环境观察
        ('reflection', '反思'),        # 深度反思
        ('plan', '计划'),              # 未来计划
        ('dialogue', '对话'),          # 对话记录
        ('action', '行动'),            # 自己的行动
        ('reaction', '反应'),          # 对他人的反应
        ('thought', '想法'),           # 内心想法
        ('goal', '目标'),              # 短期目标
    ]

        # 重要性等级
    IMPORTANCE_LEVELS = [
        (1, '微不足道'),
        (2, '低'),
        (3, '普通'),
        (4, '重要'),
        (5, '非常重要'),
        (6, '关键'),
        (7, '人生转折'),
        (8, '刻骨铭心'),
        (9, '改变认知'),
        (10, '灵魂烙印'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name='memories', verbose_name="所属智能体")
    

    # 是否长期记忆 方便查询
    is_long_term = models.BooleanField(default=False,verbose_name="是否长期记忆")
    source = models.CharField(max_length=50,blank=True,verbose_name="来源")
    
    # 记忆内容
    memory_type = models.CharField(max_length=20, choices=MEMORY_TYPES, default='observation', verbose_name="记忆类型")
    content = models.TextField(verbose_name="记忆内容")
    importance = models.IntegerField(choices=IMPORTANCE_LEVELS, default=3, verbose_name="重要程度")
    
    # 情感标签
    emotion = models.CharField(max_length=20, blank=True, null=True, verbose_name="情感标签")
    emotion_score = models.FloatField(default=0, verbose_name="情感分数")  # -1 到 1
    
    # 关联信息
    related_agent_id = models.CharField(max_length=100, blank=True, null=True, verbose_name="关联智能体ID")
    related_location = models.CharField(max_length=100, blank=True, null=True, verbose_name="关联位置")
    
    # 时间信息
    timestamp = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    expire_time = models.DateTimeField(null=True, blank=True, verbose_name="过期时间")  # 记忆可能遗忘
    
    # 用于向量检索
    embedding = models.JSONField(null=True, blank=True, verbose_name="向量表示")
    
    class Meta:
        verbose_name = "记忆"
        verbose_name_plural = "记忆"
        ordering = ['-importance', '-timestamp']
        indexes = [
            models.Index(fields=['agent', 'memory_type']),
            models.Index(fields=['agent', 'importance']),
            models.Index(fields=['timestamp']),
        ]
    
    def __str__(self):
        return f"{self.agent.name} - {self.get_memory_type_display()}: {self.content[:50]}..."
    
    def to_dict(self):
        """转换为字典"""
        return {
            'id': str(self.id),
            'type': self.memory_type,
            'content': self.content,
            'importance': self.importance,
            'emotion': self.emotion,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }
    
    def is_recent(self, hours=24):
        """检查是否是最近的记忆"""
        from django.utils import timezone
        delta = timezone.now() - self.timestamp
        return delta.total_seconds() < hours * 3600

class Location(models.Model):
    """地图位置定义"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True, verbose_name="位置名称")
    description = models.TextField(blank=True, verbose_name="位置描述")
    
    # 坐标范围（矩形区域）
    x_min = models.FloatField(default=0, verbose_name="X最小值")
    x_max = models.FloatField(default=0, verbose_name="X最大值")
    y_min = models.FloatField(default=0, verbose_name="Y最小值")
    y_max = models.FloatField(default=0, verbose_name="Y最大值")
    
    # 中心点（用于显示）
    center_x = models.FloatField(default=0, verbose_name="中心X")
    center_y = models.FloatField(default=0, verbose_name="中心Y")
    
    # 场景中的物品列表
    scene_objects = models.JSONField(default=list, verbose_name="场景物品")
    
    # 可在此位置进行的活动
    available_activities = models.JSONField(default=list, verbose_name="可用活动")
    
    # 是否公共场所
    is_public = models.BooleanField(default=True, verbose_name="是否公共区域")
    
    class Meta:
        verbose_name = "位置"
        verbose_name_plural = "位置"
        ordering = ['name']
    
    def __str__(self):
        return self.name
    
    def contains_point(self, x, y):
        """检查点是否在区域内"""
        return (self.x_min <= x <= self.x_max) and (self.y_min <= y <= self.y_max)

class DailySchedule(models.Model):
    """智能体每日计划"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    agent = models.ForeignKey(Agent, on_delete=models.CASCADE, related_name='schedules')
    date = models.DateField(verbose_name="日期")
    
    # 计划内容（JSON格式）
    activities = models.JSONField(default=list, verbose_name="活动列表")
    # 格式: [{"time": "08:00", "activity": "起床", "location": "家", "duration": 30}, ...]
    
    summary = models.TextField(blank=True, verbose_name="计划总结")
    is_active = models.BooleanField(default=True, verbose_name="是否生效")
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = "每日计划"
        verbose_name_plural = "每日计划"
        unique_together = [['agent', 'date']]
        ordering = ['-date']
    
    def __str__(self):
        return f"{self.agent.name} - {self.date}计划"

class Dialogue(models.Model):
    """对话记录"""
    id = models.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)

    # 参与对话的智能体
    speaker = models.ForeignKey(Agent, on_delete=models.CASCADE,related_name='spoken_dialogues')
    listener = models.ForeignKey(Agent, on_delete=models.CASCADE,related_name='heard_dialogues')

    # 对话内容
    content = models.CharField(max_length=100,verbose_name="对话内容")
    location = models.CharField(max_length=100, blank=True, null=True, verbose_name="发生地点")
    topic = models.CharField(max_length=100,blank=True,null=True,verbose_name="话题")

    # 时间
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = "对话"
        verbose_name_plural = "对话"

    def __str__(self):
        return f"{self.speaker.name} -> {self.listener.name}:{self.content[:50]}"