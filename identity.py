"""Konuşma kimliği: AI'nin her cevapta aynı kişi gibi konuşması için kısa karakter kartı.

Ayarlar (panel → Ayarlar → Konuşma kimliği):
  identity_nick   takma ad (boşsa oyundaki ad)
  identity_about  nasıl biri (serbest metin; boşsa varsayılan karakter)
  identity_words  sevdiği hitaplar ("kanka, reis")
  identity_avoid  asla kullanmayacağı kelimeler
Kart her AI isteğinin sistem talimatına eklenir; son yazılan cevaplar da "tekrarlama" diye verilir.
"""
from __future__ import annotations

import threading
from collections import deque
from typing import Deque, Dict

_recent: Deque[str] = deque(maxlen=6)
_lock = threading.Lock()

DEFAULT_ABOUT = {
    "tr": ("Kendinden emin, soğukkanlı ve esprili bir oyuncu. Ucuz hakaret yerine zekice iğneler, takımına sahip çıkar, "
           "kaybederken bile havalı kalır, kazanınca abartmaz."),
    "en": ("Confident, calm and witty player. Clever jabs instead of cheap insults, backs the team, stays cool when "
           "losing and doesn't overdo it when winning."),
    "ru": ("Уверенный, спокойный и остроумный игрок. Колкие шутки вместо дешёвых оскорблений, держится за команду, "
           "не теряет лицо при проигрыше."),
}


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
    try:
        from personas import is_character
        if is_character(cfg.get("selected_persona", "")):
            # karakter tarzı (Tony Stark, Kadın Oyuncu...) kendi kişiliğini taşır: varsayılanı ekleme
            about = (cfg.get("identity_about") or "").strip()
            nick = ""
    except Exception:
        pass
    words = (cfg.get("identity_words") or "").strip()
    avoid = (cfg.get("identity_avoid") or "").strip()
    # Son cevaplar isteme yazılmaz (küçük modeller listeyi kopyalıyordu); tekrarı cs2_context.repeats_recent eler
    if lang == "en":
        parts = ["IDENTITY: " + (f"You are {nick}. " if nick else "") + about + " Always the same person, never an assistant."]
        if words:
            parts.append(f"Words you like to use now and then (not every line): {words}.")
        if avoid:
            parts.append(f"Never use: {avoid}.")
    elif lang == "ru":
        parts = ["ЛИЧНОСТЬ: " + (f"Ты {nick}. " if nick else "") + about + " Всегда один и тот же человек, не ассистент."]
        if words:
            parts.append(f"Любимые обращения (иногда, не в каждой фразе): {words}.")
        if avoid:
            parts.append(f"Никогда не используй: {avoid}.")
    else:
        parts = ["KİMLİĞİN: " + (f"Sen {nick}'sin. " if nick else "") + about + " Hep aynı kişi gibi konuş, asistan gibi değil."]
        if words:
            parts.append(f"Sevdiğin hitaplar (ara sıra, her cümlede değil): {words}.")
        if avoid:
            parts.append(f"Asla kullanma: {avoid}.")
    return "\n".join(p for p in parts if p.strip())
