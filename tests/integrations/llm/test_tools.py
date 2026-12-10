from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from app.exceptions import ConflictError
from app.integrations.llm.tools import execute_tool, parse_tool_arguments

USER = SimpleNamespace(id=uuid4())


def make_medicine(name: str, expiry_offset_days: int = 100, stock: int = 10) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid4(),
        name=name,
        generic_name="Paracetamol",
        stock_quantity=stock,
        price=Decimal("2.50"),
        expiry_date=date.today() + timedelta(days=expiry_offset_days),
    )


def patch_medicine_search(medicines: list) -> patch:
    return patch(
        "app.integrations.llm.tools.MedicineRepository.get_all", AsyncMock(return_value=medicines)
    )


async def test_unknown_tool_returns_error() -> None:
    result = await execute_tool("nope", {}, AsyncMock(), USER)

    assert "Unknown tool" in result["error"]


async def test_invalid_arguments_return_error() -> None:
    result = await execute_tool("record_sale", {"medicine_name": "Napa", "quantity": 0}, AsyncMock(), USER)

    assert "Invalid arguments" in result["error"]


async def test_check_stock_returns_matches() -> None:
    with patch_medicine_search([make_medicine("Napa")]):
        result = await execute_tool("check_stock", {"medicine_name": "napa"}, AsyncMock(), USER)

    assert result["found"] is True
    assert result["medicines"][0]["name"] == "Napa"
    assert result["medicines"][0]["price"] == "2.50"


async def test_check_stock_reports_no_match() -> None:
    with patch_medicine_search([]):
        result = await execute_tool("check_stock", {"medicine_name": "xyz"}, AsyncMock(), USER)

    assert result["found"] is False


async def test_expiring_soon_splits_expired_and_upcoming() -> None:
    medicines = [make_medicine("Soon", 5), make_medicine("Past", -3)]
    with patch_medicine_search(medicines):
        result = await execute_tool("get_expiring_soon", {"days": 30}, AsyncMock(), USER)

    assert [item["name"] for item in result["expiring"]] == ["Soon"]
    assert [item["name"] for item in result["already_expired"]] == ["Past"]


async def test_record_sale_with_ambiguous_match_lists_candidates() -> None:
    with patch_medicine_search([make_medicine("Napa Extra"), make_medicine("Napa Rapid")]):
        result = await execute_tool(
            "record_sale", {"medicine_name": "Napa", "quantity": 1}, AsyncMock(), USER
        )

    assert result["candidates"] == ["Napa Extra", "Napa Rapid"]


async def test_record_sale_with_no_match_returns_error() -> None:
    with patch_medicine_search([]):
        result = await execute_tool(
            "record_sale", {"medicine_name": "Napa", "quantity": 1}, AsyncMock(), USER
        )

    assert "No medicine" in result["error"]


async def test_record_sale_success() -> None:
    medicine = make_medicine("Napa")
    sale_response = SimpleNamespace(
        medicine_name="Napa",
        quantity=2,
        total_price=Decimal("5.00"),
        customer_name=None,
        sold_at=SimpleNamespace(isoformat=lambda: "2026-12-10T10:00:00"),
    )
    with patch_medicine_search([medicine]), patch(
        "app.integrations.llm.tools.SaleService.record_sale", AsyncMock(return_value=sale_response)
    ):
        result = await execute_tool(
            "record_sale", {"medicine_name": "Napa", "quantity": 2}, AsyncMock(), USER
        )

    assert result["success"] is True
    assert result["total_price"] == "5.00"


async def test_record_sale_domain_error_is_returned_to_model() -> None:
    with patch_medicine_search([make_medicine("Napa")]), patch(
        "app.integrations.llm.tools.SaleService.record_sale",
        AsyncMock(side_effect=ConflictError("Not enough stock")),
    ):
        result = await execute_tool(
            "record_sale", {"medicine_name": "Napa", "quantity": 99}, AsyncMock(), USER
        )

    assert result == {"error": "Not enough stock"}


def test_parse_tool_arguments_handles_bad_input() -> None:
    assert parse_tool_arguments(None) == {}
    assert parse_tool_arguments('{"a": 1}') == {"a": 1}
    assert parse_tool_arguments("oops") is None
    assert parse_tool_arguments("[1]") is None
