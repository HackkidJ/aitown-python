from pydantic import BaseModel, Field
from typing import List,Dict,Optional,Any,Literal
from datetime import datetime

class LLMRequest(BaseModel):
    """请求格式"""
    prompt: str
    system_prompt: Optional[str] = None
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = 500
    model_type: Optional[str] = None
    stream: bool = False

class LLMResponse(BaseModel):
    """响应格式"""
    content: str
    model_used: str
    tokens_used: Optional[int] = None
    finish_reason: Optional[str] = None
    latency_ms: Optional[int] = None
    created_at: datetime = Field(default_factory=datetime.now)

class AgentAction(BaseModel):
    """智能体行动格式"""
    action_type: Literal["move", "talk", "interact", "wait", "think"]
    target_location: Optional[List[float]] = None
    target_agent_id: Optional[str] = None
    dialogue: Optional[str] = None
    duration_minutes: int = 5
    reason: str

class DailyPlan(BaseModel):
    """每日计划格式"""
    activities:List[Dict[str,str]] # [{"time": "08:00", "activity": "起床"}]
    summary:str

class Reflection(BaseModel):
    """反思格式"""
    insights: List[str]
    new_goals: List[str]
    moode_change: str