import psycopg
import pymupdf
import pytest

from paperpilot import library
from paperpilot.models import Answer, Chunk, Claim
from paperpilot.store import (
    closest_chunks,
    connect,
    find_paper,
    keyword_chunks,
    list_papers,
    load_messages,
    save_message,
    save_paper,
    start_conversation,
)

TEST_DATABASE = "postgresql://localhost:5433/paperpilot_test"


def vector(*start: float) -> list[float]:
    return [*start, *[0.0] * (384 - len(start))]


def count(conn, table):
    return conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]


def test_paper_is_still_there_after_reconnecting(conn):
    assert find_paper(conn, "hash") is None  # a read first, as in the real program
    paper_id = save_paper(conn, "A", "hash", [Chunk(id=0, page=3, text="a\x00b")], [vector(1)])
    with connect(TEST_DATABASE) as later:
        assert find_paper(later, "hash") == paper_id
        [chunk] = closest_chunks(later, [paper_id], vector(1), 5)
    assert (chunk.page, chunk.text) == (3, "ab")


def test_failed_save_leaves_nothing_behind(conn):
    chunks = [Chunk(id=0, page=1, text="good"), Chunk(id=1, page=1, text="bad")]
    with pytest.raises(psycopg.Error):
        save_paper(conn, "A", "hash", chunks, [vector(1), [1.0]])  # second vector is too short
    assert count(conn, "papers") == count(conn, "chunks") == 0


def test_search_returns_closest_first_and_only_from_chosen_papers(conn):
    chunks = [Chunk(id=i, page=i + 1, text=f"chunk {i}") for i in range(3)]
    paper_id = save_paper(conn, "A", "a", chunks, [vector(0, 1), vector(1), vector(1, 1)])
    other_id = save_paper(conn, "B", "b", [Chunk(id=0, page=9, text="other paper")], [vector(1)])
    found = closest_chunks(conn, [paper_id], vector(1), 2)
    assert [chunk.text for chunk in found] == ["chunk 1", "chunk 2"]
    both = closest_chunks(conn, [paper_id, other_id], vector(1), 2)
    assert [(chunk.paper, chunk.paper_id) for chunk in both] == [("A", paper_id), ("B", other_id)]


def test_papers_are_listed_with_their_opening(conn):
    chunks = [Chunk(id=0, page=1, text="A Title by Ada"), Chunk(id=1, page=1, text="later")]
    save_paper(conn, "file name", "a", chunks, [vector(1), vector(1)])
    [paper] = list_papers(conn)
    assert (paper.title, paper.opening) == ("file name", "A Title by Ada")


def test_same_file_is_processed_once(conn, tmp_path, monkeypatch):
    calls = []

    def fake_embed(texts):
        calls.append(texts)
        return [vector(1) for _ in texts]

    monkeypatch.setattr(library, "embed_passages", fake_embed)
    path = tmp_path / "paper.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((72, 72), "some words")
        pdf.save(path)
    copy = tmp_path / "renamed.pdf"
    copy.write_bytes(path.read_bytes())
    assert library.add_paper(conn, path) == library.add_paper(conn, copy)
    assert len(calls) == count(conn, "papers") == 1


def test_keyword_search_prefers_rare_words(conn):
    texts = ["the model model model", "the model uses \ufb01ne-tuning", "a model", "nothing here"]
    chunks = [Chunk(id=i, page=1, text=text) for i, text in enumerate(texts)]
    paper_id = save_paper(conn, "A", "a", chunks, [vector(1)] * 4)
    other_id = save_paper(conn, "B", "b", [Chunk(id=0, page=1, text="fine-tuning")], [vector(1)])
    found = keyword_chunks(conn, [paper_id], "Which model did they fine-tune?", 5)
    assert found[0].text == texts[1]
    assert {chunk.text for chunk in found} == set(texts[:3])
    assert other_id not in {chunk.paper_id for chunk in found}
    assert keyword_chunks(conn, [paper_id], "the of & | !", 5) == []


def test_chat_is_saved_with_its_citations(conn):
    paper_id = save_paper(conn, "A", "a", [Chunk(id=0, page=2, text="text")], [vector(1)])
    given = closest_chunks(conn, [paper_id], vector(1), 5)
    claims = [
        Claim(text="real", chunk_id=given[0].id, quote="q"),
        Claim(text="invented passage", chunk_id=999_999, quote="q"),
    ]
    chat = start_conversation(conn, "A chat")
    save_message(conn, chat, "first", Answer(found=True, claims=claims), given)
    save_message(conn, chat, "second", Answer(found=False, claims=claims), given)
    first, second = load_messages(conn, chat)
    assert [citation.chunk for citation in first.citations] == [given[0], None]
    assert (second.question, second.citations) == ("second", [])
