"""The Freehold web UI server. Stdlib http.server, binds localhost only.

Chats never leave the machine: the UI stores history in the browser's
localStorage and talks only to this server, which talks only to your
local Ollama / llama.cpp. No account, no telemetry, no cloud fallback.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .backends import Ollama, OpenAICompat
from .hardware import detect, load_catalog, verdicts

STATIC = Path(__file__).parent / "static"


def make_handler(ollama: Ollama, openai_compat: OpenAICompat):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):  # keep the terminal clean
            pass

        def _send(self, code: int, body: bytes, content_type: str):
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj: dict):
            self._send(code, json.dumps(obj).encode(), "application/json")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, (STATIC / "index.html").read_bytes(),
                           "text/html; charset=utf-8")
            elif self.path == "/api/status":
                hw = detect()
                self._json(200, {
                    "hardware": hw.to_dict(),
                    "ollama": {"available": ollama.available(),
                               "version": ollama.version()},
                    "openai_compat": {"available": openai_compat.available()},
                    "installed_models": ollama.models() + openai_compat.models(),
                    "catalog": [v.to_dict() for v in verdicts(hw)],
                })
            elif self.path == "/api/models":
                self._json(200, {"models": ollama.models() + openai_compat.models(),
                                 "catalog": load_catalog()})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            try:
                payload = json.loads(self.rfile.read(length) or b"{}")
            except json.JSONDecodeError:
                return self._json(400, {"error": "invalid JSON"})

            if self.path == "/api/pull":
                return self._stream_pull(payload.get("model", ""))
            if self.path == "/api/chat":
                return self._stream_chat(payload)
            self._json(404, {"error": "not found"})

        def _sse_start(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.send_header("Cache-Control", "no-cache")
            self.send_header("Connection", "close")
            self.end_headers()

        def _sse(self, obj: dict):
            self.wfile.write(f"data: {json.dumps(obj)}\n\n".encode())
            self.wfile.flush()

        def _stream_pull(self, model: str):
            if not model:
                return self._json(400, {"error": "model required"})
            self._sse_start()
            try:
                for progress in ollama.pull(model):
                    self._sse(progress)
                self._sse({"type": "done"})
            except Exception as exc:  # surfaced to the UI, not swallowed
                self._sse({"type": "error", "error": str(exc)})

        def _stream_chat(self, payload: dict):
            model = payload.get("model", "")
            messages = payload.get("messages", [])
            backend_name = payload.get("backend", "ollama")
            backend = openai_compat if backend_name == "openai-compat" else ollama
            if not model or not messages:
                return self._json(400, {"error": "model and messages required"})
            self._sse_start()
            try:
                for event in backend.chat_stream(model, messages, payload.get("options")):
                    self._sse(event)
            except Exception as exc:
                self._sse({"type": "error", "error": str(exc)})

    return Handler


def serve(port: int = 3210, ollama: Ollama | None = None,
          openai_compat: OpenAICompat | None = None) -> None:
    handler = make_handler(ollama or Ollama(), openai_compat or OpenAICompat())
    server = ThreadingHTTPServer(("127.0.0.1", port), handler)
    print(f"Freehold is running at http://127.0.0.1:{port}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBye — your chats stayed on this machine the whole time.")
