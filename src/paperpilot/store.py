import psycopg
from psycopg.rows import class_row

from paperpilot.models import Chunk

# 384 is the vector size of BGE-small. No vector index: comparing every chunk is exact.
SCHEMA = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE IF NOT EXISTS papers (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL,
    file_hash text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS chunks (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    paper_id bigint NOT NULL REFERENCES papers ON DELETE CASCADE,
    page integer NOT NULL,
    position integer NOT NULL,
    text text NOT NULL,
    embedding vector(384) NOT NULL,
    UNIQUE (paper_id, position)
);
"""


def connect(url: str) -> psycopg.Connection:
    # Without autocommit, a read would open a transaction and later saves would never commit.
    conn = psycopg.connect(
        url,
        autocommit=True,
        connect_timeout=5,
        options="-c statement_timeout=30000 -c client_min_messages=warning",
    )
    conn.execute(SCHEMA)
    return conn


def find_paper(conn: psycopg.Connection, file_hash: str) -> int | None:
    row = conn.execute("SELECT id FROM papers WHERE file_hash = %s", (file_hash,)).fetchone()
    return row[0] if row else None


def save_paper(
    conn: psycopg.Connection,
    title: str,
    file_hash: str,
    chunks: list[Chunk],
    vectors: list[list[float]],
) -> int:
    """Save the paper and all its chunks, or nothing if any part fails."""
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            "INSERT INTO papers (title, file_hash) VALUES (%s, %s) RETURNING id",
            (title, file_hash),
        )
        paper_id = cur.fetchone()[0]
        cur.executemany(
            "INSERT INTO chunks (paper_id, page, position, text, embedding)"
            " VALUES (%s, %s, %s, %s, %s::vector)",
            [
                # PostgreSQL text can't hold NUL characters, and some PDFs contain them.
                (paper_id, chunk.page, chunk.id, chunk.text.replace("\x00", ""), str(vector))
                for chunk, vector in zip(chunks, vectors, strict=True)
            ],
        )
    return paper_id


def closest_chunks(
    conn: psycopg.Connection, paper_id: int, vector: list[float], top_k: int
) -> list[Chunk]:
    with conn.cursor(row_factory=class_row(Chunk)) as cur:
        return cur.execute(
            "SELECT id, page, text FROM chunks WHERE paper_id = %s"
            " ORDER BY embedding <=> %s::vector, position LIMIT %s",  # <=> is cosine distance
            (paper_id, str(vector), top_k),
        ).fetchall()
