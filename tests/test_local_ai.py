"""Yerel AI sağlayıcısı: OpenAI uyumlu sahte sunucuyla uçtan uca (Ollama / LM Studio yerine)."""
import asyncio
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auto_tracker  # noqa: E402

auto_tracker.AutoGameTracker.start = lambda self: None

SEEN = []


class FakeOllama(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _json(self, obj):
        body = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.endswith("/models"):
            self._json({"object": "list", "data": [{"id": "gemma3:12b"}, {"id": "qwen3:8b"}]})

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        SEEN.append(req)
        self._json({"id": "x", "object": "chat.completion", "model": req["model"],
                    "choices": [{"index": 0, "finish_reason": "stop",
                                 "message": {"role": "assistant", "content": "Oha kanka, yerelden selam!"}}]})


def _server():
    srv = HTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def test_local_provider_end_to_end(monkeypatch):
    import ai_brain
    srv = _server()
    url = f"http://127.0.0.1:{srv.server_port}/v1"
    cfg = {"ai_provider": "local", "local_ai_url": url, "local_ai_model": "gemma3:12b", "ai_language": "tr",
           "selected_persona": "argo"}
    monkeypatch.setattr(ai_brain, "load_config", lambda: dict(cfg))
    b = ai_brain.AIBrain()
    assert b.active_provider() == "local"
    reply = asyncio.run(b._complete("sys", "selam", max_tokens=40, use_history=False))
    assert reply.startswith("Oha kanka")
    assert SEEN[-1]["model"] == "gemma3:12b" and SEEN[-1]["messages"][0]["content"].startswith("sys\n\nKİMLİĞİN")
    t = asyncio.run(b.test_connection())
    assert t["ok"] and t["provider"] == "local"
    srv.shutdown()


def test_provider_order_and_offline(monkeypatch):
    import ai_brain
    cfg = {"ai_provider": "auto", "local_ai_model": "gemma3:12b"}
    monkeypatch.setattr(ai_brain, "load_config", lambda: dict(cfg))
    b = ai_brain.AIBrain()
    b.xai_key, b.client = "", None
    monkeypatch.setattr(b, "_init_client", lambda: None)
    assert b.active_provider() == "offline"         # anahtar yok ama yerele düşme izni yok: model yüklenmez
    cfg["local_ai_fallback"] = True
    assert b.active_provider() == "local"           # izin verildiyse yerel devreye girer
    cfg["local_ai_model"] = ""
    assert b.active_provider() == "offline"
    cfg["ai_provider"] = "local"
    assert b.active_provider() == "offline"         # yerel seçili ama model yok


def test_models_endpoint(monkeypatch):
    from fastapi.testclient import TestClient
    import server
    srv = _server()
    c = TestClient(server.app)
    r = c.get(f"/api/local_ai/models?url=http://127.0.0.1:{srv.server_port}/v1").json()
    assert r["ok"] and r["models"] == ["gemma3:12b", "qwen3:8b"]
    r = c.get("/api/local_ai/models?url=http://127.0.0.1:9/v1").json()   # kapalı port
    assert not r["ok"] and "ulaşılamadı" in r["error"]
    srv.shutdown()


def test_unload_sends_keep_alive_zero():
    import ai_brain
    srv_seen = []

    class H(FakeOllama):
        def do_POST(self):
            srv_seen.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self._json({})

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ai_brain.unload_local_model({"local_ai_url": f"http://127.0.0.1:{srv.server_port}/v1", "local_ai_model": "gemma3:12b"})
    assert srv_seen == [("/api/generate", {"model": "gemma3:12b", "keep_alive": 0})]
    ai_brain.unload_local_model({"local_ai_model": ""})   # model yoksa hiçbir şey göndermez
    srv.shutdown()
