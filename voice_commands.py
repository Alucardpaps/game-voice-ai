"""Sesli komutlar: kullanıcının KENDİ mikrofonundan "bot ..." diye başlayan cümleler.

Yanlışlıkla tetiklenmesin diye cümle uyandırma kelimesiyle başlamalı ("bot", "asistan").
Komutlar AI'ye gitmez; onay takıma söylenmez, yalnızca panelde görünür.
"""
from __future__ import annotations

import re
from typing import Any, Dict, Optional, Tuple

WAKE = ("bot", "asistan", "assistant", "бот")

# Konuşmada araya giren, komutu değiştirmeyen sözler
_FILLER = {"lutfen", "hadi", "artik", "simdi", "kanka", "abi", "ya", "bi", "bir", "biraz", "bana", "please", "now", "пожалуйста"}
_ASK = r"(?:\w*(?: misin| misiniz)?)"
_OFF = rf"(?:kapa{_ASK}|durdur{_ASK}|off)"
_ON = rf"(?:ac(?:sana|in|ar misin|abilir misin)?|baslat{_ASK}|on)"

# (kalıp, eylem, değer): "bot" sonrasındaki sözün TAMAMI uymalı. "bot sert vurdu" ya da "bot temizle şurayı" komut değildir.
_RULES = [(re.compile(p), a, v) for p, a, v in [
    (r"sesini ac\w*|konus(?:sana|abilirsin|ur musun)?|speak|talk|unmute|говори", "quiet", False),
    (rf"sus(?:sana|un|ar misin|abilir misin)?|sessiz(?: ol\w*| kal\w*)?|konusma(?:sana|yin|yi kes)?|kapa ceneni|cenen\w* kapa\w*"
     r"|shut up|be quiet|quiet|mute|тихо|молчи|замолчи", "quiet", True),
    (rf"ses(?:i|ini|li|li konusmayi?)? {_OFF}|voice off|mute voice|выключи звук", "voice", False),
    (rf"ses(?:i|li|li konusmayi?)? {_ON}|voice on|unmute voice|включи звук", "voice", True),
    (rf"(?:ekonomi\w*|para(?:yi)?|economy|money)(?: info\w*)? {_OFF}", "money", False),
    (rf"(?:ekonomi\w*|para(?:yi)?|economy|money)(?: info\w*)? {_ON}", "money", True),
    (rf"(?:dalasma\w*|banter|taunt) {_OFF}", "banter", False),
    (rf"(?:dalasma\w*|banter|taunt) {_ON}", "banter", True),
    (rf"(?:info\w*|radar\w*|callouts?) {_OFF}", "info", False),
    (rf"(?:info\w*|radar\w*|callouts?) {_ON}", "info", True),
    (rf"yazma(?:sana|yi kes)?|(?:yazi(?:yi)?|yazma(?:yi)?|text) {_OFF}", "text", False),
    (rf"yaz(?:sana|abilirsin)?|(?:yazi(?:yi)?|yazma(?:yi)?|text) {_ON}", "text", True),
    (r"(?:mac )?gecmis\w*(?: goster\w*| ac\w*)?|(?:show )?history|история", "history", None),
    (r"(?:sohbet\w* )?temizle(?:sene|r misin)?|clear(?: chat)?|очисти(?: чат)?", "clear", None),
    (r"(?:mac )?ozet\w*(?: goster\w*| ver\w*| cikar\w*| gec\w*)?|summary|итоги", "summary", None),
    (rf"kalibrasyon\w* {_ON}|calibration start|start calibration", "calibration", True),
    (rf"kalibrasyon\w* {_OFF}|calibration stop|stop calibration", "calibration", False),
]]

_LANGS = {"turkce": "tr", "turkish": "tr", "tr": "tr", "ingilizce": "en", "english": "en", "en": "en",
          "rusca": "ru", "russian": "ru", "русский": "ru", "русски": "ru", "ru": "ru"}
_LANG_NOISE = {"dil", "dili", "dilini", "language", "speak", "talk", "in", "to", "switch", "set", "говори", "по", "на", "язык"}
_STYLES = {"sert": "grok", "kufurlu": "grok", "harsh": "grok", "toxic": "grok", "argo": "argo", "komik": "argo", "slang": "argo",
           "funny": "argo", "esprili": "troll", "troll": "troll", "witty": "troll", "ciddi": "tryhard", "igl": "tryhard",
           "serious": "tryhard", "koc": "coach", "coach": "coach", "robot": "cyborg", "cyborg": "cyborg"}
_STYLE_WORDS = {"tarz", "tarzi", "tarzin", "tarzini", "stil", "stili", "karakter", "karakteri", "style", "persona"}
_MODE_WORDS = {"mod", "modu", "moda", "moduna", "profil", "profili", "mode", "preset"}
_DO = {"yap", "yapsana", "ol", "olsana", "olsun", "olsunlar", "sec", "gec", "gecsene", "gibi", "konus", "konussana", "be"}
_PLAIN_ALIASES = {"female", "male_alpha", "nonbinary", "non_binary"}   # "bot abi", "bot kız" hitap da olabilir: tarz sözü şart


def _norm(t: str) -> str:
    """Küçük harf, noktalama yok, tek boşluk."""
    t = (t or "").replace("İ", "i").replace("I", "ı" if re.search(r"[çğıöşüÇĞİÖŞÜ]", t or "") else "i").lower()
    return " ".join(re.sub(r"[^\w\s]", " ", t).split())


def _fold(t: str) -> str:
    """Türkçe harf kullanmadan yazılan ("bot yazi kapat") ya da büyük harfli komut da tanınır."""
    return _norm(t).translate(str.maketrans("çğıöşüâî", "cgiosuai"))


def _persona(name: str, explicit: bool) -> str:
    from personas import EXTENDED_PERSONAS
    for pid, spec in EXTENDED_PERSONAS.items():
        if pid in _PLAIN_ALIASES and not explicit:
            continue
        if name in {_fold(pid.replace("_", " ")), _fold(pid), *(_fold(a) for a in spec.get("aliases", []))}:
            return pid
    return ""


def parse(text: str) -> Optional[Tuple[str, Any]]:
    """("quiet", True) gibi bir komut ya da None (komut değil → normal konuşma)."""
    words = _norm(text).split()
    if len(words) < 2 or words[0] not in WAKE:
        return None
    # "bot meme <isim>" / "bot mem <isim>" / "bot ses efekti <isim>"
    if words[1] in ("meme", "mem", "efekt"):
        return "meme", " ".join(words[2:]).strip()
    if words[1:3] == ["ses", "efekti"]:
        return "meme", " ".join(words[3:]).strip()

    said = _fold(" ".join(words[1:])).split()
    said = [w for w in said if w not in _FILLER] or said
    rest = " ".join(said)
    for pattern, action, value in _RULES:
        if pattern.fullmatch(rest):
            return action, value

    core = [w for w in said if w not in _DO]
    lang = [w for w in core if w not in _LANG_NOISE]
    if len(lang) == 1 and lang[0] in _LANGS:
        return "lang", _LANGS[lang[0]]
    # "bot mod rekabetçi" / "bot profil sessiz" / "bot rekabetçi mod"
    if any(w in _MODE_WORDS for w in core):
        from presets import resolve
        pid = resolve(" ".join(w for w in core if w not in _MODE_WORDS))
        if pid:
            return "preset", pid
    explicit = any(w in _STYLE_WORDS or w in _MODE_WORDS for w in core) or len(core) < len(said)
    name = " ".join(w for w in core if w not in _STYLE_WORDS and w not in _MODE_WORDS)
    if name in _STYLES:
        return "style", _STYLES[name]
    pid = _persona(name, explicit) if name else ""
    return ("style", pid) if pid else None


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
