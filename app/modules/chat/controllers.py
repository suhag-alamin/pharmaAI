from functools import lru_cache
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_session
from app.integrations.llm.client import GroqClient
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.models import User
from app.modules.chat.schemas import ChatRequest, ChatResponse
from app.modules.chat.services import ChatService

router = APIRouter(prefix="/api/v1/chat", tags=["chat"])


@lru_cache
def get_groq_client() -> GroqClient:
    return GroqClient()


def get_chat_service(
    session: Annotated[AsyncSession, Depends(get_session)],
    current_user: Annotated[User, Depends(get_current_user)],
    llm_client: Annotated[GroqClient, Depends(get_groq_client)],
) -> ChatService:
    return ChatService(llm_client, session, current_user)


@router.post("", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    chat_service: Annotated[ChatService, Depends(get_chat_service)],
) -> ChatResponse:
    return await chat_service.handle_chat(payload)
