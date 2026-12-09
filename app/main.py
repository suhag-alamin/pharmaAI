from fastapi import FastAPI

from app.modules.auth.controllers import router as auth_router

app = FastAPI(title="PharmaAI")

app.include_router(auth_router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}
