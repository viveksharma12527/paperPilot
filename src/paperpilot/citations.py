import re
import unicodedata

from paperpilot.models import Chunk, Claim

# Hyphens between letters, so "detec- tor" and "detector" compare as equal.
HYPHEN = re.compile(r"(?<=[^\W\d_])[-\u00ad\u2010\u2011]\s*(?=[^\W\d_])")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = HYPHEN.sub("", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_in_passage(quote: str, passage: str, min_words: int = 5) -> bool:
    wanted = normalise(quote)
    if len(wanted.split()) < min_words:
        return False
    # The edges stop "0.5" from matching inside "-0.5" or "10.5".
    pattern = rf"(?<![\w.\-\u2212]){re.escape(wanted)}(?!\w|\.\d)"
    return re.search(pattern, normalise(passage)) is not None


def find_source(claim: Claim, chunks: list[Chunk]) -> Chunk | None:
    """Return the cited chunk if the quote is really in it, otherwise None."""
    for chunk in chunks:
        if chunk.id == claim.chunk_id and quote_in_passage(claim.quote, chunk.text):
            return chunk
    return None
