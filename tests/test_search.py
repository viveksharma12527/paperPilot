from paperpilot import rerank as rerank_module
from paperpilot.models import Chunk, Paper
from paperpilot.search import combine


def chunk(number: int) -> Chunk:
    return Chunk(id=number, paper_id=1, page=1, text=f"chunk {number}")


def test_chunks_found_by_both_searches_come_first():
    combined = combine([chunk(1), chunk(2)], [chunk(3), chunk(2)])
    assert [c.id for c in combined] == [2, 1, 3]


def test_reranker_sees_whose_paper_it_is(monkeypatch):
    seen = []

    class FakeModel:
        def predict(self, pairs):
            import numpy

            seen.extend(pairs)
            return numpy.array([0.1, 0.9])

    monkeypatch.setattr(rerank_module, "_model", FakeModel)
    papers = [Paper(id=1, title="file", opening="A Title by Ada")]
    ranked = rerank_module.rerank("q", [chunk(1), chunk(2)], papers)
    assert [c.id for c in ranked] == [2, 1]
    assert seen[0] == ("q", "A Title by Ada\nchunk 1")
    assert rerank_module.rerank("q", [], papers) == []
