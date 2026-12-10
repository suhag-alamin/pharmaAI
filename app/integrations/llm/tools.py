import json
from collections.abc import Awaitable, Callable
from datetime import date, timedelta
from typing import Any

from pydantic import BaseModel, Field, ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.exceptions import AppError
from app.modules.auth.models import User
from app.modules.medicines.models import Medicine
from app.modules.medicines.repositories import MedicineRepository
from app.modules.medicines.schemas import MedicineListParams
from app.modules.sales.repositories import SaleRepository
from app.modules.sales.schemas import SaleCreate
from app.modules.sales.services import SaleService

MAX_STOCK_RESULTS = 10
MAX_EXPIRING_RESULTS = 50
MAX_EXPIRY_WINDOW_DAYS = 365
DEFAULT_EXPIRY_WINDOW_DAYS = 30

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "check_stock",
            "description": "Look up current stock, price and expiry for a medicine by brand or generic name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "medicine_name": {
                        "type": "string",
                        "description": "Brand or generic name, e.g. Napa or Paracetamol",
                    }
                },
                "required": ["medicine_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_expiring_soon",
            "description": "List medicines that expire within the given number of days.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {
                        "type": "integer",
                        "description": "Look-ahead window in days (default 30)",
                        "default": DEFAULT_EXPIRY_WINDOW_DAYS,
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_sale",
            "description": "Record a sale of a medicine and reduce its stock.",
            "parameters": {
                "type": "object",
                "properties": {
                    "medicine_name": {"type": "string"},
                    "quantity": {"type": "integer", "description": "Units sold, at least 1"},
                    "customer_name": {"type": "string", "description": "Optional customer name"},
                },
                "required": ["medicine_name", "quantity"],
            },
        },
    },
]


class CheckStockArguments(BaseModel):
    medicine_name: str = Field(min_length=1, max_length=255)


class ExpiringSoonArguments(BaseModel):
    days: int = Field(default=DEFAULT_EXPIRY_WINDOW_DAYS, ge=1, le=MAX_EXPIRY_WINDOW_DAYS)


class RecordSaleArguments(BaseModel):
    medicine_name: str = Field(min_length=1, max_length=255)
    quantity: int = Field(gt=0)
    customer_name: str | None = Field(default=None, max_length=255)


def _describe_medicine(medicine_record: Medicine) -> dict[str, Any]:
    return {
        "name": medicine_record.name,
        "generic_name": medicine_record.generic_name,
        "stock_quantity": medicine_record.stock_quantity,
        "price": str(medicine_record.price),
        "expiry_date": medicine_record.expiry_date.isoformat(),
    }


async def _check_stock(
    arguments: dict[str, Any], session: AsyncSession, current_user: User | None
) -> dict[str, Any]:
    parsed_arguments = CheckStockArguments(**arguments)
    matching_medicines = await MedicineRepository(session).get_all(
        MedicineListParams(search=parsed_arguments.medicine_name)
    )
    if not matching_medicines:
        return {"found": False, "message": f"No medicine matching '{parsed_arguments.medicine_name}' is in stock records."}
    return {
        "found": True,
        "medicines": [_describe_medicine(record) for record in matching_medicines[:MAX_STOCK_RESULTS]],
    }


async def _get_expiring_soon(
    arguments: dict[str, Any], session: AsyncSession, current_user: User | None
) -> dict[str, Any]:
    parsed_arguments = ExpiringSoonArguments(**arguments)
    today = date.today()
    cutoff_date = today + timedelta(days=parsed_arguments.days)
    candidate_medicines = await MedicineRepository(session).get_all(
        MedicineListParams(expiry_before=cutoff_date + timedelta(days=1))
    )
    expiring_medicines = [
        record for record in candidate_medicines if today <= record.expiry_date <= cutoff_date
    ]
    already_expired = [record for record in candidate_medicines if record.expiry_date < today]
    return {
        "window_days": parsed_arguments.days,
        "expiring": [_describe_medicine(record) for record in expiring_medicines[:MAX_EXPIRING_RESULTS]],
        "already_expired": [_describe_medicine(record) for record in already_expired[:MAX_EXPIRING_RESULTS]],
    }


def _pick_single_medicine(
    medicine_name: str, matching_medicines: list[Medicine]
) -> Medicine | None:
    if len(matching_medicines) == 1:
        return matching_medicines[0]
    exact_matches = [
        record for record in matching_medicines if record.name.lower() == medicine_name.lower()
    ]
    return exact_matches[0] if len(exact_matches) == 1 else None


async def _record_sale(
    arguments: dict[str, Any], session: AsyncSession, current_user: User | None
) -> dict[str, Any]:
    if current_user is None:
        return {"error": "Recording a sale requires a signed-in user."}
    parsed_arguments = RecordSaleArguments(**arguments)
    matching_medicines = await MedicineRepository(session).get_all(
        MedicineListParams(search=parsed_arguments.medicine_name)
    )
    if not matching_medicines:
        return {"error": f"No medicine matching '{parsed_arguments.medicine_name}' was found."}

    selected_medicine = _pick_single_medicine(parsed_arguments.medicine_name, matching_medicines)
    if selected_medicine is None:
        candidate_names = [record.name for record in matching_medicines[:MAX_STOCK_RESULTS]]
        return {
            "error": "More than one medicine matches. Ask which one is meant.",
            "candidates": candidate_names,
        }

    sale_response = await SaleService(SaleRepository(session)).record_sale(
        SaleCreate(
            medicine_id=selected_medicine.id,
            quantity=parsed_arguments.quantity,
            customer_name=parsed_arguments.customer_name,
        ),
        current_user,
    )
    return {
        "success": True,
        "medicine_name": sale_response.medicine_name,
        "quantity": sale_response.quantity,
        "total_price": str(sale_response.total_price),
        "customer_name": sale_response.customer_name,
        "sold_at": sale_response.sold_at.isoformat(),
    }


ToolHandler = Callable[[dict[str, Any], AsyncSession, User | None], Awaitable[dict[str, Any]]]

TOOL_HANDLERS: dict[str, ToolHandler] = {
    "check_stock": _check_stock,
    "get_expiring_soon": _get_expiring_soon,
    "record_sale": _record_sale,
}


async def execute_tool(
    tool_name: str,
    arguments: dict[str, Any],
    session: AsyncSession,
    current_user: User | None,
) -> dict[str, Any]:
    handler = TOOL_HANDLERS.get(tool_name)
    if handler is None:
        return {"error": f"Unknown tool '{tool_name}'."}
    try:
        return await handler(arguments, session, current_user)
    except ValidationError as error:
        return {"error": f"Invalid arguments: {_summarize_validation_error(error)}"}
    except AppError as error:
        return {"error": error.detail}


def _summarize_validation_error(error: ValidationError) -> str:
    return "; ".join(
        f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}" for item in error.errors()
    )


def parse_tool_arguments(raw_arguments: str | None) -> dict[str, Any] | None:
    if not raw_arguments:
        return {}
    try:
        parsed_arguments = json.loads(raw_arguments)
    except json.JSONDecodeError:
        return None
    return parsed_arguments if isinstance(parsed_arguments, dict) else None
