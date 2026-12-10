import json
from typing import Any

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.applications import Starlette

from app.config import settings
from app.database import async_session_factory
from app.integrations.llm.prompts import PHARMACY_SYSTEM_PROMPT
from app.integrations.llm.tools import DEFAULT_EXPIRY_WINDOW_DAYS, execute_tool
from app.modules.medicines.repositories import MedicineRepository
from app.modules.medicines.schemas import MedicineListParams, MedicineResponse
from app.modules.medicines.services import MedicineService

LOCAL_HOSTS = ["127.0.0.1:*", "localhost:*", "[::1]:*"]
LOCAL_ORIGINS = ["http://127.0.0.1:*", "http://localhost:*", "http://[::1]:*"]

mcp_server = MCPServer(
    "pharma-ai",
    instructions="Read-only access to a pharmacy's medicine stock, expiry dates and catalog.",
)


@mcp_server.tool()
async def check_stock(medicine_name: str) -> dict[str, Any]:
    """Look up current stock, price and expiry date for a medicine by brand or generic name."""
    async with async_session_factory() as session:
        return await execute_tool("check_stock", {"medicine_name": medicine_name}, session, None)


@mcp_server.tool()
async def get_expiring_medicines(days: int = DEFAULT_EXPIRY_WINDOW_DAYS) -> dict[str, Any]:
    """List medicines expiring within the next N days, plus any already expired."""
    async with async_session_factory() as session:
        return await execute_tool("get_expiring_soon", {"days": days}, session, None)


@mcp_server.resource("pharmacy://medicines/catalog", mime_type="application/json")
async def medicine_catalog() -> str:
    async with async_session_factory() as session:
        medicine_records = await MedicineService(MedicineRepository(session)).list_medicines(
            MedicineListParams()
        )
    catalog = [
        MedicineResponse.model_validate(record).model_dump(mode="json") for record in medicine_records
    ]
    return json.dumps(catalog)


@mcp_server.prompt(name="pharmacy-assistant")
def pharmacy_assistant() -> str:
    return PHARMACY_SYSTEM_PROMPT


def build_sse_app() -> Starlette:
    transport_security = TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=[*LOCAL_HOSTS, *settings.mcp_allowed_hosts],
        allowed_origins=LOCAL_ORIGINS,
    )
    return mcp_server.sse_app(transport_security=transport_security)


if __name__ == "__main__":
    mcp_server.run("stdio")
