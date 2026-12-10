import asyncio
import sys
from pathlib import Path

from app.database import async_session_factory, engine
from app.exceptions import AppError
from app.integrations.embeddings.client import EmbeddingClient
from app.modules.knowledge.repositories import KnowledgeRepository
from app.modules.knowledge.services import KnowledgeService

DEFAULT_KNOWLEDGE_DIRECTORY = Path(__file__).resolve().parent.parent / "data" / "knowledge"


async def run_ingestion(directory: Path) -> dict[str, int]:
    try:
        async with async_session_factory() as session:
            service = KnowledgeService(KnowledgeRepository(session), EmbeddingClient())
            return await service.ingest_directory(directory)
    finally:
        await engine.dispose()


def main() -> None:
    directory = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_KNOWLEDGE_DIRECTORY
    try:
        chunk_counts = asyncio.run(run_ingestion(directory))
    except AppError as error:
        sys.exit(error.detail)

    for filename, chunk_count in chunk_counts.items():
        print(f"{filename}: {chunk_count} chunks")


if __name__ == "__main__":
    main()
