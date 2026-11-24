"""Konumlar dilden bağımsız saklanır, seçili dilde yazılır."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import cs2_util  # noqa: E402
from auto_tracker import AutoGameTracker  # noqa: E402


def test_canonical_from_any_language():
    assert cs2_util.canonical_callout("A Araba") == "A Car"
    assert cs2_util.canonical_callout("a car") == "A Car"
    assert cs2_util.canonical_callout("Плент Б") == "B Site"
    assert cs2_util.canonical_callout("bilinmeyen yer") == ""


def test_resolve_canon_is_language_free():
    canon = cs2_util.resolve_cs2_callout("de_dust2", "1200 1800 0", lang="canon")
    assert canon == "A Car"
    assert cs2_util.get_localized_callout(canon, "en") == "A Car"
    assert cs2_util.get_localized_callout(canon, "tr") == "A Araba"


def _tracker(loc):
    t = AutoGameTracker.__new__(AutoGameTracker)
    t.last_gsi_state = {"health": 80, "money": 1000, "bomb": "", "bomb_loc": ""}
    t.my_last_loc = loc
    return t


def test_callouts_follow_selected_language():
    t = _tracker("A Car")
    assert t._compose_tactical_callout("clear", "en", "", "de_dust2", "") == "A Car clear."
    assert t._compose_tactical_callout("clear", "tr", "", "de_dust2", "") == "A Araba temiz."
    # Eski sürümden kalma Türkçe kayıt bile İngilizce yazılır
    t = _tracker("A Araba")
    assert t._compose_tactical_callout("status", "en", "", "de_dust2", "") == "A Car, 80 HP."
