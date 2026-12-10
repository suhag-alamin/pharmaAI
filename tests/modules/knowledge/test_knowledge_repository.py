from unittest.mock import AsyncMock, MagicMock

from sqlalchemy.dialects import postgresql

from app.modules.knowledge.repositories import (
    KnowledgeRepository,
    build_similarity_query,
)


def compile_query(threshold: float, limit: int) -> str:
    statement = build_similarity_query([0.1, 0.2], limit=limit, threshold=threshold)
    return str(
        statement.compile(
            dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
        )
    )


def test_query_uses_cosine_distance_operator_with_threshold_and_limit() -> None:
    compiled_query = compile_query(threshold=0.3, limit=5)

    assert "<=>" in compiled_query
    assert "<= 0.7" in compiled_query
    assert "ORDER BY" in compiled_query
    assert "LIMIT 5" in compiled_query


async def test_search_similar_returns_scalar_results() -> None:
    session = MagicMock()
    execute_result = MagicMock()
    execute_result.scalars.return_value.all.return_value = ["chunk"]
    session.execute = AsyncMock(return_value=execute_result)

    results = await KnowledgeRepository(session).search_similar([0.1, 0.2])

    assert results == ["chunk"]


async def test_insert_chunks_commits_once() -> None:
    session = MagicMock()
    session.commit = AsyncMock()
    chunk = {"content": "text", "source": "a.md", "chunk_index": 0, "embedding": [0.1] * 384}

    await KnowledgeRepository(session).insert_chunks([chunk])

    session.add_all.assert_called_once()
    session.commit.assert_awaited_once()


async def test_delete_by_source_does_not_commit() -> None:
    session = MagicMock()
    session.execute = AsyncMock()
    session.commit = AsyncMock()

    await KnowledgeRepository(session).delete_by_source("a.md")

    session.execute.assert_awaited_once()
    session.commit.assert_not_awaited()
