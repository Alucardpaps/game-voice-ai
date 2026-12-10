"""İyileştirmeler ve regresyon testleri: GSI bomba çökmesi, think filtresi, sesli komutlar, geçmiş API, haritalar."""
import asyncio
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auto_tracker  # noqa: E402
import pytest  # noqa: E402
from pathlib import Path  # noqa: E402

_ROOT = Path(__file__).resolve().parent.parent

auto_tracker.AutoGameTracker.start = lambda self: None


def test_bomb_planted_without_position_does_not_crash(monkeypatch):
    """Normal maçta GSI bomb.position göndermez; CT tarafında NameError çıkmamalı."""
    import game_profiles
    import cs2_util

    monkeypatch.setattr(game_profiles, "get_profile", lambda *a, **k: SimpleNamespace(supports_gsi=True))
    monkeypatch.setattr(cs2_util, "resolve_cs2_callout", lambda *a, **k: "")
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr", "info_noise": "minimal"})

    emitted = []
    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        auto_mode=True, text_enabled=True, voice_enabled=False,
        _broadcast=lambda *_: None, deliver_mode=lambda k: (True, False),
        append_history=lambda *_: None, type_in_game_chat=lambda *a, **k: None,
    )
    t = auto_tracker.AutoGameTracker(bot)

    async def fake_emit(text, label, type_chat=True, speak=True):
        emitted.append((label, text))

    t._emit = fake_emit
    clock = [2000.0]
    monkeypatch.setattr(auto_tracker.time, "time", lambda: clock[0])

    def pkt(bomb_state="", phase="live"):
        return {
            "provider": {"steamid": "1"},
            "map": {"name": "de_mirage", "round": 1, "mode": "competitive",
                    "team_ct": {"score": 0}, "team_t": {"score": 0}},
            "round": {"phase": phase, "bomb": bomb_state},
            "bomb": {"state": bomb_state} if bomb_state else {},
            "player": {
                "steamid": "1", "name": "Tester", "team": "CT",
                "state": {"health": 100, "defusekit": True, "money": 3000, "flashed": 0, "burning": 0},
                "match_stats": {"kills": 0, "deaths": 0},
            },
        }

    async def run():
        await t.process_gsi_payload(pkt(""))
        clock[0] += 10.0
        await t.process_gsi_payload(pkt("planted"))
        await asyncio.sleep(0)

    asyncio.run(run())
    planted = [txt for lbl, txt in emitted if lbl == "BOMB_PLANTED"]
    assert len(planted) == 1
    assert "site belli değil" in planted[0] and "Kitim var" in planted[0]


def test_clean_reply_strips_thinking_tags_and_clean_history(monkeypatch):
    import ai_brain

    assert ai_brain._clean_reply("<think>iç düşünce burada\nsatır 2</think> B Site temiz!") == "B Site temiz!"
    assert ai_brain._clean_reply("<think>yarım kalan düşünce") == ""

    monkeypatch.setattr(ai_brain, "load_config", lambda: {"ai_provider": "local", "local_ai_model": "qwen3:8b", "ai_language": "tr"})
    b = ai_brain.AIBrain()

    async def fake_complete(sys_p, usr_p, max_tokens=70, use_history=True):
        return "Geldim kanka."

    monkeypatch.setattr(b, "_complete", fake_complete)
    reply = asyncio.run(b.generate_response("Takım arkadaşın 'Ali' yazdı: 'nerdesin'", remember_as="Ali: nerdesin"))
    assert reply == "Geldim kanka."
    assert b.history[-2]["parts"] == ["Ali: nerdesin"]


def test_audio_engine_adapts_mismatched_fixed_voice(monkeypatch):
    import audio_engine

    ae = audio_engine.AudioEngine()
    monkeypatch.setattr(audio_engine, "load_config", lambda: {"ai_language": "ru", "tts_voice": "tr-TR-AhmetNeural"})
    assert ae._tts_voice_and_lang("Привет")[1] == "ru-RU-DmitryNeural"

    monkeypatch.setattr(audio_engine, "load_config", lambda: {"ai_language": "tr", "tts_voice": "ru-RU-DmitryNeural"})
    assert ae._tts_voice_and_lang("Selam")[1] == "tr-TR-AhmetNeural"

    monkeypatch.setattr(audio_engine, "load_config", lambda: {"ai_language": "ru", "tts_voice": "en-US-AndrewMultilingualNeural"})
    assert ae._tts_voice_and_lang("Привет")[1] == "en-US-AndrewMultilingualNeural"


def test_new_voice_commands_and_execution(monkeypatch):
    import bot_service as bs
    import voice_commands as vc

    assert vc.parse("bot ses kapat") == ("voice", False)
    assert vc.parse("bot ses aç") == ("voice", True)
    assert vc.parse("bot ekonomi aç") == ("money", True)
    assert vc.parse("bot dalaşma kapat") == ("banter", False)
    assert vc.parse("bot geçmiş") == ("history", None)
    assert vc.parse("bot temizle") == ("clear", None)
    assert vc.parse("bot rekabetçi mod") == ("preset", "rekabetci")

    saved, events, history = {}, [], []
    monkeypatch.setattr(bs, "save_config", lambda u: saved.update(u) or saved)
    monkeypatch.setattr(bs, "load_config", lambda: {"ai_language": "tr", "tts_voice": "tr-TR-AhmetNeural"})

    fake = SimpleNamespace(
        tracker=SimpleNamespace(_quiet_until=0.0),
        audio=SimpleNamespace(set_state=lambda *_: None),
        brain=SimpleNamespace(clear_history=lambda: None),
        voice_enabled=True,
        chat_history=[{"user": "x", "bot": "y"}],
        append_history=history.append,
        _broadcast=events.append,
    )
    asyncio.run(bs.BotService.run_voice_command(fake, "bot ses kapat"))
    assert saved["voice_playback_enabled"] is False and fake.voice_enabled is False
    assert {"type": "voice_playback_state", "enabled": False} in events

    asyncio.run(bs.BotService.run_voice_command(fake, "bot dili rusça"))
    assert saved["ai_language"] == "ru" and saved["tts_voice"] == "ru-RU-DmitryNeural"

    asyncio.run(bs.BotService.run_voice_command(fake, "bot temizle"))
    assert fake.chat_history == [] and {"type": "clear_history"} in events


def test_match_history_delete_clear_and_endpoints(tmp_path, monkeypatch):
    import match_history
    import server
    from fastapi.testclient import TestClient

    match_history.save({"map": "Mirage", "rounds": 10, "kills": 12, "deaths": 8, "score_us": 13, "score_them": 5},
                       match_id="m1", status="finished")
    match_history.save({"map": "Inferno", "rounds": 12, "kills": 15, "deaths": 10, "score_us": 10, "score_them": 13},
                       match_id="m2", status="finished")
    assert len(match_history.load()) == 2

    c = TestClient(server.app)
    r = c.post("/api/match/history/delete", json={"id": "m1"}).json()
    assert r["ok"] is True
    assert [m["id"] for m in match_history.load()] == ["m2"]

    r2 = c.post("/api/match/history/clear").json()
    assert r2["ok"] is True and r2["removed"] == 1
    assert match_history.load() == []

    diag = c.get("/api/diagnostics").json()
    assert "provider" in diag and "game_voice" in diag and "discord_voice" in diag


def test_new_cs2_maps():
    import cs2_context

    assert cs2_context.map_display("de_mills") == "Mills"
    assert cs2_context.map_display("de_thera") == "Thera"
    assert cs2_context.map_display("cs_office") == "Office"
    assert "CT" in cs2_context.bomb_site_tip("de_thera", "CT", "A Site", "tr")
    assert cs2_context.bomb_site_tip("cs_office", "CT", "A Site", "tr") == ""
    # Bazı hazır cümlelerde isim yok: rastgele tek seçime değil, havuza bakılır
    assert any("Can" in cs2_context.offline_taunt("tr", "Can", {"map": "cs_italy"}) for _ in range(80))


def test_extended_personas_voices_and_commands(monkeypatch):
    import ai_brain
    import audio_engine
    import personas
    import tone
    import voice_commands as vc

    required = ("female", "egirl", "male_alpha", "nonbinary", "femboy",
                "tony_stark", "gollum", "yoda", "gandalf", "gimli",
                "dr_strange", "thanos", "anime_girl", "jim_carrey", "hamambocegi")
    for pid in required:
        assert pid in personas.EXTENDED_PERSONAS
        assert pid in ai_brain.PERSONA_PROMPTS_TR
        assert pid in ai_brain.PERSONA_PROMPTS_EN
        assert pid in ai_brain.PERSONA_PROMPTS_RU
        assert pid in audio_engine.PERSONA_VOICE_MAP
        assert pid in tone.TONES

    assert vc.parse("bot tarzı tony stark") == ("style", "tony_stark")
    assert vc.parse("bot tarzı hamamböceği yap") == ("style", "hamambocegi")
    assert vc.parse("bot tarzı anime kızı") == ("style", "anime_girl")
    assert vc.parse("bot tarzı kadın") == ("style", "female")
    assert vc.parse("bot meme hamamböceği") == ("meme", "hamamböceği")
    assert vc.parse("bot meme thanos") == ("meme", "thanos")

    # Karakter ve cinsiyet temaları varsayılan ses yerine kendi ses profilini kullanır
    ae = audio_engine.AudioEngine()
    monkeypatch.setattr(audio_engine, "load_config", lambda: {
        "ai_language": "tr", "tts_voice": "tr-TR-AhmetNeural", "selected_persona": "anime_girl"
    })
    _eng, v, _l, _r, pitch = ae._tts_voice_and_lang("B-baka!")
    assert v == "tr-TR-EmelNeural" and "+18" in pitch


@pytest.mark.skipif(not (_ROOT / "meme_sounds" / "manifest.json").exists(),
                    reason="meme_sounds/ indirilmemiş (git deposunda yok)")
def test_meme_library_endpoints_and_playback(tmp_path, monkeypatch):
    import io
    import numpy as np
    import soundfile as sf
    import meme_audio
    import server
    from fastapi.testclient import TestClient

    monkeypatch.setattr(meme_audio, "user_dir", lambda: tmp_path / "user_memes")

    # 1) Paketli gerçek indirilmiş memeler listede ve okunabilir olmalı
    items = meme_audio.list_memes()
    ids = {m["id"] for m in items}
    assert {"hamam_bocegi", "autotune_roach", "gollum_precious", "tony_stark_cave", "yoda_death", "thanos_snap"} <= ids
    roach = meme_audio.find_meme("hamamböceği")
    assert roach is not None
    loaded = meme_audio.load_audio(roach["id"], max_seconds=2.0)
    assert loaded is not None and len(loaded[0]) > 0 and loaded[1] > 0

    # 2) Sahte HTTP indirme doğrulaması (gerçek WAV ile)
    buf = io.BytesIO()
    sf.write(buf, np.zeros(8000, dtype=np.float32), 16000, format="WAV")
    wav_bytes = buf.getvalue()

    class FakeResp:
        status_code = 200
        content = wav_bytes

        def raise_for_status(self):
            pass

    import requests
    monkeypatch.setattr(requests, "get", lambda *a, **k: FakeResp())
    dl = meme_audio.download_meme("https://www.myinstants.com/media/sounds/test-roach.mp3", "Test Roach", "hamambocegi")
    assert dl["id"] == "test_roach" and meme_audio.get_meme_path("test_roach").exists()

    c = TestClient(server.app)
    assert len(c.get("/api/personas").json()["personas"]) >= 25
    assert len(c.get("/api/memes?category=hamambocegi").json()["memes"]) >= 4
    f_resp = c.get("/api/memes/file/hamam_bocegi")
    assert f_resp.status_code == 200 and len(f_resp.content) > 500


@pytest.mark.skipif(not (_ROOT / "meme_sounds" / "manifest.json").exists(),
                    reason="meme_sounds/ indirilmemiş (git deposunda yok)")
def test_action_wheel_meme_switch_and_hotkey(tmp_path, monkeypatch):
    import asyncio
    import config
    import action_wheel_bridge as awb
    import server
    from fastapi.testclient import TestClient

    # Varsayılan kısayol NVIDIA Alt+Z ile çakışmayan F2 olmalı
    assert config.DEFAULT_CONFIG["action_wheel_hotkey"] == "f2"

    # Config kaydı sırasında action_wheel_hotkey değişirse hotkey.reload() çağrılmalı
    reloads = []
    monkeypatch.setattr(server, "load_config", lambda: dict(config.DEFAULT_CONFIG))
    monkeypatch.setattr(server, "save_config", lambda u: {**config.DEFAULT_CONFIG, **u})
    monkeypatch.setattr(server.bot_service.hotkey, "reload", lambda: reloads.append(True))
    monkeypatch.setattr(server.bot_service, "_broadcast", lambda *a, **k: None)

    c = TestClient(server.app)
    r_cfg = c.post("/api/config", json={"action_wheel_hotkey": "alt+x"})
    assert r_cfg.status_code == 200 and len(reloads) == 1

    # Sayfalar ve geçiş API'si (Taktik, Meme ve 2025-2026 Türk AI Hamamböceği & Turkroach)
    awb.action_wheel_bridge.set_page("tactic")
    items_res = c.get("/api/wheel/items").json()
    assert len(items_res["pages"]["tactic"]) == 8
    assert len(items_res["pages"]["meme"]) == 8
    assert len(items_res["pages"]["roach"]) == 8
    assert items_res["pages"]["meme"][0]["meme_id"] == "hamam_bocegi"
    assert items_res["pages"]["roach"][0]["meme_id"] == "doktur_yokmu"

    # Yalnızca Türk hamamböceği & Turkroach sesleri hamambocegi kategorisinde olmalı
    roach_cat_ids = {m["id"] for m in c.get("/api/memes?category=hamambocegi").json()["memes"]}
    assert {
        "doktur_yokmu", "mirac_lulululu", "lvbel_c5", "blok3_ask",
        "mehter_turkroach", "turk_roach_clip", "hamam_bocegi", "autotune_roach", "bentley_bocek",
    } <= roach_cat_ids
    assert not (roach_cat_ids & {"oggy_roach", "oggy_loud", "anil_cockroach", "la_cucaracha", "sinek_sesi"})

    p_res = c.post("/api/wheel/page", json={"page": "roach"}).json()
    assert p_res["page"] == "roach" and awb.action_wheel_bridge.page == "roach"

    # Seçili hamambocegi teması AI makrolarının offline havuzunda 7 alt-kültür repliği döndürür
    from personas import get_persona_macro_pool
    for topic in ("doktur", "akil", "kavga", "diva", "rap", "meslek", "turkroach"):
        assert len(get_persona_macro_pool("hamambocegi", topic, "tr")) >= 4

    import ai_brain as ab_mod
    monkeypatch.setattr(ab_mod, "load_config", lambda: {
        **config.DEFAULT_CONFIG, "ai_provider": "offline", "selected_persona": "hamambocegi", "ai_language": "tr"
    })
    brain_roach = ab_mod.AIBrain()
    macro_reply = asyncio.run(brain_roach.generate_ai_macro("roast"))
    assert macro_reply in get_persona_macro_pool("hamambocegi", "roast", "tr")

    # Sesli hamamböceği meme dilimi (ör. mahalle kavgası / diva) -> speak_phrase çağrılır
    spoken = []

    async def fake_speak_phrase(text, label="", also_type=True, team_only=True):
        spoken.append((text, label))

    monkeypatch.setattr(server.bot_service, "speak_phrase", fake_speak_phrase)
    rs_res = c.post("/api/wheel/fire", json={"kind": "roach_say:diva"}).json()
    assert rs_res["status"] == "success" and len(spoken) == 1 and rs_res["text"] == spoken[0][0]

    # Meme dilimini ateşleme -> play_meme(force=True) çağrılır
    played = []

    async def fake_play_meme(q="", auto_download=True, force=False):
        played.append((q, auto_download, force))
        return {"id": q or "hamam_bocegi", "title": "Hamam Böceği"}

    monkeypatch.setattr(server.bot_service, "play_meme", fake_play_meme)
    fire_res = c.post("/api/wheel/fire", json={"kind": "meme:hamam_bocegi"}).json()
    assert fire_res["status"] == "success" and "Hamam Böceği" in fire_res["text"]
    assert played == [("hamam_bocegi", True, True)]

    # Bridge klavye kısayolu aktif sayfayı kullanmalı
    loop = asyncio.new_event_loop()
    try:
        monkeypatch.setattr(server.bot_service, "loop", loop)
        scheduled = []

        def fake_rcts(coro, lp):
            coro.close()
            scheduled.append(lp)

        monkeypatch.setattr(awb.asyncio, "run_coroutine_threadsafe", fake_rcts)
        awb.action_wheel_bridge.set_page("meme")
        awb.action_wheel_bridge._key_fire(0)
        assert scheduled == [loop]
    finally:
        awb.action_wheel_bridge.set_page("tactic")
        loop.close()

    # /wheel HTML & CSS: kare .corner kutuları kaldırılmış, Meme + Böcek geçişi ve tam saydam arka plan
    html = c.get("/wheel").text
    assert 'id="btn-page-meme"' in html and 'id="btn-page-tactic"' in html and 'id="btn-page-roach"' in html
    assert 'class="corner' not in html
    css = c.get("/static/wheel.css").text
    assert "transparent !important" in css
    from pathlib import Path
    da_text = (Path(__file__).resolve().parent.parent / "desktop_app.py").read_text(encoding="utf-8")
    assert "transparent=True" in da_text and "DwmSetWindowAttribute(hwnd, 38" in da_text
