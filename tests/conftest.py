"""Testler gerçek oyuncu hafızasına (people.json) yazmasın."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def _isolated_people(tmp_path, monkeypatch):
    import people_memory
    monkeypatch.setattr(people_memory.people, "_path", tmp_path / "people.json")
    monkeypatch.setattr(people_memory.people, "_data", None)
    # Konuşma arşivi ve öğrenme kaydı da geçici klasöre
    monkeypatch.setattr(people_memory.convo_log, "_root", tmp_path)
    monkeypatch.setattr(people_memory.convo_log, "_learn", None)
    monkeypatch.setattr(people_memory.convo_log, "_pending", {})
    yield


@pytest.fixture(autouse=True)
def _isolated_match_history(tmp_path, monkeypatch):
    """El sonu ara kayıtlar gerçek match_history.json'a yazılmasın."""
    import match_history
    monkeypatch.setattr(match_history, "_path", lambda: tmp_path / "match_history.json")
    yield


@pytest.fixture(autouse=True)
def _no_local_stt_model(monkeypatch):
    """Testler 1 GB'lık konuşma modelini yüklemesin/indirmesin."""
    import local_stt
    monkeypatch.setattr(local_stt, "ensure_loading", lambda: False)
    yield
