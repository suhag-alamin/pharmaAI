import json
import logging
from collections.abc import Awaitable, Callable, Sequence
from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.exceptions import AppError
from app.integrations.llm.prompts import (
    NO_KNOWLEDGE_FOUND_NOTE,
    PHARMACY_SYSTEM_PROMPT,
    build_knowledge_context,
)
from app.integrations.llm.tools import (
    TOOL_DEFINITIONS,
    execute_tool,
    parse_tool_arguments,
)
from app.modules.auth.models import User
from app.modules.chat.schemas import ChatRequest, ChatResponse

ALLOWED_CLIENT_ROLES = {"user", "assistant"}
TOOL_LIMIT_MESSAGE = (
    "I could not finish that request. Please try again with a simpler question."
)

logger = logging.getLogger(__name__)


class KnowledgeExcerpt(Protocol):
    source: str
    content: str


ContextRetriever = Callable[[str], Awaitable[Sequence[KnowledgeExcerpt]]]


class ChatClient(Protocol):
    async def chat(
        self, messages: list[dict[str, Any]], tools: list[dict[str, Any]] | None = None
    ) -> Any: ...


class ChatRequestError(AppError):
    status_code = 422


class ChatService:
    def __init__(
        self,
        llm_client: ChatClient,
        session: AsyncSession,
        current_user: User,
        context_retriever: ContextRetriever | None = None,
    ) -> None:
        self._llm_client = llm_client
        self._session = session
        self._current_user = current_user
        self._context_retriever = context_retriever

    async def handle_chat(self, request: ChatRequest) -> ChatResponse:
        conversation = await self._build_conversation(request)
        tool_names_called: list[str] = []

        for _ in range(settings.chat_max_tool_rounds):
            assistant_message = await self._llm_client.chat(conversation, TOOL_DEFINITIONS)
            tool_calls = getattr(assistant_message, "tool_calls", None)
            if not tool_calls:
                return ChatResponse(
                    message=assistant_message.content or "",
                    tool_calls_made=tool_names_called,
                )

            conversation = [*conversation, self._to_assistant_entry(assistant_message)]
            for tool_call in tool_calls:
                tool_names_called.append(tool_call.function.name)
                conversation = [*conversation, await self._run_tool_call(tool_call)]

        return ChatResponse(message=TOOL_LIMIT_MESSAGE, tool_calls_made=tool_names_called)

    async def _build_conversation(self, request: ChatRequest) -> list[dict[str, Any]]:
        disallowed_roles = {m.role for m in request.messages} - ALLOWED_CLIENT_ROLES
        if disallowed_roles:
            raise ChatRequestError("Only user and assistant messages can be sent.")
        if request.messages[-1].role != "user":
            raise ChatRequestError("The last message must be from the user.")

        system_prompt = await self._build_system_prompt(request.messages[-1].content)
        conversation: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        conversation.extend({"role": m.role, "content": m.content} for m in request.messages)
        return conversation

    async def _build_system_prompt(self, question: str) -> str:
        if self._context_retriever is None:
            return PHARMACY_SYSTEM_PROMPT

        knowledge_section = NO_KNOWLEDGE_FOUND_NOTE
        try:
            excerpts = await self._context_retriever(question)
        except Exception:
            logger.exception("Knowledge base lookup failed")
            await self._session.rollback()
        else:
            if excerpts:
                knowledge_section = build_knowledge_context(
                    [(excerpt.source, excerpt.content) for excerpt in excerpts]
                )
        return f"{PHARMACY_SYSTEM_PROMPT}\n{knowledge_section}"

    async def _run_tool_call(self, tool_call: Any) -> dict[str, Any]:
        arguments = parse_tool_arguments(tool_call.function.arguments)
        if arguments is None:
            tool_result: dict[str, Any] = {"error": "Tool arguments must be a JSON object."}
        else:
            tool_result = await execute_tool(
                tool_call.function.name, arguments, self._session, self._current_user
            )
        return {
            "role": "tool",
            "tool_call_id": tool_call.id,
            "name": tool_call.function.name,
            "content": json.dumps(tool_result),
        }

    @staticmethod
    def _to_assistant_entry(assistant_message: Any) -> dict[str, Any]:
        return {
            "role": "assistant",
            "content": assistant_message.content or "",
            "tool_calls": [
                {
                    "id": tool_call.id,
                    "type": "function",
                    "function": {
                        "name": tool_call.function.name,
                        "arguments": tool_call.function.arguments or "{}",
                    },
                }
                for tool_call in assistant_message.tool_calls
            ],
        }
