"""Sesli komutlar: yalnızca "bot ..." ile, doğru ayarı değiştirir, takıma söylenmez."""
import asyncio
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import voice_commands as vc  # noqa: E402

import auto_tracker  # noqa: E402

# bot_service içe aktarılınca gerçek servis kurulur: arka plan thread'leri (mikrofon vb.) testte başlamasın
auto_tracker.AutoGameTracker.start = lambda self: None


def test_parse_requires_wake_word():
    assert vc.parse("bot sus") == ("quiet", True)
    assert vc.parse("Bot, konuş!") == ("quiet", False)
    assert vc.parse("bot info kapat") == ("info", False)
    assert vc.parse("bot tarzı sert yap") == ("style", "grok")
    assert vc.parse("bot dili ingilizce yap") == ("lang", "en")
    assert vc.parse("bot özet") == ("summary", None)
    for normal in ("sus artık", "robot gibi oynuyorsun", "bot ne diyorsun", "aga bot musun", ""):
        assert vc.parse(normal) is None, normal


def test_run_command_changes_settings_without_speaking(monkeypatch):
    import bot_service as bs
    saved, spoken, history = {}, [], []
    monkeypatch.setattr(bs, "save_config", lambda u: saved.update(u) or saved)
    monkeypatch.setattr(bs, "load_config", lambda: {"ai_language": "tr"})

    async def speak(text, *a, **k):
        spoken.append(text)

    fake = SimpleNamespace(
        tracker=SimpleNamespace(_quiet_until=0.0),
        audio=SimpleNamespace(set_state=lambda *_: None, speak_text=speak),
        brain=SimpleNamespace(clear_history=lambda: None),
        append_history=history.append, _broadcast=lambda *_: None,
    )
    run = bs.BotService.run_voice_command

    assert asyncio.run(run(fake, "bot nasılsın")) is None              # komut değil
    assert asyncio.run(run(fake, "bot sus")) == "Tamam, 2 dakika susuyorum."
    assert fake.tracker._quiet_until > 0
    asyncio.run(run(fake, "bot info kapat"))
    asyncio.run(run(fake, "bot tarzı ciddi yap"))
    assert saved == {"radar_auto_callouts": False, "selected_persona": "tryhard"}
    assert spoken == []                                                  # onay takıma söylenmez
    assert all(h["source"] == "command" for h in history)
