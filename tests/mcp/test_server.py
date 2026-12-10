import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.integrations.llm.prompts import PHARMACY_SYSTEM_PROMPT
from app.main import app
from app.mcp import server


def make_medicine(name: str = "Napa") -> SimpleNamespace:
    now = datetime.now(UTC)
    return SimpleNamespace(
        id=uuid4(),
        name=name,
        generic_name="Paracetamol",
        category="painkiller",
        manufacturer="Beximco",
        price=Decimal("2.50"),
        stock_quantity=10,
        expiry_date=date.today() + timedelta(days=10),
        requires_prescription=False,
        created_at=now,
        updated_at=now,
    )


def patch_session() -> patch:
    session_context = MagicMock()
    session_context.__aenter__ = AsyncMock(return_value=AsyncMock())
    session_context.__aexit__ = AsyncMock(return_value=False)
    return patch.object(server, "async_session_factory", MagicMock(return_value=session_context))


def patch_medicines(medicines: list) -> patch:
    return patch(
        "app.integrations.llm.tools.MedicineRepository.get_all", AsyncMock(return_value=medicines)
    )


async def test_registers_expected_tools_resource_and_prompt() -> None:
    tool_names = {tool.name for tool in (await server.mcp_server.list_tools())}
    prompt_names = {prompt.name for prompt in (await server.mcp_server.list_prompts())}
    resource_uris = {str(resource.uri) for resource in (await server.mcp_server.list_resources())}

    assert tool_names == {"check_stock", "get_expiring_medicines"}
    assert prompt_names == {"pharmacy-assistant"}
    assert resource_uris == {"pharmacy://medicines/catalog"}


async def test_check_stock_returns_matching_medicines() -> None:
    with patch_session(), patch_medicines([make_medicine("Napa")]):
        result = await server.check_stock("napa")

    assert result["found"] is True
    assert result["medicines"][0]["name"] == "Napa"


async def test_get_expiring_medicines_lists_expiring_stock() -> None:
    with patch_session(), patch_medicines([make_medicine("Napa")]):
        result = await server.get_expiring_medicines(30)

    assert [entry["name"] for entry in result["expiring"]] == ["Napa"]


async def test_catalog_resource_returns_json_list() -> None:
    with patch_session(), patch(
        "app.mcp.server.MedicineRepository.get_all", AsyncMock(return_value=[make_medicine("Napa")])
    ):
        catalog = json.loads(await server.medicine_catalog())

    assert catalog[0]["name"] == "Napa"
    assert catalog[0]["price"] == "2.50"


def test_prompt_returns_system_prompt() -> None:
    assert server.pharmacy_assistant() == PHARMACY_SYSTEM_PROMPT


def test_mcp_app_is_mounted() -> None:
    assert any(getattr(route, "path", None) == "/mcp" for route in app.routes)
