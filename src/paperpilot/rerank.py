from functools import cache

from paperpilot.config import settings
from paperpilot.embed import load_model
from paperpilot.models import Chunk, Paper


@cache
def _model():
    from sentence_transformers import CrossEncoder  # slow, so only when it is needed

    return load_model(CrossEncoder, settings.reranker_model, max_length=512)


def rerank(question: str, chunks: list[Chunk], papers: list[Paper]) -> list[Chunk]:
    """Read the question and each chunk together, and put the best chunks first."""
    if not chunks:
        return []
    # A chunk rarely says whose paper it is from, so show the title and authors with it.
    openings = {paper.id: " ".join(paper.opening.split()[:30]) for paper in papers}
    pairs = [(question, f"{openings[chunk.paper_id]}\n{chunk.text}") for chunk in chunks]
    scores = _model().predict(pairs).tolist()
    ranked = sorted(zip(scores, chunks), key=lambda pair: -pair[0])
    return [chunk for _, chunk in ranked]
