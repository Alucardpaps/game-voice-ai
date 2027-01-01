"""Sistemin konuşma tonu: başlıklara (alanlara) ayrılmış ton seçimi.

Başlıklar (alanlar):
  chat   — sohbet cevapları (panel, takım sesi/yazısı, Discord)
  info   — taktik/radar/bomba/ölüm infoları
  praise — övgü ve form yorumları
  banter — rakibe laf / dalaşma

Her alan için ayrı ton seçilebilir; "auto" ana "Cevap tarzı"nı (selected_persona) izler.
Tonlar bilgiyi DEĞİŞTİRMEZ: yalnızca kısa bir ağız/üslup eki ekler. "Sade" ek eklemez.
"""
from __future__ import annotations

import random
import re
from collections import deque
from typing import Dict, List, Optional

# id -> (etiket, grup başlığı, AI personası, dalaşma sertliği)
TONES: Dict[str, Dict[str, str]] = {
    "sert":    {"label": "💀 Sert küfürlü",  "group": "Sert",      "persona": "grok",    "spice": "spicy"},
    "argo":    {"label": "😎 Komik argo",    "group": "Eğlenceli", "persona": "argo",    "spice": "normal"},
    "esprili": {"label": "🎭 Esprili",       "group": "Eğlenceli", "persona": "troll",   "spice": "normal"},
    "ciddi":   {"label": "🏆 Ciddi IGL",     "group": "Ciddi",     "persona": "tryhard", "spice": "soft"},
    "koc":     {"label": "🧘 Koç",           "group": "Ciddi",     "persona": "coach",   "spice": "soft"},
    "robot":   {"label": "🤖 Robot",         "group": "Ciddi",     "persona": "cyborg",  "spice": "soft"},
    "sade":    {"label": "📋 Sade (ek yok)", "group": "Ciddi",     "persona": "tryhard", "spice": "soft"},
}
AREAS = ("chat", "info", "praise", "banter")
AREA_LABELS = {"chat": "💬 Sohbet", "info": "📡 İnfo", "praise": "🏆 Övgü", "banter": "⚔️ Rakibe laf"}
PERSONA_TO_TONE = {"grok": "sert", "argo": "argo", "troll": "esprili", "tryhard": "ciddi",
                   "coach": "koc", "cyborg": "robot", "custom": "argo"}

# Alan başına ek olasılığı: sık tekrar yapmamak için ölçülü
_RATE = {"info": 0.25, "praise": 0.75, "chat": 0.50, "banter": 0.85}
_CHARACTER_TONES: set = set()   # personas.py tarzları (ön ekleri daha seyrek)

# ton -> dil -> alan -> ("ön"|"son", ek listesi)
_FLAVOR: Dict[str, Dict[str, Dict[str, List[tuple]]]] = {
    "sert": {
        "tr": {
            "info":   [("son", "amk"), ("son", "aq"), ("son", "uyanın lan"), ("ön", "Lan"), ("son", "siktir et bekleme")],
            "praise": [("son", "amına koyim!"), ("ön", "Oha amk,"), ("son", "yok böyle bir şey amk!"), ("son", "canavar gibi oynuyorsun lan!")],
            "chat":   [("son", "amk"), ("ön", "Lan"), ("son", "aq"), ("ön", "Hassiktir,")],
        },
        "en": {
            "info":   [("son", "fuck"), ("ön", "Holy shit,"), ("son", "wake the fuck up")],
            "praise": [("son", "holy fucking shit!"), ("ön", "Fuck yes,"), ("son", "absolute fucking menace!")],
            "chat":   [("son", "damn"), ("ön", "Shit,"), ("son", "for fuck's sake")],
        },
        "ru": {
            "info":   [("son", "бля"), ("ön", "Ёпта,"), ("son", "проснитесь нахуй")],
            "praise": [("son", "охуенно!"), ("ön", "Бля,"), ("son", "ебать ты зверь!")],
            "chat":   [("son", "бля"), ("ön", "Ёпта,")],
        },
    },
    "argo": {
        "tr": {
            "info":   [("son", "kanka"), ("ön", "Aga"), ("son", "haberiniz olsun"), ("ön", "Oha,")],
            "praise": [("son", "kral!"), ("ön", "Oha kanka,"), ("son", "adam bitti!"), ("son", "kafayı yedim!")],
            "chat":   [("son", "kanka"), ("ön", "Aga"), ("son", "yok artık")],
        },
        "en": {
            "info":   [("son", "bro"), ("ön", "Yo,"), ("son", "no cap")],
            "praise": [("son", "no cap!"), ("ön", "Bro,"), ("son", "you're cooking!")],
            "chat":   [("son", "bro"), ("ön", "Nah fam,")],
        },
        "ru": {
            "info":   [("son", "бро"), ("ön", "Слышь,")],
            "praise": [("son", "жиза!"), ("ön", "Бро,"), ("son", "ты разносишь!")],
            "chat":   [("son", "бро"), ("ön", "Ну ты чё,")],
        },
    },
    "esprili": {
        "tr": {
            "info":   [("son", "misafir ağırlayın"), ("son", "çay demleyin"), ("ön", "Haber bülteni:")],
            "praise": [("son", "Netflix belgeseli çekilir!"), ("ön", "Biri bunu kaydetsin,"), ("son", "rakip Steam'i silecek!")],
            "chat":   [("son", "hehe"), ("ön", "Valla,")],
        },
        "en": {
            "info":   [("son", "guests incoming"), ("ön", "Breaking news:")],
            "praise": [("son", "somebody clip that!"), ("ön", "Documentary-worthy,")],
            "chat":   [("son", "lol"), ("ön", "Honestly,")],
        },
        "ru": {
            "info":   [("son", "гости пришли"), ("ön", "Срочные новости:")],
            "praise": [("son", "это в хайлайты!"), ("ön", "Кто-нибудь заклипайте,")],
            "chat":   [("son", "хех"), ("ön", "Честно,")],
        },
    },
    "ciddi": {
        "tr": {"info": [("son", "trade hazır olun"), ("son", "açıları tutun")],
               "praise": [("son", "devam."), ("ön", "Temiz.")], "chat": [("ön", "Net:")]},
        "en": {"info": [("son", "be ready to trade"), ("son", "hold angles")],
               "praise": [("son", "keep it up."), ("ön", "Clean.")], "chat": [("ön", "Copy:")]},
        "ru": {"info": [("son", "будьте готовы к размену")],
               "praise": [("son", "продолжаем."), ("ön", "Чисто.")], "chat": [("ön", "Принял:")]},
    },
    "koc": {
        "tr": {"info": [("son", "sakin oynayın"), ("son", "acele yok")],
               "praise": [("son", "aynen böyle devam!"), ("ön", "Çok iyi,")], "chat": [("son", "sakin kalalım")]},
        "en": {"info": [("son", "stay calm"), ("son", "no rush")],
               "praise": [("son", "keep doing that!"), ("ön", "Great job,")], "chat": [("son", "stay calm")]},
        "ru": {"info": [("son", "спокойно")],
               "praise": [("son", "так держать!"), ("ön", "Отлично,")], "chat": [("son", "спокойно")]},
    },
    "robot": {
        "tr": {"info": [("ön", "[TAKTİK]"), ("ön", "Sektör raporu:")],
               "praise": [("ön", "[VERİMLİLİK YÜKSEK]"), ("son", "Hedef etkisiz.")], "chat": [("ön", "[İŞLENDİ]")]},
        "en": {"info": [("ön", "[TACTICAL]"), ("ön", "Sector report:")],
               "praise": [("ön", "[EFFICIENCY HIGH]"), ("son", "Target neutralized.")], "chat": [("ön", "[PROCESSED]")]},
        "ru": {"info": [("ön", "[ТАКТИКА]")],
               "praise": [("ön", "[ЭФФЕКТИВНОСТЬ ВЫСОКАЯ]")], "chat": [("ön", "[ОБРАБОТАНО]")]},
    },
    "sade": {},
}

try:
    from personas import EXTENDED_PERSONAS as _EXT_PERSONAS
    for _pid, _pspec in _EXT_PERSONAS.items():
        TONES[_pid] = {
            "label": _pspec["label"],
            "group": _pspec["group"],
            "persona": _pid,
            "spice": _pspec.get("spice", "normal"),
        }
        PERSONA_TO_TONE[_pid] = _pid
        if _pspec.get("flavor"):
            _FLAVOR[_pid] = _pspec["flavor"]
        _CHARACTER_TONES.add(_pid)
except Exception:
    pass

_recent: Dict[str, deque] = {}


def tone_for(area: str, cfg: Dict) -> str:
    """Alan için seçili ton. "auto" ya da boş: ana cevap tarzını izler."""
    t = (cfg.get(f"tone_{area}") or "auto").lower()
    if t not in TONES and t != "auto":
        try:
            from personas import resolve_persona
            t = resolve_persona(t)
        except Exception:
            pass
    if t not in TONES:
        sel = (cfg.get("selected_persona") or "argo").lower()
        try:
            from personas import resolve_persona
            sel = resolve_persona(sel)
        except Exception:
            pass
        t = PERSONA_TO_TONE.get(sel, "argo")
    return t


def persona_for(area: str, cfg: Dict) -> str:
    return TONES[tone_for(area, cfg)]["persona"]


def spice_for(cfg: Dict) -> str:
    """Rakibe laf sertliği: "Rakibe laf" tonu açıkça seçildiyse o belirler, yoksa banter_spice ayarı."""
    if (cfg.get("tone_banter") or "auto").lower() in TONES:
        return TONES[cfg["tone_banter"].lower()]["spice"]
    return cfg.get("banter_spice", "normal")


def stylize(text: str, area: str, lang: str, tone: str, rate: Optional[float] = None) -> str:
    """Metne tonun kısa ağız ekini ekler. Bilgi değişmez; 'sade' ya da şans tutmazsa olduğu gibi döner."""
    text = (text or "").strip()
    if not text:
        return text
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    pool = _FLAVOR.get(tone, {}).get(lang, {}).get(area) or []
    r = _RATE.get(area, 1.0) if rate is None else rate
    if rate is None and tone in _CHARACTER_TONES:
        r *= 0.75  # karakter üslubu hissedilsin ama her cümlede spam olmasın
    if not pool or random.random() > r:
        return text
    key = f"{tone}:{lang}:{area}"
    rec = _recent.setdefault(key, deque(maxlen=max(1, len(pool) - 1)))
    idx = random.choice([i for i in range(len(pool)) if i not in rec] or list(range(len(pool))))
    rec.append(idx)
    pos, extra = pool[idx]
    if pos == "ön":
        # "Çok iyi, tek mermi..." — normal kelime küçülür, callout adı ("B Site") korunur
        if extra.endswith(",") and re.match(r"^[A-ZÇĞİÖŞÜА-Я][a-zçğıöşüа-я]", text):
            text = text[0].lower() + text[1:] if text[0] != "İ" else "i" + text[1:]
        return f"{extra} {text}"
    end = text[-1] if text[-1] in ".!?" else ""
    body = text[:-1] if end else text
    last = re.findall(r"\w+", body.casefold())[-1:]
    if last and last[0] in re.findall(r"\w+", extra.casefold()):
        return text  # "Ne demek kanka, kanka!" olmasın
    if extra[-1] in ".!?":
        return f"{body}, {extra}"
    return f"{body}, {extra}{end or '.'}"


def options() -> List[Dict[str, str]]:
    """Panel için: başlıklara (grup) göre ton listesi."""
    return [{"id": k, "label": v["label"], "group": v["group"]} for k, v in TONES.items()]
