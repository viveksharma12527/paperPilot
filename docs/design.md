# PaperPilot requirements and design

Dec 23, 2026 · @Soham

## Summary

PaperPilot answers questions about research papers and backs every claim with a page number and an exact quote. When the papers don’t contain the answer, it says so.

It is a personal project for learning the full RAG and agent stack. It is built in three phases, using free tools only.

| Phase | Outcome | Main technologies |
| --- | --- | --- |
| Prototype | Ask one paper questions in the terminal | PyMuPDF, BGE-small, NumPy, Gemini |
| Alpha | A small, measured library of 10–20 papers | PostgreSQL + pgvector, Streamlit, Ragas, reranker |
| Beta | An agent other people can use online | LangGraph, FastAPI, Redis, Langfuse, Docker |

Three decisions shape the design:

- **Code checks the quotes, not the AI.** Plain text matching confirms that each quote exists in the paper.
- **Measure before adding.** A new tool goes in only when a test score or a real problem calls for it.
- **Search and answering stay separate.** Each can be tested alone, so a wrong answer can be traced to its cause.

## Requirements

### What it must do

| ID | Requirement | Phase |
| --- | --- | --- |
| FR-1 | Read a text-based PDF and keep the page number of every passage | Prototype |
| FR-2 | Answer a question using only passages found in the paper | Prototype |
| FR-3 | Give the paper, page and exact quote for every claim | Prototype |
| FR-4 | Flag any claim whose quote is not found in the cited passage | Prototype |
| FR-5 | Say “not in the paper” when the evidence is missing | Prototype |
| FR-6 | Keep uploaded papers after a restart, and skip duplicates | Alpha |
| FR-7 | Search one paper, selected papers or the whole library | Alpha |
| FR-8 | Offer a web page for upload and chat, where a citation opens its passage | Alpha |
| FR-9 | Search each paper separately when a question compares papers | Beta |
| FR-10 | Show both sides when papers disagree, and label its own conclusion as an opinion | Beta |
| FR-11 | Provide login, so users see only their own papers | Beta |
| FR-12 | Process uploads in the background and show their status | Beta |
| FR-13 | Delete a paper together with its passages | Beta |
| FR-14 | Collect thumbs up or down on each answer | Beta |

### How well it must work

These are starting targets. Review them after the first alpha measurement.

| ID | Quality | Target | Measured with |
| --- | --- | --- | --- |
| NFR-1 | Right passage in the top 5 (Recall@5) | At least 0.85 | Own script |
| NFR-2 | Answer supported by its passages (faithfulness) | At least 0.90 | Ragas |
| NFR-3 | Quotes marked verified that exist in the source | 100% | Own script |
| NFR-4 | Unanswerable questions correctly refused | At least 9 of 10 | Test set |
| NFR-5 | Response time for 95% of simple questions | Under 8 seconds | Langfuse |
| NFR-6 | Response time for 95% of agent questions | Under 30 seconds | Langfuse |
| NFR-7 | Running cost | €0 | Provider dashboards |
| NFR-8 | Secrets in the repository | None | Secret scan in CI |

### Not included

GraphRAG and voice mode come after beta. Scanned PDFs, exam papers and a mobile app are out of scope.

## Architecture

*Diagram: Adding papers and asking questions meet at one paper store (PaperPilot components, by the phase they arrive in)*

Asking a question\
Adding a paper\
Question · CLI, Streamlit\
Agent · LangGraph\
Search · Best passages\
Answer · Gemini\
Check quotes · Text matching\
Paper store · PostgreSQL + pgvector (memory in the prototype)\
PDF · Upload or path\
Job queue · Redis, worker\
Extract text · PyMuPDF\
Split · About 200 words\
Embed · BGE-small\
From the prototype · Added in alpha · Added in beta

The prototype has no agent or queue: a question goes straight to search, and a PDF goes straight to text extraction.

### Technology choices

| Choice | Why | Change it when |
| --- | --- | --- |
| PyMuPDF | Fast, keeps page numbers | Tables or columns come out wrong; try Docling |
| BGE-small | Runs on a laptop CPU | Recall@5 stays below target; try BGE-M3 |
| pgvector | One database for papers, users and vectors | Search is slow with a much larger library; try Qdrant |
| Gemini free tier | No cost, good answers | Limits block work; use Ollama for development |
| LangGraph | Clear steps, loops and limits | A plain function does the job |

### Agent steps (beta)

1. **Plan:** split the question into smaller searches, one per paper when comparing.
2. **Search:** collect passages for each part.
3. **Grade:** decide whether the evidence is enough. If not, reword and search again, up to 3 searches in total.
4. **Write:** answer with a quote for every claim, or say the evidence is missing.
5. **Check:** match quotes in code, then ask the model whether each quote supports its claim. Rewrite once if a claim fails, then remove it.

### Data model

| Table | Main fields | Phase |
| --- | --- | --- |
| papers | id, owner\_id (beta), title, file\_hash, status, created\_at | Alpha |
| chunks | id, paper\_id, page, position, text, embedding, text\_search | Alpha |
| messages | id, conversation\_id, role, content, created\_at | Alpha |
| citations | id, message\_id, chunk\_id, claim, quote, verified, support | Alpha |
| users | id, email, password\_hash, created\_at | Beta |
| conversations | id, user\_id (beta), title, created\_at | Alpha |
| feedback | id, message\_id, rating, comment | Beta |

A chunk never crosses a page, so its page number is always exact. The embedding model’s name is stored in the settings, because changing the model means embedding every paper again.

### API (beta)

| Method and path | Purpose |
| --- | --- |
| POST /papers | Upload a PDF; returns the paper id and a “processing” status |
| GET /papers | List the user’s papers and their status |
| DELETE /papers/{id} | Delete a paper and its chunks |
| POST /questions | Ask a question; returns the answer and its citations |
| POST /messages/{id}/feedback | Rate an answer |
| GET /health | Check that the app and database are running |

## Coding patterns

Start with plain functions. Add an interface only when a second implementation arrives, such as pgvector replacing the in-memory store.

### Project structure

```text
paperpilot/
  CLAUDE.md             rules for Claude Code
  pyproject.toml
  .env.example          names of the settings, never real keys
  docs/design.md        this document, exported as Markdown
  docs/decisions/       one short note per big decision
  docs/log.md           what failed, what changed, new scores
  src/paperpilot/
    config.py           settings read from .env
    models.py           Page, Chunk, SearchHit, Claim, Answer
    parse.py            PDF to pages
    chunk.py            pages to chunks
    embed.py            text to vectors
    search.py           question to best chunks
    answer.py           chunks to answer (Gemini)
    citations.py        quote checking
    cli.py              terminal interface
    store.py            alpha: PostgreSQL + pgvector
    ui.py               alpha: Streamlit
    agent.py            beta: LangGraph steps
    api.py              beta: FastAPI
    worker.py           beta: background jobs
  tests/                fast tests, no network
  evals/                questions, scoring scripts, results
```

### Rules

| Pattern | Rule | Why |
| --- | --- | --- |
| One job per module | parse.py never calls Gemini; ui.py never writes SQL | A bug has one place to live |
| Typed data | Pass Pydantic models between modules, not loose dictionaries | Mistakes show up early |
| Interfaces when needed | Define a Protocol for the store and the LLM in alpha | Swap tools without rewriting |
| Settings in one place | Read keys and model names only in config.py | One line changes the model |
| Structured LLM output | Ask for JSON that matches the Answer model, and validate it | No fragile text parsing |
| Prompts as code | Keep each prompt in a named constant with a version | Scores can be tied to a prompt |
| Limits on every call | Set a timeout, up to 3 retries with growing waits, and a step limit | No endless loops or lost quota |
| Tests without network | Use a fake LLM in tests; call Gemini only in evals | Fast, free, repeatable |
| PDF text is untrusted | Mark it as data in the prompt, and give the model no power to delete or send | A paper can contain hidden instructions |

### Core models

```python
from typing import Literal
from pydantic import BaseModel


class Chunk(BaseModel):
    id: str
    paper: str
    page: int
    text: str


class Claim(BaseModel):
    text: str
    chunk_id: str
    quote: str
    verified: bool = False  # set by our code, never by the model
    support: Literal["supported", "partly", "unsupported"] | None = None  # beta


class Answer(BaseModel):
    found: bool  # False means "not in the paper"
    claims: list[Claim]
```

Reset `verified` to `False` on every claim before checking it, in case the model fills it in.

### Quote check

It copes with line breaks, split words and joined letters, and rejects a quote that drops a minus sign or cuts a number short.

```python
import re
import unicodedata

HYPHEN = re.compile(r"(?<=[^\W\d_])[-\u00ad\u2010\u2011]\s*(?=[^\W\d_])")


def normalise(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)
    text = HYPHEN.sub("", text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def quote_in_passage(quote: str, passage: str, min_words: int = 5) -> bool:
    wanted = normalise(quote)
    if len(wanted.split()) < min_words:
        return False
    pattern = rf"(?<![\w.\-\u2212]){re.escape(wanted)}(?!\w|\.\d)"
    return re.search(pattern, normalise(passage)) is not None
```

A verified quote proves the words are in the paper. It does not prove they support the claim, which is why beta adds a second check.

## Phases

Finish each phase by passing its exit test. Each task is small enough for one Claude Code session and one commit.

### Phase 0: Setup

- [ ] Create the GitHub repository and the project with `uv`
- [ ] Add CLAUDE.md, .gitignore and .env.example
- [ ] Add Ruff and pytest, with one passing test
- [ ] Choose one familiar paper, and write 10 questions with answers and page numbers

**Exit test:** `uv run pytest` passes, and `git status` does not list the .env file.

### Phase 1: Prototype

- [x] P1: Extract pages with their numbers (FR-1)
- [x] P2: Split pages into chunks of about 200 words with a 40-word overlap
- [x] P3: Embed the chunks, and find the top 5 with NumPy
- [x] P4: Check by hand that search finds the right page for the 10 questions
- [x] P5: Answer with Gemini using structured output (FR-2, FR-5)
- [x] P6: Check quotes, and print the page and a verified mark (FR-3, FR-4)
- [x] P7: Record the results in docs/log.md

**Exit test:** all 10 questions are checked by hand, the unanswerable one is refused, and an invented quote is flagged.

### Phase 2: Alpha

- [x] A1: Store papers and chunks in PostgreSQL with pgvector, and skip duplicates (FR-6)
- [ ] A2: Build 50 test questions: 25 simple, 15 across papers, 10 unanswerable
- [ ] A3: Write the scoring script, and save the first scores as the baseline
- [ ] A4: Add keyword search, combine it with vector search, and compare scores
- [ ] A5: Add the reranker, and compare scores
- [ ] A6: Build the Streamlit page for upload, chat and citations (FR-7, FR-8)
- [ ] A7: Run tests on every push with GitHub Actions

**Exit test:** NFR-1 to NFR-4 are met on simple and unanswerable questions. Record the across-paper scores as the baseline for beta.

### Phase 3: Beta

- [ ] B1: Move the search-and-answer flow into LangGraph with the same scores
- [ ] B2: Add planning, evidence grading and the 3-search limit (FR-9)
- [ ] B3: Add the support check and disagreement handling (FR-10)
- [ ] B4: Trace every step in Langfuse
- [ ] B5: Put FastAPI in front, with login and separate user data (FR-11)
- [ ] B6: Process uploads with Redis and a worker (FR-12)
- [ ] B7: Add deletion and feedback (FR-13, FR-14)
- [ ] B8: Package with Docker, deploy, and block changes that lower the scores

**Exit test:** across-paper scores beat the alpha baseline, one user cannot open another user’s paper, and someone else completes an upload and a question without help.

## Building it with Claude Code

Give Claude one task ID at a time, and commit only code you can explain.

### Setup

```bash
uv init --package paperpilot
cd paperpilot
uv add pymupdf sentence-transformers numpy google-genai pydantic-settings
uv add --dev pytest ruff
mkdir -p docs/decisions tests evals
```

Then put CLAUDE.md in the project folder, export this document as Markdown to `docs/design.md`, and start `claude` there.

### The loop for every task

1. Ask for a plan, and read it before any code is written.
2. Write the test first, or ask Claude to write it and check that it tests the right thing.
3. Write the core logic yourself for P2, P3 and P6, and ask Claude to review it. Let Claude write the routine parts.
4. Run the tests and Ruff.
5. Explain the code back in your own words. If you can’t, ask Claude to explain it before committing.
6. Commit, tick the task, and start a new session for the next one.

### Prompts to copy

**Start a task**

```text
Read CLAUDE.md and docs/design.md. We are doing task P1 only.
Explain the approach in simple words, list the files you will change,
and wait for my approval before writing code.
```

**Review code I wrote**

```text
I wrote chunk.py for task P2. Review it against docs/design.md.
Point out bugs and missing edge cases, but don't rewrite it.
Give me hints so I can fix it myself.
```

**Test an improvement**

```text
We are doing task A4. Run the evals first and note the scores.
Make the change, run them again, and show both in a table.
If the scores don't improve, recommend whether to undo it.
```

**Close a phase**

```text
Check Phase 1 against its exit test in docs/design.md.
For each point, show the evidence. List anything not done.
Don't start Phase 2.
```

## Risks and open decisions

| Risk | What to do |
| --- | --- |
| Gemini’s free limits block testing | Save responses by prompt and model; develop with Ollama |
| The agent uses several calls per question | Send simple questions straight to search |
| Free hosting lacks memory for the models | Host a demo with papers already processed |
| PDF columns or tables are read in the wrong order | Check the extracted text in P1 before going further |
| Unpublished papers are sent to an outside API | Use only public papers, or run Ollama |
| Too many tools at once | No new tool without a failing score or a real problem |

Open decisions:

- [ ] **Licence, before publishing:** PyMuPDF is offered under AGPL or a paid licence. Publish the code under a compatible licence, or switch to pypdf.
- [ ] **Name, before publishing:** a Python package called [paperpilot](https://pypi.org/project/paperpilot/1.4.1/) already exists. Choose another public name.
- [ ] **Hosting, before B8:** compare the free plans available at that time.
