"""Kişi notları: biten maçtaki konuşmalardan "bu kişi hakkında ne öğrendik" çıkarır.

Seçili AI'ye kişinin kendi sözleri verilir; yalnızca kendisi hakkında söylediği şeyler istenir ve her not için sözün
aynısı (alıntı) şart koşulur. Alıntı kişinin sözlerinde yoksa not atılır: model uydurduğunda kalıcı hafızaya girmesin.
"""
from __future__ import annotations

import json
import re
import time
from typing import Any, Dict, List

MIN_NEW = 2      # en az bu kadar yeni anlamlı söz birikince bakılır
MAX_NOTES = 12
BATCH = 40       # bir seferde modele verilen söz

_SYSTEM = ("You extract lasting personal facts that a game player said about THEMSELVES in chat, to remember them in later matches: "
           "name, age, city or country, language, job or school, family, pets, hobbies, favourite weapon/map/team, PC or internet problems, "
           "regular playing times, plans with a time.\n"
           "Ignore: callouts, insults, jokes, opinions about other players, single-round events, greetings.\n"
           "Most chats contain NO facts; then answer {{\"facts\": []}}.\n"
           "Answer only JSON: {{\"facts\": [{{\"quote\": \"<their exact words>\", \"fact\": \"<short fact in {lang}, third person>\"}}]}}")
_LANG = {"tr": "Turkish", "en": "English", "ru": "Russian"}


_SELF = re.compile(r"\b(?:i|im|my|ben|benim|bende|я|мой|моя|мне|\w{3,}(?:yım|yim|yum|yüm|ıyorum|iyorum|uyorum|üyorum))\b")


_PRONOUN = {"i", "im", "my", "ben", "benim", "bende", "я", "мой", "моя", "мне"}


def _norm(s: str) -> str:
    return " ".join(re.findall(r"\w+", (s or "").replace("İ", "i").lower()))


def parse(raw: str, lines: List[str]) -> List[Dict[str, str]]:
    """Modelin cevabından alıntısı gerçekten söylenmiş notlar."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        facts = json.loads(m.group(0)).get("facts", []) if m else []
    except (ValueError, AttributeError):
        return []
    said = [_norm(x) for x in lines]
    out = []
    for f in facts if isinstance(facts, list) else []:
        if not isinstance(f, dict):
            continue
        quote, fact = _norm(str(f.get("quote", ""))), " ".join(str(f.get("fact", "")).split())
        # "maks 12" gibi kırpık sözden kişi bilgisi çıkmaz: ya kendinden söz etmeli ya da en az üç kelime olmalı
        words = quote.split()
        if len(words) < 3 and (not _SELF.search(quote) or all(w in _PRONOUN for w in words)):
            continue
        source = next((s for s in said if f" {quote} " in f" {s} "), "")   # tam kelime: "benim" her söze uyuyordu
        if len(quote) < 5 or not (4 <= len(fact) <= 120) or not source:
            continue
        if any(num not in source.split() and num not in re.findall(r"\d+", source) for num in re.findall(r"\d+", fact)):
            continue   # sözde geçmeyen sayı ("35 yaşında") uydurmadır
        out.append({"text": fact.rstrip("."), "quote": str(f["quote"])[:120]})
    return out


def add(p: Dict[str, Any], found: List[Dict[str, str]]) -> int:
    """Yeni notları kişiye ekler; aynı söze ya da aynı bilgiye ait olan tekrar yazılmaz."""
    notes = p.setdefault("notes", [])
    n = 0
    for f in found:
        words = set(_norm(f["text"]).split())
        if any(_norm(o["quote"]) == _norm(f["quote"]) or len(words & set(_norm(o["text"]).split())) >= 0.7 * len(words) for o in notes):
            continue
        notes.append({**f, "t": int(time.time())})
        n += 1
    p["notes"] = notes[-MAX_NOTES:]
    return n


async def learn(brain, people, lang: str, limit: int = 8) -> int:
    """Yeni sözü birikmiş kişilere bakar; eklenen not sayısını döndürür."""
    if brain.active_provider() == "offline":
        return 0
    total = 0
    for name, lines, upto in people.unread_lines(MIN_NEW, limit):
        user = f"Player '{name}' wrote:\n" + "\n".join(f"- {x}" for x in lines[-BATCH:])
        raw = await brain.extract(_SYSTEM.format(lang=_LANG.get(lang, "English")), user)
        if raw is None:
            break   # AI'ye ulaşılamadı: okunmuş sayma, sonra yeniden denenir
        total += people.add_notes(name, parse(raw, lines), upto)
    if total:
        print(f"[Hafıza] {total} yeni kişi notu")
    return total
