import argparse
from pathlib import Path

import httpx2
import psycopg
import pymupdf
from google.genai import errors
from pydantic import ValidationError

from paperpilot.answer import ask_gemini
from paperpilot.citations import find_source
from paperpilot.config import settings
from paperpilot.library import add_paper
from paperpilot.models import Answer, Chunk
from paperpilot.search import search
from paperpilot.store import connect, list_papers


def format_answer(answer: Answer, chunks: list[Chunk]) -> str:
    if not answer.found or not answer.claims:
        return "Not in the papers (or the search did not find it)."
    lines = []
    for claim in answer.claims:
        source = find_source(claim, chunks)
        label = f"{source.paper}, page {source.page}, quote verified" if source else "NOT VERIFIED"
        lines.append(f'- {claim.text}\n  [{label}] "{claim.quote}"')
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Ask questions about research papers.")
    parser.add_argument("pdfs", type=Path, nargs="*", help="leave empty to ask all saved papers")
    paths = parser.parse_args().pdfs
    for path in paths:
        if not path.is_file():
            parser.error(f"There is no file at {path}")

    try:
        conn = connect(settings.database_url)
    except psycopg.Error as error:
        parser.error(f"Can't open the database. Is PostgreSQL running? {error}")
    if paths:
        print("Reading the papers. The first run also downloads the search model...")
    paper_ids = []
    for path in paths:
        try:
            paper_ids.append(add_paper(conn, path))
        except (ValueError, pymupdf.FileDataError) as error:
            parser.error(f"Can't read {path}: {error}")
    papers = list_papers(conn)
    if not papers:
        parser.error("No papers are saved yet. Give me a PDF.")
    if paper_ids:
        papers = [paper for paper in papers if paper.id in paper_ids]
    print("Searching:", ", ".join(paper.title for paper in papers))

    has_key = bool(settings.gemini_api_key.get_secret_value())
    if not has_key:
        print("No GEMINI_API_KEY in .env, so you will see the passages found, not an answer.")

    print("Ask a question, or press Enter to quit.")
    while question := input("\n> ").strip():
        found = search(conn, papers, question)
        if not has_key:
            for chunk in found:
                print(f"\n[{chunk.paper}, page {chunk.page}] {chunk.text}")
            continue
        print("Best matches:", ", ".join(f"{chunk.paper} page {chunk.page}" for chunk in found))
        try:
            print(format_answer(ask_gemini(question, found, papers), found))
        except (errors.APIError, httpx2.HTTPError) as error:
            print(f"Gemini request failed: {error}")
        except ValidationError:
            print("Gemini sent back an unreadable answer. Try again.")


if __name__ == "__main__":
    main()
