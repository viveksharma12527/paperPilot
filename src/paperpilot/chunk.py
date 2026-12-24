from paperpilot.models import Chunk, Page


def split_pages(pages: list[Page], size: int = 200, overlap: int = 40) -> list[Chunk]:
    """Split each page on its own, so every chunk has exactly one page number."""
    chunks: list[Chunk] = []
    for page in pages:
        words = page.text.split()
        if not words:
            continue
        for start in range(0, max(len(words) - overlap, 1), size - overlap):
            text = " ".join(words[start : start + size])
            chunks.append(Chunk(id=len(chunks), page=page.number, text=text))
    return chunks
