"""Kalıcı konuşma arşivi: eski kayıtların toplanması, hatırlama, kişi notları, silme."""
import asyncio
import json
import time

import person_notes
from conversation_log import UNKNOWN, ConversationLog
from people_memory import convo_log, people


def _jsonl(path, rows):
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def test_old_records_are_collected_once_into_one_file(tmp_path):
    t = 1_790_000_000
    _jsonl(tmp_path / "conversations" / "2026-01.jsonl", [{"t": t, "who": "Mert", "text": "selam beyler"}])
    _jsonl(tmp_path / "conversations" / "2026-09.jsonl", [{"t": t + 900, "who": "ben", "to": "Mert", "text": "hoş geldin"}])
    (tmp_path / "people.json").write_text(json.dumps({"mert": {"name": "Mert", "lines": [
        {"who": "them", "text": "selam beyler", "t": t + 1}, {"who": "them", "text": "izmirdeyim ben", "t": t + 50, "map": "de_nuke"}]}}), encoding="utf-8")
    _jsonl(tmp_path / "calibration" / "mac.jsonl", [{"t": 1, "kind": "radar"}, {"t": t + 2, "kind": "chat", "text": "selam beyler"},
                                                    {"t": t + 70, "kind": "chat", "text": "kim bu ya"}])
    _jsonl(tmp_path / "calibration" / "deneme.jsonl", [{"t": t, "kind": "chat", "text": "sahte test sözü"}])
    log = ConversationLog(tmp_path)
    log.preload()
    texts = [(r["who"], r["text"]) for r in log._ensure()]
    assert texts == [("Mert", "selam beyler"), ("Mert", "izmirdeyim ben"), (UNKNOWN, "kim bu ya"), ("ben", "hoş geldin")]
    assert [f.name for f in (tmp_path / "conversations").glob("*.jsonl")] == ["tum_konusmalar.jsonl"]
    log.heard("Mert", "yeni söz")
    again = ConversationLog(tmp_path)   # yeniden açılış: ikinci kez aktarmaz, yeni söz de duruyor
    assert len(again._ensure()) == 5


def test_broken_line_does_not_lose_the_rest(tmp_path):
    log = ConversationLog(tmp_path)
    log.heard("Ali", "birinci söz")
    with log.path().open("a", encoding="utf-8") as f:
        f.write('{"t": 1, "who": "Al\n')
    log.heard("Ali", "ikinci söz")
    assert [r["text"] for r in ConversationLog(tmp_path).with_person("ali")] == ["birinci söz", "ikinci söz"]


def test_recall_finds_same_topic_from_earlier_match():
    people.start_match("de_nuke")
    people.note_message("Mert", "yarın izmire taşınıyorum kanka", "team", intent="conversation")
    people.note_reply("Mert", "hayırlı olsun")
    people.note_message("Mert", "bu el smoke lazım", "team", intent="conversation")
    people.match_id = "de_dust2@2"
    people.note_message("Mert", "izmir çok sıcak ya", "team", intent="conversation")
    memory = people.remembered("Mert", "izmir çok sıcak ya", "tr")
    assert "izmire taşınıyorum" in memory and "smoke" not in memory and "çok sıcak" not in memory
    assert people.remembered("Mert", "awp alma artık", "tr") == ""
    assert people.remembered("Hiç Görülmemiş", "izmir", "tr") == ""


def test_remember_me_uses_matches_and_is_honest():
    people.start_match("de_nuke")
    people.note_message("Yeni", "beni hatırladın mı", "team", intent="conversation")
    assert "ilk kez" in people.remembered("Yeni", "beni hatırladın mı", "tr", about_us=True)


def test_notes_need_a_real_quote():
    raw = ('```json\n{"facts": [{"quote": "I am from Kazan", "fact": "Kazanlı"}, {"quote": "I have a dog", "fact": "köpeği var"}, 5]}\n```')
    assert [f["text"] for f in person_notes.parse(raw, ["lol", "i am from kazan bro"])] == ["Kazanlı"]
    short = '{"facts": [{"quote": "maks 12", "fact": "12 yaşında"}, {"quote": "im 25", "fact": "25 yaşında"}]}'
    assert [f["text"] for f in person_notes.parse(short, ["maks 12", "im 25"])] == ["25 yaşında"]
    assert person_notes.parse("saçma", ["x"]) == [] and person_notes.parse('{"facts": 3}', ["x"]) == []
    p = {}
    assert person_notes.add(p, [{"text": "Kazan'da yaşıyor", "quote": "from kazan"}]) == 1
    assert person_notes.add(p, [{"text": "Kazan'da yaşıyor", "quote": "kazan my city"}]) == 0


def test_learning_stores_notes_and_does_not_reread():
    class Brain:
        calls = 0
        answer = '{"facts": [{"quote": "öğretmenim ben", "fact": "öğretmen"}]}'

        def active_provider(self):
            return "local"

        async def extract(self, system, user):
            Brain.calls += 1
            return Brain.answer
    people.start_match("de_nuke")
    people.note_message("Mert", "öğretmenim ben kanka", "team", intent="conversation")
    people.note_message("Mert", "yarın okul var", "team", intent="conversation")
    Brain.answer, good = None, Brain.answer
    assert asyncio.run(person_notes.learn(Brain(), people, "tr")) == 0   # AI kapalı: okunmuş sayılmaz
    Brain.answer = good
    assert asyncio.run(person_notes.learn(Brain(), people, "tr")) == 1
    assert asyncio.run(person_notes.learn(Brain(), people, "tr")) == 0 and Brain.calls == 2
    people.match_id = "yeni@9"
    assert "öğretmen" in people.remembered("Mert", "sen öğretmen misin", "tr")
    assert people.history("Mert")["notes"] == ["öğretmen"]


def test_forgetting_a_person_removes_their_lines_from_the_file():
    people.start_match("de_nuke")
    for who in ("Mert", "Ali"):
        people.note_message(who, f"ben {who} burdayım", "team", intent="conversation")
        people.note_reply(who, "selam dostum")
    readable = convo_log.write_readable()
    assert "Mert" in readable.read_text(encoding="utf-8-sig")
    people.forget("Mert")
    assert not readable.exists() and "Mert" not in convo_log.path().read_text(encoding="utf-8")
    assert len(convo_log.with_person("Ali")) == 2
    people.forget()
    assert convo_log.stats()["lines"] == 0


def test_large_archive_is_fast(tmp_path):
    log = ConversationLog(tmp_path)
    _jsonl(log.path(), [{"meta": 1, "imported": True}] + [{"t": i, "who": f"oyuncu{i % 300}", "text": f"söz numara {i} izmir"} for i in range(60000)])
    log.preload()
    start = time.perf_counter()
    log.recall("oyuncu5", "izmir nasıl")
    assert time.perf_counter() - start < 0.5
