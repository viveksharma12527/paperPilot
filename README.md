# PaperPilot prototype

Ask questions about one research paper in the terminal. Each claim comes with a quote, and the code checks that the quote is really in the paper.

## Run it

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. In this folder, run `uv sync`. It installs PyTorch, so the first time is a large download.
3. Copy `.env.example` to `.env` and put your Gemini key after `GEMINI_API_KEY=`.
4. Put a PDF in this folder and run `uv run paperpilot paper.pdf`.

Without a key, it prints the passages it found. Use that to check the search first.

## How it works

| Step | File |
| --- | --- |
| PDF to pages | `parse.py` |
| Pages to chunks of 200 words | `chunk.py` |
| Chunks to vectors, and the 5 closest to a question | `search.py` |
| Question and 5 chunks to an answer (the only LLM call) | `answer.py` |
| Check each quote against its chunk | `citations.py` |
| Terminal | `cli.py` |

"Quote verified" means the words are in the paper. It doesn't prove that they support the claim, so read the quote.

## Test it

- `uv run pytest` tests the code, with no key or network needed.
- `evals/questions.csv` is for your 10 questions. Include one that the paper doesn't answer.
- To use another Gemini model, add `GEMINI_MODEL=...` to `.env`.
