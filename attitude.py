"""Kişiye göre tavır (RDR2'deki gibi): bot herkese aynı davranmaz, kim ne yaptıysa hatırlar.

Her oyuncunun -100..100 arası bir tavır puanı vardır ve people.json'da maçlar arası saklanır:
  hakaret düşürür, övgü/teşekkür/selam yükseltir, özür büyük ölçüde onarır; her yeni maçta biraz unutulur.
Puan beş kademeye çevrilir ve hem AI istemine hem de "dalaşılsın mı, ne sertlikte" kararına girer.
"""
from __future__ import annotations

import re
import time
from typing import Any, Dict, Optional

STAGES = ("nemesis", "tense", "neutral", "respect", "close")
POINTS = {"insult": -18.0, "apology": 28.0, "praise": 12.0, "encouragement": 9.0, "thanks": 8.0,
          "laugh": 5.0, "greeting": 3.0, "killed_me": -2.0}
_ONCE_PER_MATCH = {"greeting"}
FORGET = 0.8   # yeni maçta kalan oran

_APOLOGY = re.compile(r"(?<!\w)(özür|ozur|pardon|kusura bakma|affet|hakkını helal|sorry|sry|my bad|apolog\w*|"
                      r"извини\w*|прости\w*|сорри|сори|entschuldig\w*|perd[oó]n|désolé|desole|scusa|przepraszam)(?!\w)", re.I)
_LAUGH = re.compile(r"(?<!\w)((?:[ah]{2,}|[ha]{4,}|x+d+|lo+l+|lma+o+|kekw?|jaja\w*|[ахз]{4,}|хд+)|güldüm|guldum|komik(?:sin)?|funny|ржу|смешно|ору)(?!\w)", re.I)
_AT_YOU = re.compile(r"""(?<!\w)(sen|seni|sana|senin|you|u|ur|your|ты|тебя|тебе|твой|твоя|du|dich|tu|te|eres|m[ıiuü]s[ıiuü]n(?:[ıiuü]z)?|"""
                     # "-sin" tek başına yetmez: "kesin", "olsun", "gelsin" kişiye hitap değil
                     r"""\w+(?:yorsun|[ae]rs[ıi]n|[ıiuü]rs[ıiuü]n)(?:uz|[ıi]z)?|"""
                     r"""(?:salak|aptal|mal|noob|nub|çöp|cop|ezik|gerizekal[ıi]|rezil|beceriksiz|kötü|kotu|hileci|bot)s[ıiuü]n(?:[ıiuü]z)?)(?!\w)""", re.I)
_SELF = re.compile(r"(?<!\w)(benim hatam|ben kötü|i'?m (?:so )?(?:bad|trash)|my fault|я нуб|я рак)(?!\w)", re.I)


def event_for(text: str, intent: str, *, channel: str = "team", mentioned: bool = False) -> Optional[str]:
    """Bu mesaj ilişkiyi nasıl etkiler? Takım içinde genel sızlanma ("bu el çöp") hakaret sayılmaz."""
    t = text or ""
    if _APOLOGY.search(t):
        return "apology"
    if intent == "frustration":
        if _SELF.search(t):
            return None
        if channel == "all" or mentioned or _AT_YOU.search(t):
            return "insult"
        return None
    if intent in ("praise", "encouragement", "thanks", "greeting"):
        return intent
    if _LAUGH.search(t):
        return "laugh"
    return None


def apply(p: Dict[str, Any], event: Optional[str], match_id: str, text: str = "") -> float:
    """Kişi kaydını günceller, yeni puanı döndürür."""
    score = float(p.get("mood", 0.0))
    if p.get("mood_match") != match_id:
        score *= FORGET
        if abs(score) < 4:
            score = 0.0
        p["mood_match"], p["mood_once"] = match_id, []
    if event in _ONCE_PER_MATCH:
        if event in p.get("mood_once", []):
            event = None
        else:
            p.setdefault("mood_once", []).append(event)
    delta = POINTS.get(event or "", 0.0)
    if event == "insult":
        if score > 0:
            score *= 0.25       # hakaret önceki iyi niyeti hızla eritir
        last = p.get("grudge") or {}
        if last.get("m") == match_id:
            delta *= 1.3        # aynı maçta üst üste
        p["grudge"] = {"text": (text or "")[:80], "m": match_id, "t": int(time.time())}
    elif event == "apology" and score + delta > -55:
        p.pop("grudge", None)   # barışıldı
    elif delta > 0 and score < -20:
        delta *= 0.5            # kırgınken güzel söz yarı etkili
    score = max(-100.0, min(100.0, score + delta))
    p["mood"] = round(score, 1)
    return score


def stage_of(p: Optional[Dict[str, Any]], friend: bool = False) -> str:
    score = float((p or {}).get("mood", 0.0))
    if friend and score > -55:
        return "close" if score > -20 else "tense"   # ekip arkadaşı kolay kolay düşman olmaz, kırılır
    if score <= -55:
        return "nemesis"
    if score <= -20:
        return "tense"
    if score < 20:
        return "neutral"
    return "respect" if score < 55 else "close"


LABEL = {"nemesis": "🔥 Kanlı bıçaklı", "tense": "😠 Gergin", "neutral": "😐 Nötr", "respect": "🤝 Saygı", "close": "💛 Kanka"}

_PROMPT = {
    "nemesis": {
        "tr": "Tavrın: bu kişiyle kanlı bıçaklısın. Soğuk, alaycı ve üstten konuş; geri adım atma, iyi niyet gösterme.",
        "en": "Your attitude: this person is your nemesis. Cold, mocking, looking down on them; never back off or be nice.",
        "ru": "Твоё отношение: это твой заклятый враг. Холодно, насмешливо, свысока; не отступай.",
    },
    "tense": {
        "tr": "Tavrın: aran bozuk. Mesafeli ve iğneli konuş, kısa kes; ama sataşmadıkça kavgayı büyütme.",
        "en": "Your attitude: there is bad blood. Distant, dry and prickly, keep it short; don't escalate unless they do.",
        "ru": "Твоё отношение: вы не ладите. Отстранённо, с колкостью, коротко; сам не раздувай ссору.",
    },
    "neutral": {"tr": "", "en": "", "ru": ""},
    "respect": {
        "tr": "Tavrın: bu kişiye saygın var. Sıcak ve takdir eden konuş; takılırsan da dostça takıl.",
        "en": "Your attitude: you respect this person. Warm and appreciative; any teasing is friendly.",
        "ru": "Твоё отношение: ты его уважаешь. Тепло, с признанием; подколы только дружеские.",
    },
    "close": {
        "tr": "Tavrın: bu kişi kankan. Çok samimi, koruyucu ve rahat konuş; laf atsa bile şaka say.",
        "en": "Your attitude: this is your close buddy. Very warm, loyal, relaxed; even their trash talk is a joke.",
        "ru": "Твоё отношение: это твой бро. Очень тепло и по-свойски; даже подколы — шутка.",
    },
}
_GRUDGE = {
    "tr": "Sana daha önce \"{t}\" demişti; unutmadın. Uygunsa ima et, aynen alıntılama.",
    "en": "They once told you \"{t}\"; you haven't forgotten. Hint at it if it fits, don't quote it.",
    "ru": "Раньше он сказал тебе \"{t}\"; ты не забыл. Намекни, если к месту, не цитируй.",
}


def prompt(p: Optional[Dict[str, Any]], lang: str, friend: bool = False) -> str:
    """AI istemine eklenecek tavır satırı (nötrse boş)."""
    lang = lang if lang in ("tr", "en", "ru") else "en"
    stage = stage_of(p, friend)
    parts = [_PROMPT[stage][lang]] if _PROMPT[stage][lang] else []
    grudge = ((p or {}).get("grudge") or {}).get("text")
    if grudge and stage in ("nemesis", "tense"):
        parts.append(_GRUDGE[lang].format(t=grudge))
    return " ".join(parts)


_SPICE = ("soft", "normal", "spicy")


def spice_for(stage: str, configured: str) -> str:
    """Dalaşma sertliği: ayardaki üst sınır aşılmaz; sevilen kişiye yumuşar, can düşmanına tam doz."""
    top = _SPICE.index(configured) if configured in _SPICE else 1
    drop = {"nemesis": 0, "tense": 0, "neutral": 0, "respect": 1, "close": 2}[stage]
    return _SPICE[max(0, top - drop)]
