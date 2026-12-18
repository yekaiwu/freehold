# Qwen4-35B-A3B on public benchmarks (partial)

The full run is still in progress: per-track items_done < items_planned means scores cover only the items finished so far. Items are started in a fixed shuffled, stratified order, so the finished items are close to a random stratified sample of the track (not the easiest or hardest ones), but an item that was in flight when a chunk was stopped is re-run later, so early partial numbers can lean slightly towards shorter items. Read the 95% intervals, they are wide at this n.

Generated 2026-12-18T10:11:58+08:00 from `full` run files. Hardware: Apple M5 Max, 48 GB unified memory. Engine: llama.cpp b13056, Q4_K_M, 2 (one chunk used 3, some may use 1) parallel slots, thinking mode, temperature 1.0.

| Track | Items | Score | 95% CI | Mean tokens/item | Mean s/item (concurrent streams) |
|---|---|---|---|---|---|
| gpqa | 55/198 | 48/55 = 87.3% | 76-94% | 4884 | 77.7 |
| evalplus | 175/542 | 143/175 = 81.7% | 75-87% | 1505 | 23.6 |
| lcb | 136/342 | 95/136 = 69.8% | 62-77% | 11604 | 187.7 |

Memory: llama-server RSS peaked at 34.74 GiB (non-reclaimable footprint 6.05 GiB, Metal in-use 26.97 GiB) with 2-3 x 65,536-token slots.
Single-stream decode: 85.7 tok/s (median over 18 samples, one slot busy). Median per-stream decode speed over all items, with 2-3 streams sharing the GPU: about 66 tok/s.

## Caveats

- Not comparable to leaderboards: temperature 1.0 single sample, 2-3 concurrent streams, Q4_K_M quantisation, local llama.cpp.
- LiveCodeBench uses only the 342 newest problems (v5+v6 additions); they predate the model, so contamination cannot be ruled out.
- EvalPlus: HumanEval/32 cannot pass in stock EvalPlus (upstream bug) and is kept for comparability; see NOTES-upstream-quirks.md.
- Generated code is run in a macOS Seatbelt sandbox (no network, writes only to a scratch dir, memory/process watchdog).
- GPQA Diamond: options shuffled deterministically per question; a response cut off at the token cap or without 'Answer: X' counts as wrong.
- BrowseComp-Plus and Terminal-Bench are NOT in this bundle (not yet run on the model).

Files: `results.json` (everything above, machine-readable), `items.csv`, `raw/*.jsonl` (verbatim rows incl. generated code; GPQA rows omit the response text because GPQA asks that its examples are not posted online), sha256 in `results.json`.
This is not a `freehold bench` result file and must not be placed in `benchmarks/results/` of freehold: that directory is for files produced by `freehold bench`.
