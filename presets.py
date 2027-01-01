"""Hızlı profiller: tek tıkla (ya da "bot mod ...") birden çok ayarı birlikte değiştirir."""
from __future__ import annotations

from typing import Any, Dict

# voice/text: çalışan servisteki anlık bayraklar; diğerleri config
PRESETS: Dict[str, Dict[str, Any]] = {
    "rekabetci": {
        "label": "🏆 Rekabetçi", "desc": "Ciddi, yalnızca gerekli sorulara cevap, rakiple dalaşma yok",
        "config": {"selected_persona": "tryhard", "tone_chat": "auto", "tone_info": "sade", "tone_praise": "ciddi",
                   "tone_banter": "auto", "enemy_banter_enabled": False, "kill_taunt_enabled": False,
                   "reply_mode": "selective", "info_noise": "minimal", "radar_auto_callouts": True},
        "voice": True, "text": True,
    },
    "eglence": {
        "label": "😎 Eğlence", "desc": "Komik argo, dalaşma açık",
        "config": {"selected_persona": "argo", "tone_chat": "argo", "tone_info": "auto", "tone_praise": "argo",
                   "tone_banter": "argo", "enemy_banter_enabled": True, "kill_taunt_enabled": True,
                   "reply_mode": "most", "banter_spice": "normal", "info_noise": "minimal", "radar_auto_callouts": True},
        "voice": True, "text": True,
    },
    "sert": {
        "label": "💀 Sert", "desc": "Küfürlü rakibe laf, info ciddi, takıma sakin",
        "config": {"selected_persona": "grok", "tone_chat": "argo", "tone_info": "ciddi", "tone_praise": "sert",
                   "tone_banter": "sert", "enemy_banter_enabled": True, "kill_taunt_enabled": True,
                   "reply_mode": "most", "banter_spice": "spicy", "info_noise": "minimal", "radar_auto_callouts": True},
        "voice": True, "text": True,
    },
    "sessiz": {
        "label": "🤫 Sessiz", "desc": "Hiç konuşmaz; yalnızca kısa info yazar",
        "config": {"tone_info": "sade", "enemy_banter_enabled": False, "kill_taunt_enabled": False,
                   "reply_mode": "selective", "info_noise": "minimal", "radar_auto_callouts": True},
        "voice": False, "text": True,
    },
}

ALIASES = {"rekabetçi": "rekabetci", "rekabet": "rekabetci", "competitive": "rekabetci", "ciddi": "rekabetci", "eğlence": "eglence",
           "fun": "eglence", "komik": "eglence", "toxic": "sert", "harsh": "sert", "quiet": "sessiz", "silent": "sessiz"}


def resolve(name: str) -> str:
    n = (name or "").strip().lower()
    n = ALIASES.get(n, n)
    return n if n in PRESETS else ""


def options():
    return [{"id": k, "label": v["label"], "desc": v["desc"]} for k, v in PRESETS.items()]


async def apply(bot, name: str) -> Dict[str, Any]:
    """Profili uygular (config + çalışan ses/yazı bayrakları). Bilinmeyen profilde boş döner."""
    from config import save_config
    pid = resolve(name)
    if not pid:
        return {}
    p = PRESETS[pid]
    save_config(dict(p["config"]))
    if getattr(bot, "brain", None) is not None and hasattr(bot.brain, "clear_history"):
        bot.brain.clear_history()
    if getattr(bot, "voice_enabled", None) is not None and bot.voice_enabled != p["voice"]:
        bot.voice_enabled = p["voice"]
        save_config({"voice_playback_enabled": p["voice"]})
        bot._broadcast({"type": "voice_playback_state", "enabled": p["voice"]})
    if getattr(bot, "text_enabled", None) is not None and bot.text_enabled != p["text"]:
        bot.text_enabled = p["text"]
        save_config({"text_output_enabled": p["text"]})
        bot._broadcast({"type": "text_output_state", "enabled": p["text"]})
    bot._broadcast({"type": "preset_applied", "id": pid, "label": p["label"]})
    return {"id": pid, "label": p["label"]}
