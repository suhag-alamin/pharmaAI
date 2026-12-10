import logging
from typing import Any

from groq import APIConnectionError, APIError, AsyncGroq

from app.config import settings
from app.exceptions import ServiceUnavailableError

logger = logging.getLogger(__name__)


class GroqClient:
    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._client = AsyncGroq(api_key=api_key or settings.groq_api_key)
        self._model = model or settings.groq_model

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
    ) -> Any:
        request_options: dict[str, Any] = {"model": self._model, "messages": messages}
        if tools:
            request_options["tools"] = tools
            request_options["tool_choice"] = "auto"

        try:
            completion = await self._client.chat.completions.create(**request_options)
        except (APIConnectionError, APIError):
            logger.exception("Groq chat completion failed")
            raise ServiceUnavailableError(
                "The assistant is unavailable right now. Please try again shortly."
            ) from None
        return completion.choices[0].message
