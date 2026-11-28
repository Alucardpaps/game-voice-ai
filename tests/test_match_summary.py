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


def test_history_checkpoint_then_finish(tmp_path):
    import match_history
    r = MatchReport()
    r.start("de_inferno", "competitive")
    r.on_round(2, 180, True, hs=1, side="T")
    r.note_stats({"kills": 2, "assists": 0, "deaths": 0})
    r.note_teammates(["Mert", "Ali"])
    match_history.save(r.build("tr", 1, 0, "Inferno"), match_id=r.match_id, status="incomplete")
    r.on_round(0, 20, False, side="T")
    r.note_stats({"kills": 2, "assists": 1, "deaths": 1})
    match_history.save(r.build("tr", 1, 1, "Inferno"), match_id=r.match_id, status="incomplete")
    items = match_history.load()
    assert len(items) == 1 and items[0]["rounds"] == 2 and items[0]["result"] is None   # tek kayıt, güncellendi
    assert items[0]["side"] == "T" and items[0]["timeline"] == ["T:2W", "T:0L"] and items[0]["hs_pct"] == 50
    assert "⏸" in match_history.text("tr")                                               # yarım maç işaretli
    match_history.save(r.build("tr", 13, 7, "Inferno"), match_id=r.match_id, status="finished")
    items = match_history.load()
    assert len(items) == 1 and items[0]["status"] == "finished" and items[0]["result"] == "win"
    assert items[0]["teammates"] == ["Mert", "Ali"]
    s = match_history.stats()
    assert s["by_map"]["Inferno"]["winrate"] == 100 and s["overall"]["hs_pct"] == 50
