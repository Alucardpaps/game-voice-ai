import os
import sys
import json
from typing import Any, Dict
from paths import app_dir
from footstep_detector import DEFAULTS as FOOTSTEP_DEFAULTS
from voice_listener import DEFAULTS as TEAM_VOICE_DEFAULTS

# Çıktı dosyaya/boruya yönlenince Windows kod sayfası Rusça metinde hata verip cevabı yarıda kesmesin
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(errors="replace")
    except (AttributeError, ValueError, OSError):
        pass   # konsolsuz exe'de akış yok

CONFIG_FILE = app_dir() / "config.json"
# Bu açılışta config.json yoksa ilk kurulumdur (dil vb. bilgisayara göre otomatik seçilir)
FRESH_INSTALL = not CONFIG_FILE.exists()

DEFAULT_CONFIG: Dict[str, Any] = {
    "gemini_api_key": os.getenv("GEMINI_API_KEY", ""),
    "xai_api_key": os.getenv("XAI_API_KEY", ""),
    "ai_provider": "auto",  # auto | xai | gemini | offline
    "xai_model": "grok-4.6",
    # Yerel AI (Ollama / LM Studio, OpenAI uyumlu): ai_provider "local" ya da auto'da son yedek
    "local_ai_url": "http://127.0.0.1:11434/v1",
    "local_ai_model": "",
    "reply_mode": "most",             # most: gürültü/taktik/sus dışındaki mesajlara cevap · selective: yalnızca soru/istek/laf/selam/övgü
    "local_ai_fallback": False,       # otomatik modda bulut çökerse yerel modele düş (model yüklenir: RAM/ekran kartı)
    "local_ai_keep_alive": 10,        # "Yerel AI" seçiliyken model kaç dakika bellekte kalsın
    "local_ai_device": "gpu",         # gpu: hafif modelle ~0,3 sn (önerilen) · cpu: ekran kartını hiç kullanmaz ama ~10 sn
    "local_ai_ctx": 2048,             # bağlam (küçük = az bellek)
    "local_ai_threads": 0,            # işlemcide kaç iş parçacığı (0 = otomatik, oyuna çekirdek bırakır)
    "selected_persona": "argo",
    "player_name": "",
    "identity_nick": "",              # konuşma kimliği: takma ad (boşsa oyundaki ad)
    "identity_about": "",             # nasıl biri (boşsa: emin, soğukkanlı, esprili)
    "identity_words": "kanka, reis",  # ara sıra kullanılan hitaplar
    "identity_avoid": "",             # asla kullanılmayacak kelimeler                # oyundaki adın (isteğe bağlı; GSI gelmeden kendi mesajlarını tanır)
    "custom_persona_prompt": "Sen esprili bir Türk oyuncususun. Kısa ve komik cevaplar ver.",
    "multilingual_reply": True,       # başka dilde yazan/konuşana kendi dilinde cevap + "sistem dilinde konuş" ricası
    "voice_languages": ["tr", "en", "ru"],  # takım/Discord sesinde denenecek diller
    "fresh_replies": True,            # övgü/teselli/selam gibi hazır cevaplar yerine AI ile özgün cevap (AI yetişmezse hazır)
    "local_ai_candidates": 3,         # yerel AI yeterince hızlıysa kaç aday cevap üretip en özgününü seçsin (1 = kapalı)
    "tts_engine": "fast",             # fast: yerel Supertonic 3 (hazır değilse Edge) · edge: yalnızca Edge-TTS
    "stt_engine": "local",            # local: yerel Qwen3-ASR (hazır değilse çevrimiçi) · online: Google/xAI
    "fast_tts_steps": 5,              # yerel ses kalitesi: 5 hızlı · 8 daha pürüzsüz
    "tts_voice": "tr-TR-AhmetNeural",
    "tts_rate": "+10%",
    "tts_pitch": "+0Hz",
    "input_device_index": None,
    "output_device_index": None,
    "output_device_name": None,
    "mirror_to_headset": True,
    "headset_device_index": None,
    "headset_device_name": None,
    "hotkey": "caps_lock",
    "listen_mode": "toggle",
    "type_hotkey": "f9",
    "game_chat_key": "y",
    "ai_macro_keys_enabled": True,
    "text_output_enabled": True,
    "text_toggle_hotkey": "f8",
    "voice_playback_enabled": True,
    "voice_toggle_hotkey": "f6",
    "auto_mic_enabled": True,
    "game_ptt_key": "v",
    "language_toggle_hotkey": "f7",
    "ai_language": "tr",
    "web_port": 8000,
    "active_game": "generic",
    "auto_switch_game": True,
    "hud_enabled": True,
    "hud_click_through": True,
    "hud_toggle_hotkey": "f4",
    "hud_interact_hotkey": "f10",
    "action_wheel_hotkey": "f2",
    # --- Radar / info ayarları ---
    "radar_enabled": True,            # radar ekran taraması
    "radar_auto_callouts": True,      # radarda kırmızı düşman görünce takım sohbetine yaz
    "radar_voice_callouts": False,    # radar infosunu mikrofondan da söyle
    "radar_callout_cooldown": 12.0,   # aynı bölge kaç sn sonra tekrar yazılabilir
    "radar_min_gap": 3.5,             # iki radar mesajı arası en az sn
    "radar_box": None,                # [sol, üst, kenar] px — radar yeri farklıysa elle ayarla
    "radar_zoom_mult": 1.0,           # mesafe/konum kayıyorsa ince ayar (0.6 - 1.6)
    "info_noise": "minimal",          # minimal | normal | all
    "absurd_tails": False,            # info sonuna kısa absürt espri
    "absurd_tail_chance": 0.35,
    # --- Ses / yazı ---
    "output_mode": "smart",           # smart: info yazılır, tepki söylenir (ikisi birden değil) | both
    "tts_prewarm": True,              # hazır cümleleri önceden seslendir (gecikmesiz)
    "enemy_banter_enabled": True,     # karşı takım / all chat ile dalaşma
    "round_start_money": False,       # her el başı para/ekonomi infosu (panelden açılır)
    "kill_taunt_enabled": True,       # kill sonrası all chat'e laf sokma (sıklık oyun moduna göre)
    "banter_spice": "normal",         # soft | normal | spicy — dalaşma sertliği (ırk/aile vb. her zaman yasak)
    "coach_hints_enabled": True,
    # Ton başlıkları: "auto" = ana cevap tarzını izler; sert | argo | esprili | ciddi | koc | robot | sade
    "calibration_record": False,
    "custom_phrases": [],             # 🗣️ panelden eklenen kendi hazır cümlelerin (en fazla 20)      # 🧪 maç boyunca ölçüm kaydı (calibration/*.jsonl)
    "tone_chat": "auto",
    "tone_info": "auto",
    "tone_praise": "auto",
    "tone_banter": "auto",      # HUD'da kişisel hatırlatma (zırh/kit/util/şarjör) — takıma gitmez
    # --- Ayak sesi algılama (CS2, oyun sesi loopback) — varsayılan KAPALI ---
    # Eşikler sentetik sinyalle ayarlandı, oyunda /api/footsteps/debug ile kalibre edin.
    "footstep_detect": False,
    **FOOTSTEP_DEFAULTS,
    **TEAM_VOICE_DEFAULTS,
}

_cache: Dict[str, Any] = {"mtime": None, "data": None}


def load_config() -> Dict[str, Any]:
    """Diskteki config.json (değişmediyse önbellekten; radar thread saniyede birçok kez çağırır)."""
    config = DEFAULT_CONFIG.copy()
    try:
        mtime = CONFIG_FILE.stat().st_mtime if CONFIG_FILE.exists() else None
    except Exception:
        mtime = None
    if mtime is not None and _cache["mtime"] == mtime and _cache["data"] is not None:
        config.update(_cache["data"])
    elif CONFIG_FILE.exists():
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                saved = json.load(f)
                config.update(saved)
                _cache["mtime"], _cache["data"] = mtime, saved
        except Exception as e:
            print(f"Ayar dosyası yüklenirken hata oluştu: {e}")
    if os.getenv("GEMINI_API_KEY"):
        config["gemini_api_key"] = os.getenv("GEMINI_API_KEY")
    if os.getenv("XAI_API_KEY"):
        config["xai_api_key"] = os.getenv("XAI_API_KEY")
    return config


def save_config(new_config: Dict[str, Any]) -> Dict[str, Any]:
    config = load_config()
    config.update(new_config)
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        _cache["mtime"] = None
    except Exception as e:
        print(f"Ayar dosyası kaydedilirken hata oluştu: {e}")
    return config


def mask_secret(value: str) -> str:
    if not value or len(value) < 8:
        return ""
    return value[:4] + "..." + value[-4:]
