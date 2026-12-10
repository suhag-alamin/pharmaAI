import asyncio
from pathlib import Path

from app.config import settings
from app.exceptions import NotFoundError
from app.integrations.embeddings.client import EmbeddingClient
from app.modules.knowledge.chunking import split_into_chunks
from app.modules.knowledge.models import KnowledgeChunk
from app.modules.knowledge.repositories import KnowledgeRepository

MARKDOWN_PATTERN = "*.md"


class KnowledgeService:
    def __init__(self, repository: KnowledgeRepository, embedding_client: EmbeddingClient) -> None:
        self._repository = repository
        self._embedding_client = embedding_client

    async def ingest_file(self, filepath: Path) -> int:
        if not filepath.is_file():
            raise NotFoundError(f"The file {filepath.name} could not be found.")

        chunk_texts = split_into_chunks(filepath.read_text(encoding="utf-8"))
        embeddings = await asyncio.to_thread(self._embedding_client.embed_batch, chunk_texts)
        chunk_records = [
            {
                "content": chunk_text,
                "source": filepath.name,
                "chunk_index": chunk_index,
                "embedding": embedding,
            }
            for chunk_index, (chunk_text, embedding) in enumerate(zip(chunk_texts, embeddings))
        ]

        await self._repository.delete_by_source(filepath.name)
        await self._repository.insert_chunks(chunk_records)
        return len(chunk_records)

    async def ingest_directory(self, dirpath: Path) -> dict[str, int]:
        if not dirpath.is_dir():
            raise NotFoundError(f"The folder {dirpath} could not be found.")

        markdown_files = sorted(dirpath.glob(MARKDOWN_PATTERN))
        if not markdown_files:
            raise NotFoundError(f"No markdown files were found in {dirpath}.")

        return {
            markdown_file.name: await self.ingest_file(markdown_file)
            for markdown_file in markdown_files
        }

    async def search(self, query: str) -> list[KnowledgeChunk]:
        cleaned_query = query.strip()
        if not cleaned_query:
            return []
        query_embedding = await asyncio.to_thread(self._embedding_client.embed, cleaned_query)
        return await self._repository.search_similar(
            query_embedding,
            limit=settings.rag_top_k,
            threshold=settings.rag_similarity_threshold,
        )
