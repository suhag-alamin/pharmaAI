from fastapi import FastAPI

from app.exception_handlers import register_exception_handlers
from app.modules.auth.controllers import router as auth_router

app = FastAPI(title="PharmaAI")

register_exception_handlers(app)

app.include_router(auth_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
