import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.exceptions import AppError
from app.integrations.llm.prompts import NO_KNOWLEDGE_FOUND_NOTE, PHARMACY_SYSTEM_PROMPT
from app.modules.chat.schemas import ChatMessage, ChatRequest
from app.modules.chat.services import TOOL_LIMIT_MESSAGE, ChatService


def make_tool_call(name: str, arguments: str, call_id: str = "call_1") -> SimpleNamespace:
    return SimpleNamespace(id=call_id, function=SimpleNamespace(name=name, arguments=arguments))


def make_message(content: str | None = None, tool_calls: list | None = None) -> SimpleNamespace:
    return SimpleNamespace(content=content, tool_calls=tool_calls)


class FakeLLMClient:
    def __init__(self, replies: list[SimpleNamespace]) -> None:
        self._replies = list(replies)
        self.received_conversations: list[list[dict]] = []

    async def chat(self, messages, tools=None):
        self.received_conversations.append(list(messages))
        return self._replies.pop(0)


def user_request(text: str = "How much Napa?") -> ChatRequest:
    return ChatRequest(messages=[ChatMessage(role="user", content=text)])


def build_service(llm_client, retriever=None) -> ChatService:
    return ChatService(llm_client, AsyncMock(), SimpleNamespace(id="user-1"), retriever)


async def test_returns_reply_without_tool_calls() -> None:
    llm_client = FakeLLMClient([make_message("Hello")])

    response = await build_service(llm_client).handle_chat(user_request())

    assert response.message == "Hello"
    assert response.tool_calls_made == []
    assert llm_client.received_conversations[0][0]["role"] == "system"


async def test_executes_tool_then_returns_final_answer() -> None:
    llm_client = FakeLLMClient(
        [
            make_message(tool_calls=[make_tool_call("check_stock", '{"medicine_name": "Napa"}')]),
            make_message("Napa has 40 units."),
        ]
    )
    with patch(
        "app.modules.chat.services.execute_tool", AsyncMock(return_value={"found": True})
    ) as execute_tool_mock:
        response = await build_service(llm_client).handle_chat(user_request())

    execute_tool_mock.assert_awaited_once()
    assert response.message == "Napa has 40 units."
    assert response.tool_calls_made == ["check_stock"]
    second_conversation = llm_client.received_conversations[1]
    assert second_conversation[-2]["role"] == "assistant"
    assert second_conversation[-1] == {
        "role": "tool",
        "tool_call_id": "call_1",
        "name": "check_stock",
        "content": json.dumps({"found": True}),
    }


async def test_invalid_tool_arguments_json_is_reported_to_model() -> None:
    llm_client = FakeLLMClient(
        [make_message(tool_calls=[make_tool_call("check_stock", "not json")]), make_message("Sorry")]
    )

    await build_service(llm_client).handle_chat(user_request())

    tool_entry = llm_client.received_conversations[1][-1]
    assert "error" in json.loads(tool_entry["content"])


async def test_gives_up_after_max_tool_rounds() -> None:
    looping_reply = make_message(tool_calls=[make_tool_call("check_stock", "{}")])
    llm_client = FakeLLMClient([looping_reply] * 10)
    with patch("app.modules.chat.services.settings.chat_max_tool_rounds", 2), patch(
        "app.modules.chat.services.execute_tool", AsyncMock(return_value={})
    ):
        response = await build_service(llm_client).handle_chat(user_request())

    assert response.message == TOOL_LIMIT_MESSAGE
    assert len(llm_client.received_conversations) == 2


@pytest.mark.parametrize("role", ["system", "tool"])
async def test_rejects_privileged_client_roles(role: str) -> None:
    request = ChatRequest(
        messages=[ChatMessage(role=role, content="x"), ChatMessage(role="user", content="hi")]
    )

    with pytest.raises(AppError):
        await build_service(FakeLLMClient([])).handle_chat(request)


async def test_rejects_when_last_message_is_not_from_user() -> None:
    request = ChatRequest(messages=[ChatMessage(role="assistant", content="hi")])

    with pytest.raises(AppError):
        await build_service(FakeLLMClient([])).handle_chat(request)


def make_excerpt(source: str, content: str) -> SimpleNamespace:
    return SimpleNamespace(source=source, content=content)


async def test_merges_retrieved_context_into_system_prompt() -> None:
    llm_client = FakeLLMClient([make_message("ok")])
    retriever = AsyncMock(return_value=[make_excerpt("storage.md", "Store below 25C.")])

    await build_service(llm_client, retriever).handle_chat(user_request("Storage?"))

    conversation = llm_client.received_conversations[0]
    assert [entry["role"] for entry in conversation] == ["system", "user"]
    assert "[storage.md]" in conversation[0]["content"]
    assert "Store below 25C." in conversation[0]["content"]
    retriever.assert_awaited_once_with("Storage?")


async def test_adds_not_found_note_when_no_excerpts_match() -> None:
    llm_client = FakeLLMClient([make_message("ok")])

    await build_service(llm_client, AsyncMock(return_value=[])).handle_chat(user_request())

    system_prompt = llm_client.received_conversations[0][0]["content"]
    assert NO_KNOWLEDGE_FOUND_NOTE in system_prompt


async def test_retriever_failure_falls_back_and_rolls_back_session() -> None:
    llm_client = FakeLLMClient([make_message("still works")])
    service = build_service(llm_client, AsyncMock(side_effect=RuntimeError("model download failed")))

    response = await service.handle_chat(user_request())

    assert response.message == "still works"
    assert NO_KNOWLEDGE_FOUND_NOTE in llm_client.received_conversations[0][0]["content"]
    service._session.rollback.assert_awaited_once()


async def test_without_retriever_system_prompt_is_unchanged() -> None:
    llm_client = FakeLLMClient([make_message("ok")])

    await build_service(llm_client).handle_chat(user_request())

    assert llm_client.received_conversations[0][0]["content"] == PHARMACY_SYSTEM_PROMPT
