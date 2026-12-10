from typing import Literal

from pydantic import BaseModel, Field

MAX_CHAT_MESSAGES = 50
MAX_MESSAGE_LENGTH = 4000


class ChatMessage(BaseModel):
    role: Literal["system", "user", "assistant", "tool"]
    content: str = Field(max_length=MAX_MESSAGE_LENGTH)
    tool_call_id: str | None = None
    name: str | None = None


class ChatRequest(BaseModel):
    messages: list[ChatMessage] = Field(min_length=1, max_length=MAX_CHAT_MESSAGES)


class ChatResponse(BaseModel):
    message: str
    tool_calls_made: list[str] = Field(default_factory=list)
