"""Konuşma beyni: durum tanıma, "[niyet] cevap" biçimi, eski satırların karışmaması, telsiz süzgeci."""
import asyncio
from types import SimpleNamespace

import pytest

import ai_brain
import auto_tracker
import dialogue
import situation_lines
from conversation_analysis import analyze_message, decide_reply
from people_memory import people
from voice_listener import is_game_radio


@pytest.mark.parametrize("text,name", [
    ("can you f2 pls", "vote_no"), ("f2 bas abi atmasınlar", "vote_no"), ("f1 for surrender guys its over", "surrender"),
    ("şunu atalım afk", "vote_yes"), ("kick him", "vote_yes"), ("sesim geliyor mu", "mic_check"), ("my ping is 200 wtf", "lag"),
    ("pingim 200 oynayamıyorum", "lag"), ("faremin pili bitti", "hardware"), ("1 dk geliyorum kapı çaldı", "away"),
    ("where are you from", "origin"), ("nerelisin kanka", "origin"), ("kaç saatin var", "hours"), ("Sen botsun değil mi?", "bot_talk"),
    ("You fucking AI bot.", "bot_talk"), ("Fuck you.", "insult"), ("awp alma artık para yok", "buy_advice"), ("sorry guys", "apology"),
    ("сколько часов у тебя", "hours"), ("пинг 200", "lag"),
])
def test_situations_are_understood(text, name):
    assert dialogue.situation(text) == name
    for lang in ("tr", "en", "ru"):
        assert dialogue.note(name, lang) and situation_lines.lines(name, lang)


@pytest.mark.parametrize("text", ["smoke atmayın", "2 mid 1 long", "good luck team", "iyi şanslar", "не повезло", "unlucky", "the bot has the bomb",
                                  "rush b", "nice shot", "1 min left"])
def test_normal_lines_are_not_situations(text):
    assert dialogue.situation(text) == ""


def test_situations_fix_wrong_intents():
    # eskiden: konum sorusu / taktik sanılıp hazır ya da boş cevap dönüyordu
    for text in ("where are you from", "sesim geliyor mu", "1 dk geliyorum kapı çaldı", "şunu atalım afk"):
        assert decide_reply(text, channel="team", lang="tr")["mode"] == "ai", text
    assert analyze_message("Fuck you.")["intent"] == "frustration"
    # gerçek callout ve sus isteği değişmedi
    assert decide_reply("2 mid 1 long", channel="team", lang="tr")["mode"] == "none"
    assert analyze_message("shut up")["intent"] == "quiet_request"
    assert decide_reply("sorry guys", channel="all", lang="en", banter_enabled=False)["mode"] == "none"


def test_reply_format_is_split():
    assert dialogue.split_reply("[özür diliyor] sorun değil, devam") == ("özür diliyor", "sorun değil, devam")
    assert dialogue.split_reply("sorun değil") == ("", "sorun değil")
    assert dialogue.split_reply("[yarım kalan niyet") == ("", "")   # niyet metni asla sohbete yazılmaz


def test_prompt_has_meaning_and_last_exchange():
    m = dialogue.build_messages("en", "can you f2 pls", last_bot="what's wrong", before="help", persona="egirl")
    assert "F2 means NO" in m[-1]["content"] and "what's wrong" in m[-1]["content"]
    assert len(m[0]["content"]) < 1200
    # sabit kısım mesajdan mesaja değişmez (Ollama önbelleği)
    assert m[:-1] == dialogue.build_messages("en", "hello there", persona="egirl")[:-1]


def _brain(monkeypatch, answers):
    b = ai_brain.AIBrain()
    seen = []

    def chat(messages, max_tokens, temperature=None):
        seen.append(messages)
        return answers[min(len(seen) - 1, len(answers) - 1)]
    monkeypatch.setattr(b, "_local_chat", chat)
    monkeypatch.setattr(ai_brain, "_chosen_replies", [])
    monkeypatch.setattr("identity._recent", __import__("collections").deque(maxlen=10))
    return b, seen


def test_converse_strips_meaning_and_retries_bad_candidate(monkeypatch):
    b, seen = _brain(monkeypatch, ["[x] bu harita berbat", "[haritadan şikayetçi] idare et, birazdan değişir"])
    assert asyncio.run(b.converse("bu harita berbat", "tr")) == "idare et, birazdan değişir."
    assert len(seen) == 2


def test_known_situation_falls_back_to_written_line(monkeypatch):
    b, _ = _brain(monkeypatch, ["[yarım"])
    assert asyncio.run(b.converse("sesim geliyor mu", "tr", voice=False)) in situation_lines.lines("mic_check", "tr", False)
    assert asyncio.run(b.converse("bambaşka bir konu", "tr")) == ""


def test_old_lines_in_other_language_stay_out_of_prompt():
    people.start_match("de_dust2")
    people.note_message("Kaileena", "kanka bugün çok iyiydin ya", "team", intent="praise")
    people.note_reply("Kaileena", "eyvallah kanka sen de süpersin")
    people.start_match("cs_office")
    people.note_message("Kaileena", "can you f2 pls", "team", intent="conversation")
    ctx = people.context("Kaileena", "en")
    assert "kanka bugün" not in ctx and "süpersin" not in ctx and "sen:" not in ctx


def test_voice_follow_up_knows_what_was_said(monkeypatch):
    calls = []

    async def converse(msg, lang, **info):
        calls.append(info)
        return "that aim is terrible"
    monkeypatch.setattr(auto_tracker, "load_config", lambda: {"ai_language": "en"})
    bot = SimpleNamespace(brain=SimpleNamespace(converse=converse, active_provider=lambda: "local"), chat_history=[])
    t = auto_tracker.AutoGameTracker(bot)
    asyncio.run(t._voice_reply("we lost that round", "en", channel="discord"))
    asyncio.run(t._voice_reply("it is", "en", channel="discord"))
    assert calls[0]["last_bot"] == "" and calls[1]["last_bot"] == "that aim is terrible"


def test_character_radio_is_filtered_but_players_are_not():
    for line in ("Brenade out.", "Deploy smoke. Deploy flashbang.", "Move it, son. Smoke.", "I'm bringing the hostages out.", "Clear out."):
        assert is_game_radio(line), line
    for line in ("he is in long", "let's go b now guys", "can you drop me", "clear your corners bro", "good luck team"):
        assert not is_game_radio(line), line


@pytest.mark.parametrize("text,mark", [
    ("sen neler yapıyorsun bakalım", "?"), ("ses geliyor mu", "?"), ("buradayım işte, sende ne var ne yok", "?"), ("sorun değil, devam", "."),
    ("internetten geliyorum, sen nerelisin", "?"), ("ne güzel oynadın", "."), ("nothing much, just gaming, you", "?"), ("what's on your agenda", "?"),
    ("still counts though, isn't it", "?"), ("we will cover for you", "."), ("I hear you", "."), ("what a shot", "."), ("из интернета, а ты", "?"),
    ("не парься", "."),
])
def test_questions_end_with_question_mark(text, mark):
    assert ai_brain._clean_reply(text) == text + mark


def test_light_model_only_when_memory_is_short():
    import local_model as lm
    inst = {"gemma4:e4b": 6_590_000_000, "gemma3:4b": 3_350_000_000}
    assert lm.decide("gemma4:e4b", inst, [], 9000, False) == "gemma4:e4b"
    assert lm.decide("gemma4:e4b", inst, [], 4000, True) == "gemma3:4b"          # oyun önce açılmış
    assert lm.decide("gemma4:e4b", inst, ["gemma4:e4b"], 2000, True) == "gemma4:e4b"   # sığmış, dokunma
    assert lm.decide("gemma4:e4b", inst, ["gemma4:e4b"], 200, True) == "gemma3:4b"     # bellek sıkıştı
    assert lm.decide("gemma4:e4b", inst, ["gemma3:4b"], 5000, True, "gemma3:4b") == "gemma3:4b"   # maçta geri zıplama yok
    assert lm.decide("gemma4:e4b", inst, ["gemma3:4b"], 5000, False, "gemma3:4b") == "gemma4:e4b"
    assert lm.decide("gemma4:e4b", inst, [], None, True) == "gemma4:e4b"         # ölçülemiyor: karışma
    assert lm.decide("gemma4:e4b", {"gemma4:e4b": 1}, [], 100, True) == "gemma4:e4b"   # hafif model kurulu değil


def test_russian_message_uses_the_same_brain(monkeypatch):
    b, seen = _brain(monkeypatch, ["[спрашивает откуда я] секрет, а ты"])
    monkeypatch.setattr(b, "active_provider", lambda: "local")
    assert asyncio.run(b.reply_foreign("откуда ты", "ru", sender="x")) == "секрет, а ты?"
    assert "Ты игрок" in seen[0][0]["content"]
