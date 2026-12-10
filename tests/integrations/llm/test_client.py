from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest
from groq import APIConnectionError

from app.exceptions import ServiceUnavailableError
from app.integrations.llm.client import GroqClient


def make_client(create_mock: AsyncMock) -> GroqClient:
    client = GroqClient(api_key="test-key", model="test-model")
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_mock)))
    return client


async def test_returns_first_choice_message_and_sends_tools() -> None:
    completion = SimpleNamespace(choices=[SimpleNamespace(message="hello")])
    create_mock = AsyncMock(return_value=completion)

    message = await make_client(create_mock).chat([{"role": "user", "content": "hi"}], tools=[{"x": 1}])

    assert message == "hello"
    options = create_mock.await_args.kwargs
    assert options["model"] == "test-model"
    assert options["tool_choice"] == "auto"


async def test_omits_tool_options_without_tools() -> None:
    completion = SimpleNamespace(choices=[SimpleNamespace(message="hello")])
    create_mock = AsyncMock(return_value=completion)

    await make_client(create_mock).chat([{"role": "user", "content": "hi"}])

    assert "tools" not in create_mock.await_args.kwargs


async def test_maps_provider_failure_to_service_unavailable() -> None:
    failure = APIConnectionError(request=httpx.Request("POST", "https://api.groq.com"))
    create_mock = AsyncMock(side_effect=failure)

    with pytest.raises(ServiceUnavailableError):
        await make_client(create_mock).chat([{"role": "user", "content": "hi"}])
