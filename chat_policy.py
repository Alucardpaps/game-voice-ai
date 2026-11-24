"""Oyun içi yazılı mesajlardan hangilerine cevap verilir?

Her mesaja cevap vermek hem spam hem saçma ("что", "xd", takım arkadaşının
"b 2" callout'u...). Cevap yalnızca şu durumlarda verilir:
- bize hitap (adımız geçiyor),
- bize/takıma soru ya da istek (drop, info, nerede, gel, yardım...),
- rakibin laf atması (flame) — dalaşma açıksa,
- selamlaşma / gg (maç başı-sonu nezaketi),
- takım arkadaşının bizi övmesi / teselli etmesi.
Geri kalan her şey panelde görünür ama cevapsız kalır.
"""
from __future__ import annotations

import re
from typing import Iterable, Optional

from cs2_context import has_word, is_flame

QUESTION_WORDS = {
    "tr": ["ne", "neden", "niye", "nerede", "nerde", "nereye", "kim", "kimse", "nasıl", "kaç", "hangi", "mı", "mi", "mu", "mü", "var mı"],
    "en": ["what", "why", "where", "who", "how", "which", "when", "anyone", "can you", "should we", "do we"],
    "ru": ["что", "почему", "где", "кто", "как", "сколько", "куда", "когда"],
}
REQUEST_WORDS = [
    # tr
    "drop", "drop at", "silah at", "para yok", "bana al", "info", "info ver", "gel", "gelin", "yardım", "rotate",
    "dön", "dönün", "rush", "bekle", "save", "eco", "smoke", "flash", "molotof", "bomba", "c4", "at bana",
    # en
    "need", "help", "buy me", "drop me", "come", "rotate", "wait", "push", "save", "eco", "smoke", "flash", "bomb",
    # ru
    "дроп", "скинь", "помоги", "сюда", "ротейт", "жди", "раш", "эко",
]
GREETINGS = ["glhf", "gl hf", "gl", "hf", "gg", "ggwp", "gg wp", "wp", "selam", "sa", "merhaba", "hi", "hello", "привет"]
PRAISE = ["nice", "nice shot", "wp", "helal", "adamsın", "eline sağlık", "güzel", "krall", "kral", "ns", "nt",
          "sağlık olsun", "красава", "хорош", "молодец", "thanks", "ty", "eyvallah", "sağol"]
NOISE = {"?", "??", "???", "!", "xd", "xdd", "lol", "lmao", "k", "ok", "okay", "tamam", "ok.", "что", "чё", "хм",
         "hm", "hmm", "ha", "haha", "jaja", ".", "..", "...", "e", "a", "o", "of", "off", "ah", "oh", "bruh", "-"}


def _norm(msg: str) -> str:
    return re.sub(r"\s+", " ", (msg or "").strip().lower())


def chat_reply_reason(msg: str, is_all_chat: bool, my_names: Iterable[str], lang: str,
                      banter_enabled: bool = True) -> Optional[str]:
    """Cevap verilecekse nedenini ("mention", "question", "flame"...), verilmeyecekse None döndürür."""
    text = _norm(msg)
    if len(text) < 2 or text in NOISE:
        return None
    if re.fullmatch(r"[\W\d_]+", text):  # sadece emoji/sayı/işaret
        return None
    lang = lang if lang in QUESTION_WORDS else "tr"

    mentioned = any(n and len(n) >= 3 and n.lower() in text for n in my_names)
    asks = "?" in text or has_word(text, QUESTION_WORDS[lang] + QUESTION_WORDS["en"])
    wants = has_word(text, REQUEST_WORDS)
    flame = is_flame(text, lang)
    words = len(text.split())

    if mentioned:
        return "mention"
    if is_all_chat:
        if flame:
            return "flame" if banter_enabled else None
        if has_word(text, GREETINGS) and words <= 4:
            return "greeting"
        # Rakibin genel sohbeti/sorusu bize değilse karışmayız
        return None
    # Takım sohbeti
    if (asks or wants) and words >= 2:
        return "question" if asks else "request"
    if has_word(text, PRAISE) and words <= 6:
        return "praise"
    if flame:
        return "flame"  # takım arkadaşı laf attı: yumuşak cevap
    return None
