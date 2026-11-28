"""Kalibrasyon kaydı: kapalıyken yazmaz, açıkken yazar, özet doğru."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import calibration  # noqa: E402


def test_records_only_when_enabled_and_summarizes(tmp_path, monkeypatch):
    import paths
    import config
    monkeypatch.setattr(paths, "app_dir", lambda: tmp_path)
    state = {"calibration_record": False}
    monkeypatch.setattr(config, "load_config", lambda: dict(state))
    rec = calibration.CalibrationRecorder()
    monkeypatch.setattr(calibration, "recorder", rec)

    rec.log("emit", label="RADAR", text="x")
    assert not list(tmp_path.glob("calibration/*.jsonl"))         # kapalı: dosya yok

    state["calibration_record"] = True
    rec._cfg_ts = 0
    rec.log("radar", enemies=[{"dist_units": 400, "dist_label": "yakın"}, {"dist_units": 1800, "dist_label": "uzak"}])
    rec.log("radar", enemies=[{"dist_units": 999}])                # 0,5 sn içinde: seyreltilir
    rec.log("voice", src="game", seconds=1.4, text="drop at", intent="drop_request", replied=True)
    rec.log("chat", channel="team", intent="tactical_info", mode="none", text="b 2")
    for _ in range(3):
        rec.log("emit", label="RADAR", text="1 düşman")

    s = calibration.summarize()
    assert s["radar"]["scans_with_enemy"] == 1
    assert s["radar"]["labels"] == {"yakın": 1, "uzak": 1}
    assert s["voice"]["segments"] == 1 and s["voice"]["replied"] == 1
    assert s["chat"]["modes"] == {"none": 1}
    assert s["bot_output"]["by_label"] == {"RADAR": 3}
