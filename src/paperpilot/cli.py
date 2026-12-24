import argparse
from pathlib import Path

import httpx2
import pymupdf
from google.genai import errors
from pydantic import ValidationError

from paperpilot.answer import ask_gemini
from paperpilot.chunk import split_pages
from paperpilot.citations import find_source
from paperpilot.config import settings
from paperpilot.models import Answer, Chunk
from paperpilot.parse import read_pages


def format_answer(answer: Answer, chunks: list[Chunk]) -> str:
    if not answer.found or not answer.claims:
        return "Not in the paper (or the search did not find it)."
    lines = []
    for claim in answer.claims:
        source = find_source(claim, chunks)
        label = f"page {source.page}, quote verified" if source else "NOT VERIFIED"
        lines.append(f'- {claim.text}\n  [{label}] "{claim.quote}"')
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about one research paper.")
    parser.add_argument("pdf", type=Path)
    path = parser.parse_args().pdf
    if not path.is_file():
        parser.error(f"There is no file at {path}")

    try:
        chunks = split_pages(read_pages(path))
    except (ValueError, pymupdf.FileDataError) as error:
        parser.error(f"Can't read {path}: {error}")

    print(f"Preparing {len(chunks)} chunks. The first run also downloads the search model...")
    from paperpilot.search import PaperIndex  # slow to import, so only after the PDF is readable

    index = PaperIndex(chunks)
    has_key = bool(settings.gemini_api_key.get_secret_value())
    if not has_key:
        print("No GEMINI_API_KEY in .env, so you will see the passages found, not an answer.")

    print("Ask a question, or press Enter to quit.")
    while question := input("\n> ").strip():
        found = index.search(question)
        if not has_key:
            for chunk in found:
                print(f"\n[page {chunk.page}] {chunk.text}")
            continue
        print("Best matches on pages:", ", ".join(str(chunk.page) for chunk in found))
        try:
            print(format_answer(ask_gemini(question, found), found))
        except (errors.APIError, httpx2.HTTPError) as error:
            print(f"Gemini request failed: {error}")
        except ValidationError:
            print("Gemini sent back an unreadable answer. Try again.")


if __name__ == "__main__":
    main()
