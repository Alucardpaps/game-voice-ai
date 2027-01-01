"""10 tester turu — Türkçe sohbet sınıflandırması: günlük callout'lar, ekler, büyük İ, olumsuz istekler."""
import pytest

import attitude
import dialogue
import tone
from conversation_analysis import analyze_message, decide_reply

CASES = {
    "quiet_request": ["sus", "sussana", "susar mısın", "sesini kes", "çeneni kapat", "sessiz ol", "sessiz lütfen", "konuşma artık",
                      "SUSUN", "muted", "silent please", "kapa çeneni", "bot sus"],
    "drop_request": ["silah atsana", "ak atsana", "bana silah al", "dropla beni", "SİLAH AT", "drop", "awp ver kanka", "param yok drop atar mısın"],
    "help_request": ["yardıma gelin", "buraya gelin", "yanıma gel", "yardım edin"],
    "info_request": ["İNFO VER", "nerede bunlar"],
    "frustration": ["malsın", "salaksın", "noobsun", "çöpsün", "orospu çocuğu", "salaksınız", "gg ez"],
    "praise": ["süpersin", "kralsın", "efsane", "çok iyisin", "İyi oynadın", "ELLERİNE SAĞLIK", "wp"],
    "thanks": ["tşk", "tsk", "eyw", "saol", "sağ ol", "teşekkür ederim", "çok teşekkürler"],
    "greeting": ["gg", "gg wp", "gg wp beyler", "ggwp"],
    "tactical_info": ["rampada biri var", "bomba b de", "a da 2 kişi", "2 kişi b", "tünelde 3", "arkanda", "50 vurdum", "a ya gidin"],
}


@pytest.mark.parametrize("intent,msg", [(k, m) for k, ms in CASES.items() for m in ms])
def test_intent(intent, msg):
    assert analyze_message(msg)["intent"] == intent


@pytest.mark.parametrize("msg", ["sessiz yürü", "sessiz gidin", "a ya sessiz girelim", "boş konuşma", "güzel konuşma", "mikrofonun muted mı"])
def test_ordinary_lines_do_not_mute_the_bot(msg):
    assert analyze_message(msg)["intent"] != "quiet_request"


@pytest.mark.parametrize("msg", ["drop istemiyorum", "drop yok", "gerek yok drop", "yardım etmeyin", "silah atma"])
def test_negated_requests_are_not_accepted(msg):
    assert analyze_message(msg)["intent"] not in ("drop_request", "help_request")


@pytest.mark.parametrize("msg", ["EVİNE DÖN", "iyi oynayamıyorsun", "5 kişi miyiz?", "a ya yapma", "iyi misin"])
def test_no_false_matches(msg):
    assert analyze_message(msg)["intent"] not in ("praise", "tactical_info", "quiet_request")


def test_gg_in_team_chat_is_not_answered_like_match_start():
    assert decide_reply("gg wp", channel="team", lang="tr")["reply"].startswith("gg")


def test_general_complaint_is_not_a_personal_insult():
    for msg in ("kesin hileci bu", "olsun kötü el", "gelsin o noob"):
        assert attitude.event_for(msg, "frustration", channel="team") is None, msg
    for msg in ("çok kötüsün", "salaksın", "sen noob", "kötü oynuyorsun"):
        assert attitude.event_for(msg, "frustration", channel="team") == "insult", msg


def test_ping_and_utility_calls_are_not_situations():
    assert dialogue.situation("ping at") == ""
    assert dialogue.situation("pingim 200") == "lag"
    for msg in ("onu at flash", "şunu atın smoke", "bunu atma daha"):
        assert dialogue.situation(msg) != "vote_yes", msg
    assert dialogue.situation("şunu atalım") == "vote_yes"


def test_tone_does_not_repeat_the_same_address(monkeypatch):
    for _ in range(40):
        assert "kanka, kanka" not in tone.stylize("Ne demek kanka!", "chat", "tr", "argo", rate=1.0).lower()
