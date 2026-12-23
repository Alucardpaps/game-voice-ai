"""Test kullanıcılarının AI cevabı ve dil bulguları."""
import pytest

import ai_brain
import cs2_context
import cs2_util
import identity
import languages


@pytest.mark.parametrize("text", ["Saat 5:30 gibi başlarız", "Bomba kuruldu: A Site", "Dikkat: arkanda biri var", "Plan şu: B'ye gidiyoruz"])
def test_colon_is_not_always_a_speaker(text):
    assert cs2_util.strip_name_prefix(text) == text
    assert ai_brain.strip_speaker_prefix(text) == text


def test_real_speaker_prefixes_go():
    cs2_util.note_speaker("Alucard")
    for t in ("Alucard: selam", "Bot: selam", "[CT] Mehmet: selam", "Mehmet (Mid): selam", "Asistan: Alucard: selam"):
        assert cs2_util.strip_name_prefix(t) == "selam", t


@pytest.mark.parametrize("raw,want", [
    ('{"reply": "Selam kanka"}', "Selam kanka"), ('```json\n{"cevap": "Geliyorum"}\n```', "Geliyorum"),
    ("[annoyed] Sakin ol", "Sakin ol"), ("(gülerek) Sakin ol", "Sakin ol"), ("Düz cümle", "Düz cümle"),
])
def test_model_wrappers_are_removed(raw, want):
    assert ai_brain._unwrap(raw) == want


@pytest.mark.parametrize("text", ["ananı", "a n a n ı", "аnanı", "0rospu çocuğu", "özürlü müsün", "OZURLU", "your mom is bad",
                                  "твою мать", "n1gger", "kill urself", "ret\u200bard"])
def test_slur_variants_are_caught(text):
    assert cs2_context.contains_slur(text)


@pytest.mark.parametrize("text", ["Ananas aldım", "anahtar bende", "anne ben oyundayım", "bacak hasarı", "bana gel", "A B C bölgesi temiz",
                                  "мамонт", "skill diff", "analiz yapalım", "3 kişi A'da", "manan ne", "5 5 5", "annemi aradım"])
def test_ordinary_words_are_not_slurs(text):
    assert not cs2_context.contains_slur(text)


def test_avoided_words_are_dropped():
    cfg = {"identity_avoid": "kanka, reis"}
    assert identity.drop_avoided("Tamam kanka, geliyorum", cfg) == "Tamam, geliyorum"
    assert identity.drop_avoided("Reis", cfg) == ""
    assert identity.drop_avoided("Kankalar geldi", cfg) == "Kankalar geldi"


@pytest.mark.parametrize("text", ["i need money", "behind you", "watch your back", "sorry my bad", "cover me please", "last guy is down", "no money"])
def test_short_english_is_recognised(text):
    assert languages.detect(text) == "en"


@pytest.mark.parametrize("text", ["last kaldım", "bomb nerede", "no kanka", "ok geliyorum", "eco yapalım", "flash atıyorum", "nice atış",
                                  "smoke at", "rush b", "mid temiz", "a site", "gg wp", "save atalım", "one tap attı", "drop awp", "push yok"])
def test_turkish_and_game_words_are_not_english(text):
    assert languages.detect(text) != "en"
