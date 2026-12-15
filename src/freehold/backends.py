"""Talk to local inference servers. Stdlib only — no requests, no httpx.

Primary backend: Ollama (easiest install, vision, model pulling).
Secondary: any OpenAI-compatible server (llama.cpp's llama-server,
LM Studio, vLLM) for people who want the GGUF/SSD-offload path.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request

OLLAMA_URL = "http://127.0.0.1:11434"
OPENAI_URL = "http://127.0.0.1:8080/v1"


def _get(url: str, timeout: float = 3.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode())


def _post(url: str, payload: dict, timeout: float = 600.0):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"})
    return urllib.request.urlopen(req, timeout=timeout)


class Ollama:
    name = "ollama"

    def __init__(self, base: str = OLLAMA_URL):
        self.base = base.rstrip("/")

    def available(self) -> bool:
        try:
            _get(f"{self.base}/api/version", timeout=2)
            return True
        except Exception:
            return False

    def version(self) -> str | None:
        try:
            return _get(f"{self.base}/api/version", timeout=2).get("version")
        except Exception:
            return None

    def models(self) -> list[dict]:
        try:
            tags = _get(f"{self.base}/api/tags", timeout=5).get("models", [])
        except Exception:
            return []
        return [{"id": m["name"], "size_gb": round(m.get("size", 0) / 1024**3, 1),
                 "backend": self.name} for m in tags]

    def has_model(self, tag: str) -> bool:
        names = {m["id"] for m in self.models()}
        return tag in names or f"{tag}:latest" in names or tag.split(":")[0] + ":latest" in names

    def pull(self, tag: str):
        """Yield progress dicts from Ollama's pull stream."""
        with _post(f"{self.base}/api/pull", {"model": tag, "stream": True}) as r:
            for line in r:
                if line.strip():
                    yield json.loads(line)

    def chat_stream(self, model: str, messages: list[dict], options: dict | None = None):
        """Yield normalised events: {type: token|done, ...}.

        Messages use Freehold's shape: {role, content, images?: [base64]}.
        The final done event carries Ollama's own timing counters, which
        is what the benchmark harness trusts over wall-clock guesses.
        """
        payload = {"model": model, "messages": messages, "stream": True}
        if options:
            payload["options"] = options
        with _post(f"{self.base}/api/chat", payload) as r:
            for line in r:
                if not line.strip():
                    continue
                chunk = json.loads(line)
                msg = chunk.get("message", {})
                if msg.get("content"):
                    yield {"type": "token", "content": msg["content"]}
                if msg.get("thinking"):
                    yield {"type": "thinking", "content": msg["thinking"]}
                if chunk.get("done"):
                    yield {"type": "done", "stats": _ollama_stats(chunk)}


def _ollama_stats(chunk: dict) -> dict:
    def secs(ns):
        return round(ns / 1e9, 3) if ns else None

    eval_count = chunk.get("eval_count")
    eval_secs = secs(chunk.get("eval_duration"))
    prompt_count = chunk.get("prompt_eval_count")
    prompt_secs = secs(chunk.get("prompt_eval_duration"))
    return {
        "output_tokens": eval_count,
        "prompt_tokens": prompt_count,
        "decode_tok_s": round(eval_count / eval_secs, 2) if eval_count and eval_secs else None,
        "prefill_tok_s": round(prompt_count / prompt_secs, 2) if prompt_count and prompt_secs else None,
        "load_s": secs(chunk.get("load_duration")),
        "total_s": secs(chunk.get("total_duration")),
    }


class OpenAICompat:
    """llama.cpp llama-server / LM Studio / vLLM."""

    name = "openai-compat"

    def __init__(self, base: str = OPENAI_URL):
        self.base = base.rstrip("/")

    def available(self) -> bool:
        try:
            _get(f"{self.base}/models", timeout=2)
            return True
        except Exception:
            return False

    def models(self) -> list[dict]:
        try:
            data = _get(f"{self.base}/models", timeout=5).get("data", [])
        except Exception:
            return []
        return [{"id": m["id"], "size_gb": None, "backend": self.name} for m in data]

    def chat_stream(self, model: str, messages: list[dict], options: dict | None = None):
        converted = []
        for m in messages:
            if m.get("images"):
                parts = [{"type": "text", "text": m["content"]}]
                for img in m["images"]:
                    parts.append({"type": "image_url",
                                  "image_url": {"url": f"data:image/png;base64,{img}"}})
                converted.append({"role": m["role"], "content": parts})
            else:
                converted.append({"role": m["role"], "content": m["content"]})
        payload = {"model": model, "messages": converted, "stream": True,
                   "stream_options": {"include_usage": True}}
        if options and "num_predict" in options:
            payload["max_tokens"] = options["num_predict"]
        if options and "temperature" in options:
            payload["temperature"] = options["temperature"]
        usage = {}
        with _post(f"{self.base}/chat/completions", payload) as r:
            for raw in r:
                line = raw.decode(errors="ignore").strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                chunk = json.loads(data)
                if chunk.get("usage"):
                    usage = chunk["usage"]
                for choice in chunk.get("choices", []):
                    delta = choice.get("delta", {})
                    if delta.get("content"):
                        yield {"type": "token", "content": delta["content"]}
                    if delta.get("reasoning_content"):
                        yield {"type": "thinking", "content": delta["reasoning_content"]}
        yield {"type": "done", "stats": {
            "output_tokens": usage.get("completion_tokens"),
            "prompt_tokens": usage.get("prompt_tokens"),
            "decode_tok_s": None, "prefill_tok_s": None,
            "load_s": None, "total_s": None}}
