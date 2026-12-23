"""Testler gerçek oyuncu hafızasına (people.json) yazmasın."""
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


@pytest.fixture(autouse=True)
def _isolated_config(tmp_path, monkeypatch):
    """Testler kullanıcının config.json'unu ne okusun ne yazsın; sonuç kişisel ayara bağlı olmasın."""
    import config
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("XAI_API_KEY", raising=False)
    monkeypatch.setattr(config, "CONFIG_FILE", tmp_path / "config.json")
    monkeypatch.setattr(config, "_cache", {"mtime": None, "data": None})
    yield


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
def _isolated_calibration(tmp_path, monkeypatch):
    """Test sözleri gerçek kalibrasyon kayıtlarına (oradan da konuşma arşivine) karışmasın."""
    import calibration
    monkeypatch.setattr(calibration.CalibrationRecorder, "_dir", lambda self: tmp_path)
    monkeypatch.setattr(calibration.recorder, "_file", None)
    monkeypatch.setattr(calibration.recorder, "_enabled", False)
    monkeypatch.setattr(calibration.recorder, "_cfg_ts", 0.0)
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


# "import server" servisi gerçekten başlatıyordu: testler mikrofonu açmasın, genel kısayolları dinlemesin.
import auto_tracker as _auto_tracker  # noqa: E402
import hotkey_listener as _hotkey_listener  # noqa: E402

_auto_tracker.AutoGameTracker.start = lambda self: None
_hotkey_listener.HotkeyListener.start = lambda self: None

# Sunucu yalnızca yerel adreslerden istek kabul eder; test istemcisi de paneldeki adresi kullanır.
from starlette.testclient import TestClient as _TestClient  # noqa: E402

_client_init = _TestClient.__init__


def _local_client_init(self, app, base_url="http://127.0.0.1:8000", **kw):
    _client_init(self, app, base_url=base_url, **kw)


_TestClient.__init__ = _local_client_init
