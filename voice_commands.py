"""Sesli komutlar: kullanıcının KENDİ mikrofonundan "bot ..." diye başlayan cümleler.

Yanlışlıkla tetiklenmesin diye cümle uyandırma kelimesiyle başlamalı ("bot", "asistan").
Komutlar AI'ye gitmez; onay takıma söylenmez, yalnızca panelde görünür.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

WAKE = ("bot", "asistan", "assistant", "бот")

# (kalıplar, eylem, değer) — ilk eşleşen kazanır
_RULES = [
    (("ses kapat", "sesi kapat", "ses kapa", "sesi kapa", "sesli kapat", "voice off", "mute voice", "выключи звук"), "voice", False),
    (("ses aç", "sesi aç", "sesli aç", "voice on", "unmute voice", "включи звук"), "voice", True),
    (("ekonomi kapat", "ekonomiyi kapat", "para kapat", "parayı kapat", "economy off", "money off"), "money", False),
    (("ekonomi aç", "ekonomiyi aç", "para aç", "parayı aç", "economy on", "money on"), "money", True),
    (("dalaşma kapat", "dalaşmayı kapat", "banter off", "taunt off"), "banter", False),
    (("dalaşma aç", "dalaşmayı aç", "banter on", "taunt on"), "banter", True),
    (("sus", "sessiz", "konuşma", "kapa çeneni", "shut up", "be quiet", "mute", "тихо", "молчи"), "quiet", True),
    (("konuş", "sesini aç", "speak", "talk", "unmute", "говори"), "quiet", False),
    (("info kapat", "infoyu kapat", "info kapa", "info off", "radar kapat", "callouts off"), "info", False),
    (("info aç", "infoyu aç", "info on", "radar aç", "callouts on"), "info", True),
    (("yazı kapat", "yazma", "text off"), "text", False),
    (("yazı aç", "yaz", "text on"), "text", True),
    (("geçmiş", "maç geçmişi", "history", "история"), "history", None),
    (("temizle", "sohbeti temizle", "clear", "очисти"), "clear", None),
    (("özet", "summary", "итоги"), "summary", None),
    (("kalibrasyon başlat", "kalibrasyon aç", "calibration start", "start calibration"), "calibration", True),
    (("kalibrasyon durdur", "kalibrasyon kapat", "calibration stop", "stop calibration"), "calibration", False),
    (("türkçe", "turkish", "dil tr"), "lang", "tr"),
    (("ingilizce", "english", "dil en"), "lang", "en"),
    (("rusça", "russian", "русский"), "lang", "ru"),
    (("sert", "küfürlü", "harsh", "toxic"), "style", "grok"),
    (("argo", "komik", "slang", "funny"), "style", "argo"),
    (("esprili", "troll", "witty"), "style", "troll"),
    (("ciddi", "igl", "serious"), "style", "tryhard"),
    (("koç", "coach"), "style", "coach"),
    (("robot", "cyborg"), "style", "cyborg"),
]


def _norm(t: str) -> str:
    """Küçük harf, noktalama yok, tek boşluk."""
    return " ".join(re.sub(r"[^\w\s]", " ", (t or "").lower()).split())


def parse(text: str) -> Optional[Tuple[str, Any]]:
    """("quiet", True) gibi bir komut ya da None (komut değil → normal konuşma)."""
    t = _norm(text)
    words = t.split()
    if not words or words[0] not in WAKE:
        return None
    # "bot meme <isim>" / "bot mem <isim>" / "bot ses efekti <isim>"
    if len(words) >= 2 and words[1] in ("meme", "mem", "efekt"):
        return "meme", " ".join(words[2:]).strip()
    if len(words) >= 3 and words[1:3] == ["ses", "efekti"]:
        return "meme", " ".join(words[3:]).strip()
    rest = " " + " ".join(words[1:]) + " "
    # "bot mod rekabetçi" / "bot profil sessiz" / "bot rekabetçi mod"
    for i, w in enumerate(words[1:], start=1):
        if w in ("mod", "modu", "profil", "profili", "mode", "preset"):
            from presets import resolve
            for cand_idx in (i + 1, i - 1):
                if 1 <= cand_idx < len(words):
                    pid = resolve(words[cand_idx])
                    if pid:
                        return "preset", pid
    # Genişletilmiş karakter / cinsiyet kimliği / hamamböceği temaları
    try:
        from personas import resolve_alias
        clean_words = [w for w in words[1:] if w not in ("tarz", "tarzı", "tarzi", "stili", "modu", "karakteri", "yap", "ol", "olsun", "olsunlar", "seç")]
        cand = " ".join(clean_words)
        pid = resolve_alias(cand)
        if pid:
            return "style", pid
    except Exception:
        pass
    for phrases, action, value in _RULES:
        if any(f" {p} " in rest for p in phrases):
            return action, value
    return None


CONFIRM = {
    ("quiet", True): {"tr": "Tamam, 2 dakika susuyorum.", "en": "Okay, quiet for 2 minutes.", "ru": "Ок, молчу 2 минуты."},
    ("quiet", False): {"tr": "Tamam, yine konuşuyorum.", "en": "Okay, talking again.", "ru": "Ок, снова говорю."},
    ("voice", False): {"tr": "Sesli konuşma kapatıldı.", "en": "Voice playback off.", "ru": "Озвучка выключена."},
    ("voice", True): {"tr": "Sesli konuşma açıldı.", "en": "Voice playback on.", "ru": "Озвучка включена."},
    ("money", False): {"tr": "El başı para infosu kapatıldı.", "en": "Round-start money call off.", "ru": "Инфо по экономике выключено."},
    ("money", True): {"tr": "El başı para infosu açıldı.", "en": "Round-start money call on.", "ru": "Инфо по экономике включено."},
    ("banter", False): {"tr": "Rakiple dalaşma kapatıldı.", "en": "Enemy banter off.", "ru": "Подколы соперника выключены."},
    ("banter", True): {"tr": "Rakiple dalaşma açıldı.", "en": "Enemy banter on.", "ru": "Подколы соперника включены."},
    ("info", False): {"tr": "Otomatik info kapatıldı.", "en": "Auto callouts off.", "ru": "Авто-инфо выключено."},
    ("info", True): {"tr": "Otomatik info açıldı.", "en": "Auto callouts on.", "ru": "Авто-инфо включено."},
    ("text", False): {"tr": "Oyuna yazma kapatıldı.", "en": "Typing in game off.", "ru": "Набор в чат выключен."},
    ("text", True): {"tr": "Oyuna yazma açıldı.", "en": "Typing in game on.", "ru": "Набор в чат включён."},
    ("clear", None): {"tr": "Sohbet temizlendi.", "en": "Chat cleared.", "ru": "Чат очищен."},
    ("calibration", True): {"tr": "Kalibrasyon kaydı başladı.", "en": "Calibration recording started.", "ru": "Запись калибровки начата."},
    ("calibration", False): {"tr": "Kalibrasyon kaydı durdu.", "en": "Calibration recording stopped.", "ru": "Запись калибровки остановлена."},
}


def confirm_text(action: str, value: Any, lang: str) -> str:
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    if (action, value) in CONFIRM:
        return CONFIRM[(action, value)][lang]
    if action == "preset":
        from presets import PRESETS
        return {"tr": "Profil: ", "en": "Preset: ", "ru": "Профиль: "}[lang] + PRESETS[value]["label"]
    if action == "lang":
        return {"tr": "Dil: Türkçe", "en": "Language: English", "ru": "Язык: русский"}[value]
    if action == "meme":
        q = str(value or "").strip()
        return {"tr": f"Meme çalınıyor: {q or 'rastgele'}", "en": f"Playing meme: {q or 'random'}",
                "ru": f"Включаю мем: {q or 'случайный'}"}[lang]
    if action == "style":
        names = {"grok": "sert küfürlü", "argo": "komik argo", "troll": "esprili", "tryhard": "ciddi IGL",
                 "coach": "koç", "cyborg": "robot"}
        try:
            from personas import EXTENDED_PERSONAS
            if value in EXTENDED_PERSONAS:
                names[value] = EXTENDED_PERSONAS[value]["label"]
        except Exception:
            pass
        return {"tr": f"Tarz: {names.get(value, value)}", "en": f"Style: {value}", "ru": f"Стиль: {value}"}[lang]
    return ""
