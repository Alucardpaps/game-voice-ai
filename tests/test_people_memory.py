"""Oyuncu hafızası: maçlar arası tanıma, selam, bağlam, ekip arkadaşı."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from people_memory import AUTO_FRIEND_MATCHES, PeopleMemory  # noqa: E402


def mem(tmp_path):
    return PeopleMemory(tmp_path / "people.json")


def test_known_from_earlier_match_gets_one_greeting(tmp_path):
    m = mem(tmp_path)
    m.start_match("de_mirage")
    assert m.note_message("Ali", "gg", "all")["known"] is False
    assert m.greeting("Ali") == ""                 # ilk maç: tanımıyoruz
    m.match_id = ""
    m.start_match("de_inferno")
    m.match_id += "-2"
    assert m.note_message("ali", "yine mi siz", "all")["known"] is True
    g = m.greeting("Ali", "tr", "team")
    assert "ali" in g.lower()
    assert m.greeting("Ali") == ""                 # aynı maçta ikinci selam yok


def test_context_has_old_lines_and_match_flow(tmp_path):
    m = mem(tmp_path)
    m.start_match("de_dust2")
    m.note_message("Veli", "ez noobs", "all")
    m.note_reply("Veli", "skor tabelasına bak")
    m.start_match("de_nuke")
    m.match_id += "-2"
    m.note_message("Kerem", "selam", "team")
    m.note_message("Veli", "yine geldim", "all")
    ctx = m.context("Veli", "tr")
    assert "1 maçta" in ctx and "ez noobs" in ctx and "skor tabelasına bak" in ctx
    assert "Kerem: selam" in ctx                  # bu maçın akışı
    assert m.history_pairs("Veli")[0] == ("Veli", "ez noobs")


def test_persists_and_forget(tmp_path):
    m = mem(tmp_path)
    m.start_match("de_ancient")
    m.note_message("Zeynep", "nice", "team")
    m.save(force=True)
    m2 = mem(tmp_path)
    assert m2.summary()[0]["name"] == "Zeynep"
    assert m2.forget("zeynep") == 1 and m2.summary() == []


def test_friend_auto_from_squad_and_manual(tmp_path):
    m = mem(tmp_path)
    for i in range(AUTO_FRIEND_MATCHES):
        m.start_match("de_mirage")
        m.match_id += f"-{i}"
        m.note_teammates(["Kanka1", "Yabanci"] if i == 0 else ["Kanka1"])
    assert m.is_friend("Kanka1") and not m.is_friend("Yabanci")
    m.set_friend("Yabanci", True)
    m.set_friend("Kanka1", False)                  # elle seçim otomatiği ezer
    assert m.is_friend("Yabanci") and not m.is_friend("Kanka1")
    assert m.friends() == ["Yabanci"]
    # ekip arkadaşına ilk maçta bile selam, "kanka" tarzı bağlam
    m.start_match("de_vertigo")
    m.match_id += "-x"
    m.note_message("Yabanci", "hazır mısın", "team")
    assert m.greeting("Yabanci", "tr")
    assert "kanka" in m.context("Yabanci", "tr").lower()


def test_chat_reply_greets_known_player(monkeypatch, tmp_path):
    import asyncio
    from types import SimpleNamespace
    import auto_tracker
    import people_memory

    p = mem(tmp_path)
    monkeypatch.setattr(auto_tracker, "people", p)
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr", "reply_mode": "most"})
    p.set_friend("Mert", True)
    p.start_match("de_mirage")
    typed, history = [], []

    async def fake_reply(prompt, **kw):
        fake_reply.prompt = prompt
        return "Hazırım kanka"

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        chat_history=history, append_history=history.append, text_enabled=True,
        type_in_game_chat=lambda text, team_only=False: typed.append((text, team_only)),
        brain=SimpleNamespace(generate_response=fake_reply), _job_lock=None,
    )
    t = auto_tracker.AutoGameTracker(bot)
    p.note_message("Mert", "hazır mısın bu el", "team")
    greet = p.greeting("Mert", "tr", "team")
    asyncio.run(t._process_chat_message("Mert", "hazır mısın bu el", is_enemy_or_all=False, greet=greet))
    assert typed and typed[-1][1] is True
    import cs2_context
    assert typed[-1][0].startswith(cs2_context.humanize_chat(greet, "tr")) and "hazırım" in typed[-1][0]
    assert "!" not in typed[-1][0] and '"' not in typed[-1][0]   # oyun sohbetine insan gibi yazılır
    assert "kanka" in fake_reply.prompt.lower()     # ekip arkadaşı bağlamı AI'ye gitti
    assert p.history_pairs("Mert")[-1][0] == "me"    # cevap hafızaya kaydedildi
    assert people_memory.people is not p
