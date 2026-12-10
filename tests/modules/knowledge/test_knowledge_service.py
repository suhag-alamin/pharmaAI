from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.exceptions import NotFoundError
from app.modules.knowledge.services import KnowledgeService


def build_service() -> tuple[KnowledgeService, MagicMock, MagicMock]:
    repository = MagicMock()
    repository.delete_by_source = AsyncMock()
    repository.insert_chunks = AsyncMock()
    repository.search_similar = AsyncMock(return_value=["chunk"])
    embedding_client = MagicMock()
    embedding_client.embed_batch.side_effect = lambda texts: [[0.5] * 3 for _ in texts]
    embedding_client.embed.return_value = [0.5] * 3
    return KnowledgeService(repository, embedding_client), repository, embedding_client


async def test_ingest_file_replaces_existing_chunks(tmp_path: Path) -> None:
    service, repository, _ = build_service()
    markdown_file = tmp_path / "storage.md"
    markdown_file.write_text("First paragraph.\n\nSecond paragraph.", encoding="utf-8")

    chunk_count = await service.ingest_file(markdown_file)

    assert chunk_count == 1
    repository.delete_by_source.assert_awaited_once_with("storage.md")
    inserted_chunks = repository.insert_chunks.await_args.args[0]
    assert inserted_chunks[0]["source"] == "storage.md"
    assert inserted_chunks[0]["chunk_index"] == 0
    assert inserted_chunks[0]["embedding"] == [0.5] * 3


async def test_ingest_file_missing_raises_not_found(tmp_path: Path) -> None:
    service, _, _ = build_service()

    with pytest.raises(NotFoundError):
        await service.ingest_file(tmp_path / "missing.md")


async def test_ingest_directory_only_reads_markdown_files(tmp_path: Path) -> None:
    service, _, _ = build_service()
    (tmp_path / "b.md").write_text("Beta", encoding="utf-8")
    (tmp_path / "a.md").write_text("Alpha", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("Ignored", encoding="utf-8")

    chunk_counts = await service.ingest_directory(tmp_path)

    assert list(chunk_counts) == ["a.md", "b.md"]


async def test_ingest_directory_errors_when_empty_or_missing(tmp_path: Path) -> None:
    service, _, _ = build_service()

    with pytest.raises(NotFoundError):
        await service.ingest_directory(tmp_path)
    with pytest.raises(NotFoundError):
        await service.ingest_directory(tmp_path / "nope")


async def test_search_embeds_query_then_searches() -> None:
    service, repository, embedding_client = build_service()

    results = await service.search("  warfarin and ibuprofen ")

    assert results == ["chunk"]
    embedding_client.embed.assert_called_once_with("warfarin and ibuprofen")
    assert repository.search_similar.await_args.args[0] == [0.5] * 3


async def test_search_with_blank_query_skips_embedding() -> None:
    service, repository, embedding_client = build_service()

    assert await service.search("   ") == []
    embedding_client.embed.assert_not_called()
    repository.search_similar.assert_not_awaited()
