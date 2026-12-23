"""Test kullanıcılarının hafıza ve gizlilik bulguları."""
import json
import time

import person_notes
import player_names
from conversation_log import ConversationLog
from people_memory import PeopleMemory, convo_log, people


def test_names_are_one_person():
    k = player_names.key
    assert k("IŞIK") == k("ışık") and k("İlker") == k("ilker") == k("[KLAN] ilker") and k("al") != k("alucard")
    assert k("ali\u200e") == k("Ali")


def test_broken_people_file_is_backed_up(tmp_path):
    f = tmp_path / "people.json"
    f.write_text('{"ali": {"name": "Ali", ', encoding="utf-8")
    m = PeopleMemory(f)
    assert m.summary() == []
    m.note_message("Veli", "selam", "team")
    m.save(force=True)
    assert [p for p in tmp_path.glob("people.bozuk-*.json") if "Ali" in p.read_text(encoding="utf-8")]


def test_bom_and_duplicate_people_are_merged(tmp_path):
    def person(name, matches):
        return {"name": name, "first_seen": 1, "last_seen": 2, "matches": matches, "maps": [], "last_match": "", "lines": [],
                "team": 0, "enemy": 0, "greeted_match": "", "friend": None, "team_matches": [], "mood": 0.0}
    f = tmp_path / "people.json"
    f.write_text(json.dumps({"ışık": person("ışık", 2), "işik": person("IŞIK", 3)}), encoding="utf-8-sig")
    assert len(PeopleMemory(f).summary()) == 1


def test_torn_line_does_not_lose_the_archive(tmp_path):
    log = ConversationLog(tmp_path)
    log.heard("Ali", "izmirde yaşıyorum ben")
    with open(log.path(), "ab") as f:
        f.write(b'{"t": 5, "who": "Veli", "text": "yar\xc5')
    log = ConversationLog(tmp_path)
    log.heard("Kerem", "yeni gelen söz burada")
    again = ConversationLog(tmp_path)
    assert again.with_person("Ali") and again.with_person("Kerem")


def test_forget_leaves_no_trace(tmp_path):
    people.start_match("de_mirage")
    people.note_message("Zeynep", "ankarada oturuyorum ben", "team", intent="conversation")
    people.note_reply("Zeynep", "güzel şehir", "team")
    people.note_message("Ali", "selam millet nasılsınız", "team", intent="greeting")
    assert people.forget("ZEYNEP") == 1
    people.note_reply("Zeynep", "geç kalan cevap", "team")   # hazırlanmakta olan cevap kişiyi geri getirmez
    people.add_notes("Zeynep", [{"text": "Ankara'da oturuyor", "quote": "ankarada oturuyorum"}], int(time.time()))
    people.save(force=True)
    left = "".join(p.read_text(encoding="utf-8", errors="replace") for p in tmp_path.rglob("*") if p.is_file())
    assert "zeynep" not in left.lower() and "ankara" not in left.lower() and "geç kalan" not in left
    assert convo_log.with_person("Ali")


def test_forget_endpoint_clears_history_and_panel(monkeypatch):
    import match_history
    from fastapi.testclient import TestClient
    import server
    match_history.save({"map": "Mirage", "teammates": ["Zeynep", "Ali"], "kills": 1, "deaths": 1, "rounds": 3}, match_id="m1")
    people.note_message("Zeynep", "selam", "team")
    monkeypatch.setattr(server.bot_service, "chat_history", [{"sender": "Zeynep", "user": "x"}, {"sender": "Ali", "user": "y"}])
    r = TestClient(server.app).post("/api/people/forget", json={"name": "zeynep"})
    assert r.json()["removed"] == 1
    assert [h["sender"] for h in server.bot_service.chat_history] == ["Ali"]
    assert match_history.load()[0]["teammates"] == ["Ali"]


def test_invented_notes_are_rejected():
    lines = ["35 lira verdim", "benim adım Kerem", "maks 12"]

    def notes(fact, quote):
        return person_notes.parse(json.dumps({"facts": [{"fact": fact, "quote": quote}]}), lines)
    assert notes("Adı Kerem", "benim adım Kerem")
    assert not notes("40 yaşında", "benim adım Kerem")
    assert not notes("Doktor olarak çalışıyor", "benim")
    assert not notes("Yalnız yaşıyor", "yalnız yaşıyorum ben")


def test_many_people_are_scanned_quickly(tmp_path):
    log = ConversationLog(tmp_path)
    rows = [{"meta": 1, "imported": True}] + [{"t": i, "who": f"oyuncu{i % 300}", "text": f"söz numara {i}"} for i in range(20000)]
    log.path().parent.mkdir(parents=True, exist_ok=True)
    log.path().write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
    log.preload()
    start = time.perf_counter()
    assert len(log.by_person()) == 300
    assert time.perf_counter() - start < 1.0
