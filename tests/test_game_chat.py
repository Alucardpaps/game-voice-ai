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

    async def fake_response(prompt, **kw):
        return "AI cevabı"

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
        f.write("11/24 21:00:43  [HERKES] rakip_oyuncu‎ [ÖLÜ]: ")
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
    team_replies = [x for x, team in typed if team]
    assert len(team_replies) == 1 and team_replies[0] != "AI cevabı"   # drop isteği: türüne göre hazır cevap
    assert "atıyorum" not in team_replies[0]                             # yapılmamış eylem iddiası yok
    shown = [(h.get("sender"), h.get("source"), h.get("user")) for h in history if h.get("user")]
    replies = [(h.get("sender"), h.get("source"), h.get("bot")) for h in history if h.get("bot")]
    # Her mesaj panele düşer (cevap verilmeyen "hadi" dahil)
    assert ("rakip_oyuncu", "allchat", "ez noobs") in shown
    assert ("mehmet", "teamchat", "aga drop atsana") in shown
    assert ("mehmet", "teamchat", "hadi") in shown
    # Cevaplar ayrı satır, ses düğmesi yok
    assert ("rakip_oyuncu", "allchat", "Skor tablosuna bak da öyle konuş kanka!") in replies
    assert any(r[0] == "mehmet" and r[1] == "teamchat" for r in replies)
    assert len(replies) == 2
    assert all(not h.get("audio_url") for h in history)


def test_reply_by_type():
    from conversation_analysis import decide_reply

    def mode(text, channel="team", **kw):
        kw.setdefault("reply_mode", "selective")
        d = decide_reply(text, channel=channel, lang="tr", my_names=["testoyuncu"], **kw)
        return d["intent"], d["mode"]

    # Rakip / all chat: laf atma -> AI dalaşma, selam -> hazır, hitap -> cevap; geri kalanı sessiz
    assert mode("ez noobs", "all") == ("frustration", "banter")
    assert mode("glhf", "all") == ("greeting", "template")
    assert mode("testoyuncu bot musun", "all")[1] in ("banter", "ai")
    assert mode("что", "all")[1] == "none"
    assert mode("who wants to trade skins", "all")[1] == "none"
    assert mode("ez noobs", "all", banter_enabled=False)[1] == "none"
    # Takım: istek/övgü/teselli -> hazır, soru -> AI; callout, sus, gürültü -> sessiz
    assert mode("aga drop atsana") == ("drop_request", "template")
    assert mode("helal kanka") == ("praise", "template")
    assert mode("nt") == ("encouragement", "template")
    assert mode("bu el ne yapıyoruz?") == ("question", "ai")
    assert mode("b 2")[1] == "none"
    assert mode("a site 3 kişi") == ("tactical_info", "none")
    assert mode("sus artık") == ("quiet_request", "none")
    assert mode("xd")[1] == "none"
    # Bilinen düşman konumu varsa info isteğine gerçek konumla, yoksa "bilgim yok"
    d = decide_reply("nerede bunlar", channel="team", lang="tr", known={"enemy_loc": "B Site"})
    assert "B Site" in d["reply"]
    d = decide_reply("nerede bunlar", channel="team", lang="tr", known={})
    assert "B Site" not in d["reply"] and d["mode"] == "template"
    # "Çoğuna" modu (varsayılan): genel sohbete ve takım sohbetine de cevap; gürültü/taktik/sus yine sessiz
    most = lambda t, ch="team": decide_reply(t, channel=ch, lang="en")["mode"]  # noqa: E731
    assert most("ace failed", "all") == "ai" and most("idiot finans", "all") == "banter"
    assert most("aynen öyle") == "ai"
    assert most("\\", "all") == most("stfu", "all") == most("they are rushing lobby") == "none"
    assert decide_reply("ace failed", channel="all", lang="en", banter_enabled=False)["mode"] == "none"


def test_reader_follows_recreated_and_truncated_log(tmp_path, monkeypatch):
    """CS2 her açılışta console.log'u yeniden oluşturur; okuyucu yeni dosyaya geçmeli, eski satırları atlamalı."""
    import datetime as dt
    log = tmp_path / "console.log"
    log.write_text("\ufeffeski oturum satırı\n" * 50, encoding="utf-8")
    monkeypatch.setattr(auto_tracker, "find_cs2_console_log", lambda: log)
    seen = []
    bot = SimpleNamespace(audio=SimpleNamespace(is_speaking=False), _broadcast=lambda *_: None)
    t = auto_tracker.AutoGameTracker(bot)
    t._handle_chat_log_line = seen.append
    threading.Thread(target=t._chat_log_loop, daemon=True).start()
    time.sleep(0.5)
    now = dt.datetime.now()
    old = (now - dt.timedelta(minutes=10)).strftime("%m/%d %H:%M:%S")
    new = now.strftime("%m/%d %H:%M:%S")
    # 1) silinip yeniden oluşturuldu (oyun yeniden açıldı)
    log.unlink()
    log.write_text(f"\ufeff{old}  [HERKES] eski: 10 dk önce\n{new}  [HERKES] Kaileena\u200e: ace failed\n", encoding="utf-8")
    time.sleep(3.0)
    # 2) yeni satır eklendi
    with open(log, "a", encoding="utf-8") as f:
        f.write(f"{new}  [T] mate\u200e: drop atsana\n")
    time.sleep(1.0)
    # 3) aynı dosya kesildi (truncate) ve yeniden yazıldı
    log.write_text(f"{new}  [HERKES] rakip\u200e: idiot\n", encoding="utf-8")
    time.sleep(3.0)
    t._stop_event.set()
    joined = " | ".join(seen)
    assert "ace failed" in joined and "drop atsana" in joined and "idiot" in joined, seen
    assert "10 dk önce" not in joined and "eski oturum" not in joined, seen
