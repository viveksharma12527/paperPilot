import hashlib
from pathlib import Path

import psycopg

from paperpilot.chunk import split_pages
from paperpilot.embed import embed_passages
from paperpilot.parse import read_pages
from paperpilot.store import find_paper, save_paper


def add_paper(conn: psycopg.Connection, path: Path) -> int:
    """Return the paper's id, reading and saving the PDF only the first time."""
    file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    paper_id = find_paper(conn, file_hash)
    if paper_id is not None:
        return paper_id
    chunks = split_pages(read_pages(path))
    vectors = embed_passages([chunk.text for chunk in chunks])
    return save_paper(conn, path.stem, file_hash, chunks, vectors)
