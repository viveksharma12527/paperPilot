import psycopg

from paperpilot.embed import embed_question
from paperpilot.models import Chunk, Paper
from paperpilot.rerank import rerank
from paperpilot.store import closest_chunks, keyword_chunks

CANDIDATES = 20  # taken from each kind of search before they are combined


def combine(*rankings: list[Chunk]) -> list[Chunk]:
    """Reciprocal rank fusion: chunks near the top of several lists come first."""
    scores: dict[int, float] = {}
    chunks: dict[int, Chunk] = {}
    for ranking in rankings:
        for rank, chunk in enumerate(ranking, start=1):
            chunks[chunk.id] = chunk
            scores[chunk.id] = scores.get(chunk.id, 0) + 1 / (60 + rank)  # 60 is the usual constant
    return sorted(chunks.values(), key=lambda chunk: -scores[chunk.id])


def search(
    conn: psycopg.Connection, papers: list[Paper], question: str, top_k: int = 5
) -> list[Chunk]:
    ids = [paper.id for paper in papers]
    by_meaning = closest_chunks(conn, ids, embed_question(question), CANDIDATES)
    by_words = keyword_chunks(conn, ids, question, CANDIDATES)
    return rerank(question, combine(by_meaning, by_words), papers)[:top_k]
