# PaperPilot

Ask questions about one research paper in the terminal. Each claim comes with a quote, and the code checks that the quote is really in the paper.

## Run it

1. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
2. In this folder, run `uv sync`. It installs PyTorch, so the first time is a large download.
3. Set up the database (macOS with Homebrew). PaperPilot expects it on port 5433:

   ```bash
   brew install postgresql@18 pgvector
   echo "port = 5433" >> "$(brew --prefix)/var/postgresql@18/postgresql.conf"
   brew services run postgresql@18
   "$(brew --prefix postgresql@18)/bin/createdb" -p 5433 paperpilot
   "$(brew --prefix postgresql@18)/bin/createdb" -p 5433 paperpilot_test
   ```

   After a restart of your Mac, only repeat the `brew services run` line.
4. Copy `.env.example` to `.env` and put your Gemini key after `GEMINI_API_KEY=`.
5. Put a PDF in this folder and run `uv run paperpilot paper.pdf`. The paper is saved, so the next run skips reading it.

Without a key, it prints the passages it found. Use that to check the search first.

## How it works

| Step | File |
| --- | --- |
| PDF to pages | `parse.py` |
| Pages to chunks of 200 words | `chunk.py` |
| Text to vectors | `embed.py` |
| Save papers and chunks in PostgreSQL | `store.py` |
| Question to the 5 closest chunks | `search.py` |
| Question and 5 chunks to an answer (the only LLM call) | `answer.py` |
| Check each quote against its chunk | `citations.py` |
| Terminal | `cli.py` |

"Quote verified" means the words are in the paper. It doesn't prove that they support the claim, so read the quote.

## Test it

- `uv run pytest` tests the code, with no key or internet needed. The database tests are skipped if PostgreSQL isn't running.
- A saved paper keeps its old chunks and vectors. After changing `chunk.py` or the embedding model, empty the database with `"$(brew --prefix postgresql@18)/bin/psql" -p 5433 paperpilot -c "TRUNCATE papers CASCADE"`.
- `evals/questions.csv` is for your 10 questions. Include one that the paper doesn't answer.
- To use another Gemini model, add `GEMINI_MODEL=...` to `.env`.
