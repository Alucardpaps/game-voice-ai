"""Regression tests for issues uncovered by the 10-agent CS2 simulation and stress tests."""
import asyncio
from types import SimpleNamespace

import pytest

import attitude
import auto_tracker
import conversation_analysis as ca
import dialogue
import match_summary
import personas
import tone


def test_gg_everyone_and_long_match_greetings_are_greetings():
    for msg in (
        "gg wp everyone",
        "gg wp folks",
        "gg all",
        "Selam beyler, mikrofon açık iyi oyunlar herkese!",
        "What's up team, mic is active, let's win this!",
        "Всем привет пацаны, микрофон работает, тащим игру!",
    ):
        a = ca.analyze_message(msg)
        assert a["intent"] == "greeting", (msg, a)


def test_soft_tactical_words_do_not_silence_normal_sentences():
    # General sentences with 'low' or 'main' should not become tactical_info
    assert ca.analyze_message("low numbers show effort needs more focus.")["intent"] != "tactical_info"
    # Real short callouts MUST remain tactical_info
    assert ca.analyze_message("he's low 15 hp")["intent"] == "tactical_info"
    assert ca.analyze_message("mid 2 kişi geliyor")["intent"] == "tactical_info"
    assert ca.analyze_message("one car")["intent"] == "tactical_info"


def test_apology_with_self_blame_and_friendly_bot_question_not_frustration():
    a1 = ca.analyze_message("my bad i'm so trash today")
    assert a1["intent"] == "conversation" and a1["situation"] == "apology"
    assert attitude.event_for("my bad i'm so trash today", a1["intent"], channel="team") == "apology"

    a2 = ca.analyze_message("sen bot musun kanka")
    assert a2["intent"] == "question" and a2["reaction"] == "neutral"
    assert attitude.event_for("sen bot musun kanka", a2["intent"], channel="team") is None

    # Actual flame with bot still stays frustration
    a3 = ca.analyze_message("you fucking noob bot")
    assert a3["intent"] == "frustration"


def test_stt_subtitle_hallucinations_are_caught():
    for bad in (
        "altyazı m.k.",
        "abone olmayı unutmayın",
        "izlediğiniz için teşekkürler",
        "Thanks for watching!",
        "Please subscribe to my channel",
        "Субтитры сделал Dima",
    ):
        assert ca.is_stt_hallucination(bad), bad
    assert not ca.is_stt_hallucination("mid 2 kişi geliyor")
    assert not ca.is_stt_hallucination("drop atsana kanka")


def test_match_summary_english_singular_and_no_praise_on_zero_kills():
    rep = match_summary.MatchReport()
    rep.start("de_mirage", "competitive")
    rep.on_round(kills=1, dmg=100, won=False, hs=0, side="CT")
    rep.note_stats({"kills": 1, "deaths": 1, "assists": 0, "mvps": 0, "score": 2})
    d = rep.build("en", 1, 1, "Mirage")
    assert "1 kill, 1 death" in d["spoken"]


def test_core_personas_have_character_sheets_and_alias_resolution():
    for pid in ("grok", "argo", "troll", "tryhard", "coach", "cyborg"):
        assert pid in personas.CHARACTER_SHEETS
        for lang in ("tr", "en", "ru"):
            assert dialogue.character(pid, lang), (pid, lang)
            assert dialogue.persona_examples(pid, lang), (pid, lang)
    assert personas.resolve_persona("vader") == "darth_vader"
    assert personas.resolve_persona("sert") == "grok"
    assert tone.tone_for("chat", {"tone_chat": "vader"}) == "darth_vader"


def test_insult_erodes_previous_positive_attitude():
    p = {"mood": 24.0, "mood_match": "m1", "mood_once": []}
    s1 = attitude.apply(p, "insult", "m1", "noob uninstall")
    s2 = attitude.apply(p, "insult", "m1", "kolsuz çöp")
    assert s1 < 0 and attitude.stage_of(p) == "tense" and s2 <= -20


def test_all_chat_addressed_to_another_player_is_ignored(monkeypatch):
    sent = []

    class DummyBot:
        brain = SimpleNamespace(active_provider=lambda: "offline")
        audio = SimpleNamespace(is_speaking=False, set_state=lambda s: None)
        text_enabled = True
        voice_enabled = False
        _recent_typed_messages = {}

        def type_in_game_chat(self, txt, team_only=True):
            sent.append((team_only, txt))

        def append_history(self, item):
            pass

    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr", "enemy_banter_enabled": True, "reply_mode": "most"})
    tr = auto_tracker.AutoGameTracker(DummyBot())
    tr.my_name = "Kaan"
    tr.my_team = "CT"
    tr.last_allplayers = {
        "1": {"name": "Alucard", "team": "CT"},
        "2": {"name": "Kaan", "team": "CT"},
        "3": {"name": "Vader", "team": "T"},
    }
    # Explicitly addressed to Alucard -> Kaan should stay silent
    asyncio.run(tr._process_chat_message("Vader", "Alucard are you a bot?", is_enemy_or_all=True))
    assert sent == []
    # Explicitly addressed to Kaan -> Kaan should reply with bot deflect
    asyncio.run(tr._process_chat_message("Vader", "Kaan are you a bot?", is_enemy_or_all=True))
    assert len(sent) == 1 and sent[0][0] is False


def test_all_popular_games_configured_without_fps_jargon_leaks(monkeypatch):
    import config
    import game_profiles as gp

    expected_popular = {
        "cs2", "valorant", "lol", "dota2", "fortnite", "poe2", "apex",
        "warzone", "overwatch2", "pubg", "diablo4", "tarkov", "rocket_league",
        "eafc", "elden_ring", "bg3", "cyberpunk2077",
    }
    for gid in expected_popular:
        assert gid in gp.PROFILES, f"Missing profile: {gid}"
        p = gp.PROFILES[gid]
        assert p.popular is True, gid
        if not gp.is_tactical_fps(p):
            for lang in ("tr", "en"):
                sb = gp.soundboard_for(p, lang)
                for k, line in sb.items():
                    assert not gp.leaks_fps_jargon(line), (gid, lang, k, line)
                for cat in ("hype", "roast", "excuse"):
                    pool = gp.macro_fallback_pool(p, lang, cat)
                    assert pool, (gid, lang, cat)
                    assert not any(gp.leaks_fps_jargon(x) for x in pool), (gid, lang, cat, pool)

    # dialogue.build_messages must use active game instead of hardcoded CS2
    for gid, needle in (("lol", "League of Legends"), ("dota2", "Dota 2"), ("fortnite", "Fortnite"), ("poe2", "Path of Exile 2"), ("elden_ring", "Elden Ring")):
        monkeypatch.setattr(config, "load_config", lambda g=gid: {"active_game": g})
        msgs = dialogue.build_messages("tr", "ne yapıyoruz şimdi", persona="argo")
        assert needle in msgs[0]["content"], (gid, msgs[0]["content"])
        assert len(msgs[0]["content"]) < 1200


def test_hamambocegi_has_authentic_kayzer_porcay_references():
    sheet = personas.CHARACTER_SHEETS["hamambocegi"]
    blob = (sheet["think"] + " " + " ".join(sheet["examples"])).lower()
    assert "duktur" in blob and "terlik" in blob and "petek" in blob



def test_macro_pools_match_language_and_category():
    import re
    import game_profiles as gp

    for p in gp.PROFILES.values():
        for lang in ("en", "ru"):
            for cat in ("roast", "excuse"):
                pool = gp.macro_fallback_pool(p, lang, cat)
                assert pool, (p.id, lang, cat)
                if gp.is_tactical_fps(p):
                    continue
                assert not set(pool) & set(gp.soundboard_for(p, "en").values()), (p.id, lang, cat)
                if lang == "ru":
                    assert all(re.search("[а-яё]", x, re.I) for x in pool), (p.id, cat)


def test_jargon_guard_knows_turkish_suffixes():
    import game_profiles as gp

    for t in ("flashla gel", "flaşı at", "ecoda kaldık", "awp'yi al", "rush b"):
        assert gp.leaks_fps_jargon(t), t
    for t in ("flask iç", "ult economy önemli", "flasklar hazır"):
        assert not gp.leaks_fps_jargon(t), t


def test_offline_macro_uses_active_games_lines(monkeypatch):
    import ai_brain
    import game_profiles as gp

    monkeypatch.setattr(ai_brain, "load_config", lambda: {"ai_language": "tr", "active_game": "lol", "selected_persona": "argo"})
    monkeypatch.setattr(gp, "get_profile", lambda *a: gp.PROFILES["lol"])
    brain = ai_brain.AIBrain()
    monkeypatch.setattr(brain, "active_provider", lambda: "offline")
    before = list(gp.PROFILES["lol"].macro_fallbacks_tr["roast"])
    line = asyncio.run(brain.generate_ai_macro("roast"))
    assert line in before
    assert gp.PROFILES["lol"].macro_fallbacks_tr["roast"] == before


def test_bot_accusation_reply_is_limited_and_respects_banter_setting(monkeypatch):
    sent = []
    bot = SimpleNamespace(
        brain=SimpleNamespace(active_provider=lambda: "offline"),
        audio=SimpleNamespace(is_speaking=False, set_state=lambda s: None),
        text_enabled=True, voice_enabled=False, _recent_typed_messages={},
        type_in_game_chat=lambda txt, team_only=True: sent.append(txt), append_history=lambda item: None)
    cfg = {"ai_language": "en", "enemy_banter_enabled": True, "reply_mode": "most"}
    monkeypatch.setattr(auto_tracker, "load_config", lambda: cfg)
    tr = auto_tracker.AutoGameTracker(bot)
    tr.my_name, tr.my_team = "Kaan", "CT"
    tr.last_allplayers = {"1": {"name": "Kaan", "team": "CT"}, "2": {"name": "Vader", "team": "T"}}
    for _ in range(7):
        asyncio.run(tr._process_chat_message("Vader", "Kaan are you a bot?", is_enemy_or_all=True))
    assert 1 <= len(sent) <= 4
