"""Reproducible benchmarks on real consumer laptops.

Methodology (see docs/benchmarks.md for the long version):
- Fixed prompts, fixed temperature 0, fixed output budgets, warm-up run
  discarded, median of N runs reported — never the best run.
- Speed comes from the server's own counters (Ollama eval_duration),
  cross-checked with client-side TTFT. A single tok/s number without
  the full tuple (model, quant, engine, hardware, context) is not a
  benchmark, so every result file records the whole tuple.
- Quality checks are deterministic and exact-match where possible.
  They are a smoke test that the model is really working (especially
  vision), not a capability leaderboard.
"""
from __future__ import annotations

import base64
import json
import platform
import statistics
import time
from datetime import date
from pathlib import Path

from . import __version__
from .backends import Ollama
from .hardware import Hardware, detect

SUITE_VERSION = "1.0"

# ~2k tokens of filler for the prefill test, generated deterministically.
_FILLER = ("The history of computing is a history of making machines smaller, "
           "cheaper and closer to the person using them. ") * 90

TASKS = [
    {
        "id": "short-chat",
        "kind": "text",
        "prompt": "In two sentences, explain why the sky is blue.",
        "num_predict": 128,
        "check": None,
    },
    {
        "id": "reasoning",
        "kind": "text",
        "prompt": ("A laptop costs $1,200. It is discounted by 25%, then a 10% "
                   "student discount is applied to the discounted price. "
                   "What is the final price in dollars? Reply with just the number."),
        "num_predict": 256,
        "check": {"contains_any": ["810", "$810"]},
    },
    {
        "id": "coding",
        "kind": "text",
        "prompt": ("Write a Python function `median(xs)` that returns the median of a "
                   "list of numbers without importing anything. Code only, no explanation."),
        "num_predict": 384,
        "check": {"contains_all": ["def median", "sorted"]},
    },
    {
        "id": "long-prefill",
        "kind": "text",
        "prompt": _FILLER + "\n\nQuestion: what is this passage about? Answer in one short sentence.",
        "num_predict": 64,
        "check": {"contains_any": ["computing", "machines", "computer"]},
    },
    {
        "id": "vision-ocr",
        "kind": "vision",
        "prompt": "What word and number are written in this image? Reply with just that text.",
        "num_predict": 64,
        "check": {"contains_all": ["ORCHID", "42"]},
    },
]


# 5x7 block font for the vision test image. The PNG is generated at
# runtime with stdlib zlib/struct so the repo ships zero binary assets
# and every machine benchmarks against byte-identical pixels.
_FONT = {
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    " ": ["00000"] * 7,
}


def _png_bytes(text: str = "ORCHID 42", scale: int = 14, pad: int = 40) -> bytes:
    import struct
    import zlib

    glyph_w, glyph_h, gap = 5, 7, 2
    width = pad * 2 + (len(text) * (glyph_w + gap) - gap) * scale
    height = pad * 2 + glyph_h * scale
    rows = []
    for y in range(height):
        row = bytearray(b"\x00")  # filter byte
        gy = (y - pad) // scale
        for x in range(width):
            gx_total = (x - pad) // scale
            idx, gx = divmod(gx_total, glyph_w + gap)
            ink = (0 <= gy < glyph_h and 0 <= idx < len(text)
                   and gx < glyph_w and _FONT[text[idx]][gy][gx] == "1")
            row += b"\x0a\x0a\x28" if ink else b"\xff\xff\xff"
        rows.append(bytes(row))

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(b"".join(rows)))
            + chunk(b"IEND", b""))


def vision_image_b64() -> str:
    return base64.b64encode(_png_bytes()).decode()


def check_answer(task: dict, text: str) -> bool | None:
    check = task.get("check")
    if not check:
        return None
    low = text.lower()
    if "contains_all" in check:
        return all(s.lower() in low for s in check["contains_all"])
    if "contains_any" in check:
        return any(s.lower() in low for s in check["contains_any"])
    return None


def run_task(backend: Ollama, model: str, task: dict) -> dict:
    message = {"role": "user", "content": task["prompt"]}
    if task["kind"] == "vision":
        message["images"] = [vision_image_b64()]
    start = time.perf_counter()
    ttft = None
    text_parts: list[str] = []
    stats: dict = {}
    for event in backend.chat_stream(
        model, [message],
        options={"temperature": 0, "num_predict": task["num_predict"], "num_ctx": 8192},
    ):
        if event["type"] == "token":
            if ttft is None:
                ttft = time.perf_counter() - start
            text_parts.append(event["content"])
        elif event["type"] == "done":
            stats = event["stats"]
    text = "".join(text_parts)
    return {
        "task": task["id"],
        "ttft_s": round(ttft, 3) if ttft is not None else None,
        "wall_s": round(time.perf_counter() - start, 3),
        "decode_tok_s": stats.get("decode_tok_s"),
        "prefill_tok_s": stats.get("prefill_tok_s"),
        "output_tokens": stats.get("output_tokens"),
        "prompt_tokens": stats.get("prompt_tokens"),
        "passed": check_answer(task, text),
        "answer_preview": text.strip()[:200],
    }


def _median(values: list) -> float | None:
    vals = [v for v in values if v is not None]
    return round(statistics.median(vals), 2) if vals else None


def run_suite(backend: Ollama, model: str, runs: int = 3,
              hw: Hardware | None = None, progress=print) -> dict:
    hw = hw or detect()
    progress(f"Warming up {model} (discarded)…")
    run_task(backend, model, TASKS[0])

    per_task = []
    for task in TASKS:
        attempts = []
        for i in range(runs):
            progress(f"  {task['id']} run {i + 1}/{runs}…")
            attempts.append(run_task(backend, model, task))
        per_task.append({
            "task": task["id"],
            "kind": task["kind"],
            "runs": attempts,
            "median_decode_tok_s": _median([a["decode_tok_s"] for a in attempts]),
            "median_prefill_tok_s": _median([a["prefill_tok_s"] for a in attempts]),
            "median_ttft_s": _median([a["ttft_s"] for a in attempts]),
            "passed": attempts[-1]["passed"],
        })

    scored = [t for t in per_task if t["passed"] is not None]
    return {
        "schema_version": 1,
        "suite_version": SUITE_VERSION,
        "freehold_version": __version__,
        "date": date.today().isoformat(),
        "model": model,
        "engine": {"name": "ollama", "version": backend.version()},
        "hardware": hw.to_dict(),
        "settings": {"temperature": 0, "num_ctx": 8192, "runs_per_task": runs,
                     "aggregation": "median", "warmup_discarded": True},
        "summary": {
            "median_decode_tok_s": _median([t["median_decode_tok_s"] for t in per_task]),
            "median_ttft_s": _median([t["median_ttft_s"] for t in per_task]),
            "quality_passed": sum(1 for t in scored if t["passed"]),
            "quality_total": len(scored),
            "vision_passed": next((t["passed"] for t in per_task
                                   if t["task"] == "vision-ocr"), None),
        },
        "tasks": per_task,
        "submitter": {"github": None, "notes": ""},
        "python": platform.python_version(),
    }


def result_filename(result: dict) -> str:
    hw = result["hardware"]
    machine = (hw.get("gpu") or hw["cpu"]).lower()
    machine = "".join(c if c.isalnum() else "-" for c in machine).strip("-")
    machine = "-".join(machine.split("-")[:4])
    model = result["model"].replace(":", "-").replace("/", "-")
    return f"{result['date']}-{machine}-{model}.json"


def save_result(result: dict, directory: str | Path = "benchmarks/results") -> Path:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / result_filename(result)
    path.write_text(json.dumps(result, indent=2) + "\n")
    return path
