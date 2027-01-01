"""Test kullanıcılarının maç takibi ve oyun sohbeti bulguları."""
import asyncio
from types import SimpleNamespace

import pytest

import auto_tracker
from people_memory import people
from tests.test_praise import _packet


@pytest.fixture
def rig(monkeypatch):
    import cs2_util
    import game_profiles
    monkeypatch.setattr(game_profiles, "get_profile", lambda *a, **k: SimpleNamespace(supports_gsi=True))
    monkeypatch.setattr(cs2_util, "resolve_cs2_callout", lambda *a, **k: "")
    cfg = {"ai_language": "tr", "info_noise": "minimal", "player_name": "alucard", "enemy_banter_enabled": True}
    monkeypatch.setattr(auto_tracker, "load_config", lambda: cfg)
    r = SimpleNamespace(history=[], typed=[], events=[], cfg=cfg)
    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        auto_mode=True, text_enabled=True, voice_enabled=False, _recent_typed_messages={}, chat_history=[],
        _broadcast=r.events.append, deliver_mode=lambda k: (True, False),
        append_history=r.history.append, type_in_game_chat=lambda text, team_only=False: r.typed.append(text))
    r.bot, r.t = bot, auto_tracker.AutoGameTracker(bot)
    r.clock = [5000.0]
    monkeypatch.setattr(auto_tracker.time, "time", lambda: r.clock[0])

    def feed(*packets):
        async def run():
            for p, dt in packets:
                r.clock[0] += dt
                await r.t.process_gsi_payload(p)
                await asyncio.sleep(0)
            await asyncio.sleep(0)
        asyncio.run(run())
    r.feed = feed
    return r


def pkt(*a, map_phase="live", ct=0, t=0, **k):
    p = _packet(*a, **k)
    p["map"]["phase"] = map_phase
    p["map"]["team_ct"], p["map"]["team_t"] = {"score": ct}, {"score": t}
    return p


def _match(ct):
    return [(pkt("live", 1, 30, 0, 0, 0, 0), 5), (pkt("live", 1, 30, 0, 0, 0, 0), 5), (pkt("live", 1, 29, 1, 1, 1, 100), 1),
            (pkt("over", 1, 29, 1, 1, 1, 100, win_team="CT", ct=ct), 5),
            (pkt("over", 1, 29, 1, 1, 1, 100, win_team="CT", map_phase="gameover", ct=ct), 3)]


def test_second_match_on_the_same_map_is_separate(rig):
    import match_history
    rig.feed(*_match(1))
    rig.clock[0] += 60
    rig.feed(*_match(1))
    assert len([h for h in rig.history if h.get("source") == "summary"]) == 2
    assert len(match_history.load()) == 2


def test_warmup_is_silent(rig):
    rig.feed((pkt("live", 1, 30, 0, 0, 0, 0, map_phase="warmup"), 5), (pkt("live", 1, 29, 1, 1, 1, 100, map_phase="warmup"), 2),
             (pkt("live", 0, 29, 1, 1, 1, 100, map_phase="warmup"), 2))
    said = [h["bot"] for h in rig.history if h.get("bot")]
    assert len(said) <= 1 and all("selam" in s.lower() or "iyi oyunlar" in s.lower() for s in said)   # yalnızca maç başı selamı


def test_menu_and_null_packets_do_nothing(rig):
    rig.feed((pkt("live", 1, 30, 0, 0, 0, 0), 5), ({"provider": {"name": "cs2"}, "player": {"activity": "menu"}}, 2),
             ({"map": None, "player": None, "round": None}, 1),
             ({"map": {"name": "de_mirage", "phase": "live", "team_ct": None}, "player": {"state": None, "match_stats": None}}, 1))
    assert not any("öld" in x.lower() for x in rig.typed)


def test_own_name_is_matched_exactly(rig):
    heard = lambda: [h["user"] for h in rig.history if h.get("user")]   # noqa: E731
    for who in ("al", "Ghost", "Hostage"):
        rig.t._handle_chat_log_line(f"11/24 21:00:43  [HERKES] {who}: naber {who}")
    assert len(heard()) == 3
    rig.t._handle_chat_log_line("11/24 21:00:43  [HERKES] alucard: benim yazdığım")
    assert len(heard()) == 3


def test_echo_is_swallowed_once_and_expires(rig):
    rig.bot._recent_typed_messages["iyi oyundu"] = rig.clock[0]
    assert rig.t._pop_echo("iyi oyundu") and not rig.t._pop_echo("iyi oyundu")
    rig.bot._recent_typed_messages["iyi oyundu"] = rig.clock[0] - 60
    assert not rig.t._pop_echo("iyi oyundu")


def test_quiet_request_stops_replies(rig, monkeypatch):
    scheduled = []

    def capture(coro, loop):
        scheduled.append(coro)
        coro.close()
    monkeypatch.setattr(auto_tracker.asyncio, "run_coroutine_threadsafe", capture)
    rig.t.loop = object()
    rig.t._handle_chat_log_line("11/24 21:00:43  [T] mehmet: bot sus artık")
    scheduled.clear()
    rig.clock[0] += 10
    rig.t._handle_chat_log_line("11/24 21:00:53  [T] kerem: çok iyi oynadın")
    assert scheduled == []
    rig.clock[0] += 200
    rig.t._handle_chat_log_line("11/24 21:04:53  [T] kerem: çok iyi oynadın")
    assert scheduled


def test_tilted_team_is_not_answered_one_by_one(rig, monkeypatch):
    replies = []

    def capture(coro, loop):
        replies.append(coro.__name__)
        coro.close()
    monkeypatch.setattr(auto_tracker.asyncio, "run_coroutine_threadsafe", capture)
    rig.t.loop = object()
    for i, who in enumerate(["a1", "b2", "c3", "d4", "e5"]):
        rig.clock[0] += 5
        rig.t._handle_chat_log_line(f"11/24 21:00:{10 + i}  [T] {who}ali: takım çöp ya")
    assert replies.count("_answer_chat") == 1


def test_team_chat_is_not_leaked_to_all_chat():
    people.start_match("de_mirage")
    people.note_message("Ali", "B sitesine sessizce gidelim", "team")
    people.note_message("Ali", "selam millet", "all")
    assert "sessizce" in people.context("Ali", "tr")
    assert "sessizce" not in people.context("Ali", "tr", public=True)
    assert all("sessizce" not in x[1] for x in people.history_pairs("Ali", public=True))


def _with_brain(rig, reply="tamamdır geliyorum hemen"):
    async def ai(*a, **k):
        return reply
    rig.bot.brain = SimpleNamespace(_complete=ai, generate_response=ai, reply_foreign=ai, active_provider=lambda: "xai")


def test_chat_is_answered_after_team_voice_was_heard(rig, monkeypatch):
    """Takım sesi bir kez duyulunca sohbet cevabı hazırlanırken çöküyor, bot maç boyunca susuyordu."""
    _with_brain(rig)

    async def no_reply(*a, **k):
        return ""
    monkeypatch.setattr(rig.t, "_voice_reply", no_reply)
    rig.bot.audio.transcribe_wav_bytes = lambda *a, **k: "smoke atıyorum bekleyin"
    people.start_match("de_dust2")

    async def run():
        await rig.t._handle_team_voice(b"\0" * 32044, "game")
        assert people.match_convo, "takım sesi maç akışına girmeli"
        await rig.t._process_chat_message("kerem", "bugün nasılsın dostum")
        await rig.t._process_chat_message("rakip", "sen nerelisin", is_enemy_or_all=True)
    asyncio.run(run())
    assert len(rig.typed) == 2


def test_reply_error_is_recorded(rig, monkeypatch):
    async def boom(*a, **k):
        raise ValueError("deneme")
    monkeypatch.setattr(rig.t, "_process_chat_message", boom)
    asyncio.run(rig.t._answer_chat("kerem", "selam", False, ""))
    assert "ValueError: deneme" in rig.t.chat_error


def test_stfu_from_team_does_not_block_questions(rig):
    rig.t._team_quiet(rig.clock[0])
    now = rig.clock[0] + 10
    assert not rig.t._quiet_blocks("question", now) and not rig.t._quiet_blocks("greeting", now)
    assert rig.t._quiet_blocks("conversation", now) and not rig.t._quiet_blocks("conversation", now, all_chat=True)
    rig.t._quiet_by_user = True      # kullanıcının "bot sus" komutu tam sessizliktir
    rig.t._team_quiet(now)
    assert rig.t._quiet_blocks("question", now) and rig.t._quiet_blocks("conversation", now, all_chat=True)
    assert not rig.t._quiet_blocks("question", now + 200)


def test_unanswered_voice_does_not_swallow_the_next_one(rig, monkeypatch):
    said, asked = iter(["shift shift bro", "who is still alive guys"]), []

    async def answer(text, *a, **k):
        asked.append((text, k["reply_mode"]))
        return "" if "shift" in text else "two left"

    async def speak(text):
        pass
    monkeypatch.setattr(rig.t, "_voice_reply", answer)
    rig.bot.audio.transcribe_wav_bytes = lambda *a, **k: next(said)
    rig.bot.audio.speak_text = speak
    rig.cfg["reply_mode"] = "most"

    async def run():
        await rig.t._handle_team_voice(b"\0" * 32044, "game")
        rig.clock[0] += 2
        await rig.t._handle_team_voice(b"\0" * 32044, "game")
    asyncio.run(run())
    assert asked == [("shift shift bro", "most"), ("who is still alive guys", "most")]
    assert rig.t.team_voice_status["game"]["last_reply"] == "two left" and not rig.t._team_voice_busy


def test_character_lines_are_not_players():
    from voice_listener import is_game_radio
    for line in ("Let's call my brother.", "Throw in the flashback.", "Flashbang! I throw a flashbang.", "Let's go. Lay down smoke.",
                 "Remember, this is Bandit Country. Poison moves. Throw fire.", "activated in the bulb."):
        assert is_game_radio(line), line
    for line in ("Fuck you, idiota.", "Come on, come on, let's go! Who is it?", "Nice flash, motherfucker. One round, one.",
                 "Behind you, terobase. Behind you, hello.", "can someone smoke mid please", "let's go b this round guys"):
        assert not is_game_radio(line), line
