"""Mermi/hasar tabanlı övgü: birim testleri + GSI el senaryosu."""
import asyncio
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from praise import (  # noqa: E402
    PraiseWriter,
    ShotTracker,
    engagement_praise_ok,
    form_kind,
    kill_praise_kind,
)


def ak(clip):
    return {"name": "ak47", "type": "rifle", "clip": clip}


# ---------------------------------------------------------------- ShotTracker
def test_counts_bullets_per_kill():
    t = ShotTracker()
    t.update(ak(30), 0, 0.0)
    t.update(ak(29), 100, 0.1)
    assert t.on_kill()["bullets"] == 1
    t.update(ak(20), 150, 0.4)
    assert t.on_kill()["bullets"] == 9


def test_reload_and_weapon_switch_are_not_shots():
    t = ShotTracker()
    t.update(ak(5), 0, 0.0)
    t.update(ak(30), 0, 0.2)                                   # şarjör doldu
    t.update({"name": "deagle", "type": "pistol", "clip": 7}, 0, 0.3)  # silah değişti
    t.update({"name": "deagle", "type": "pistol", "clip": 6}, 0, 0.4)
    assert t.round_fired == 1


def test_engagement_without_kill_reported_once():
    t = ShotTracker()
    t.update(ak(30), 0, 0.0)
    t.update(ak(27), 81, 0.3)
    assert t.pop_finished_engagement(1.0) is None             # henüz bitmedi
    eng = t.pop_finished_engagement(3.5)
    assert eng == {"bullets": 3, "dmg": 81}
    assert t.pop_finished_engagement(9.0) is None             # bir kez


def test_engagement_with_kill_is_not_reported_as_hit():
    t = ShotTracker()
    t.update(ak(30), 0, 0.0)
    t.update(ak(28), 100, 0.2)
    t.on_kill()
    assert t.pop_finished_engagement(5.0) is None


# ---------------------------------------------------------------- seçimler
def test_kill_kinds():
    base = {"bullets": 9, "hs": False, "weapon": "ak47", "round_kills": 1, "hp": 100, "entry": False}
    assert kill_praise_kind(base) is None                      # sıradan kill: sessiz
    assert kill_praise_kind({**base, "bullets": 1, "hs": True}) == "onetap"
    assert kill_praise_kind({**base, "bullets": 1, "weapon": "awp"}) == "sniper"
    assert kill_praise_kind({**base, "bullets": 3}) == "efficient_kill"
    assert kill_praise_kind({**base, "hp": 12}) == "lowhp"
    assert kill_praise_kind({**base, "round_kills": 3}) == "multi"


def test_engagement_threshold():
    assert engagement_praise_ok(3, 81)
    assert not engagement_praise_ok(12, 81)    # çok mermi
    assert not engagement_praise_ok(2, 30)     # az hasar


def test_form_kind():
    assert form_kind(10, 18, 9, 95, 0, 0) == "form_summary"
    assert form_kind(10, 18, 9, 95, 0, 8) is None             # yakın zamanda söylendi
    assert form_kind(4, 3, 4, 60, 3, 0) == "form_streak"
    assert form_kind(10, 6, 9, 60, 1, 0) is None              # kötü maç: övgü yok


def test_writer_does_not_repeat_back_to_back():
    w = PraiseWriter()
    lines = [w.line("efficient_kill", "tr", n=2) for _ in range(30)]
    assert all(a != b for a, b in zip(lines, lines[1:]))
    assert "2 mermi" in " ".join(lines)


# ---------------------------------------------------------------- GSI senaryosu
def _packet(phase, rnd, clip, kills, rk, rhs, dmg, hp=100, deaths=0, win_team=""):
    return {
        "provider": {"steamid": "1"},
        "map": {"name": "de_mirage", "round": rnd, "mode": "competitive",
                "team_ct": {"score": 0}, "team_t": {"score": 0}},
        "round": {"phase": phase, "win_team": win_team},
        "player": {
            "steamid": "1", "name": "Tester", "team": "CT",
            "state": {"health": hp, "round_kills": rk, "round_killhs": rhs, "round_totaldmg": dmg,
                      "money": 4000, "flashed": 0, "burning": 0, "equip_value": 4000},
            "match_stats": {"kills": kills, "deaths": deaths},
            "weapons": {"weapon_1": {"name": "weapon_ak47", "type": "Rifle", "state": "active", "ammo_clip": clip}},
        },
    }


def test_round_scenario(monkeypatch):
    import auto_tracker
    import game_profiles
    import cs2_util

    monkeypatch.setattr(game_profiles, "get_profile", lambda *a, **k: SimpleNamespace(supports_gsi=True))
    monkeypatch.setattr(cs2_util, "resolve_cs2_callout", lambda *a, **k: "")
    cfg = {"ai_language": "tr", "info_noise": "minimal", "kill_taunt_enabled": False}
    monkeypatch.setattr(auto_tracker, "load_config", lambda: dict(cfg))

    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        auto_mode=True, text_enabled=True, voice_enabled=True,
        _broadcast=lambda *_: None, deliver_mode=lambda k: (k == "info", k != "info"),
        append_history=lambda *_: None, type_in_game_chat=lambda *a, **k: None,
    )
    t = auto_tracker.AutoGameTracker(bot)
    said = []

    async def fake_emit(text, label, type_chat=True, speak=True):
        said.append((label, text))

    t._emit = fake_emit
    clock = [1000.0]
    monkeypatch.setattr(auto_tracker.time, "time", lambda: clock[0])

    async def feed(pkt, dt):
        clock[0] += dt
        await t.process_gsi_payload(pkt)
        await asyncio.sleep(0)

    async def run():
        await feed(_packet("live", 1, 30, 0, 0, 0, 0), 0)        # taban paket
        await feed(_packet("live", 1, 30, 0, 0, 0, 0), 5)       # selamdan sonra biraz zaman
        await feed(_packet("live", 1, 29, 1, 1, 1, 100), 1)      # tek mermi kafa
        await feed(_packet("live", 1, 20, 2, 2, 1, 200), 8)      # 9 mermi: sıradan kill
        await feed(_packet("live", 1, 17, 2, 2, 1, 281), 8)      # 3 mermi, 81 hasar, kill yok
        await feed(_packet("live", 1, 17, 2, 2, 1, 281), 9)      # çatışma bitti
        await feed(_packet("live", 1, 12, 3, 3, 1, 381), 9)      # üçleme
        await feed(_packet("over", 1, 12, 3, 3, 1, 381, win_team="CT"), 9)  # el sonu

    asyncio.run(run())
    said = [x for x in said if x[0] != "Maç Başlangıcı"]  # maç başı selamı bu testin konusu değil
    kinds = [lbl for lbl, _ in said]
    texts = " | ".join(x for _, x in said)
    assert kinds[0] == "SELF_KILL" and ("Tek mermi" in said[0][1] or "Bir mermi" in said[0][1] or "Tek tık" in said[0][1])
    assert kinds.count("SELF_KILL") == 2, texts                # 9 mermilik kill sessiz geçti
    assert "HIT_INFO" in kinds and "81" in texts
    assert "ROUND_WIN" in kinds and "381" in texts
    assert t._match_rounds == 1 and t._kill_streak_rounds == 1
