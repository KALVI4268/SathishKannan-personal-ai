from typing import Literal

from pydantic import BaseModel, Field

Mode = Literal["fast", "balanced", "deep_thinking", "research", "coding", "agent"]
Language = Literal["auto", "english", "tamil", "hindi"]
ResponseLength = Literal["short", "medium", "long"]


class AppSettings(BaseModel):
    ai_name: str = Field(default="Sathish AI", min_length=1, max_length=40)
    owner_name: str = Field(default="Sathish Kannan", max_length=80)
    language: Language = "auto"
    default_model: str = Field(default="qwen2.5:0.5b", min_length=1, max_length=200)
    context_length: int = Field(default=2048, ge=1024, le=4096)
    mode: Mode = "balanced"
    response_length: ResponseLength = "medium"
    personality: str = Field(default="helpful, honest, and concise", max_length=500)
    system_instructions: str = Field(default="", max_length=2000)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=8000)


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=50)
    model: str | None = Field(default=None, max_length=200)
    mode: Mode | None = None
    context_length: int | None = Field(default=None, ge=1024, le=4096)


class ModelAction(BaseModel):
    model: str = Field(min_length=1, max_length=200)
    confirm: bool = False
