# Log

| Date | What changed | Result before | Result after | Decision |
| --- | --- | --- | --- | --- |
| 2026-12-24 | First prototype check: AgentForensics paper (12 pages, 33 chunks), 10 questions, `gemini-2.5-flash`, `PROMPT_V1` | none | Search found an expected page for 8 of 9 answerable questions. Answers: 8 of 9 correct, and the unanswerable one was refused. All 9 quotes verified. | Keep as is. Look at question 8 again in A4 |
| 2026-12-24 | A1: papers and vectors moved from memory (NumPy) to PostgreSQL with pgvector | Expected page found for 8 of 9 | 8 of 9, with the same pages in the same order for all 10 questions | Keep |
| 2026-12-24 | A3: scoring script, first scores on the 50 questions (3 papers searched together, vector search, `PROMPT_V2`) | none | Recall@5: simple 0.84, across 0.51. Correct: simple 17/25, across 2/15, unanswerable 10/10 | Baseline |
| 2026-12-24 | A4: keyword search (BM25) combined with vector search | simple 0.84, across 0.51 | simple 0.84, across 0.42 | No gain alone. Keep it only because of A5 |
| 2026-12-24 | A5: reranker (`ms-marco-MiniLM-L6-v2`) over both searches, shown each paper's opening words | simple 0.84, across 0.42 | simple 1.00, across 0.51. Correct: simple 21/25, across 1/15, unanswerable 10/10 | Keep |
| 2026-12-24 | Default model `gemini-3.8-flash` to `gemini-3.5-flash-lite` | 3.8 could not be scored: over quota or timing out | the A3 and A5 scores | Keep |

## Notes on the alpha scores

Answers by `gemini-3.5-flash-lite`, graded by `gemini-3.1-flash-lite`. Each question is in `evals/results/`.

| Target | Needed | Baseline (A3) | Now (A5) |
| --- | --- | --- | --- |
| NFR-1 Recall@5, simple | 0.85 | 0.84 | 1.00 |
| NFR-2 faithfulness, simple | 0.90 | 1.00 | 0.96 |
| NFR-3 verified quotes that are in the PDF | 100% | 24 of 24 | 33 of 33 |
| NFR-4 unanswerable refused | 9 of 10 | 10 of 10 | 10 of 10 |

- **Across-paper baseline for beta:** Recall@5 0.51, correct 1/15, faithfulness 0.88. One search usually fills the 5 places with one paper. B2 plans a search per paper.
- **Is keyword search worth it?** Reranking vector results alone gave simple 0.92, across 0.64. Adding keywords gave 1.00 and 0.51. Kept because the alpha target is on simple questions. Check again in B2.
- **Larger reranker** (`bge-reranker-base`): simple 0.96, across 0.61, about 9 times slower. Not used.
- **PostgreSQL's own ranking** (`ts_rank_cd`) gave simple 0.76, across 0.57 when combined, so BM25 replaced it.
- **A stricter check:** Recall@5 only compares pages. The exact supporting text was in the 5 passages for 0.96 of simple questions (vector search: 0.80).
- **A wrong answer with a verified quote:** 0.61% instead of 0.86%, from a table whose columns are lost in the text. Of the other three simple misses, two were refused with the right page found, and one was marked wrong for leaving out a reason the question did not ask for.
- **Faithfulness** comes from a short Gemini check in `evals/score.py`, not Ragas, to avoid its many packages.
- **Limits:** the search was chosen and scored on the same 50 questions, so new questions may score lower. Claude wrote the questions, and Vivek has not checked the answers yet.

## Notes on the first check

- **Question 8 failed** (final verdict and confidence in the worked example). Search returned pages 6, 5, 2, 2, 10, not 8, 9 or 11. Gemini then described what a verdict contains instead of refusing. Its quote was real and marked verified, so a verified quote does not mean a correct answer.
- **Question 3 was close.** The page with the default patch count came fourth of five.
- **Model:** the default `gemini-3.8-flash` returned 503 and 504 errors, so this run set `GEMINI_MODEL=gemini-2.5-flash`. The default has not been checked on these questions.
- **Invented quotes:** Gemini did not invent any. `test_only_real_quotes_are_shown_as_verified` covers that case.
- Claude wrote the questions and marked the answers. Vivek approved closing Phase 1 on 2026-12-24.
