# Contributing to Freehold

## The most valuable contribution: your laptop's numbers

```bash
freehold bench --github your-handle
```

Copy the JSON it saves into `benchmarks/results/` in your fork and open a
PR. CI validates the schema; the leaderboard regenerates on merge. Bench on
AC power if you can, and note battery/thermal conditions in the PR or in
`submitter.notes`. Honestly-labelled real-world conditions beat lab
conditions nobody lives in.

## Code

- Zero runtime dependencies is a hard rule. Stdlib Python 3.9+ and vanilla
  JS in one HTML file. If a feature needs a dependency, it needs a very
  good argument first.
- `python -m unittest discover -s tests -v` must pass on macOS, Linux and
  Windows (CI checks all three).
- Hardware detection changes need a test with a fake `Hardware` object —
  see `tests/test_freehold.py` for the pattern. Never recommend a model that
  will swap; when in doubt, size down.

## Model catalog

New open vision model dropped? Add it to `src/freehold/models.json` with:
Ollama tag, real download size (from the Ollama library page, not a blog),
a conservative `min_memory_gb` including context/image headroom, license,
and a one-line honest blurb. Catalog stays ordered largest → smallest and
vision-capable — that is the product promise.

## Docs

Fix anything that confused you during setup. That confusion is data.
