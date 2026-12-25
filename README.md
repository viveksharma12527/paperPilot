# PaperPilot

Ask questions about your research papers, on a web page or in the terminal. Each claim comes with a quote, and the code checks that the quote is really in the paper.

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
5. Start the web page with `uv run streamlit run src/paperpilot/ui.py`, add PDFs in the sidebar and ask. Open a citation to see its passage.

   Or use the terminal: `uv run paperpilot paper.pdf` asks that paper, and `uv run paperpilot` asks all saved papers.

Papers and chats are saved, so a PDF is read only once. Each question is answered on its own: the chat isn't a memory for follow-up questions.

Without a key, the terminal prints the passages it found. Use that to check the search first.

## How it works

| Step | File |
| --- | --- |
| PDF to pages | `parse.py` |
| Pages to chunks of 200 words | `chunk.py` |
| Text to vectors | `embed.py` |
| Save papers and chunks in PostgreSQL | `store.py` |
| Find 20 chunks by meaning and 20 by keywords (BM25), and combine them | `search.py`, `store.py` |
| Read each one next to the question, and keep the best 5 | `rerank.py` |
| Question and 5 chunks to an answer (the only LLM call) | `answer.py` |
| Check each quote against its chunk | `citations.py` |
| Terminal and web page | `cli.py`, `ui.py` |

"Quote verified" means the words are in the paper. It doesn't prove that they support the claim, so read the quote.

## Test it

- `uv run pytest` tests the code, with no key or internet needed. The database tests are skipped if PostgreSQL isn't running.
- A saved paper keeps its old chunks and vectors. After changing `chunk.py` or the embedding model, empty the database with `"$(brew --prefix postgresql@18)/bin/psql" -p 5433 paperpilot -c "TRUNCATE papers CASCADE"`.
- `uv run python evals/score.py NAME` scores the search on the 50 questions in `evals/test_set.csv`. Add `--answers` to score Gemini's answers too: about 100 free calls, paced to stay under 15 a minute. It needs arXiv papers 1701.06538, 2111.07725 and 2606.14639 as `papers/NUMBER.pdf`. Results go to `evals/results/` and `docs/log.md`.
- GitHub runs the tests, the lint and a secret scan on every push.
- To use another Gemini model, add `GEMINI_MODEL=...` to `.env`.
