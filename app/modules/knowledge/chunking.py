import re

DEFAULT_CHUNK_SIZE = 500
DEFAULT_OVERLAP = 100
PARAGRAPH_SEPARATOR = "\n\n"


def split_into_chunks(
    text: str, chunk_size: int = DEFAULT_CHUNK_SIZE, overlap: int = DEFAULT_OVERLAP
) -> list[str]:
    if overlap >= chunk_size:
        raise ValueError("overlap must be smaller than chunk_size")

    max_piece_length = chunk_size - overlap - len(PARAGRAPH_SEPARATOR)
    paragraphs = [part.strip() for part in re.split(r"\n\s*\n", text) if part.strip()]
    pieces = [piece for paragraph in paragraphs for piece in _split_long_text(paragraph, max_piece_length)]

    chunks: list[str] = []
    current_chunk = ""
    for piece in pieces:
        candidate = f"{current_chunk}{PARAGRAPH_SEPARATOR}{piece}" if current_chunk else piece
        if len(candidate) <= chunk_size:
            current_chunk = candidate
            continue
        chunks.append(current_chunk)
        current_chunk = f"{_overlap_tail(current_chunk, overlap)}{PARAGRAPH_SEPARATOR}{piece}"

    if current_chunk:
        chunks.append(current_chunk)
    return chunks


def _split_long_text(text: str, max_length: int) -> list[str]:
    if len(text) <= max_length:
        return [text]

    pieces: list[str] = []
    current_piece = ""
    for word in text.split():
        candidate = f"{current_piece} {word}" if current_piece else word
        if len(candidate) <= max_length:
            current_piece = candidate
            continue
        if current_piece:
            pieces.append(current_piece)
        current_piece = word[:max_length]
    if current_piece:
        pieces.append(current_piece)
    return pieces


def _overlap_tail(text: str, overlap: int) -> str:
    tail = text[-overlap:]
    first_space = tail.find(" ")
    return tail[first_space + 1 :] if first_space != -1 else tail
