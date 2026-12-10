import itertools

import pytest

from app.modules.knowledge.chunking import split_into_chunks


def test_empty_text_gives_no_chunks() -> None:
    assert split_into_chunks("  \n\n ") == []


def test_short_text_is_a_single_chunk() -> None:
    assert split_into_chunks("One paragraph.") == ["One paragraph."]


def test_chunks_respect_size_limit() -> None:
    text = "\n\n".join(f"Paragraph {index} " + "word " * 40 for index in range(12))

    chunks = split_into_chunks(text, chunk_size=300, overlap=60)

    assert len(chunks) > 1
    assert all(len(chunk) <= 300 for chunk in chunks)


def test_consecutive_chunks_overlap() -> None:
    text = "\n\n".join(f"Sentence number {index} about medicine storage." for index in range(30))

    chunks = split_into_chunks(text, chunk_size=200, overlap=50)

    for previous_chunk, next_chunk in itertools.pairwise(chunks):
        overlap_words = previous_chunk.split()[-2:]
        assert " ".join(overlap_words) in next_chunk


def test_oversized_paragraph_is_split_on_words() -> None:
    chunks = split_into_chunks("word " * 400, chunk_size=200, overlap=40)

    assert len(chunks) > 1
    assert all(len(chunk) <= 200 for chunk in chunks)


def test_rejects_overlap_not_smaller_than_chunk_size() -> None:
    with pytest.raises(ValueError):
        split_into_chunks("text", chunk_size=100, overlap=100)
