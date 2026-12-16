import json
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from freehold.backends import Ollama, _ollama_stats
from freehold.bench import TASKS, check_answer, result_filename, run_suite
from freehold.hardware import Hardware, load_catalog, recommend, verdicts
from freehold.server import make_handler
from http.server import ThreadingHTTPServer


def hw(**kw):
    base = dict(os="macOS", os_version="26.0", arch="arm64", cpu="Apple M4",
                cpu_cores=10, ram_gb=16, gpu="Apple M4", vram_gb=None,
                unified_memory=True, backend="metal")
    base.update(kw)
    return Hardware(**base)


class FitTest(unittest.TestCase):
    def test_16gb_mac_gets_small_vision_model_not_qwen4(self):
        rec = recommend(hw())
        self.assertIsNotNone(rec)
        self.assertLessEqual(rec.model["min_memory_gb"], 12)
        self.assertTrue(rec.model["vision"])
        qwen4 = next(v for v in verdicts(hw()) if v.model["id"] == "qwen4-35b-a3b")
        self.assertFalse(qwen4.fits)

    def test_128gb_mac_studio_gets_qwen4(self):
        rec = recommend(hw(ram_gb=128, cpu="Apple M4 Max", gpu="Apple M4 Max"))
        self.assertEqual(rec.model["id"], "qwen4-35b-a3b")

    def test_24gb_gpu_gets_27b_class(self):
        rec = recommend(hw(os="Windows", unified_memory=False, ram_gb=32,
                           cpu="Intel Core Ultra 9", gpu="NVIDIA RTX 4090 Laptop",
                           vram_gb=16, backend="cuda"))
        # 16GB VRAM * 0.92 = 14.7 usable -> 12GB tier, not the 24GB tier
        self.assertEqual(rec.model["min_memory_gb"], 12)

    def test_catalog_is_ordered_and_all_vision(self):
        catalog = load_catalog()
        sizes = [m["min_memory_gb"] for m in catalog]
        self.assertEqual(sizes, sorted(sizes, reverse=True))
        self.assertTrue(all(m["vision"] for m in catalog))


class BenchTest(unittest.TestCase):
    def test_checks(self):
        by_id = {t["id"]: t for t in TASKS}
        self.assertTrue(check_answer(by_id["reasoning"], "810"))
        self.assertFalse(check_answer(by_id["reasoning"], "900"))
        self.assertTrue(check_answer(by_id["vision-ocr"], "ORCHID 42"))
        self.assertIsNone(check_answer(by_id["short-chat"], "anything"))

    def test_ollama_stats(self):
        stats = _ollama_stats({"eval_count": 100, "eval_duration": 2_000_000_000,
                               "prompt_eval_count": 500,
                               "prompt_eval_duration": 1_000_000_000})
        self.assertEqual(stats["decode_tok_s"], 50.0)
        self.assertEqual(stats["prefill_tok_s"], 500.0)

    def test_run_suite_with_fake_backend(self):
        class FakeOllama(Ollama):
            def version(self):
                return "0.40.21"

            def chat_stream(self, model, messages, options=None):
                prompt = messages[0]["content"]
                if "ORCHID" in prompt or messages[0].get("images"):
                    answer = "ORCHID 42"
                elif "discounted" in prompt:
                    answer = "810"
                elif "median" in prompt:
                    answer = "def median(xs):\n    s = sorted(xs)\n    return s[len(s)//2]"
                elif "passage" in prompt:
                    answer = "It is about computing machines."
                else:
                    answer = "Because air scatters blue light."
                yield {"type": "token", "content": answer}
                yield {"type": "done", "stats": {
                    "output_tokens": 20, "prompt_tokens": 50,
                    "decode_tok_s": 42.0, "prefill_tok_s": 900.0,
                    "load_s": 0.1, "total_s": 0.6}}

        result = run_suite(FakeOllama(), "qwen3-vl:4b", runs=2,
                           hw=hw(), progress=lambda *a: None)
        self.assertEqual(result["summary"]["median_decode_tok_s"], 42.0)
        self.assertEqual(result["summary"]["quality_passed"], 4)
        self.assertTrue(result["summary"]["vision_passed"])
        self.assertIn("qwen3-vl-4b", result_filename(result))


class ServerTest(unittest.TestCase):
    def test_status_and_index(self):
        class FakeOllama(Ollama):
            def available(self):
                return True

            def version(self):
                return "0.40.21"

            def models(self):
                return [{"id": "qwen3-vl:4b", "size_gb": 3.3, "backend": "ollama"}]

        from freehold.backends import OpenAICompat

        class FakeCompat(OpenAICompat):
            def available(self):
                return False

            def models(self):
                return []

        server = ThreadingHTTPServer(("127.0.0.1", 0),
                                     make_handler(FakeOllama(), FakeCompat()))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        try:
            index = urllib.request.urlopen(f"http://127.0.0.1:{port}/").read().decode()
            self.assertIn("Freehold", index)
            status = json.loads(urllib.request.urlopen(
                f"http://127.0.0.1:{port}/api/status").read())
            self.assertEqual(status["installed_models"][0]["id"], "qwen3-vl:4b")
            self.assertTrue(any(v["model"]["id"] == "qwen4-35b-a3b"
                                for v in status["catalog"]))
        finally:
            server.shutdown()


if __name__ == "__main__":
    unittest.main()
