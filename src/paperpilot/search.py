import psycopg

from paperpilot.embed import embed_question
from paperpilot.models import Chunk
from paperpilot.store import closest_chunks


def search(conn: psycopg.Connection, paper_id: int, question: str, top_k: int = 5) -> list[Chunk]:
    return closest_chunks(conn, paper_id, embed_question(question), top_k)
