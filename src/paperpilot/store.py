import psycopg
from psycopg.rows import class_row

from paperpilot.models import Answer, Chunk, Citation, Claim, Conversation, Message, Paper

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
-- Added in A4, so databases made in A1 get it too. NFKC splits joined letters such as "ﬁ".
ALTER TABLE chunks ADD COLUMN IF NOT EXISTS text_search tsvector
    GENERATED ALWAYS AS (to_tsvector('english', normalize(text, NFKC))) STORED;
CREATE TABLE IF NOT EXISTS conversations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    title text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS messages (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id bigint NOT NULL REFERENCES conversations ON DELETE CASCADE,
    question text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
-- No "verified" column: citations.py checks the quote each time it is shown.
CREATE TABLE IF NOT EXISTS citations (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message_id bigint NOT NULL REFERENCES messages ON DELETE CASCADE,
    chunk_id bigint REFERENCES chunks ON DELETE SET NULL,
    claim text NOT NULL,
    quote text NOT NULL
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


def list_papers(conn: psycopg.Connection) -> list[Paper]:
    with conn.cursor(row_factory=class_row(Paper)) as cur:
        return cur.execute(
            "SELECT p.id, p.title, coalesce(left(c.text, 300), '') AS opening"
            " FROM papers p LEFT JOIN chunks c ON c.paper_id = p.id AND c.position = 0"
            " ORDER BY p.title, p.id"
        ).fetchall()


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
    conn: psycopg.Connection, paper_ids: list[int], vector: list[float], top_k: int
) -> list[Chunk]:
    with conn.cursor(row_factory=class_row(Chunk)) as cur:
        return cur.execute(
            "SELECT c.id, c.paper_id, p.title AS paper, c.page, c.text"
            " FROM chunks c JOIN papers p ON p.id = c.paper_id WHERE c.paper_id = ANY(%s)"
            " ORDER BY c.embedding <=> %s::vector, c.id LIMIT %s",  # <=> is cosine distance
            (paper_ids, str(vector), top_k),
        ).fetchall()


# BM25 (k1 = 1.2, b = 0.75): rare words count more, and long chunks get no advantage.
KEYWORD_SEARCH = """
WITH scope AS (
    SELECT id, paper_id, page, text, text_search, greatest(length(text_search), 1) AS words
    FROM chunks WHERE paper_id = ANY(%(paper_ids)s)
), totals AS (
    SELECT count(*) AS chunks, avg(words) AS average FROM scope
), hits AS (
    SELECT scope.id, scope.words, word.lexeme, cardinality(word.positions) AS times,
           count(*) OVER (PARTITION BY word.lexeme) AS found_in
    FROM scope, unnest(scope.text_search) AS word
    WHERE word.lexeme = ANY(tsvector_to_array(to_tsvector('english', %(question)s)))
), scores AS (
    SELECT hits.id, sum(
        ln(1 + (totals.chunks - found_in + 0.5) / (found_in + 0.5))
        * times * 2.2 / (times + 1.2 * (0.25 + 0.75 * words / totals.average))
    ) AS score
    FROM hits, totals GROUP BY hits.id
)
SELECT scope.id, scope.paper_id, papers.title AS paper, scope.page, scope.text
FROM scores JOIN scope USING (id) JOIN papers ON papers.id = scope.paper_id
ORDER BY scores.score DESC, scope.id LIMIT %(top_k)s
"""


def keyword_chunks(
    conn: psycopg.Connection, paper_ids: list[int], question: str, top_k: int
) -> list[Chunk]:
    """Chunks that share words with the question, best first."""
    values = {"paper_ids": paper_ids, "question": question, "top_k": top_k}
    with conn.cursor(row_factory=class_row(Chunk)) as cur:
        return cur.execute(KEYWORD_SEARCH, values).fetchall()


def start_conversation(conn: psycopg.Connection, title: str) -> int:
    row = conn.execute("INSERT INTO conversations (title) VALUES (%s) RETURNING id", (title,))
    return row.fetchone()[0]


def list_conversations(conn: psycopg.Connection) -> list[Conversation]:
    with conn.cursor(row_factory=class_row(Conversation)) as cur:
        return cur.execute("SELECT id, title FROM conversations ORDER BY id DESC").fetchall()


def save_message(
    conn: psycopg.Connection,
    conversation_id: int,
    question: str,
    answer: Answer,
    chunks: list[Chunk],
) -> None:
    """Save the question and its answer, or nothing if any part fails."""
    given = {chunk.id for chunk in chunks}
    claims = answer.claims if answer.found else []
    with conn.transaction(), conn.cursor() as cur:
        cur.execute(
            "INSERT INTO messages (conversation_id, question) VALUES (%s, %s) RETURNING id",
            (conversation_id, question),
        )
        message_id = cur.fetchone()[0]
        cur.executemany(
            "INSERT INTO citations (message_id, chunk_id, claim, quote) VALUES (%s, %s, %s, %s)",
            [
                (message_id, c.chunk_id if c.chunk_id in given else None, c.text, c.quote)
                for c in claims
            ],
        )


def load_messages(conn: psycopg.Connection, conversation_id: int) -> list[Message]:
    messages: dict[int, Message] = {}
    rows = conn.execute(
        "SELECT m.id, m.question, t.claim, t.quote, c.id, c.paper_id, p.title, c.page, c.text"
        " FROM messages m LEFT JOIN citations t ON t.message_id = m.id"
        " LEFT JOIN chunks c ON c.id = t.chunk_id LEFT JOIN papers p ON p.id = c.paper_id"
        " WHERE m.conversation_id = %s ORDER BY m.id, t.id",
        (conversation_id,),
    )
    for message_id, question, claim, quote, chunk_id, paper_id, paper, page, text in rows:
        message = messages.setdefault(message_id, Message(question=question, citations=[]))
        if claim is None:
            continue
        chunk = None
        if chunk_id is not None:
            chunk = Chunk(id=chunk_id, paper_id=paper_id, paper=paper, page=page, text=text)
        message.citations.append(
            Citation(claim=Claim(text=claim, chunk_id=chunk_id or 0, quote=quote), chunk=chunk)
        )
    return list(messages.values())
