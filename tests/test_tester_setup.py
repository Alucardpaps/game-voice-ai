"""10 tester turu — ayar kaybı, bozuk config.json, kurulumun elle seçimi ezmesi."""
import json
import threading

import auto_setup
import config


def test_concurrent_saves_keep_every_value():
    errs = []

    def work(n):
        for i in range(15):
            config.save_config({f"k{n}": i})
            if config.load_config().get(f"k{n}") != i:
                errs.append((n, i))
    config.save_config({"player_name": "alucard", "gemini_api_key": "test-key-123"})
    ts = [threading.Thread(target=work, args=(n,)) for n in range(4)]
    [t.start() for t in ts]; [t.join() for t in ts]
    saved = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))
    assert not errs and all(saved[f"k{n}"] == 14 for n in range(4))
    assert saved["player_name"] == "alucard" and saved["gemini_api_key"] == "test-key-123"


def test_bom_and_ansi_files_are_read():
    body = json.dumps({"player_name": "Şahin", "gemini_api_key": "test-key-123"}, ensure_ascii=False)
    for raw in (body.encode("utf-8-sig"), body.encode("cp1254")):
        config.CONFIG_FILE.write_bytes(raw)
        config._cache.update(mtime=None, data=None)
        config.save_config({"tts_rate": "+5%"})
        saved = json.loads(config.CONFIG_FILE.read_text(encoding="utf-8"))
        assert saved["player_name"] == "Şahin" and saved["gemini_api_key"] == "test-key-123"


def test_broken_file_is_backed_up_before_overwrite():
    config.CONFIG_FILE.write_text('{"gemini_api_key": "test-key-123",', encoding="utf-8")
    config.save_config({"player_name": "x"})
    kept = list(config.CONFIG_FILE.parent.glob("config.bozuk-*.json"))
    assert kept and "test-key-123" in kept[0].read_text(encoding="utf-8")


def test_wrong_types_fall_back_to_defaults():
    config.CONFIG_FILE.write_text(json.dumps({"ai_provider": 1, "custom_phrases": "merhaba", "radar_enabled": "x", "player_name": "ok"}), encoding="utf-8")
    c = config.load_config()
    assert (c["ai_provider"], c["custom_phrases"], c["radar_enabled"], c["player_name"]) == ("auto", [], True, "ok")


def test_env_key_is_not_written_to_disk(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "env-only-test-key")
    assert config.save_config({"player_name": "x"})["gemini_api_key"] == "env-only-test-key"
    assert "env-only-test-key" not in config.CONFIG_FILE.read_text(encoding="utf-8")


def test_setup_keeps_hand_picked_keys(monkeypatch):
    monkeypatch.setattr(auto_setup, "read_cs2_binds", lambda: {"+voicerecord": "f", "messagemode": "g"})
    config.save_config({"active_game": "cs2", "game_ptt_key": "both"})
    auto_setup._cs2_keys_step()
    c = config.load_config()
    assert c["game_ptt_key"] == "both" and c["game_chat_key"] == "g"
    monkeypatch.setattr(auto_setup, "read_cs2_binds", lambda: {"messagemode": "h"})
    auto_setup._cs2_keys_step()   # kurulumun kendi seçtiği tuş güncellenebilir
    assert config.load_config()["game_chat_key"] == "h"


def test_setup_does_not_pick_embedding_or_huge_model(monkeypatch):
    import requests

    def fake(models):
        class R:
            raise_for_status = staticmethod(lambda: None)
            json = staticmethod(lambda: {"data": [{"id": m} for m in models]})
        monkeypatch.setattr(requests, "get", lambda *a, **k: R)
    for models, want in ((["nomic-embed-text", "qwen2.5:7b"], "qwen2.5:7b"), (["qwen2.5-coder:32b", "llama3.2:3b"], "llama3.2:3b")):
        config.save_config({"ai_provider": "auto", "local_ai_model": ""})
        fake(models)
        auto_setup._ai_step()
        assert config.load_config()["local_ai_model"] == want


def test_api_key_can_be_cleared_and_blank_is_ignored(monkeypatch):
    from fastapi.testclient import TestClient
    import server
    c = TestClient(server.app)
    config.save_config({"xai_api_key": "test-key-123456"})
    c.post("/api/config", json={"xai_api_key": "   "})
    assert config.load_config()["xai_api_key"] == "test-key-123456"
    c.post("/api/config", json={"clear_keys": ["xai_api_key"]})
    assert config.load_config()["xai_api_key"] == ""
