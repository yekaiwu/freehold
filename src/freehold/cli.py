"""freehold — own your AI, don't rent it. One command to a private ChatGPT on your laptop.

  freehold            detect hardware, pick a model that fits, pull it, open the UI
  freehold doctor     show your hardware and which models honestly fit
  freehold bench      run the reproducible benchmark suite on a model
  freehold models     list the catalog with fit verdicts for this machine
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import subprocess
import sys
import webbrowser

from . import __version__
from .backends import Ollama, OpenAICompat
from .hardware import detect, recommend, verdicts

OLLAMA_INSTALL = {
    "Darwin": "brew install ollama   (or download from https://ollama.com/download)",
    "Linux": "curl -fsSL https://ollama.com/install.sh | sh",
    "Windows": "winget install Ollama.Ollama   (or download from https://ollama.com/download)",
}


def _print_verdicts(hw) -> None:
    print(f"\nYour machine: {hw.label()}")
    print(f"Usable model memory: ~{hw.usable_memory_gb:.0f}GB "
          f"({'unified' if hw.unified_memory else 'VRAM' if hw.vram_gb else 'system RAM, CPU inference'})\n")
    for v in verdicts(hw):
        m = v.model
        mark = "✓ fits " if v.fits else "✗ too big"
        print(f"  {mark}  {m['name']:<22} {m['download_gb']:>5.1f}GB download · "
              f"needs ~{m['min_memory_gb']}GB · vision {'yes' if m['vision'] else 'no'}")
        if v.note:
            print(f"           ↳ {v.note}")


def cmd_doctor(args) -> int:
    hw = detect()
    ollama = Ollama(args.ollama_url)
    if args.json:
        print(json.dumps({"hardware": hw.to_dict(),
                          "ollama": {"available": ollama.available(),
                                     "version": ollama.version()},
                          "verdicts": [v.to_dict() for v in verdicts(hw)]}, indent=2))
        return 0
    _print_verdicts(hw)
    rec = recommend(hw)
    if rec:
        print(f"\nRecommended for you: {rec.model['name']}  ({rec.model['ollama_tag']})")
        print(f"  {rec.model['blurb']}")
    print(f"\nOllama: {'running, v' + str(ollama.version()) if ollama.available() else 'not running'}")
    if not ollama.available():
        print(f"  Install: {OLLAMA_INSTALL.get(platform.system(), 'https://ollama.com/download')}")
    return 0


def cmd_models(args) -> int:
    _print_verdicts(detect())
    return 0


def _ensure_ollama(ollama: Ollama) -> bool:
    if ollama.available():
        return True
    if shutil.which("ollama"):
        print("Starting Ollama…")
        subprocess.Popen(["ollama", "serve"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        import time
        for _ in range(30):
            time.sleep(0.5)
            if ollama.available():
                return True
    print("\nOllama isn't running. Freehold uses it as the inference engine "
          "(free, open source, runs fully offline after download).")
    print(f"Install it with:\n  {OLLAMA_INSTALL.get(platform.system(), 'https://ollama.com/download')}")
    print("Then run `freehold` again.")
    return False


def _pull_with_progress(ollama: Ollama, tag: str) -> bool:
    print(f"Downloading {tag} — this is the one big download; after it, everything is offline.")
    last_pct = -1
    try:
        for progress in ollama.pull(tag):
            total, done = progress.get("total"), progress.get("completed")
            if total and done:
                pct = int(done * 100 / total)
                if pct != last_pct and pct % 2 == 0:
                    print(f"\r  {progress.get('status', '')} {pct}% "
                          f"({done / 1024**3:.1f}/{total / 1024**3:.1f}GB)", end="", flush=True)
                    last_pct = pct
            elif progress.get("status"):
                print(f"\r  {progress['status']}…", end="", flush=True)
    except Exception as exc:
        print(f"\nDownload failed: {exc}")
        return False
    print("\nDone.")
    return True


def cmd_up(args) -> int:
    from .server import serve

    hw = detect()
    ollama = Ollama(args.ollama_url)
    _print_verdicts(hw)

    rec = recommend(hw)
    tag = args.model or (rec.model["ollama_tag"] if rec else None)
    if not tag:
        print("\nNo catalog model fits this machine. That's the honest answer — "
              "a cloud model will serve you better than a local one that swaps.")
        return 1
    if not args.model and rec:
        print(f"\nPicked for your hardware: {rec.model['name']} ({tag})")

    if not _ensure_ollama(ollama):
        return 1
    if not ollama.has_model(tag):
        if not args.yes:
            answer = input(f"Download {tag} now? [Y/n] ").strip().lower()
            if answer in ("n", "no"):
                print("Skipped. The UI will open; you can pull a model from there.")
                tag = None
        if tag and not _pull_with_progress(ollama, tag):
            return 1

    if not args.no_browser:
        webbrowser.open(f"http://127.0.0.1:{args.port}")
    serve(port=args.port, ollama=ollama,
          openai_compat=OpenAICompat(args.openai_url))
    return 0


def cmd_bench(args) -> int:
    from .bench import run_suite, save_result

    ollama = Ollama(args.ollama_url)
    if not _ensure_ollama(ollama):
        return 1
    model = args.model
    if not model:
        rec = recommend(detect())
        model = rec.model["ollama_tag"] if rec else None
    if not model:
        print("No model fits this machine to benchmark.")
        return 1
    if not ollama.has_model(model):
        if not _pull_with_progress(ollama, model):
            return 1

    result = run_suite(ollama, model, runs=args.runs)
    if args.github:
        result["submitter"]["github"] = args.github
    path = save_result(result, args.out)
    s = result["summary"]
    print(f"\n{model} on {result['hardware']['label']}")
    print(f"  decode (median): {s['median_decode_tok_s']} tok/s · "
          f"TTFT (median): {s['median_ttft_s']}s · "
          f"quality: {s['quality_passed']}/{s['quality_total']} · "
          f"vision: {'pass' if s['vision_passed'] else 'FAIL'}")
    print(f"\nSaved to {path}")
    print("Contribute it so the next person with your laptop knows what to expect:")
    print("  1. Fork https://github.com/yekaiwu/freehold")
    print(f"  2. Copy {path} into benchmarks/results/ in your fork")
    print("  3. Open a PR — CI validates the schema, the leaderboard updates on merge")
    return 0


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="freehold",
        description="Own your AI, don't rent it: private, vision-capable, honestly sized for your laptop.")
    parser.add_argument("--version", action="version", version=f"freehold {__version__}")
    parser.add_argument("--ollama-url", default="http://127.0.0.1:11434")
    parser.add_argument("--openai-url", default="http://127.0.0.1:8080/v1",
                        help="llama.cpp / LM Studio OpenAI-compatible endpoint")
    sub = parser.add_subparsers(dest="command")

    p_up = sub.add_parser("up", help="set up a fitting model and open the chat UI (default)")
    p_up.add_argument("--model", help="Ollama tag to use instead of the recommendation")
    p_up.add_argument("--port", type=int, default=3210)
    p_up.add_argument("--yes", action="store_true", help="don't ask before downloading")
    p_up.add_argument("--no-browser", action="store_true")

    p_doctor = sub.add_parser("doctor", help="hardware + which models honestly fit")
    p_doctor.add_argument("--json", action="store_true")

    sub.add_parser("models", help="model catalog with fit verdicts")

    p_bench = sub.add_parser("bench", help="benchmark a model on this machine")
    p_bench.add_argument("--model", help="Ollama tag (default: recommendation for this machine)")
    p_bench.add_argument("--runs", type=int, default=3)
    p_bench.add_argument("--out", default="benchmarks/results")
    p_bench.add_argument("--github", help="your GitHub handle, credited in the result")

    args = parser.parse_args(argv)
    if args.command is None:  # bare `freehold` = up
        args.command = "up"
        args.model, args.port, args.yes, args.no_browser = None, 3210, False, False

    handlers = {"up": cmd_up, "doctor": cmd_doctor, "models": cmd_models, "bench": cmd_bench}
    sys.exit(handlers[args.command](args))


if __name__ == "__main__":
    main()
