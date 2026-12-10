"""Başka dile kendi dilinde cevap + dil ricası, özgün cevap seçimi ve hızlı yerel ses."""
import asyncio
import os
import sys
from types import SimpleNamespace

import numpy as np
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auto_tracker  # noqa: E402

auto_tracker.AutoGameTracker.start = lambda self: None

import ai_brain  # noqa: E402
import audio_engine  # noqa: E402
import fast_tts  # noqa: E402
import languages  # noqa: E402


@pytest.mark.parametrize("text,lang", [
    ("привет как дела", "ru"), ("раш б", "ru"), ("cyka blyat idi nahui", "ru"), ("привіт як справи друже", "uk"),
    ("why are you playing like this", "en"), ("naber kanka nasil gidiyor", "tr"), ("warum machst du das alter", "de"),
    ("kurwa co ty robisz", "pl"), ("porque no juegas bien", "es"), ("안녕", "ko"),
])
def test_detects_chat_languages(text, lang):
    assert languages.detect(text) == lang


@pytest.mark.parametrize("text", ["gg wp", "nice shot bro", "rush b pls", "one more a ramp", "ez", "drop awp", "b ye gelin", "?", ""])
def test_shared_gamer_slang_is_never_foreign(text):
    for own in ("tr", "en", "ru"):
        assert languages.foreign(text, own) is None


def test_every_language_can_ask_for_every_own_language():
    for their in languages.SUPPORTED:
        for own in languages.OWN_LANGS:
            assert bool(languages.ask_line(their, own)) == (their != own)
    assert "по-английски" in languages.ask_line("ru", "en") and "по-турецки" in languages.ask_line("ru", "tr")


def test_wrong_language_reply_is_caught():
    assert languages.wrong_language("that's nice, Veli", "tr")
    assert languages.wrong_language("sure bro", "ru")
    assert not languages.wrong_language("eyvallah kanka, sen de iyiydin", "tr")
    assert not languages.wrong_language("ну это от команды зависит", "ru")


def _tracker(monkeypatch, cfg, foreign="нормально всё будет", own_reply="eyvallah, sen de iyiydin", provider="local"):
    monkeypatch.setattr(auto_tracker, "load_config", lambda: dict(cfg))
    monkeypatch.setattr(languages, "asks", languages.AskLimiter())
    calls = {"foreign": [], "own": [], "sent": []}

    async def reply_foreign(text, their, **kw):
        calls["foreign"].append((text, their, kw))
        return foreign

    async def generate_response(prompt, **kw):
        calls["own"].append(prompt)
        return own_reply

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None), text_enabled=True, voice_enabled=False,
        brain=SimpleNamespace(reply_foreign=reply_foreign, generate_response=generate_response, active_provider=lambda: provider),
        append_history=lambda *_: None, chat_history=[], _job_lock=None,
        type_in_game_chat=lambda text, team_only: calls["sent"].append(text))
    return auto_tracker.AutoGameTracker(bot), calls


def test_foreign_chat_gets_reply_in_their_language_and_a_request(monkeypatch):
    t, calls = _tracker(monkeypatch, {"ai_language": "en"})
    asyncio.run(t._process_chat_message("Ivan", "привет как дела бро"))
    asyncio.run(t._process_chat_message("Ivan", "что будем делать"))
    assert [c[1] for c in calls["foreign"]] == ["ru", "ru"]
    assert calls["sent"][0].startswith("нормально всё будет") and "английски" in calls["sent"][0]
    assert calls["sent"][1] == "нормально всё будет"     # aynı kişiye her mesajda hatırlatılmaz


def test_foreign_request_survives_ai_failure_and_never_invents_info(monkeypatch):
    t, calls = _tracker(monkeypatch, {"ai_language": "tr"}, foreign="")
    asyncio.run(t._process_chat_message("Ivan", "привет как дела бро"))
    assert "турецки" in calls["sent"][0]
    asyncio.run(t._process_chat_message("Oleg", "где они"))
    assert len(calls["foreign"]) == 1 and "турецки" in calls["sent"][1]   # konum sorusu AI'ye gitmez


def test_foreign_handling_respects_silence_callouts_and_setting(monkeypatch):
    t, calls = _tracker(monkeypatch, {"ai_language": "en"})
    for msg in ("заткнись", "раш б"):
        asyncio.run(t._process_chat_message("Ivan", msg))
    assert calls["sent"] == []
    t, calls = _tracker(monkeypatch, {"ai_language": "en", "multilingual_reply": False})
    asyncio.run(t._process_chat_message("Ivan", "привет как дела бро"))
    assert calls["foreign"] == []


def test_foreign_voice_reply(monkeypatch):
    t, _ = _tracker(monkeypatch, {"ai_language": "tr"}, foreign="Relax, we got this.")
    reply = asyncio.run(t._voice_reply("what are you doing there", "tr"))
    assert reply.startswith("Relax, we got this.") and "Turkish" in reply


def test_praise_is_fresh_with_ai_and_ready_line_without(monkeypatch):
    t, calls = _tracker(monkeypatch, {"ai_language": "tr"})
    asyncio.run(t._process_chat_message("Ali", "iyi oynadın kanka"))
    assert calls["sent"] == ["eyvallah, sen de iyiydin"]
    for kw in ({"own_reply": ""}, {"provider": "offline"}):
        t, calls = _tracker(monkeypatch, {"ai_language": "tr"}, **kw)
        asyncio.run(t._process_chat_message("Ali", "iyi oynadın kanka"))
        assert len(calls["sent"]) == 1 and calls["sent"][0]


def test_local_retries_only_bad_candidates(monkeypatch):
    cfg = {"ai_provider": "local", "local_ai_model": "x", "ai_language": "tr"}
    monkeypatch.setattr(ai_brain, "load_config", lambda: dict(cfg))
    import identity
    monkeypatch.setattr(identity, "recent", lambda: ["sakin ol bu el bizim"])
    b = ai_brain.AIBrain()
    answers = iter(["sakin ol bu el bizim", "that's what you think", "acele etme, plan basit."])
    monkeypatch.setattr(b, "_local_complete_sync", lambda *a, **k: next(answers))
    assert b._local_best_sync("s", "u", 40, False, "tr") == "acele etme, plan basit."
    answers = iter(["hallederiz, rahat ol.", "kullanılmamalı bu cevap"])
    assert b._local_best_sync("s", "u", 40, False, "tr") == "hallederiz, rahat ol."
    assert next(answers)   # ilk cevap iyiyse ikinci aday hiç üretilmez
    monkeypatch.setattr(b, "_local_complete_sync", lambda *a, **k: "what are you doing there")
    assert b._local_best_sync("s", "u", 40, False, "tr") == ""


def test_speech_plan_follows_text_language_and_keeps_gender(monkeypatch):
    cfg = {"ai_language": "en", "tts_voice": "en-US-AvaMultilingualNeural", "tts_engine": "fast"}
    monkeypatch.setattr(audio_engine, "load_config", lambda: dict(cfg))
    ae = audio_engine.AudioEngine()
    own, ru = ae.speech_plan("I got mid this round"), ae.speech_plan("спокойно, следующий наш")
    assert own["lang"] == "en" and ru["lang"] == "ru"
    assert own["fast_voice"] == ru["fast_voice"] and own["fast_voice"].startswith("F")   # aynı kişi
    assert ru["edge_voice"] == "ru-RU-SvetlanaNeural"
    cfg["tts_voice"] = "fast:M3"
    assert ae.speech_plan("I got mid this round")["fast_voice"] == "M3"
    cfg.update(tts_engine="edge", tts_voice="tr-TR-AhmetNeural")
    assert ae.speech_plan("I got mid this round")["fast_voice"] == ""


def test_fast_voice_is_used_when_ready_and_falls_back_to_edge(monkeypatch, tmp_path):
    cfg = {"ai_language": "tr", "tts_voice": "tr-TR-AhmetNeural"}
    monkeypatch.setattr(audio_engine, "load_config", lambda: dict(cfg))
    monkeypatch.setattr(audio_engine, "tts_cache_dir", lambda: tmp_path)
    audio_engine._TTS_MEM.clear()
    edge = []

    class FakeEdge:
        def __init__(self, text, voice, **kw):
            edge.append(voice)

        async def stream(self):
            raise RuntimeError("ağ yok")
            yield

    monkeypatch.setattr(audio_engine.edge_tts, "Communicate", FakeEdge)
    ae = audio_engine.AudioEngine()
    monkeypatch.setattr(fast_tts, "ensure_loading", lambda: False)
    monkeypatch.setitem(fast_tts._state, "status", "downloading")
    assert asyncio.run(ae.generate_speech_audio("Beyler bu el bizim")) is None and edge   # hazır değil -> Edge denenir
    edge.clear()
    monkeypatch.setattr(fast_tts, "ensure_loading", lambda: True)
    made = []

    def synth(text, voice, lang, speed, steps):
        made.append((voice, lang))
        return np.sin(np.linspace(0, 900, 44100, dtype=np.float32)), 44100

    monkeypatch.setattr(fast_tts, "synthesize", synth)
    for _ in range(2):
        data, fs = asyncio.run(ae.generate_speech_audio("Beyler bu el bizim"))
        assert fs == 44100 and len(data)
    assert len(made) == 1 and made[0][0].startswith("M") and made[0][1] == "tr" and not edge   # ikincisi önbellekten


def test_local_recognition_is_used_first_and_falls_back(monkeypatch):
    import audio_engine
    import local_stt
    eng = audio_engine.AudioEngine.__new__(audio_engine.AudioEngine)
    monkeypatch.setattr(audio_engine, "load_config", lambda: {"ai_language": "tr", "stt_engine": "local"})
    monkeypatch.setattr(eng, "_transcribe_google_any", lambda wav, own: "internetten", raising=False)
    monkeypatch.setattr(local_stt, "ensure_loading", lambda: True)
    monkeypatch.setattr(local_stt, "transcribe", lambda wav: "привет как дела")
    assert eng.transcribe_wav_bytes(b"x", True) == "привет как дела"
    monkeypatch.setattr(local_stt, "transcribe", lambda wav: "")          # sessizlik: internete de sorulmaz
    assert eng.transcribe_wav_bytes(b"x", True) == ""
    monkeypatch.setattr(local_stt, "ensure_loading", lambda: False)       # model iniyor
    assert eng.transcribe_wav_bytes(b"x", True) == "internetten"


def test_local_recognition_rejects_wrong_script(monkeypatch):
    import types

    import local_stt
    import numpy as np
    from voice_listener import to_wav16k
    res = types.SimpleNamespace(text="rush, smoke bende kanka")
    stream = types.SimpleNamespace(accept_waveform=lambda *_: None, result=res)
    monkeypatch.setattr(local_stt, "_engine", types.SimpleNamespace(create_stream=lambda: stream, decode_stream=lambda s: None))
    wav = to_wav16k(np.ones(16000, dtype=np.float32) * 0.1, 16000)
    assert local_stt.transcribe(wav) == "rush, smoke bende kanka"
    res.text = "칸카 베이어 러시"          # gürültüde yanlış alfabe: çevrimiçi tanımaya bırakılır
    assert local_stt.transcribe(wav) is None
