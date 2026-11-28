"""Maç geçmişi, hızlı profiller, kendi cümlelerin, takım morali."""
import asyncio
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auto_tracker  # noqa: E402

auto_tracker.AutoGameTracker.start = lambda self: None  # arka plan thread'leri testte başlamasın


def _summary(kills, deaths, adr, us, them):
    return {"map": "Mirage", "score_us": us, "score_them": them, "result": "win" if us > them else "loss",
            "kills": kills, "assists": 1, "deaths": deaths, "kd": round(kills / max(1, deaths), 2), "adr": adr,
            "rounds": us + them, "mvp_rounds": 2, "longest_streak": 3, "moments": [], "minutes": 35}


def test_match_history_and_trend(tmp_path, monkeypatch):
    import paths
    import match_history
    monkeypatch.setattr(paths, "app_dir", lambda: tmp_path)
    match_history.save({"rounds": 0})                       # oynanmamış maç kaydedilmez
    for i in range(5):
        match_history.save(_summary(10, 15, 60, 9, 13))      # önceki 5: kötü
    for i in range(5):
        match_history.save(_summary(20, 10, 95, 13, 8))      # son 5: iyi
    s = match_history.stats()
    assert s["overall"]["matches"] == 10
    assert s["last5"]["winrate"] == 100 and s["prev5"]["winrate"] == 0
    assert s["trend"]["adr"] == 35 and s["trend"]["kd"] > 0
    txt = match_history.text("tr")
    assert "Maç geçmişi" in txt and "13-8" in txt and "▲" in txt


def test_presets_apply_and_voice_command(monkeypatch):
    import presets
    import voice_commands
    import config
    saved = {}
    monkeypatch.setattr(config, "save_config", lambda u: saved.update(u) or saved)
    events = []
    bot = SimpleNamespace(voice_enabled=True, text_enabled=True, _broadcast=events.append)
    res = asyncio.run(presets.apply(bot, "sessiz"))
    assert res["id"] == "sessiz" and bot.voice_enabled is False and saved["voice_playback_enabled"] is False
    assert saved["enemy_banter_enabled"] is False
    assert asyncio.run(presets.apply(bot, "yok-boyle")) == {}
    assert voice_commands.parse("bot mod rekabetçi") == ("preset", "rekabetci")
    assert voice_commands.parse("bot profil eğlence") == ("preset", "eglence")
    assert voice_commands.parse("bot mod falan") is None


def test_custom_phrases_api(tmp_path, monkeypatch):
    import config
    from fastapi.testclient import TestClient
    store = {"custom_phrases": []}
    monkeypatch.setattr(config, "load_config", lambda: dict(store))
    monkeypatch.setattr(config, "save_config", lambda u: store.update(u) or store)
    import server
    monkeypatch.setattr(server, "load_config", config.load_config)
    monkeypatch.setattr(server, "save_config", config.save_config)
    c = TestClient(server.app)
    assert c.post("/api/phrases", json={"text": "  Beyler   eco  "}).json()["phrases"] == ["Beyler eco"]
    c.post("/api/phrases", json={"text": "Rush B"})
    c.post("/api/phrases", json={"text": "Beyler eco"})          # tekrar: başa değil sona taşınır, çoğalmaz
    assert c.get("/api/phrases").json()["phrases"] == ["Rush B", "Beyler eco"]
    assert c.post("/api/phrases", json={"text": "   "}).status_code == 400
    assert c.post("/api/phrases/delete", json={"text": "Rush B"}).json()["phrases"] == ["Beyler eco"]


def test_team_morale_calms_once(monkeypatch):
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr"})
    events, emitted = [], []
    bot = SimpleNamespace(_broadcast=events.append, audio=SimpleNamespace(is_speaking=False))
    t = auto_tracker.AutoGameTracker(bot)
    loop = asyncio.new_event_loop()
    t.loop = loop

    async def fake_emit(text, label, type_chat=True, speak=True):
        emitted.append((label, text))

    t._emit = fake_emit
    clock = [1000.0]
    monkeypatch.setattr(auto_tracker.time, "time", lambda: clock[0])
    import threading
    th = threading.Thread(target=loop.run_forever, daemon=True)
    th.start()
    for dt in (0, 20, 20):          # 2 dk içinde 3 sinirli mesaj
        clock[0] += dt
        t._note_team_mood()
    for dt in (10, 10, 10):         # 5 dk dolmadan tekrar: söylenmez
        clock[0] += dt
        t._note_team_mood()
    import time as _t
    _t.sleep(0.2)
    loop.call_soon_threadsafe(loop.stop)
    assert [e for e in emitted if e[0] == "MORAL"] and len(emitted) == 1
    assert any(isinstance(e, dict) and e.get("type") == "morale" for e in events)
