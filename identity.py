"""Konuşma kimliği: AI'nin her cevapta aynı kişi gibi konuşması için kısa karakter kartı.

Ayarlar (panel → Ayarlar → Konuşma kimliği):
  identity_nick   takma ad (boşsa oyundaki ad)
  identity_about  nasıl biri (serbest metin; boşsa varsayılan karakter)
  identity_words  sevdiği hitaplar ("kanka, reis")
  identity_avoid  asla kullanmayacağı kelimeler
Kart her AI isteğinin sistem talimatına eklenir; son yazılan cevaplar da "tekrarlama" diye verilir.
"""
from __future__ import annotations

import re
import threading
from collections import deque
from typing import Deque, Dict

_recent: Deque[str] = deque(maxlen=10)
_lock = threading.Lock()

DEFAULT_ABOUT = {
    "tr": ("Kendinden emin, soğukkanlı ve esprili bir oyuncu. Ucuz hakaret yerine zekice iğneler, takımına sahip çıkar, "
           "kaybederken bile havalı kalır, kazanınca abartmaz."),
    "en": ("Confident, calm and witty player. Clever jabs instead of cheap insults, backs the team, stays cool when "
           "losing and doesn't overdo it when winning."),
    "ru": ("Уверенный, спокойный и остроумный игрок. Колкие шутки вместо дешёвых оскорблений, держится за команду, "
           "не теряет лицо при проигрыше."),
}

_TR_DEFAULT_WORDS = {"kanka", "reis", "aga", "hocam", "birader", "kral", "lan"}


def _words_for_lang(words: str, lang: str) -> str:
    """Varsayılan Türkçe hitapları ('kanka, reis') İngilizce/Rusça istemlere sızdırmaz."""
    items = [w.strip() for w in (words or "").split(",") if w.strip()]
    if not items or lang == "tr":
        return ", ".join(items)
    kept = [w for w in items if w.casefold() not in _TR_DEFAULT_WORDS]
    return ", ".join(kept)


def drop_avoided(text: str, cfg: Dict) -> str:
    """"Asla kullanma" listesindeki kelimeleri cümleden çıkarır (model isteme rağmen yazabiliyor)."""
    words = [w.strip() for w in (cfg.get("identity_avoid") or "").split(",") if w.strip()]
    if not words or not text:
        return text
    pat = "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True))
    out = re.sub(rf"\s*,?\s*(?<!\w)(?:{pat})(?!\w)", "", text, flags=re.I)
    if out == text:
        return text
    out = re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s{2,}", " ", out)).strip(" ,")
    return out if re.search(r"\w", out) else ""


def note_reply(text: str) -> None:
    """Üretilen cevabı hatırla (bir sonraki istekte 'bunları tekrarlama' denir)."""
    t = (text or "").strip()
    if t:
        with _lock:
            _recent.append(t[:80])


def recent() -> list:
    with _lock:
        return list(_recent)


def card(cfg: Dict, lang: str = "tr") -> str:
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    nick = (cfg.get("identity_nick") or cfg.get("player_name") or "").strip()
    about = (cfg.get("identity_about") or "").strip() or DEFAULT_ABOUT[lang]
    sel = (cfg.get("selected_persona") or "").lower()
    if sel == "custom" and (cfg.get("custom_persona_prompt") or "").strip():
        about = (cfg.get("identity_about") or "").strip()
        nick = ""
    else:
        try:
            from personas import is_character
            if is_character(sel):
                # karakter tarzı (Tony Stark, Kadın Oyuncu...) kendi kişiliğini taşır: varsayılanı ekleme
                about = (cfg.get("identity_about") or "").strip()
                nick = ""
        except Exception:
            pass
    words = _words_for_lang(cfg.get("identity_words") or "", lang)
    avoid = (cfg.get("identity_avoid") or "").strip()
    # Son cevaplar isteme yazılmaz (küçük modeller listeyi kopyalıyordu); tekrarı cs2_context.repeats_recent eler
    if lang == "en":
        parts = ["IDENTITY: " + (f"You are {nick}. " if nick else "") + (about + " " if about else "") + "Stay in character, never sound like an assistant."]
        if words:
            parts.append(f"Favorite slang to sprinkle rarely: {words}.")
        if avoid:
            parts.append(f"Never use: {avoid}.")
    elif lang == "ru":
        parts = ["ЛИЧНОСТЬ: " + (f"Ты {nick}. " if nick else "") + (about + " " if about else "") + "Будь живым игроком, а не ассистентом."]
        if words:
            parts.append(f"Любимые обращения (редко): {words}.")
        if avoid:
            parts.append(f"Никогда не используй: {avoid}.")
    else:
        parts = ["KİMLİĞİN: " + (f"Sen {nick}'sin. " if nick else "") + (about + " " if about else "") + "Hep aynı kişi gibi konuş, asistan gibi değil."]
        if words:
            parts.append(f"Sevdiğin hitaplar (nadiren, her cümlede değil): {words}.")
        if avoid:
            parts.append(f"Asla kullanma: {avoid}.")
    return "\n".join(p for p in parts if p.strip())
