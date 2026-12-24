# Log

| Date | What changed | Result before | Result after | Decision |
| --- | --- | --- | --- | --- |
| 2026-12-24 | First prototype check: AgentForensics paper (12 pages, 33 chunks), 10 questions, `gemini-2.5-flash`, `PROMPT_V1` | none | Search found an expected page for 8 of 9 answerable questions. Answers: 8 of 9 correct, and the unanswerable one was refused. All 9 quotes verified. | Keep as is. Look at question 8 again in A4 |
| 2026-12-24 | A1: papers and vectors moved from memory (NumPy) to PostgreSQL with pgvector | Expected page found for 8 of 9 | 8 of 9, with the same pages in the same order for all 10 questions | Keep |

## Notes on the first check

- **Question 8 failed** (final verdict and confidence in the worked example). Search returned pages 6, 5, 2, 2, 10, not 8, 9 or 11. Gemini then described what a verdict contains instead of refusing. Its quote was real and marked verified, so a verified quote does not mean a correct answer.
- **Question 3 was close.** The page with the default patch count came fourth of five.
- **Model:** the default `gemini-3.8-flash` returned 503 and 504 errors, so this run set `GEMINI_MODEL=gemini-2.5-flash`. The default has not been checked on these questions.
- **Invented quotes:** Gemini did not invent any. `test_only_real_quotes_are_shown_as_verified` covers that case.
- Claude wrote the questions and marked the answers. Vivek approved closing Phase 1 on 2026-12-24.
