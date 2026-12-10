from sqlalchemy import Select, delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.knowledge.models import KnowledgeChunk

DEFAULT_SEARCH_LIMIT = 5
DEFAULT_SIMILARITY_THRESHOLD = 0.3


def build_similarity_query(
    embedding: list[float], limit: int, threshold: float
) -> Select[tuple[KnowledgeChunk]]:
    cosine_distance = KnowledgeChunk.embedding.cosine_distance(embedding)
    return (
        select(KnowledgeChunk)
        .where(cosine_distance <= 1 - threshold)
        .order_by(cosine_distance)
        .limit(limit)
    )


class KnowledgeRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def delete_by_source(self, source: str) -> None:
        # Not committed here so a failed insert rolls the delete back too.
        await self.session.execute(delete(KnowledgeChunk).where(KnowledgeChunk.source == source))

    async def insert_chunks(self, chunks: list[dict]) -> None:
        self.session.add_all([KnowledgeChunk(**chunk) for chunk in chunks])
        await self.session.commit()

    async def search_similar(
        self,
        embedding: list[float],
        limit: int = DEFAULT_SEARCH_LIMIT,
        threshold: float = DEFAULT_SIMILARITY_THRESHOLD,
    ) -> list[KnowledgeChunk]:
        result = await self.session.execute(build_similarity_query(embedding, limit, threshold))
        return list(result.scalars().all())
