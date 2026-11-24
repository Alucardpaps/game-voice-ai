"""Oyun içi yazılı sohbet: console.log okuma -> cevap -> doğru kanala yazma."""
import asyncio
import os
import sys
import threading
import time
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import auto_tracker  # noqa: E402


def test_enemy_and_team_chat_get_replies(tmp_path, monkeypatch):
    log = tmp_path / "console.log"
    log.write_text("eski satır\n", encoding="utf-8")
    monkeypatch.setattr(auto_tracker, "find_cs2_console_log", lambda: log)
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {
        "ai_language": "tr", "enemy_banter_enabled": True, "banter_spice": "normal"})

    typed, history = [], []

    async def fake_complete(system, user, max_tokens=50, use_history=False):
        return "Skor tablosuna bak da öyle konuş kanka!"

    async def fake_response(prompt):
        return "Tamam kanka, atıyorum!"

    async def fake_speak(text):
        pass

    loop = asyncio.new_event_loop()
    threading.Thread(target=loop.run_forever, daemon=True).start()
    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None, speak_text=fake_speak),
        brain=SimpleNamespace(_complete=fake_complete, generate_response=fake_response),
        text_enabled=True, _broadcast=lambda *_: None, append_history=history.append,
        deliver_mode=lambda kind: (True, False),
        type_in_game_chat=lambda text, team_only=False: typed.append((text, team_only)),
    )
    t = auto_tracker.AutoGameTracker(bot)
    t.loop = loop
    reader = threading.Thread(target=t._chat_log_loop, daemon=True)
    reader.start()
    time.sleep(0.5)

    with open(log, "a", encoding="utf-8") as f:
        # Rakip, all chat — satır iki parça halinde yazılıyor
        f.write("11/24 21:00:43  [HERKES] _FOGAN_‎ [ÖLÜ]: ")
        f.flush()
        time.sleep(0.4)
        f.write("ez noobs\n")
        f.flush()
        time.sleep(0.4)
        # Hemen ardından takım arkadaşı (farklı oyuncu: ortak soğuma yüzünden kaybolmamalı)
        f.write("11/24 21:00:44  [T] mehmet‎﹫Orta: aga drop atsana\n")
        f.write("11/24 21:00:45  [T] mehmet‎﹫Orta: hadi\n")  # aynı oyuncu hemen tekrar: soğuma
        f.flush()
    time.sleep(1.2)
    t._stop_event.set()
    loop.call_soon_threadsafe(loop.stop)

    assert ("Skor tablosuna bak da öyle konuş kanka!", False) in typed   # rakibe all chat
    assert ("Tamam kanka, atıyorum!", True) in typed                     # takıma takım sohbeti
    shown = [(h.get("sender"), h.get("source"), h.get("user")) for h in history if h.get("user")]
    replies = [(h.get("sender"), h.get("source"), h.get("bot")) for h in history if h.get("bot")]
    # Her mesaj panele düşer (cevap verilmeyen "hadi" dahil)
    assert ("_FOGAN_", "allchat", "ez noobs") in shown
    assert ("mehmet", "teamchat", "aga drop atsana") in shown
    assert ("mehmet", "teamchat", "hadi") in shown
    # Cevaplar ayrı satır, ses düğmesi yok
    assert ("_FOGAN_", "allchat", "Skor tablosuna bak da öyle konuş kanka!") in replies
    assert ("mehmet", "teamchat", "Tamam kanka, atıyorum!") in replies
    assert len(replies) == 2
    assert all(not h.get("audio_url") for h in history)


def test_reply_policy():
    from chat_policy import chat_reply_reason as r
    me = ["alucard"]
    # Rakip / all chat: yalnızca laf atma, selam, bize hitap
    assert r("ez noobs", True, me, "tr") == "flame"
    assert r("glhf", True, me, "tr") == "greeting"
    assert r("alucard bot musun", True, me, "tr") == "mention"
    assert r("что", True, me, "tr") is None
    assert r("who wants to trade skins", True, me, "en") is None
    assert r("ez noobs", True, me, "tr", banter_enabled=False) is None
    # Takım: soru, istek, övgü; düz callout ve gürültü cevapsız
    assert r("aga drop atsana", False, me, "tr") == "request"
    assert r("nerede bunlar?", False, me, "tr") == "question"
    assert r("helal kanka", False, me, "tr") == "praise"
    assert r("b 2", False, me, "tr") is None
    assert r("a site 3 kişi", False, me, "tr") is None
    assert r("xd", False, me, "tr") is None
