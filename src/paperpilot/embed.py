from functools import cache

from paperpilot.config import settings

# BGE models expect this in front of the question, but not in front of the passages.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@cache
def _model():
    from sentence_transformers import SentenceTransformer  # slow, so only when it is needed

    return SentenceTransformer(settings.embedding_model)


def embed_passages(texts: list[str]) -> list[list[float]]:
    return _model().encode(texts, normalize_embeddings=True).tolist()


def embed_question(question: str) -> list[float]:
    return _model().encode(QUERY_PREFIX + question, normalize_embeddings=True).tolist()
