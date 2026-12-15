# Benchmark methodology

Vendor numbers are measured on datacenter GPUs with unlimited power and
cooling. You own a laptop. Freehold's leaderboard answers the only question
that matters before a 37GB download: **what will this model actually feel
like on a machine like mine?**

## What we measure

`freehold bench` runs five fixed tasks against a model served by Ollama:

| Task | What it tells you |
|---|---|
| `short-chat` | Everyday responsiveness (TTFT + decode speed) |
| `reasoning` | Exact-answer arithmetic — is it thinking, or guessing? |
| `coding` | A small function, checked for the right shape |
| `long-prefill` | ~2k-token prompt ingestion speed (documents, long chats) |
| `vision-ocr` | Reads a generated test image — proves vision really works end to end |

For each task: **time to first token**, **decode tok/s** and **prefill
tok/s** from the server's own counters, output/prompt token counts, and a
deterministic pass/fail quality check.

## Rules that keep the numbers honest

1. **Temperature 0, fixed prompts, fixed output budgets, fixed 8k context.**
   Same suite version ⇒ comparable rows.
2. **Warm-up run discarded** (model load time is not inference speed).
3. **Median of 3 runs, never the best run.** Thermals are real; your second
   hour matters more than your first minute.
4. **The full tuple is recorded**: model tag, engine + version, CPU, GPU,
   VRAM/unified memory, OS, settings. A tok/s number without its tuple is
   marketing, not a benchmark.
5. **Results are generated, not typed.** CI validates the schema on every
   PR. If you hand-edit a number, it will still have to survive review —
   and the raw per-run data is in the file for anyone to inspect.
6. **Quality checks are a smoke test**, not a capability leaderboard. They
   exist to catch a broken vision projector or a mis-quantized model, not
   to rank intelligence.

## Contribute your laptop

```bash
freehold bench --github your-handle          # recommended model for your machine
freehold bench --model qwen4:35b-a3b-q4_K_M  # or a specific model
```

Then fork, copy the JSON from `benchmarks/results/` into your fork, and
open a PR. The leaderboard regenerates on merge.

Please bench on AC power, note in the PR if you were on battery, and close
the 47 browser tabs. Or don't — but say so in `submitter.notes`. Real-world
conditions, honestly labelled, beat lab conditions nobody lives in.

## Most wanted machines

The gaps we most want filled (open a PR, claim your row):

- MacBook Air M1/M2/M3/M4 — 16GB and 24GB
- MacBook Pro M4 / M4 Pro / M4 Max — 24GB, 48GB, 64GB, 128GB
- RTX 4060 / 4070 / 4080 / 4090 / 5070 laptops (8–16GB VRAM)
- AMD Ryzen AI / Radeon 780M–890M integrated graphics
- Intel Core Ultra with Arc graphics
- Any 8GB-RAM laptop that survives the suite at all
- Qwen4-35B-A3B via llama.cpp SSD-offload on a 24GB GPU (the interesting one)
