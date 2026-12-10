from fastapi import FastAPI

from app.exception_handlers import register_exception_handlers
from app.mcp.server import build_sse_app
from app.modules.auth.controllers import router as auth_router
from app.modules.chat.controllers import router as chat_router
from app.modules.medicines.controllers import router as medicines_router
from app.modules.sales.controllers import router as sales_router

app = FastAPI(title="PharmaAI")

register_exception_handlers(app)

app.include_router(auth_router)
app.include_router(medicines_router)
app.include_router(sales_router)
app.include_router(chat_router)
app.mount("/mcp", build_sse_app())


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
