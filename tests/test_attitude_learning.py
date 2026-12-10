"""Kişiye göre tavır (maçlar arası) ve tepkilerden öğrenme."""
import asyncio
import json
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ai_brain  # noqa: E402
import attitude  # noqa: E402
import auto_tracker  # noqa: E402
from people_memory import convo_log, people  # noqa: E402

auto_tracker.AutoGameTracker.start = lambda self: None


def _say(name, text, intent, channel="all", **kw):
    people.note_message(name, text, channel, intent=intent, **kw)


def test_insults_build_a_nemesis_and_apology_repairs_it():
    people.start_match("de_mirage")
    for _ in range(3):
        _say("Rakip", "noob uninstall", "frustration")
    assert people.stage("Rakip") == "nemesis"
    assert "noob uninstall" in people.attitude_prompt("Rakip", "tr")      # kin: ne dediğini hatırlar
    for _ in range(2):
        _say("Rakip", "sorry man my bad", "conversation")
    assert people.stage("Rakip") == "neutral" and people.attitude_prompt("Rakip", "tr") == ""


def test_attitude_survives_matches_and_restart_but_fades():
    people.start_match("de_mirage")
    for _ in range(3):
        _say("Rakip", "ez noob", "frustration")
    people.save(force=True)
    before = people._load()["rakip"]["mood"]
    people._data = None   # uygulama yeniden açıldı
    assert people._load()["rakip"]["mood"] == before
    people.start_match("de_dust2")
    _say("Rakip", "where is everyone", "question")
    assert before < people._load()["rakip"]["mood"] < 0


def test_kind_people_become_respected_and_team_venting_is_not_an_insult():
    people.start_match("de_mirage")
    for _ in range(3):
        _say("Ali", "iyi oynadın kanka", "praise", "team")
    assert people.stage("Ali") == "respect"
    _say("Veli", "bu el çöp oldu", "frustration", "team")
    assert people.stage("Veli") == "neutral"
    _say("Veli", "sen çöpsün", "frustration", "team")
    assert people._load()["veli"]["mood"] < 0


def test_friend_gets_hurt_instead_of_becoming_enemy():
    people.start_match("de_mirage")
    people.set_friend("Kanka", True)
    assert people.stage("Kanka") == "close"
    for _ in range(2):
        _say("Kanka", "sen noobsun", "frustration", "team")
    assert people.stage("Kanka") == "tense"


def test_spice_never_exceeds_setting():
    assert attitude.spice_for("nemesis", "soft") == "soft"
    assert attitude.spice_for("nemesis", "spicy") == "spicy"
    assert attitude.spice_for("close", "spicy") == "soft"


def test_old_records_get_attitude_once(tmp_path):
    (tmp_path / "people.json").write_text(json.dumps({"eski": {"name": "Eski", "matches": 2, "lines": [
        {"who": "them", "text": "noob", "ch": "all", "m": "a"}, {"who": "me", "text": "sakin"},
        {"who": "them", "text": "uninstall trash", "ch": "all", "m": "a"}]}}), encoding="utf-8")
    people._data = None
    assert people.stage("Eski") == "tense"


def test_reactions_teach_which_mood_works(monkeypatch):
    people.start_match("de_mirage")
    monkeypatch.setattr(ai_brain, "_angle_of_reply", [])
    for i in range(4):
        ai_brain._remember_angle("klavyen hızlı elin yavaş", "kuru espri")
        people.note_reply("Ali", "klavyen hızlı elin yavaş")
        _say("Ali", "hahahaha komiksin", "conversation")
    ai_brain._remember_angle("bomba yerin altında", "benzetme")
    people.note_reply("Ali", "bomba yerin altında")
    _say("Ali", "ne diyon olm", "question")
    assert convo_log.angle_weight("kuru espri") > 0.7 > 0.5 > convo_log.angle_weight("benzetme")
    assert convo_log.bad_replies() == ["bomba yerin altında"]
    assert ai_brain.reply_score("bomba yerin altında", convo_log.bad_replies(), "tr") < -0.5
    assert convo_log.stats()["lines"] == 10
    people.forget()
    assert convo_log.stats()["lines"] == 0 and convo_log.bad_replies() == []


def test_nemesis_gets_banter_even_for_neutral_line(monkeypatch):
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr", "banter_spice": "normal"})
    systems, sent = [], []

    async def complete(system, user, **kw):
        systems.append((system, user))
        return "yine mi sen, skora bak"

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None), text_enabled=True, voice_enabled=False,
        brain=SimpleNamespace(_complete=complete, active_provider=lambda: "local"), append_history=lambda *_: None,
        chat_history=[], _job_lock=None, type_in_game_chat=lambda text, team_only: sent.append(text))
    t = auto_tracker.AutoGameTracker(bot)
    people.start_match("de_mirage")
    for _ in range(4):
        _say("Rakip", "noob uninstall", "frustration")
    asyncio.run(t._process_chat_message("Rakip", "bu harita güzelmiş", is_enemy_or_all=True))
    assert sent == ["yine mi sen, skora bak"]
    assert "kanlı bıçaklı" in systems[0][1]


def test_same_opening_is_avoided(monkeypatch):
    recent = ["Sounds like you spent the whole round spinning in circles, mate."]
    assert ai_brain.reply_score("Sounds like a goddamn jelly fortress to me", recent, "en") < -0.1
    assert ai_brain.reply_score("my grandma peeks faster than you", recent, "en") >= -0.1
