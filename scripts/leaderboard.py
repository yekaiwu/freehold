#!/usr/bin/env python3
"""Regenerate benchmarks/LEADERBOARD.md from benchmarks/results/*.json.

Also validates every result file against the required fields, so CI can
run this and fail the PR if a submission is malformed or hand-edited
into nonsense. Numbers must come from `freehold bench` — that is the
whole point of the dataset.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "benchmarks" / "results"
OUT = ROOT / "benchmarks" / "LEADERBOARD.md"

REQUIRED = ["schema_version", "suite_version", "date", "model", "engine",
            "hardware", "settings", "summary", "tasks"]


def load_results() -> list[dict]:
    results, errors = [], []
    for path in sorted(RESULTS.glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except json.JSONDecodeError as exc:
            errors.append(f"{path.name}: invalid JSON ({exc})")
            continue
        missing = [k for k in REQUIRED if k not in data]
        if missing:
            errors.append(f"{path.name}: missing {', '.join(missing)}")
            continue
        if data.get("schema_version") != 1:
            errors.append(f"{path.name}: schema_version must be 1")
            continue
        data["_file"] = path.name
        results.append(data)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        sys.exit(1)
    return results


def render(results: list[dict]) -> str:
    lines = [
        "# Consumer Laptop Leaderboard",
        "",
        "Real runs of open models on real laptops people own — not datacenter GPUs,",
        "not vendor slides. Every row was produced by `freehold bench` (median of 3,",
        "temperature 0, warm-up discarded) and merged by pull request.",
        "",
        "Add your laptop: `freehold bench --github your-handle`, then PR the JSON",
        "into `benchmarks/results/`. See [docs/benchmarks.md](../docs/benchmarks.md).",
        "",
    ]
    if not results:
        lines += [
            "_No results yet — be the first. The most wanted machines are listed in",
            "[docs/benchmarks.md](../docs/benchmarks.md#most-wanted-machines)._",
            "",
        ]
        return "\n".join(lines)

    lines += [
        "| Model | Machine | Decode tok/s | TTFT | Quality | Vision | Engine | Date | By |",
        "|---|---|---:|---:|---:|:---:|---|---|---|",
    ]
    for r in sorted(results, key=lambda r: -(r["summary"].get("median_decode_tok_s") or 0)):
        s, hw = r["summary"], r["hardware"]
        machine = hw.get("gpu") or hw["cpu"]
        ram = f"{hw['ram_gb']:.0f}GB" + (" unified" if hw.get("unified_memory") else " RAM")
        if hw.get("vram_gb"):
            ram += f", {hw['vram_gb']:.0f}GB VRAM"
        by = (r.get("submitter") or {}).get("github")
        by = f"[@{by}](https://github.com/{by})" if by else "—"
        vision = {True: "✓", False: "✗", None: "—"}[s.get("vision_passed")]
        lines.append(
            f"| `{r['model']}` | {machine} · {ram} | {s.get('median_decode_tok_s') or '—'} "
            f"| {s.get('median_ttft_s') or '—'}s | {s['quality_passed']}/{s['quality_total']} "
            f"| {vision} | {r['engine']['name']} {r['engine'].get('version') or ''} "
            f"| {r['date']} | {by} |"
        )
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    results = load_results()
    OUT.write_text(render(results))
    print(f"Wrote {OUT.relative_to(ROOT)} from {len(results)} result(s).")
