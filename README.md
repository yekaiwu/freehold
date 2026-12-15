<div align="center">

<img src="assets/banner.svg" alt="Freehold — own your AI, don't rent it" width="100%">

**Own your AI. Don't rent it.**

ChatGPT on your laptop in one command — no account, no cloud, no subscription, vision included.

Freehold checks your hardware, picks the best open model that *honestly fits*,
downloads it once, and opens a clean chat UI. Then it works offline, forever,
for free — and shows you exactly how fast your machine really is.

[![CI](https://github.com/yekaiwu/freehold/actions/workflows/ci.yml/badge.svg)](https://github.com/yekaiwu/freehold/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](pyproject.toml)
[![Dependencies: zero](https://img.shields.io/badge/dependencies-zero-brightgreen.svg)](#why-zero-dependencies)

</div>

```bash
uvx --from git+https://github.com/yekaiwu/freehold freehold
```

That's it. It detects your RAM/VRAM, recommends a model, pulls it via
[Ollama](https://ollama.com), and opens the chat at `http://127.0.0.1:3210`.
Attach an image, paste a screenshot, ask anything — nothing leaves your machine.

> No `uv`? `pipx run --spec git+https://github.com/yekaiwu/freehold freehold`,
> or clone and run `PYTHONPATH=src python3 -m freehold`. PyPI release coming.

## The problem Freehold solves

Cloud AI is leasehold: you pay rent forever, the landlord reads your mail,
and the terms change whenever they like. Freehold is the other kind of
ownership — the model lives on your machine, works offline, and nobody can
raise the rent, cap your messages, or train on your chats.

Every week a new open model drops and every guide says "just run it locally!"
Then you download 37GB, watch your laptop swap itself to death at 2 tok/s,
and conclude local AI is a scam.

**Qwen4-35B-A3B** (Dec 2026) is the perfect example: a genuinely excellent
Apache-2.0 model — 35B MoE with ~3B active, native text+image+video, 1M
context. It is also a **37GB download that needs ~48GB of usable memory**
through Ollama. On a 16GB MacBook Air it will not "run slowly". It will not run.

Freehold's whole job is telling you that *before* the download — and handing
you the model your laptop will actually love instead:

```text
$ freehold doctor

Your machine: Apple M3 · 24GB unified memory · macOS 26.1
Usable model memory: ~18GB (unified)

  ✗ too big  Qwen4 35B-A3B           37.0GB download · needs ~48GB · vision yes
  ✗ too big  Qwen3.8 27B             18.0GB download · needs ~24GB · vision yes
  ✓ fits     Qwen3-VL 8B              6.2GB download · needs ~12GB · vision yes
  ✓ fits     Qwen3-VL 4B              3.3GB download · needs ~8GB · vision yes

Recommended for you: Qwen3-VL 8B  (qwen3-vl:8b)
```

## What you get

- 🖥️ **Hardware-aware setup** — reads RAM, VRAM, unified memory, GPU and OS;
  recommends the largest vision model that fits *with headroom*. Conservative
  on purpose: a smaller model at 40 tok/s beats a flagship that swaps.
- 💬 **A ChatGPT-style UI** — streaming replies, chat history, markdown + code,
  dark/light, tok/s and time-to-first-token shown on every answer.
- 🖼️ **Vision by default** — every catalog model reads images. Drag, drop,
  paste, attach. Screenshots, documents, charts, photos.
- 🔒 **Actually private** — binds `127.0.0.1` only, chats live in your
  browser's localStorage, zero telemetry, zero accounts, works on a plane.
- ⚡ **Your choice of engine** — Ollama for the easy path, or point it at
  llama.cpp / LM Studio's OpenAI-compatible server for GGUF control
  (including Qwen4's SSD-offload trick on smaller GPUs).
- 📊 **Open benchmarks from real laptops** — see below. This is the part
  that gets better every time someone runs it.

## Model catalog (all vision, all Apache-2.0)

| Your machine | Freehold picks | Download | Why |
|---|---|---:|---|
| 64GB+ unified / 48GB+ VRAM | **Qwen4 35B-A3B** `qwen4:35b-a3b-q4_K_M` | 37GB | The flagship: image+video, 1M context |
| 32GB unified / 24GB VRAM | Qwen3.8 27B or Gemma 4 26B | 18GB | Best vision quality in this class |
| 16–24GB unified / 12GB VRAM | **Qwen3-VL 8B** | 6.2GB | The sweet spot: OCR, docs, screenshots |
| 16GB RAM / 8GB VRAM | Qwen3-VL 4B | 3.3GB | Real vision on a thin-and-light |
| 8GB RAM | MiniCPM-V 4.6 / Qwen3-VL 2B | ~1.6GB | The floor — runs almost anywhere |

Want Qwen4 on a 24GB GPU anyway? llama.cpp (b12969+) can keep its 20B
n-gram table on SSD/RAM instead of VRAM:

```bash
llama-server -hf unsloth/Qwen4-35B-A3B-GGUF:UD-IQ4_XS \
  --load-mode mmap --lazy-mode on -ot per_layer_token_embd=CPU \
  --host 127.0.0.1 --port 8080
freehold --openai-url http://127.0.0.1:8080/v1
```

## 📊 The Consumer Laptop Leaderboard

Vendor benchmarks run on datacenter GPUs. You own a laptop. So Freehold ships
a reproducible benchmark suite, and the results live in this repo as open data:

```bash
freehold bench --github your-handle
```

Five fixed tasks (chat, reasoning, coding, long-prefill, vision-OCR),
temperature 0, warm-up discarded, **median of 3 — never the best run**.
Speed comes from the server's own counters, and every result records the
full tuple: model, quant, engine version, CPU, GPU, memory, OS, settings.
A tok/s number without its tuple is marketing, not a benchmark.

PR your JSON into [`benchmarks/results/`](benchmarks/results/) and your
laptop joins the [leaderboard](benchmarks/LEADERBOARD.md) — so the next
person with your exact machine knows what to expect before downloading.
Methodology and the most-wanted machines list: [docs/benchmarks.md](docs/benchmarks.md).

**Most wanted right now:** MacBook Air M1–M4 (16/24GB) · RTX 4060/4070/5070
laptops · Ryzen AI iGPUs · Qwen4 via llama.cpp SSD-offload on 24GB.

## How is this different from…

|  | Freehold | Open WebUI | Jan / LM Studio | llmfit / homebench |
|---|---|---|---|---|
| One command, zero config | ✅ | Docker + setup | installer app | ✅ (terminal) |
| Tells you what fits *before* downloading | ✅ | ❌ | partial | ✅ |
| ChatGPT-style UI with vision | ✅ | ✅ | ✅ | ❌ |
| Contribute your laptop's benchmarks | ✅ | ❌ | ❌ | ❌ |
| Dependencies | **zero** (stdlib Python) | many | Electron/Rust app | Rust / Python |

Those are all great tools — Freehold stands on Ollama and llama.cpp rather
than reinventing inference. The gap it fills is the glue: *fit-check →
download → chat → benchmark → share*, in one command, with nothing to install
but Python.

### Why zero dependencies?

The entire app is ~1,200 lines of stdlib Python plus one HTML file. No
`pip install` roulette, no node_modules, no build step. It will still run
in five years, and you can read every line that touches your chats in an
afternoon. That's a feature.

## Commands

```bash
freehold                 # detect → recommend → download → open chat UI
freehold doctor          # your hardware + honest fit verdicts (--json too)
freehold models          # the catalog, sized for this machine
freehold bench           # benchmark the recommended model, save + share
freehold up --model qwen4:35b-a3b-q4_K_M   # override the recommendation
```

## FAQ

**Is my data really private?** The server binds `127.0.0.1`, chats are stored
in your browser, and the only network traffic is the one-time model download
from Ollama. Pull the ethernet cable and keep chatting — that's the test.

**Why Ollama?** It's the easiest cross-platform engine with vision support
and model pulling. Prefer llama.cpp/LM Studio? Freehold speaks their
OpenAI-compatible API too (`--openai-url`).

**My laptop is old. Will this work?** `freehold doctor` will tell you the
truth. 8GB RAM gets you a small vision model; below that, Freehold will
honestly tell you a cloud model serves you better. No 37GB regrets.

**Can I use it for work/commercially?** Freehold is MIT. Every catalog model
is Apache-2.0. Yes.

## Roadmap

- [ ] PyPI + Homebrew + winget releases
- [ ] First 50 leaderboard rows across Mac / RTX / Ryzen AI laptops
- [ ] Document chat (local RAG over your PDFs, still zero-dependency)
- [ ] Voice in/out with local Whisper + Piper
- [ ] `freehold bench --all` sweep across every model that fits
- [ ] One-click benchmark PR from the CLI

## Contributing

Benchmark results are the most valuable contribution — your laptop is a
data point nobody else can produce. Code, catalog updates (new models!),
and docs are welcome too. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. Models are Apache-2.0 by their respective creators (Qwen/Alibaba,
Google, OpenBMB). Freehold is not affiliated with OpenAI; "ChatGPT-style"
describes the interface people already know how to use.
