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
    yield
