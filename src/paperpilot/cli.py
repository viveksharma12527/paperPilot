import argparse
import hashlib
from pathlib import Path

import httpx2
import psycopg
import pymupdf
from google.genai import errors
from pydantic import ValidationError

from paperpilot.answer import ask_gemini
from paperpilot.chunk import split_pages
from paperpilot.citations import find_source
from paperpilot.config import settings
from paperpilot.embed import embed_passages
from paperpilot.models import Answer, Chunk
from paperpilot.parse import read_pages
from paperpilot.search import search
from paperpilot.store import connect, find_paper, save_paper


def format_answer(answer: Answer, chunks: list[Chunk]) -> str:
    if not answer.found or not answer.claims:
        return "Not in the paper (or the search did not find it)."
    lines = []
    for claim in answer.claims:
        source = find_source(claim, chunks)
        label = f"page {source.page}, quote verified" if source else "NOT VERIFIED"
        lines.append(f'- {claim.text}\n  [{label}] "{claim.quote}"')
    return "\n".join(lines)


def add_paper(conn: psycopg.Connection, path: Path) -> int:
    """Return the paper's id, reading and saving the PDF only the first time."""
    file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    paper_id = find_paper(conn, file_hash)
    if paper_id is not None:
        print("This paper is already saved.")
        return paper_id
    chunks = split_pages(read_pages(path))
    print(f"Saving {len(chunks)} chunks. The first run also downloads the search model...")
    vectors = embed_passages([chunk.text for chunk in chunks])
    return save_paper(conn, path.stem, file_hash, chunks, vectors)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about one research paper.")
    parser.add_argument("pdf", type=Path)
    path = parser.parse_args().pdf
    if not path.is_file():
        parser.error(f"There is no file at {path}")

    try:
        conn = connect(settings.database_url)
    except psycopg.Error as error:
        parser.error(f"Can't open the database. Is PostgreSQL running? {error}")
    try:
        paper_id = add_paper(conn, path)
    except (ValueError, pymupdf.FileDataError) as error:
        parser.error(f"Can't read {path}: {error}")

    has_key = bool(settings.gemini_api_key.get_secret_value())
    if not has_key:
        print("No GEMINI_API_KEY in .env, so you will see the passages found, not an answer.")

    print("Ask a question, or press Enter to quit.")
    while question := input("\n> ").strip():
        found = search(conn, paper_id, question)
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
