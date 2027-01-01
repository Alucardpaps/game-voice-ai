import os
import sys
import json
import threading
import time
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
    "local_ai_auto_light": True,      # ekran kartında yer azsa (oyun açıkken) kurulu hafif modele düş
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
    "auto_mode_enabled": True,        # canlı takip (sohbet, radar, takım sesi); mikrofon tuşu ayarından bağımsız
    "setup_auto_keys": {},            # kurulumun seçtiği tuşlar: elle değiştirilen tuş ezilmesin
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
_lock = threading.RLock()   # oku-birleştir-yaz tek parça olmalı: eşzamanlı kayıtlar birbirinin ayarını siliyordu
_ENV_KEYS = {"gemini_api_key": "GEMINI_API_KEY", "xai_api_key": "XAI_API_KEY"}


def _parse(raw: bytes) -> Dict[str, Any]:
    """Not Defteri BOM ya da ANSI (cp1254) kaydetmiş olabilir; ikisi de okunur."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("cp1254")
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("ayar dosyası bir JSON nesnesi değil")
    return data


def _fits(value: Any, default: Any) -> bool:
    if default is None:
        return True
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, (int, float)):
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if isinstance(default, (list, tuple)):
        return isinstance(value, (list, tuple)) and (not default or all(_fits(v, default[0]) for v in value))
    return isinstance(value, type(default))


def _sane(data: Dict[str, Any]) -> Dict[str, Any]:
    """Elle bozulmuş tek bir değer paneli çökertmesin: tipi uymayan ayar varsayılana döner."""
    out = {k: v for k, v in data.items() if k not in DEFAULT_CONFIG or _fits(v, DEFAULT_CONFIG[k])}
    if "custom_phrases" in out:
        out["custom_phrases"] = [p for p in out["custom_phrases"] if isinstance(p, str)]
    return out


def _read_disk() -> Dict[str, Any]:
    """Diskteki ayarlar (değişmediyse önbellekten). Dosya bozuksa son sağlam hal kullanılır."""
    with _lock:
        try:
            mtime = CONFIG_FILE.stat().st_mtime_ns
        except OSError:
            return {}
        if _cache["mtime"] != mtime or _cache["data"] is None:
            try:
                _cache["data"] = _sane(_parse(CONFIG_FILE.read_bytes()))
            except ValueError as e:
                print(f"Ayar dosyası bozuk: {e}")
                _keep_broken()
                _cache["data"] = _cache["data"] or {}
            except OSError as e:
                print(f"Ayar dosyası okunamadı: {e}")
                return _cache["data"] or {}
            _cache["mtime"] = mtime
        return _cache["data"]


def _keep_broken() -> None:
    """Üzerine yazılmadan önce bozuk dosyanın kopyası kalsın (içindeki anahtarlar kurtarılabilsin)."""
    try:
        raw = CONFIG_FILE.read_bytes()
        if raw.strip():
            CONFIG_FILE.with_name(f"config.bozuk-{time.strftime('%Y%m%d-%H%M%S')}.json").write_bytes(raw)
    except OSError as e:
        print(f"Bozuk ayar dosyası yedeklenemedi: {e}")


def load_config() -> Dict[str, Any]:
    """Diskteki config.json (değişmediyse önbellekten; radar thread saniyede birçok kez çağırır)."""
    config = DEFAULT_CONFIG.copy()
    config.update(_read_disk())
    for key, env in _ENV_KEYS.items():
        if os.getenv(env):
            config[key] = os.getenv(env)
    return config


def save_config(new_config: Dict[str, Any]) -> Dict[str, Any]:
    with _lock:
        disk = _read_disk()
        config = {**DEFAULT_CONFIG, **disk, **new_config}
        for key in _ENV_KEYS:   # ortam değişkenindeki anahtar diske düz metin yazılmasın
            if key not in new_config:
                config[key] = disk.get(key, "")
        tmp = CONFIG_FILE.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(config, indent=4, ensure_ascii=False), encoding="utf-8")
            for attempt in range(20):
                try:
                    os.replace(tmp, CONFIG_FILE)   # yarım dosya hiç görünmez
                    break
                except PermissionError:   # Windows: başka bir süreç o an okuyor
                    if attempt == 19:
                        raise
                    time.sleep(0.02)
            _cache["mtime"] = None
        except Exception as e:
            print(f"Ayar dosyası kaydedilirken hata oluştu: {e}")
        return {**load_config(), **new_config}


def mask_secret(value: str) -> str:
    if not value or len(value) < 8:
        return ""
    return value[:4] + "..." + value[-4:]
