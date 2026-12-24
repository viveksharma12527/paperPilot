import psycopg
import pymupdf
import pytest

from paperpilot import cli
from paperpilot.models import Chunk
from paperpilot.store import closest_chunks, connect, find_paper, save_paper

TEST_DATABASE = "postgresql://localhost:5433/paperpilot_test"  # emptied before every test


def vector(*start: float) -> list[float]:
    return [*start, *[0.0] * (384 - len(start))]


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


@pytest.fixture
def conn():
    try:
        conn = connect(TEST_DATABASE)
    except psycopg.OperationalError:
        pytest.skip("PostgreSQL is not running on port 5433")
    with conn:
        conn.execute("TRUNCATE papers CASCADE")
        yield conn


def test_paper_is_still_there_after_reconnecting(conn):
    assert find_paper(conn, "hash") is None  # a read first, as in the real program
    paper_id = save_paper(conn, "A", "hash", [Chunk(id=0, page=3, text="a\x00b")], [vector(1)])
    with connect(TEST_DATABASE) as later:
        assert find_paper(later, "hash") == paper_id
        [chunk] = closest_chunks(later, paper_id, vector(1), 5)
    assert (chunk.page, chunk.text) == (3, "ab")


def test_failed_save_leaves_nothing_behind(conn):
    chunks = [Chunk(id=0, page=1, text="good"), Chunk(id=1, page=1, text="bad")]
    with pytest.raises(psycopg.Error):
        save_paper(conn, "A", "hash", chunks, [vector(1), [1.0]])  # second vector is too short
    assert count(conn, "papers") == count(conn, "chunks") == 0


def test_search_returns_closest_first_and_only_from_this_paper(conn):
    chunks = [Chunk(id=i, page=i + 1, text=f"chunk {i}") for i in range(3)]
    paper_id = save_paper(conn, "A", "a", chunks, [vector(0, 1), vector(1), vector(1, 1)])
    save_paper(conn, "B", "b", [Chunk(id=0, page=9, text="other paper")], [vector(1)])
    found = closest_chunks(conn, paper_id, vector(1), 2)
    assert [chunk.text for chunk in found] == ["chunk 1", "chunk 2"]


def test_same_file_is_processed_once(conn, tmp_path, monkeypatch):
    calls = []

    def fake_embed(texts):
        calls.append(texts)
        return [vector(1) for _ in texts]

    monkeypatch.setattr(cli, "embed_passages", fake_embed)
    path = tmp_path / "paper.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "some words")
        pdf.save(path)
    copy = tmp_path / "renamed.pdf"
    copy.write_bytes(path.read_bytes())
    assert cli.add_paper(conn, path) == cli.add_paper(conn, copy)
    assert len(calls) == count(conn, "papers") == 1
