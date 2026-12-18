# Quality benchmarks (not part of the leaderboard)

`benchmarks/results/` and `LEADERBOARD.md` are for `freehold bench` output only: speed plus a smoke-test quality
check at temperature 0, median of 3. Nothing in this directory is read by `scripts/leaderboard.py`.

This directory holds capability benchmarks of a model run locally, at the sampling settings from the model card
(temperature 1.0, one sample per item), so they are **not** comparable to the leaderboard rows or to published
leaderboards. Each subdirectory is one model on one machine:

| Directory | Model | Machine | Tracks |
|---|---|---|---|
| [`qwen4-35b-a3b/`](qwen4-35b-a3b/) | Qwen4-35B-A3B Q4_K_M, llama.cpp b13056, thinking mode | Apple M5 Max, 48 GB | GPQA Diamond, EvalPlus (HumanEval+/MBPP+), LiveCodeBench (newest 342 problems) |

Each subdirectory has a `README.md` with the scores, 95% intervals and caveats, `results.json` (machine-readable, with
sha256 of every raw file), `items.csv` (one line per item) and `raw/*.jsonl` (verbatim per-item rows). The runner and grader
code is not included here.
