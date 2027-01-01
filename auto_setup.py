"""İlk kurulum sihirbazı: kullanıcı hiçbir ayarla uğraşmadan uygulamayı hazırlar.

Açılışta (arka planda) ve paneldeki "Otomatik kur" düğmesiyle çalışır. Her adım
yalnızca EMİN olduğu şeyi değiştirir; bulamadığını raporlar, kullanıcının elle
seçtiği ayarın üstüne yazmaz.

Adımlar:
  audio    — sanal mikrofon (Voicemod / VB-Cable), kulaklık aynası, fiziksel mikrofon
  game     — kurulu/çalışan oyunu bulup aktif oyun yapar (varsayılan "generic" ise)
  cs2_keys — CS2'nin kendi tuş ayarından bas-konuş ve sohbet tuşunu okur
  cs2_cfg  — GSI dosyası, console.log ve makro tuşlarını CS2 klasörüne yazar
  language — yalnızca ilk kurulumda: Windows diline göre tr / en / ru
  ai       — anahtar yoksa ve bilgisayarda Ollama/LM Studio varsa yerel AI'ye bağlanır
"""
from __future__ import annotations

import re
import threading
import time
from typing import Any, Dict, List, Optional

from config import DEFAULT_CONFIG, FRESH_INSTALL, load_config, save_config

_lock = threading.Lock()
last_report: Dict[str, Any] = {}

# CS2 tuş adı -> bizim tuş adımız (yalnızca uygulamanın basabildiği tuşlar)
_KEY_OK = re.compile(r"^([a-z0-9]|f([1-9]|1[0-2])|mouse[45]|alt|ctrl|shift|space|tab|capslock)$")


def _step(sid: str, label: str, ok: bool, detail: str, **extra) -> Dict[str, Any]:
    return {"id": sid, "label": label, "ok": bool(ok), "detail": detail, **extra}


# --------------------------------------------------------------------- ses
def _audio_step() -> Dict[str, Any]:
    from audio_engine import AudioEngine
    r = AudioEngine.ensure_audio_routing(persist=True)
    parts = []
    if r.get("routing_ok"):
        parts.append(f"Oyun mikrofonu: {r.get('output_label')}")
    if r.get("headset_label"):
        parts.append(f"Kulaklık: {r['headset_label']}")
    if r.get("input_device_index") is not None:
        try:
            import sounddevice as sd
            parts.append(f"Mikrofon: {sd.query_devices(r['input_device_index'])['name']}")
        except Exception:
            pass
    # "[#23 Windows WASAPI]" gibi teknik ekleri kullanıcıya gösterme
    parts = [re.sub(r"\s*\[#?\d+[^\]]*\]", "", p).strip() for p in parts]
    if r.get("routing_ok"):
        return _step("audio", "Ses", True, " · ".join(parts))
    extra: Dict[str, Any] = {"action": "vbcable", "action_label": "VB-Cable kur"}
    return _step("audio", "Ses", False,
                 "Sanal mikrofon yok: bot sesi oyuna gidemez. VB-Cable'ı kurup uygulamayı yeniden açın "
                 "(oyunda mikrofon olarak 'CABLE Output' seçin).", **extra)


# --------------------------------------------------------------------- oyun
def _game_step(bot) -> Dict[str, Any]:
    from game_detector import snapshot
    snap = snapshot()
    cfg = load_config()
    games = snap.get("games", [])
    installed = [g for g in games if g.get("installed")]
    running = snap.get("running")
    active = cfg.get("active_game") or "generic"
    pick = None
    if running and running != active and (active == "generic" or cfg.get("auto_switch_game", True)):
        pick = running
    elif active == "generic":
        if any(g["id"] == "cs2" for g in installed):
            pick = "cs2"
        elif installed:
            pick = installed[0]["id"]
    if pick and bot is not None:
        try:
            bot.apply_game(pick)
            active = pick
        except Exception as e:
            return _step("game", "Oyun", False, f"Oyun seçilemedi: {e}")
    name = next((g["name"] for g in games if g["id"] == active), active)
    if active == "generic":
        return _step("game", "Oyun", True, "Kurulu oyun bulunamadı; genel mod. Oyun açılınca kendiliğinden geçer.")
    return _step("game", "Oyun", True, f"{name} ({len(installed)} kurulu oyun bulundu, açılan oyuna otomatik geçer)")


# --------------------------------------------------------------------- CS2
def read_cs2_binds() -> Dict[str, str]:
    """CS2 tuş dosyasından komut -> tuş (yalnızca kullanıcının değiştirdiği tuşlar yazılıdır)."""
    import cs2_util
    found: Dict[str, str] = {}
    newest = None
    for root in cs2_util.STEAM_ROOTS:
        userdata = root / "userdata"
        if not userdata.exists():
            continue
        for f in userdata.glob("*/730/local/cfg/cs2_user_keys_0_slot0.vcfg"):
            if newest is None or f.stat().st_mtime > newest.stat().st_mtime:
                newest = f
    if newest is None:
        return found
    try:
        text = newest.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return found
    for key, cmd in re.findall(r'"([^"]+)"\s+"([^"]*)"', text):
        cmd = cmd.strip().lower()
        if cmd in ("+voicerecord", "messagemode", "messagemode2") and cmd not in found:
            found[cmd] = key.lower()
    return found


def _cs2_keys_step() -> Optional[Dict[str, Any]]:
    cfg = load_config()
    if cfg.get("active_game") != "cs2":
        return None
    binds = read_cs2_binds()
    updates: Dict[str, Any] = {}
    notes = []
    auto = dict(cfg.get("setup_auto_keys") or {})

    def _may_set(key: str) -> bool:
        """Kullanıcının elle seçtiği tuş korunur; yalnızca varsayılan ya da kurulumun kendi seçtiği değişir."""
        return cfg.get(key) in (DEFAULT_CONFIG[key], auto.get(key), "", None)

    ptt = binds.get("+voicerecord", "")
    if ptt and _KEY_OK.match(ptt):
        if cfg.get("game_ptt_key") != ptt and _may_set("game_ptt_key"):
            updates["game_ptt_key"] = ptt
        notes.append(f"bas-konuş: {str(updates.get('game_ptt_key', cfg.get('game_ptt_key'))).upper()}")
    else:
        notes.append(f"bas-konuş: {str(cfg.get('game_ptt_key', 'v')).upper()} (CS2'de bulunamadı, değiştirilmedi)")
    chat = binds.get("messagemode", "")
    if chat and _KEY_OK.match(chat):
        if cfg.get("game_chat_key") != chat and _may_set("game_chat_key"):
            updates["game_chat_key"] = chat
        notes.append(f"sohbet: {str(updates.get('game_chat_key', cfg.get('game_chat_key'))).upper()}")
    else:
        notes.append(f"sohbet: {str(cfg.get('game_chat_key', 'y')).upper()}")
    if updates:
        updates["setup_auto_keys"] = {**auto, **updates}
        save_config(updates)
    return _step("cs2_keys", "CS2 tuşları", True, " · ".join(notes))


def _cs2_cfg_step(bot) -> Optional[Dict[str, Any]]:
    if load_config().get("active_game") != "cs2":
        return None
    import cs2_util
    dirs = cs2_util.find_cs2_cfg_dirs()
    if not dirs:
        return _step("cs2_cfg", "CS2 bağlantısı", False, "CS2 klasörü bulunamadı (Steam kütüphanesi farklı bir diskte olabilir).")
    if bot is not None:
        bot._sync_cs2_cfgs()
    return _step("cs2_cfg", "CS2 bağlantısı", True,
                 "Oyun verisi (GSI), sohbet okuma ve makro tuşları kuruldu. CS2 açıksa bir kez yeniden başlatın.")


# --------------------------------------------------------------------- dil
def _windows_lang() -> str:
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return {0x1F: "tr", 0x19: "ru"}.get(lid, "en")
    except Exception:
        return "tr"


def _language_step(first_run: bool) -> Dict[str, Any]:
    cfg = load_config()
    names = {"tr": "Türkçe", "en": "English", "ru": "Русский"}
    if first_run:
        lang = _windows_lang()
        updates: Dict[str, Any] = {"ai_language": lang}
        if lang != "tr":
            updates["tts_voice"] = {"en": "en-US-ChristopherNeural", "ru": "ru-RU-DmitryNeural"}[lang]
        save_config(updates)
        return _step("language", "Dil", True, f"{names[lang]} (Windows diline göre)")
    lang = (cfg.get("ai_language") or "tr").lower()
    return _step("language", "Dil", True, names.get(lang, lang))


# --------------------------------------------------------------------- yapay zeka
_LIGHT = re.compile(r"[:\-_](?:0\.\d+|1|1\.\d+|2|3|4)b(?![a-z0-9])|mini|small|tiny|phi", re.I)   # "32b" hafif sayılmasın
_NOT_CHAT = re.compile(r"embed|bge-|rerank|whisper", re.I)


def _ai_step() -> Dict[str, Any]:
    cfg = load_config()
    if cfg.get("xai_api_key") or cfg.get("gemini_api_key"):
        return _step("ai", "Yapay zeka", True, "Bulut anahtarı girili.")
    if (cfg.get("ai_provider") == "local") and cfg.get("local_ai_model"):
        return _step("ai", "Yapay zeka", True, f"Yerel AI: {cfg['local_ai_model']}")
    if (cfg.get("ai_provider") or "auto") != "auto":
        return _step("ai", "Yapay zeka", True, f"Elle seçilmiş: {cfg.get('ai_provider')} (değiştirilmedi)")
    import requests
    base = (cfg.get("local_ai_url") or "http://127.0.0.1:11434/v1").rstrip("/")
    models: List[str] = []
    try:
        r = requests.get(base + "/models", timeout=2)
        r.raise_for_status()
        models = sorted(m.get("id", "") for m in r.json().get("data", []) if m.get("id") and not _NOT_CHAT.search(m["id"]))
    except Exception:
        pass
    if models:
        from local_model import RECOMMENDED
        light = [m for m in models if m == RECOMMENDED] or [m for m in models if _LIGHT.search(m)]
        model = (light or models)[0]
        save_config({"ai_provider": "local", "local_ai_model": model})
        return _step("ai", "Yapay zeka", True, f"Bilgisayardaki yerel AI bulundu ve seçildi: {model}")
    return _step("ai", "Yapay zeka", True,
                 "Hazır cümlelerle çalışıyor. Daha akıllı cevap için Ayarlar'dan ücretsiz Gemini anahtarı girebilirsin.",
                 optional=True)


# --------------------------------------------------------------------- ana
def run(bot=None, first_run: Optional[bool] = None) -> Dict[str, Any]:
    """Tüm adımları çalıştırır; bir adımın hatası diğerlerini durdurmaz."""
    global last_report
    if first_run is None:
        first_run = FRESH_INSTALL
    with _lock:
        steps: List[Dict[str, Any]] = []
        for name, fn in (
            ("audio", _audio_step),
            ("game", lambda: _game_step(bot)),
            ("cs2_keys", _cs2_keys_step),
            ("cs2_cfg", lambda: _cs2_cfg_step(bot)),
            ("language", lambda: _language_step(first_run)),
            ("ai", _ai_step),
        ):
            try:
                st = fn()
            except Exception as e:
                st = _step(name, name, False, f"Hata: {e}")
            if st:
                steps.append(st)
                try:  # Windows konsolu (cp1254) bazı karakterleri basamaz; kurulum yine sürer
                    print(f"[SETUP] {'OK ' if st['ok'] else 'YOK'} {st['label']}: {st['detail']}")
                except Exception:
                    pass
        save_config({"setup_last_run": time.strftime("%Y-%m-%d %H:%M")})
        cfg = load_config()
        last_report = {
            "time": time.strftime("%H:%M:%S"),
            "first_run": bool(first_run),
            "ok": all(s["ok"] for s in steps),
            "steps": steps,
            "show": not cfg.get("setup_done", False),
        }
        return last_report


def mark_done() -> None:
    save_config({"setup_done": True})
    if last_report:
        last_report["show"] = False


def install_vbcable() -> Dict[str, Any]:
    """Proje içindeki VB-Cable kurucusunu yönetici izniyle başlatır (kullanıcı UAC'yi onaylar).
    Kurucu yoksa indirme sayfasını açar."""
    import os
    import webbrowser
    from paths import resource_dir, app_dir
    for base in (resource_dir(), app_dir()):
        exe = base / "vbcable" / "VBCABLE_Setup_x64.exe"
        if exe.exists():
            try:
                import ctypes
                rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", str(exe), None, str(exe.parent), 1)
                if rc > 32:
                    return {"ok": True, "message": "VB-Cable kurucusu açıldı. 'Install Driver' deyin, bitince uygulamayı yeniden açın."}
                return {"ok": False, "message": "Kurulum iptal edildi ya da yönetici izni verilmedi."}
            except Exception as e:
                return {"ok": False, "message": f"Kurucu başlatılamadı: {e}"}
    webbrowser.open("https://vb-audio.com/Cable/")
    return {"ok": True, "message": "VB-Cable indirme sayfası açıldı. Kurup uygulamayı yeniden açın."}


def run_in_background(bot) -> None:
    def _go():
        try:
            rep = run(bot)
            if bot is not None:
                bot._broadcast({"type": "setup_report", "data": rep})
        except Exception as e:
            print(f"[!] Otomatik kurulum hatası: {e}")
    threading.Thread(target=_go, daemon=True, name="auto-setup").start()
