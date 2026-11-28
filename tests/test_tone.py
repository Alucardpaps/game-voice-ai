"""Ton başlıkları: her alan kendi tonunda, bilgi değişmeden."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import tone  # noqa: E402


def test_area_follows_main_style_unless_overridden():
    cfg = {"selected_persona": "grok"}
    assert all(tone.tone_for(a, cfg) == "sert" for a in tone.AREAS)
    cfg = {"selected_persona": "grok", "tone_info": "ciddi", "tone_praise": "argo"}
    assert tone.tone_for("info", cfg) == "ciddi"
    assert tone.tone_for("praise", cfg) == "argo"
    assert tone.tone_for("chat", cfg) == "sert"
    assert tone.persona_for("info", cfg) == "tryhard"


def test_banter_spice_follows_banter_tone():
    assert tone.spice_for({"banter_spice": "soft"}) == "soft"            # ton seçilmemiş: eski ayar
    assert tone.spice_for({"tone_banter": "sert", "banter_spice": "soft"}) == "spicy"
    assert tone.spice_for({"tone_banter": "koc"}) == "soft"


def test_stylize_keeps_the_facts():
    for t in tone.TONES:
        for lang in ("tr", "en", "ru"):
            for area in ("info", "praise", "chat"):
                for _ in range(10):
                    out = tone.stylize("B Site, 74 HP.", area, lang, t, rate=1.0)
                    assert "B Site" in out and "74 HP" in out, (t, lang, area, out)


def test_sade_adds_nothing_and_sert_swears():
    assert tone.stylize("B Site temiz.", "info", "tr", "sade", rate=1.0) == "B Site temiz."
    outs = {tone.stylize("B Site temiz.", "info", "tr", "sert", rate=1.0) for _ in range(30)}
    assert any(w in " ".join(outs).lower() for w in ("amk", "aq", "lan"))
    assert all(o != "B Site temiz." for o in outs)


def test_options_are_grouped():
    groups = {o["group"] for o in tone.options()}
    assert {"Sert", "Eğlenceli", "Ciddi"} <= groups


def test_game_detector_loop_waits_when_no_game(monkeypatch):
    """Oyun kapalıyken algılama döngüsü beklemeyi atlayıp CPU yakmamalı (eski hata: %100 CPU)."""
    import time
    import game_detector as gd
    calls = []
    monkeypatch.setattr(gd, "snapshot", lambda: calls.append(1) or {"running": None})
    import config
    monkeypatch.setattr(config, "load_config", lambda: {"auto_switch_game": True})
    gd._thread = None
    gd.start_auto_switch(lambda gid: None)
    time.sleep(1.0)
    gd.stop_auto_switch()
    assert len(calls) <= 2, f"döngü beklemiyor: 1 sn'de {len(calls)} tarama"
