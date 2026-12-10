from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    groq_api_key: str
    jwt_secret: str
    jwt_expiry_minutes: int = 1440
    embedding_model: str = "all-MiniLM-L6-v2"
    groq_model: str = "openai/gpt-oss-120b"
    chat_max_tool_rounds: int = 5
    fastembed_cache_path: str | None = None
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.3
    mcp_allowed_hosts: list[str] = []


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
