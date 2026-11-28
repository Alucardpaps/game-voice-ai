"""Maç sonu özeti: GSI 'gameover' ile özet kartı ve doğru sayılar."""
import asyncio
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from match_summary import MatchReport  # noqa: E402
from tests.test_praise import _packet  # noqa: E402


def test_report_numbers():
    r = MatchReport()
    r.start("de_mirage")
    r.on_round(3, 310, True)
    r.on_round(0, 40, False)
    r.on_round(1, 120, True)
    r.on_round(2, 180, True)
    r.add_moment("onetap"); r.add_moment("onetap"); r.add_moment("multi")
    r.note_stats({"kills": 6, "assists": 2, "deaths": 3})
    r.note_chat(True); r.note_chat(False)
    d = r.build("tr", 13, 9, "Mirage")
    assert (d["kills"], d["deaths"], d["kd"], d["adr"]) == (6, 3, 2.0, 162)
    assert d["mvp_rounds"] == 2 and d["longest_streak"] == 2 and d["result"] == "win"
    assert d["moments"][0] == ("tek mermi kafa", 2)
    assert "13-9" in d["text"] and "Kazandık" in d["text"] and "6/2/3" in d["text"]
    assert d["spoken"].startswith("Maç bitti: 6 kill")


def test_gameover_publishes_summary(monkeypatch, tmp_path):
    import auto_tracker
    import paths
    monkeypatch.setattr(paths, "app_dir", lambda: tmp_path)  # maç geçmişi geçici klasöre
    import game_profiles
    import cs2_util

    monkeypatch.setattr(game_profiles, "get_profile", lambda *a, **k: SimpleNamespace(supports_gsi=True))
    monkeypatch.setattr(cs2_util, "resolve_cs2_callout", lambda *a, **k: "")
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "tr", "info_noise": "minimal"})
    history, events = [], []
    bot = SimpleNamespace(
        audio=SimpleNamespace(is_speaking=False, set_state=lambda *_: None),
        auto_mode=True, text_enabled=True, voice_enabled=False,
        _broadcast=events.append, deliver_mode=lambda k: (False, False),
        append_history=history.append, type_in_game_chat=lambda *a, **k: None,
    )
    t = auto_tracker.AutoGameTracker(bot)
    clock = [1000.0]
    monkeypatch.setattr(auto_tracker.time, "time", lambda: clock[0])

    def pkt(*a, map_phase="live", **k):
        p = _packet(*a, **k)
        p["map"]["phase"] = map_phase
        return p

    async def run():
        for p, dt in ((pkt("live", 1, 30, 0, 0, 0, 0), 0), (pkt("live", 1, 30, 0, 0, 0, 0), 5),
                      (pkt("live", 1, 29, 1, 1, 1, 100), 1), (pkt("over", 1, 29, 1, 1, 1, 100, win_team="CT"), 5),
                      (pkt("over", 1, 29, 1, 1, 1, 100, win_team="CT", map_phase="gameover"), 3)):
            clock[0] += dt
            await t.process_gsi_payload(p)
            await asyncio.sleep(0)
        await asyncio.sleep(0)

    asyncio.run(run())
    summaries = [h for h in history if h.get("source") == "summary"]
    assert len(summaries) == 1
    d = summaries[0]["summary"]
    assert d["kills"] == 1 and d["rounds"] == 1 and ("tek mermi kafa", 1) in d["moments"]
    assert any(e.get("type") == "match_summary" for e in events if isinstance(e, dict))
