import numpy as np
from sentence_transformers import SentenceTransformer

from paperpilot.config import settings
from paperpilot.models import Chunk

# BGE models expect this in front of the question, but not in front of the passages.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class PaperIndex:
    # shortcut: vectors live in memory for one paper, move to pgvector in alpha

    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.model = SentenceTransformer(settings.embedding_model)
        self.vectors = self.model.encode([c.text for c in chunks], normalize_embeddings=True)

    def search(self, question: str, top_k: int = 5) -> list[Chunk]:
        query = self.model.encode(QUERY_PREFIX + question, normalize_embeddings=True)
        scores = self.vectors @ query  # cosine similarity, because all vectors have length 1
        return [self.chunks[i] for i in np.argsort(-scores)[:top_k]]
