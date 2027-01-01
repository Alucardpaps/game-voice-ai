"""Takım sesi dedektörü: sentetik konuşma / silah / gürültü."""
import io
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voice_listener import SpeechSegmenter, looks_like_echo, to_wav16k  # noqa: E402

SR = 48000
rng = np.random.default_rng(7)


def noise(sec, db):
    return (rng.standard_normal(int(SR * sec)) * 10 ** (db / 20)).astype(np.float32)


def voice(sec, f0=140.0, db=-24):
    """Konuşmaya benzer: temel frekans + harmonikler (≤3 kHz), 4 Hz hece zarfı, hafif perde oynaması."""
    t = np.arange(int(SR * sec)) / SR
    pitch = f0 * (1 + 0.06 * np.sin(2 * np.pi * 1.3 * t))
    phase = 2 * np.pi * np.cumsum(pitch) / SR
    x = sum((1.0 / k) * np.sin(k * phase) for k in range(1, 20) if k * f0 < 3000)
    env = 0.55 + 0.45 * np.sin(2 * np.pi * 4 * t) ** 2
    x = x * env
    x = x / np.max(np.abs(x)) * 10 ** (db / 20)
    return x.astype(np.float32)


def gunshots(n=4, db=-10):
    out = []
    for _ in range(n):
        burst = rng.standard_normal(int(SR * 0.12)) * np.exp(-np.linspace(0, 6, int(SR * 0.12)))
        out += [(burst * 10 ** (db / 20)).astype(np.float32), noise(0.25, -62)]
    return np.concatenate(out)


def run(sig):
    s = SpeechSegmenter(SR)
    out = []
    for i in range(0, len(sig), 960):  # 20 ms bloklar (gerçek akış gibi)
        out += s.push(sig[i:i + 960])
    out += s.push(noise(1.0, -62))      # sonda sessizlik: parça kapansın
    return out


def test_detects_teammate_speech_over_quiet_game():
    sig = np.concatenate([noise(1.0, -62), voice(1.6) + noise(1.6, -62)])
    segs = run(sig)
    assert len(segs) == 1
    assert 1.2 <= len(segs[0]) / SR <= 2.4


def test_ignores_gunfire_and_noise():
    assert run(np.concatenate([noise(1.0, -62), gunshots(6)])) == []
    assert run(noise(3.0, -20)) == []            # sürekli yüksek gürültü (rüzgâr/motor)


def test_too_short_is_dropped():
    assert run(np.concatenate([noise(1.0, -62), voice(0.35)])) == []


def test_long_talk_is_split():
    segs = run(np.concatenate([noise(0.5, -62), voice(12.0)]))
    assert len(segs) >= 2


def test_wav_is_16k():
    import soundfile as sf
    data, sr = sf.read(io.BytesIO(to_wav16k(voice(1.0), SR)))
    assert sr == 16000 and abs(len(data) - 16000) < 50


def test_echo_filter():
    assert looks_like_echo("oha kanka bot musun lan", ["Oha kanka, bot musun lan!"])
    assert not looks_like_echo("b site üç kişi geliyor", ["Oha kanka, bot musun lan!"])


def test_team_voice_reply_flow(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import auto_tracker

    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr", "team_voice_cooldown": 6.0})
    heard = iter(["aga bu el nasıl oynayalım", "Oha kanka bot musun lan", "a", "ikinci soru geldi kanka"])
    spoken, history = [], []

    async def fake_reply(text, **kw):
        return "Oha kanka bot musun lan!"

    async def fake_speak(text):
        spoken.append(text)

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None,
                              transcribe_wav_bytes=lambda wav, any_language=False: next(heard), speak_text=fake_speak),
        chat_history=history, append_history=history.append, last_heard_text="",
        deliver_mode=lambda kind: (False, True), type_in_game_chat=lambda *a, **k: None, voice_enabled=True,
        brain=SimpleNamespace(generate_response=fake_reply), _job_lock=None,
    )
    t = auto_tracker.AutoGameTracker(bot)
    t.loop = None

    async def run():
        for _ in range(4):
            await t._handle_team_voice(b"wav")

    asyncio.run(run())
    assert spoken == ["Oha kanka bot musun lan!"]              # yalnızca ilk konuşmaya cevap
    users = [h["user"] for h in history]
    assert "Oha kanka bot musun lan" not in users              # kendi yankısı yok sayıldı
    assert "a" not in users                                    # tek kelime yok sayıldı
    assert users[-1] == "ikinci soru geldi kanka" and history[-1]["bot"] == ""  # bekleme süresi: duyuldu, cevap yok
    assert all(h.get("source") == "team" for h in history)  # varsayılan kaynak: oyun


def test_discord_source_is_labelled(monkeypatch):
    import asyncio
    from types import SimpleNamespace
    import auto_tracker

    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr"})
    history = []

    async def fake_speak(text):
        pass

    async def fake_reply(text, **kw):
        return "Geliyorum kanka!"

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None,
                              transcribe_wav_bytes=lambda wav, any_language=False: "kanka gelsene buraya", speak_text=fake_speak),
        chat_history=history, append_history=history.append, last_heard_text="",
        deliver_mode=lambda kind: (False, True), type_in_game_chat=lambda *a, **k: None, voice_enabled=True,
        brain=SimpleNamespace(generate_response=fake_reply), _job_lock=None,
    )
    t = auto_tracker.AutoGameTracker(bot)
    asyncio.run(t._handle_team_voice(b"wav", "discord"))
    assert history[-1]["source"] == "discord" and history[-1]["bot"]
    assert t.team_voice_status["discord"]["last_text"] == "kanka gelsene buraya"
    assert t.team_voice_status["game"]["last_text"] == ""


def test_game_announcer_is_not_a_player():
    from voice_listener import is_game_radio
    for t in ("Throwing a grenade.", "Throwing smoke, counter-terrorists win.", "Let's roll.", "Need backup!", "Go go go!",
              "Let's call my brother."):   # üç ayrı maçta aynen duyuldu: karakter repliği
        assert is_game_radio(t), t
    for t in ("Yeah, let's back.", "guys need backup on b they are three", "kanka cover me diyorum sana duymuyor musun"):
        assert not is_game_radio(t), t
