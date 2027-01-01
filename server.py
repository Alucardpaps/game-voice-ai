import os
import re
import asyncio
from pathlib import Path
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, ConfigDict, field_validator, model_validator
from typing import Any, List, Optional

from config import load_config, save_config, mask_secret
from bot_service import bot_service, SOUNDBOARD_PHRASES
from audio_engine import AudioEngine

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    loop = asyncio.get_running_loop()
    bot_service.set_loop(loop)
    bot_service.start_hotkey()
    try:
        AudioEngine.ensure_audio_routing(persist=True)
    except Exception as e:
        print(f"[!] Ses yönlendirmesi ayarlanamadı: {e}")
    # İlk açılışta her şeyi kendisi ayarlar (kullanıcı panelde sonucu görür)
    if not load_config().get("setup_done", False):
        import auto_setup
        auto_setup.run_in_background(bot_service)
    import threading
    from conversation_log import log
    threading.Thread(target=log.preload, daemon=True).start()
    yield
    bot_service.shutdown()

app = FastAPI(title="GameVoice AI API", lifespan=lifespan)

from paths import resource_dir
BASE_DIR = resource_dir()
STATIC_DIR = BASE_DIR / "static"

LOCAL_HOSTS = {"127.0.0.1", "localhost", "[::1]"}


def _host_only(netloc: str) -> str:
    return (netloc or "").rsplit(":", 1)[0].lower() if not (netloc or "").endswith("]") else netloc.lower()


def request_allowed(headers: dict, path: str) -> bool:
    """İstek panelin kendisinden (ya da oyundan) mı? Tarayıcıda açık başka bir site sohbeti okuyup tuş bastıramasın.

    Host: başka alan adı 127.0.0.1'e yönlendirilmişse (DNS rebinding) reddedilir.
    Origin / Sec-Fetch-Site: tarayıcının "bu istek başka siteden" bilgisi. CS2 (GSI) bunları göndermez.
    """
    host = headers.get("host", "")
    if _host_only(host) not in LOCAL_HOSTS:
        return False
    origin = headers.get("origin")
    if origin is not None and origin.lower() not in (f"http://{host}".lower(), f"https://{host}".lower()):
        return False
    page = path in ("/", "/hud", "/wheel") or path.startswith("/static")
    return page or headers.get("sec-fetch-site", "none") in ("none", "same-origin")


class LocalOnlyMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            headers = {k.decode("latin-1").lower(): v.decode("latin-1") for k, v in scope.get("headers", [])}
            if not request_allowed(headers, scope.get("path", "")):
                if scope["type"] == "websocket":
                    await receive()
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await JSONResponse({"detail": "Yalnızca uygulamanın kendi paneli kullanabilir."}, status_code=403)(scope, receive, send)
                return
        await self.app(scope, receive, send)


app.add_middleware(LocalOnlyMiddleware)


def _clean_text(value):
    """Yarım emoji (tek surrogate) dosyaya yazılamıyor ve 500 veriyordu."""
    if isinstance(value, str):
        return value.encode("utf-16", "surrogatepass").decode("utf-16", "replace")
    if isinstance(value, list):
        return [_clean_text(v) for v in value]
    if isinstance(value, dict):
        return {k: _clean_text(v) for k, v in value.items()}
    return value


class SafeModel(BaseModel):
    @model_validator(mode="before")
    @classmethod
    def _no_broken_text(cls, data):
        return _clean_text(data)


class ConfigModel(SafeModel):
    model_config = ConfigDict(extra="ignore")

    @field_validator("game_chat_key", "game_ptt_key")
    @classmethod
    def _single_key(cls, v):
        """Tek tuş adı: "windows+r" gibi birleşimler ya da CS2 cfg'sine komut sızdıran metin kabul edilmez."""
        if v and not re.fullmatch(r"\w{1,12}|v\+mouse4", v):
            raise ValueError("geçersiz tuş")
        return v

    gemini_api_key: Optional[str] = None
    xai_api_key: Optional[str] = None
    clear_keys: Optional[List[str]] = None   # panelden silinecek API anahtarları
    ai_provider: Optional[str] = None
    local_ai_url: Optional[str] = None
    local_ai_model: Optional[str] = None
    local_ai_fallback: Optional[bool] = None
    local_ai_device: Optional[str] = None
    local_ai_keep_alive: Optional[int] = None
    local_ai_ctx: Optional[int] = None
    local_ai_threads: Optional[int] = None
    reply_mode: Optional[str] = None
    output_mode: Optional[str] = None
    tts_prewarm: Optional[bool] = None
    coach_hints_enabled: Optional[bool] = None
    radar_voice_callouts: Optional[bool] = None
    xai_model: Optional[str] = None
    selected_persona: Optional[str] = None
    custom_persona_prompt: Optional[str] = None
    tts_engine: Optional[str] = None
    stt_engine: Optional[str] = None
    fast_tts_steps: Optional[int] = None
    multilingual_reply: Optional[bool] = None
    voice_languages: Optional[List[str]] = None
    fresh_replies: Optional[bool] = None
    local_ai_candidates: Optional[int] = None
    tts_voice: Optional[str] = None
    tts_rate: Optional[str] = None
    tts_pitch: Optional[str] = None
    input_device_index: Optional[int] = None
    output_device_index: Optional[int] = None
    output_device_name: Optional[str] = None
    headset_device_index: Optional[int] = None
    headset_device_name: Optional[str] = None
    mirror_to_headset: Optional[bool] = None
    hotkey: Optional[str] = None
    listen_mode: Optional[str] = None
    game_chat_key: Optional[str] = None
    type_hotkey: Optional[str] = None
    action_wheel_hotkey: Optional[str] = None
    auto_mic_enabled: Optional[bool] = None
    game_ptt_key: Optional[str] = None
    text_output_enabled: Optional[bool] = None
    voice_playback_enabled: Optional[bool] = None
    ai_macro_keys_enabled: Optional[bool] = None
    ai_language: Optional[str] = None
    active_game: Optional[str] = None
    auto_switch_game: Optional[bool] = None
    hud_enabled: Optional[bool] = None
    hud_click_through: Optional[bool] = None
    enemy_banter_enabled: Optional[bool] = None
    kill_taunt_enabled: Optional[bool] = None
    round_start_money: Optional[bool] = None
    banter_spice: Optional[str] = None
    info_noise: Optional[str] = None
    radar_auto_callouts: Optional[bool] = None
    footstep_detect: Optional[bool] = None
    team_voice_listen: Optional[bool] = None
    player_name: Optional[str] = None
    identity_nick: Optional[str] = None
    identity_about: Optional[str] = None
    identity_words: Optional[str] = None
    identity_avoid: Optional[str] = None
    calibration_record: Optional[bool] = None
    tone_chat: Optional[str] = None
    tone_info: Optional[str] = None
    tone_praise: Optional[str] = None
    tone_banter: Optional[str] = None
    team_voice_discord: Optional[bool] = None
    footstep_device_name: Optional[str] = None

class SpeakModel(SafeModel):
    text: str

class ChatModel(SafeModel):
    text: str
    mode: str = "ai"        # ai: AI cevaplar · say: aynen söyle
    to_game: bool = False   # cevabı oyun sohbetine de yaz

class SoundboardModel(SafeModel):
    key: str

class TypeChatModel(SafeModel):
    text: Optional[str] = None
    category: Optional[str] = None

@app.get("/api/devices")
async def get_devices():
    AudioEngine.ensure_audio_routing(persist=True)
    return AudioEngine.get_audio_devices()

def _public_config(cfg: dict) -> dict:
    display = cfg.copy()
    display["gemini_api_key_masked"] = mask_secret(display.pop("gemini_api_key", "") or "")
    display["xai_api_key_masked"] = mask_secret(display.pop("xai_api_key", "") or "")
    display["ai_provider_active"] = bot_service.brain.active_provider()
    return display


@app.get("/api/config")
async def get_config():
    return _public_config(load_config())

@app.post("/api/config")
async def update_config(model: ConfigModel):
    prev_cfg = load_config()
    updates = model.model_dump(exclude_unset=True)
    for secret in ("gemini_api_key", "xai_api_key"):
        if secret in updates:
            updates[secret] = (updates[secret] or "").strip()
            if not updates[secret]:
                updates.pop(secret)   # boş bırakılan alan kayıtlı anahtarı silmez; silmek için clear_keys
    for secret in updates.pop("clear_keys", None) or []:
        if secret in ("gemini_api_key", "xai_api_key"):
            updates[secret] = ""

    try:
        import sounddevice as sd

        if "output_device_index" in updates:
            idx = updates.get("output_device_index")
            if idx is None:
                updates["output_device_name"] = None
            else:
                updates["output_device_name"] = sd.query_devices(int(idx))["name"]
        if "headset_device_index" in updates:
            idx = updates.get("headset_device_index")
            if idx is None:
                updates["headset_device_name"] = None
            else:
                updates["headset_device_name"] = sd.query_devices(int(idx))["name"]
    except Exception as e:
        print(f"[!] Aygıt adı kaydedilemedi: {e}")

    saved = save_config(updates)

    # Yerel AI modelinden çıkıldıysa ya da model/cihaz değiştiyse eski modeli VRAM'den hemen boşalt
    prev_model = (prev_cfg.get("local_ai_model") or "").strip()
    prev_local = (prev_cfg.get("ai_provider") or "auto").lower() == "local"
    new_provider = (saved.get("ai_provider") or "auto").lower()
    new_model = (saved.get("local_ai_model") or "").strip()
    model_changed = prev_model and (new_model != prev_model or (prev_local and new_provider != "local")
                                    or ("local_ai_device" in updates and updates["local_ai_device"] != prev_cfg.get("local_ai_device")))
    if model_changed and prev_local:
        try:
            import threading
            from ai_brain import unload_local_model
            threading.Thread(target=unload_local_model, args=(prev_cfg,), daemon=True).start()
        except Exception:
            pass

    if any(k in updates for k in ("gemini_api_key", "xai_api_key", "ai_provider", "selected_persona", "xai_model",
                                  "local_ai_url", "local_ai_model", "local_ai_fallback", "local_ai_device")):
        bot_service.brain.reload_client()
        if "selected_persona" in updates and updates["selected_persona"] != prev_cfg.get("selected_persona"):
            bot_service.brain.clear_history()
        bot_service._broadcast({"type": "provider_changed", "provider": bot_service.brain.active_provider()})
    if any(k in updates for k in ("hotkey", "listen_mode", "type_hotkey", "action_wheel_hotkey", "text_toggle_hotkey", "language_toggle_hotkey", "voice_toggle_hotkey", "ai_macro_keys_enabled")):
        bot_service.hotkey.reload()
    if "auto_mic_enabled" in updates:
        bot_service.auto_mic_enabled = bool(updates["auto_mic_enabled"])
    if "text_output_enabled" in updates:
        bot_service.text_enabled = bool(updates["text_output_enabled"])
    if "voice_playback_enabled" in updates:
        bot_service.voice_enabled = bool(updates["voice_playback_enabled"])
    if "ai_language" in updates:
        new_lang = str(updates["ai_language"]).lower()
        bot_service.brain.clear_history()
        # Eğer kullanıcı manuel bir ses seçmediyse ve dinamik/persona modda değilse varsayılan sesi dile göre ayarla
        if "tts_voice" not in updates:
            cur_voice = str(saved.get("tts_voice", "dynamic") or "dynamic").strip()
            if cur_voice.lower() not in ("dynamic", "random", "multi", "persona", "auto") and not cur_voice.startswith("fast:"):
                voice_map = {"tr": "dynamic", "en": "en-US-ChristopherNeural", "ru": "ru-RU-DmitryNeural"}
                auto_voice = voice_map.get(new_lang, "dynamic")
                saved["tts_voice"] = auto_voice
                save_config({"tts_voice": auto_voice})
        bot_service._sync_cs2_cfgs()
        bot_service._broadcast({"type": "language_changed", "language": new_lang, "voice": saved.get("tts_voice")})

    return {"status": "success", "config": _public_config(saved)}

@app.get("/api/local_ai/models")
async def local_ai_models(url: Optional[str] = None):
    """Yerel AI sunucusundaki modeller (Ollama / LM Studio — OpenAI uyumlu /models)."""
    import requests
    base = (url or load_config().get("local_ai_url") or "http://127.0.0.1:11434/v1").rstrip("/")
    try:
        r = await asyncio.to_thread(requests.get, base + "/models", timeout=3)
        r.raise_for_status()
        models = sorted(m.get("id", "") for m in r.json().get("data", []) if m.get("id"))
        return {"ok": True, "url": base, "models": models}
    except Exception as e:
        return {"ok": False, "url": base, "models": [],
                "error": f"Yerel AI sunucusuna ulaşılamadı ({base}). Ollama ya da LM Studio açık mı? ({type(e).__name__})"}

@app.post("/api/ai/test")
async def ai_test():
    res = await bot_service.brain.test_connection()
    return {"status": "success" if res.get("ok") else "error", **res}

@app.get("/api/calibration")
async def api_calibration():
    """Kalibrasyon kaydı durumu ve son kaydın özeti (eşik ayarı için)."""
    from calibration import recorder, summarize
    return {"status": recorder.status(), "summary": summarize()}

@app.get("/api/match/summary")
async def api_match_summary():
    """Son biten maçın özeti; maç sürüyorsa şu ana kadarki durum."""
    t = bot_service.tracker
    if t.last_match_summary:
        return {"final": True, **t.last_match_summary}
    lang = (load_config().get("ai_language") or "tr").lower()
    from cs2_context import map_display
    return {"final": False, **t.match_report.build(lang, t.score_us, t.score_them, map_display(t.last_gsi_state.get("map", "")))}

@app.get("/api/match/history")
async def api_match_history():
    """Kayıtlı maçlar (en yeni önce), genel ortalama, son 5 / önceki 5 trendi ve panel metni."""
    import match_history
    lang = (load_config().get("ai_language") or "tr").lower()
    return {**match_history.stats(limit=40), "text": match_history.text(lang)}


class MatchDeleteModel(SafeModel):
    id: str


@app.post("/api/match/history/delete")
async def api_match_history_delete(body: MatchDeleteModel):
    import match_history
    return {"ok": match_history.delete(body.id)}


@app.post("/api/match/history/clear")
async def api_match_history_clear():
    import match_history
    return {"ok": True, "removed": match_history.clear()}


@app.get("/api/diagnostics")
async def api_diagnostics():
    """Panel tanılama özeti: CS2 penceresi, radar, takım/Discord sesi ve aktif AI sağlayıcı."""
    from cs2_radar_scanner import radar_scanner
    cfg = load_config()
    rect = radar_scanner.get_cs2_client_rect()
    st = bot_service.tracker.team_voice_status
    return {
        "provider": bot_service.brain.active_provider(),
        "active_game": cfg.get("active_game", "generic"),
        "cs2_open": rect is not None,
        "client_rect": rect,
        "radar_enabled": bool(cfg.get("radar_enabled", True)),
        "radar_error": radar_scanner.last_error,
        "radar_last": radar_scanner.last_result or {},
        "game_voice": {"enabled": bool(cfg.get("team_voice_listen", False)), **st["game"]},
        "chat_error": bot_service.tracker.chat_error,
        "discord_voice": {"enabled": bool(cfg.get("team_voice_discord", False)), **st["discord"]},
    }


class PersonModel(SafeModel):
    name: str = ""
    friend: Optional[bool] = None   # True ekip arkadaşı, False değil, None otomatik


@app.get("/api/people")
async def api_people():
    """Tanıdık oyuncular (ekip arkadaşları önce): kaç maç, haritalar, son konuşma."""
    from people_memory import people
    from conversation_log import log
    return {"people": people.summary(40), "friends": people.friends(), "learning": log.stats()}


@app.post("/api/people/friend")
async def api_people_friend(body: PersonModel):
    from people_memory import people
    if not body.name.strip():
        raise HTTPException(status_code=400, detail="İsim boş")
    people.set_friend(body.name, body.friend)
    return {"ok": True, "friend": people.is_friend(body.name)}


@app.post("/api/people/forget")
async def api_people_forget(body: PersonModel):
    """İsim verilirse o kişiyi, boşsa herkesi unutur."""
    return {"ok": True, "removed": bot_service.forget_person(body.name.strip())}


@app.get("/api/people/history")
def api_people_history(name: str):
    """Bir kişiyle bugüne kadarki bütün konuşma ve hakkında öğrenilenler."""
    from people_memory import people
    return people.history(name)


@app.post("/api/conversations/open")
def api_conversations_open():
    """Bütün geçmişi okunabilir dosyaya yazar ve bilgisayarda açar."""
    from conversation_log import log
    path = log.write_readable()
    try:
        os.startfile(path)
    except OSError as e:
        return {"ok": False, "path": str(path), "error": str(e)}
    return {"ok": True, "path": str(path)}


@app.get("/api/presets")
async def api_presets():
    import presets
    return {"presets": presets.options()}


class PresetModel(SafeModel):
    id: str


@app.post("/api/presets/apply")
async def api_preset_apply(model: PresetModel):
    import presets
    res = await presets.apply(bot_service, model.id)
    if not res:
        raise HTTPException(status_code=404, detail="Profil bulunamadı")
    return {"status": "success", **res}


class PhraseModel(SafeModel):
    text: str


@app.get("/api/phrases")
async def api_phrases():
    return {"phrases": list(load_config().get("custom_phrases") or [])}


@app.post("/api/phrases")
async def api_phrase_add(model: PhraseModel):
    text = " ".join((model.text or "").split())[:120]
    if not text:
        raise HTTPException(status_code=400, detail="Cümle boş olamaz")
    items = [p for p in (load_config().get("custom_phrases") or []) if p != text]
    if len(items) >= 20:
        raise HTTPException(status_code=400, detail="En fazla 20 cümle")
    items.append(text)
    save_config({"custom_phrases": items})
    return {"phrases": items}


@app.post("/api/phrases/delete")
async def api_phrase_delete(model: PhraseModel):
    items = [p for p in (load_config().get("custom_phrases") or []) if p != model.text]
    save_config({"custom_phrases": items})
    return {"phrases": items}


@app.get("/api/tones")
async def api_tones():
    """Ton seçenekleri (başlıklara göre) ve alanların şu anki tonu."""
    import tone as tone_mod
    cfg = load_config()
    return {
        "options": tone_mod.options(),
        "areas": [{"id": a, "label": tone_mod.AREA_LABELS[a], "value": (cfg.get(f"tone_{a}") or "auto"),
                   "effective": tone_mod.tone_for(a, cfg)} for a in tone_mod.AREAS],
    }


@app.get("/api/personas")
async def api_personas():
    import personas
    return {"personas": personas.grouped_options()}


class MemePlayModel(SafeModel):
    id: str = ""
    query: str = ""


class MemeDownloadModel(SafeModel):
    url: str
    title: str = ""
    category: str = "downloaded"
    play: bool = True


@app.get("/api/memes")
async def api_memes(category: str = ""):
    import meme_audio
    return {"memes": meme_audio.list_memes(category)}


@app.get("/api/memes/file/{meme_id}")
async def api_meme_file(meme_id: str):
    import meme_audio
    p = meme_audio.get_meme_path(meme_id)
    if not p or not p.exists():
        raise HTTPException(status_code=404, detail="Meme sesi bulunamadı")
    media = "audio/wav" if p.suffix.lower() == ".wav" else "audio/mpeg"
    return FileResponse(str(p), media_type=media)


@app.post("/api/memes/play")
async def api_meme_play(model: MemePlayModel):
    key = (model.id or model.query or "").strip()
    asyncio.create_task(bot_service.play_meme(key, force=True))
    return {"status": "success", "query": key}


@app.get("/api/memes/search")
async def api_meme_search(q: str = ""):
    import meme_audio
    try:
        results = await asyncio.to_thread(meme_audio.search_online, q, 12)
        return {"ok": True, "results": results}
    except Exception as e:
        return {"ok": False, "results": [], "error": str(e)}


@app.post("/api/memes/download")
async def api_meme_download(model: MemeDownloadModel):
    import meme_audio
    try:
        entry = await asyncio.to_thread(meme_audio.download_meme, model.url, model.title, model.category)
        if model.play:
            asyncio.create_task(bot_service.play_meme(entry["id"], auto_download=False, force=True))
        return {"ok": True, "meme": entry}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/history")
async def get_history():
    return {"history": bot_service.chat_history}

@app.get("/api/history/analysis")
async def get_history_analysis():
    """Observed incoming messages only; inferred intent is not verified game info."""
    from conversation_analysis import summarize_messages
    return summarize_messages(list(bot_service.chat_history))

@app.post("/api/clear_history")
async def clear_history():
    bot_service.chat_history.clear()
    bot_service.brain.clear_history()
    bot_service._broadcast({"type": "clear_history"})
    return {"status": "success"}

@app.post("/api/speak")
async def speak(model: SpeakModel):
    if not model.text.strip():
        raise HTTPException(status_code=400, detail="Metin boş olamaz")
    asyncio.create_task(bot_service.speak_phrase(model.text.strip()))
    return {"status": "success"}

@app.post("/api/chat")
async def chat_endpoint(model: ChatModel):
    if not model.text.strip():
        raise HTTPException(status_code=400, detail="Mesaj boş olamaz")
    result = await bot_service.chat(model.text, mode=model.mode, to_game=model.to_game)
    return {"status": "success", **result}

@app.post("/api/soundboard")
async def soundboard(model: SoundboardModel):
    from game_profiles import get_profile, soundboard_for
    profile_phrases = soundboard_for(get_profile(), "tr")
    if model.key not in SOUNDBOARD_PHRASES and model.key not in profile_phrases:
        raise HTTPException(status_code=404, detail="Ses efekti bulunamadı")
    asyncio.create_task(bot_service.play_soundboard(model.key))
    return {"status": "success"}

@app.post("/api/listen/start")
async def listen_start():
    await bot_service.start_listening()
    return {"status": "success", "state": bot_service.audio.state}

@app.post("/api/listen/stop")
async def listen_stop():
    asyncio.create_task(bot_service.stop_and_process())
    return {"status": "success"}

@app.post("/api/test_voice")
async def test_voice():
    cfg = load_config()
    persona = cfg.get("selected_persona", "troll")
    lang = cfg.get("ai_language", "tr").lower()
    if lang == "ru":
        test_phrase = "Проверка звука. Тебя отлично слышно в игре и в наушниках."
    elif persona == "grok" or lang == "en":
        test_phrase = "Testing audio. Did you buy your hands on Wish, or is missing every shot your personal signature?"
    else:
        test_phrase = "Merhaba! Sesim sanal mikrofon üzerinden oyuna ve kulaklığınıza net olarak aktarılıyor."
    asyncio.create_task(bot_service.speak_phrase(test_phrase, also_type=False))
    return {"status": "success", "text": test_phrase}

@app.get("/api/tts")
async def get_tts(text: str, voice: Optional[str] = None):
    if not text.strip():
        raise HTTPException(status_code=400, detail="Metin boş olamaz")
    res = await bot_service.audio.generate_speech_audio(text, voice=voice)
    if res is None:
        raise HTTPException(status_code=503, detail="Ses üretilemedi")
    import io
    import soundfile as sf
    buf = io.BytesIO()
    sf.write(buf, res[0], res[1], format="WAV", subtype="PCM_16")
    return Response(content=buf.getvalue(), media_type="audio/wav")

@app.get("/api/tts/status")
async def tts_status():
    """Hızlı yerel ses modelinin durumu (indiriliyor / yükleniyor / hazır / hata)."""
    import fast_tts
    return {"engine": load_config().get("tts_engine", "fast"), **fast_tts.status()}

@app.get("/api/stt/status")
async def stt_status():
    """Yerel konuşma tanıma modelinin durumu."""
    import local_stt
    return {"engine": load_config().get("stt_engine", "local"), **local_stt.status()}

@app.post("/api/auto_mode/toggle")
async def toggle_auto_mode():
    enabled = bot_service.toggle_auto_mode()
    return {"status": "success", "auto_mode": enabled}

@app.get("/api/auto_mode")
async def get_auto_mode():
    return {"auto_mode": bot_service.auto_mode}

@app.post("/api/gsi")
@app.post("/gsi")
async def gsi_endpoint(request: Request):
    """CS2 oyun içi Game State Integration verilerini yakalar."""
    try:
        data = await request.json()
        await bot_service.tracker.process_gsi_payload(data)
        return {"status": "ok"}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/radar/status")
async def radar_status_endpoint():
    """Radar tarayıcısının güncel durumunu, CS2 pencere ve kalibrasyon bilgilerini döndürür."""
    from cs2_radar_scanner import radar_scanner
    from config import load_config
    cfg = load_config()
    rect = radar_scanner.get_cs2_client_rect()
    last = radar_scanner.last_result or {}
    geom = None
    if rect:
        geom = radar_scanner.radar_geometry(rect[3], rect[2])
    return {
        "status": "success",
        "cs2_open": rect is not None,
        "client_rect": rect,
        "radar_geometry": geom,
        "radar_enabled": cfg.get("radar_enabled", True),
        "radar_auto_callouts": cfg.get("radar_auto_callouts", True),
        "radar_voice_callouts": cfg.get("radar_voice_callouts", False),
        "last_scan": last,
        "last_error": radar_scanner.last_error,
    }

@app.get("/api/radar/debug")
async def radar_debug_endpoint():
    """Radar kalibrasyonu: CS2 açıkken çağır -> radar_debug.png (sarı kare = radar tahmini,
    mavi daire = merkez/sen, yeşil = algılanan kırmızı düşman pikselleri)."""
    import asyncio
    from paths import app_dir
    from cs2_radar_scanner import radar_scanner
    from config import load_config
    t = bot_service.tracker
    out = str(app_dir() / "radar_debug.png")
    lang = (load_config().get("ai_language") or "tr").lower()
    return await asyncio.to_thread(
        radar_scanner.save_debug_snapshot,
        out,
        map_name=t.last_gsi_state.get("map", ""),
        player_pos=t.my_last_position,
        player_forward=t.my_forward,
        lang=lang,
    )

@app.get("/api/team_voice/status")
async def team_voice_status():
    """Takım sesi dinleme durumu: aygıt, duyulan parça sayısı, son duyulan/cevap, son kare ölçümü."""
    cfg = load_config()
    st = bot_service.tracker.team_voice_status
    return {
        "game": {"enabled": bool(cfg.get("team_voice_listen", False)), **st["game"]},
        "discord": {"enabled": bool(cfg.get("team_voice_discord", False)), **st["discord"]},
    }

@app.get("/api/version")
async def version_endpoint():
    from version import __version__
    return {"version": __version__}

@app.get("/api/setup/status")
async def setup_status_endpoint():
    """Son otomatik kurulum raporu. show=True ise panel ilk kurulum penceresini açar."""
    import auto_setup
    cfg = load_config()
    rep = dict(auto_setup.last_report) if auto_setup.last_report else {}
    rep["show"] = not cfg.get("setup_done", False)
    rep["running"] = auto_setup._lock.locked()
    return rep

@app.post("/api/setup/run")
async def setup_run_endpoint():
    """Otomatik kurulumu şimdi çalıştırır (ses, oyun, CS2 tuşları/dosyaları, yapay zeka)."""
    import auto_setup
    rep = await asyncio.to_thread(auto_setup.run, bot_service, False)
    bot_service._broadcast({"type": "setup_report", "data": rep})
    return rep

@app.post("/api/setup/done")
async def setup_done_endpoint():
    import auto_setup
    auto_setup.mark_done()
    return {"status": "success"}

@app.post("/api/setup/vbcable")
async def setup_vbcable_endpoint():
    import auto_setup
    return await asyncio.to_thread(auto_setup.install_vbcable)

@app.get("/api/footsteps/debug")
async def footsteps_debug_endpoint(seconds: float = 30.0):
    """Ayak sesi kalibrasyonu: son `seconds` sn içindeki darbeler, elenme nedenleri ve infolar.

    kind: transient (geçerli darbe) | rejected (reason ile) | detected (ritmik dizi) | callout (yazıldı)
    reason: tts, own_move, no_gsi_position, not_live, not_focused, too_long, gun_loud, gun_broadband,
            tonal, echo, too_fast, no_rhythm, radar, cooldown, round_cap, mode, auto_mode_off
    """
    from config import load_config
    t = bot_service.tracker
    cfg = load_config()
    det = t.footstep_detector
    seconds = max(1.0, min(600.0, float(seconds)))
    return {
        "status": "success",
        "enabled": bool(cfg.get("footstep_detect", False)),
        "active_game": cfg.get("active_game"),
        **t.footstep_status,
        "noise_floor_dbfs": det.noise_floor_dbfs if det else None,
        "thresholds": {k: v for k, v in cfg.items() if k.startswith("footstep_")},
        "events": det.recent_events(seconds) if det else [],
    }

@app.get("/api/funny_texts")
async def get_funny_texts_endpoint():
    from chat_typer import get_all_funny_texts
    return get_all_funny_texts()

class AIMacroModel(SafeModel):
    action: Optional[str] = None
    category: Optional[str] = None

    def get_action(self) -> str:
        return (self.action or self.category or "reply").strip()

class CS2InfoModel(SafeModel):
    kind: str = "enemy"  # enemy, rotate, clear, status, eco, bomb

@app.post("/api/cs2/info")
async def trigger_cs2_info_endpoint(model: CS2InfoModel):
    callout = await bot_service.trigger_cs2_info(model.kind)
    return {"status": "success", "kind": model.kind, "callout": callout}

@app.post("/api/ai_macro/trigger")
async def trigger_ai_macro_endpoint(model: AIMacroModel):
    act = model.get_action()
    reply = await bot_service.trigger_ai_macro(act, from_web=True)
    return {"status": "success", "action": act, "reply": reply}

@app.post("/api/ai_macro/toggle")
async def toggle_ai_macro_endpoint():
    cfg = load_config()
    enabled = not bool(cfg.get("ai_macro_keys_enabled", True))
    save_config({"ai_macro_keys_enabled": enabled})
    bot_service.hotkey.reload()
    return {"status": "success", "enabled": enabled}

@app.post("/api/text_output/toggle")
async def toggle_text_output_endpoint():
    enabled = await bot_service.toggle_text_output()
    return {"status": "success", "text_output_enabled": enabled}

@app.get("/api/text_output/status")
async def get_text_output_status():
    return {"text_output_enabled": bot_service.text_enabled}

@app.get("/api/ai_macro/status")
async def get_ai_macro_status():
    cfg = load_config()
    return {
        "enabled": True,
        "text_output_enabled": bot_service.text_enabled,
        "voice_playback_enabled": bot_service.voice_enabled,
        "language": cfg.get("ai_language", "tr")
    }

class LanguageModel(SafeModel):
    language: str  # "tr" or "en"

@app.post("/api/language/set")
async def set_language_endpoint(model: LanguageModel):
    new_lang = await bot_service.toggle_language(target_lang=model.language)
    return {"status": "success", "language": new_lang}

@app.post("/api/language/toggle")
async def toggle_language_endpoint():
    new_lang = await bot_service.toggle_language()
    return {"status": "success", "language": new_lang}

@app.post("/api/voice_playback/toggle")
async def toggle_voice_playback_endpoint():
    enabled = await bot_service.toggle_voice_playback()
    return {"status": "success", "voice_playback_enabled": enabled}

@app.get("/api/voice_playback/status")
async def get_voice_playback_status():
    return {"voice_playback_enabled": bot_service.voice_enabled}

@app.post("/api/auto_mic/toggle")
async def toggle_auto_mic_endpoint():
    enabled = await bot_service.toggle_auto_mic()
    return {"status": "success", "auto_mic_enabled": enabled}

@app.get("/api/auto_mic/status")
async def get_auto_mic_status():
    return {"auto_mic_enabled": bot_service.auto_mic_enabled}

@app.post("/api/type_chat")
async def type_chat_endpoint(model: TypeChatModel):
    from chat_typer import type_text_into_game, get_random_funny_text
    cfg = load_config()
    chat_key = cfg.get("game_chat_key", "y")
    text = model.text or get_random_funny_text(model.category)
    if bot_service.text_enabled:
        type_text_into_game(text, chat_key=chat_key, auto_enter=True)
    return {"status": "success", "typed_text": text}

@app.post("/api/type_chat/generate")
async def type_chat_generate_endpoint():
    from chat_typer import generate_funny_text_with_ai, type_text_into_game
    cfg = load_config()
    chat_key = cfg.get("game_chat_key", "y")
    text = await generate_funny_text_with_ai(bot_service.brain)
    if bot_service.text_enabled:
        type_text_into_game(text, chat_key=chat_key, auto_enter=True)
    return {"status": "success", "typed_text": text}

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    bot_service.ws_clients.append(websocket)
    
    cfg = load_config()
    # İlk bağlantıda mevcut durumu gönder
    await websocket.send_json({
        "type": "init",
        "state": bot_service.audio.state,
        "auto_mode": bot_service.auto_mode,
        "text_output_enabled": bot_service.text_enabled,
        "voice_playback_enabled": bot_service.voice_enabled,
        "auto_mic_enabled": bot_service.auto_mic_enabled,
        "game_ptt_key": cfg.get("game_ptt_key", "v"),
        "ai_macro_enabled": bool(cfg.get("ai_macro_keys_enabled", True)),
        "language": cfg.get("ai_language", "tr"),
        "provider": bot_service.brain.active_provider(),
        "history": bot_service.chat_history,
        "game": _active_game_public(),
        "telemetry": bot_service.tracker.last_gsi_state,
        "hud_click_through": bool(cfg.get("hud_click_through", True)),
        "hud_enabled": bool(cfg.get("hud_enabled", True)),
    })
    
    try:
        while True:
            data = await websocket.receive_text()
            if data in ("ping", '{"type":"ping"}'):
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        if websocket in bot_service.ws_clients:
            bot_service.ws_clients.remove(websocket)
    except Exception:
        if websocket in bot_service.ws_clients:
            bot_service.ws_clients.remove(websocket)

# Statik web dosyaları
if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

@app.get("/")
async def index():
    index_file = STATIC_DIR / "index.html"
    if index_file.exists():
        return FileResponse(str(index_file))
    return JSONResponse({"message": "Web arayüzü dosyaları hazırlanıyor..."})

@app.get("/hud")
async def hud_page():
    hud_file = STATIC_DIR / "hud.html"
    if hud_file.exists():
        return FileResponse(str(hud_file))
    return JSONResponse({"message": "HUD yok"})

@app.get("/wheel")
async def wheel_page():
    wheel_file = STATIC_DIR / "wheel.html"
    if wheel_file.exists():
        return FileResponse(str(wheel_file))
    return JSONResponse({"message": "Action Wheel yok"})

class WheelFireModel(SafeModel):
    kind: str


class WheelPageModel(SafeModel):
    page: Optional[str] = None


@app.get("/api/wheel/items")
async def api_wheel_items():
    from action_wheel_bridge import WHEEL_ITEMS, MEME_WHEEL_ITEMS, ROACH_WHEEL_ITEMS, WHEEL_PAGES, action_wheel_bridge
    return {
        "items": WHEEL_ITEMS,
        "meme_items": MEME_WHEEL_ITEMS,
        "roach_items": ROACH_WHEEL_ITEMS,
        "pages": WHEEL_PAGES,
        "page": action_wheel_bridge.page,
    }


@app.post("/api/wheel/page")
async def api_wheel_page(model: WheelPageModel):
    from action_wheel_bridge import action_wheel_bridge
    page = action_wheel_bridge.set_page(model.page) if model.page else action_wheel_bridge.toggle_page()
    return {"status": "success", "page": page}

@app.post("/api/wheel/fire")
async def api_wheel_fire(model: WheelFireModel):
    from action_wheel_bridge import fire_wheel_item
    text = await fire_wheel_item(model.kind)
    return {"status": "success" if text else "skipped", "kind": model.kind, "text": text}

@app.post("/api/wheel/toggle")
async def api_wheel_toggle():
    from action_wheel_bridge import action_wheel_bridge
    action_wheel_bridge.toggle()
    return {"status": "success", "visible": action_wheel_bridge.visible}

@app.post("/api/wheel/show")
async def api_wheel_show():
    from action_wheel_bridge import action_wheel_bridge
    action_wheel_bridge.show()
    return {"status": "success", "visible": True}

@app.post("/api/wheel/hide")
async def api_wheel_hide():
    from action_wheel_bridge import action_wheel_bridge
    action_wheel_bridge.hide()
    return {"status": "success", "visible": False}

@app.post("/api/trigger-info")
async def api_trigger_info(kind: str = "enemy", source: str = "panel"):
    callout = await bot_service.tracker.trigger_tactical_info(kind=kind, source=source)
    return {"status": "success", "kind": kind, "callout": callout}

@app.post("/api/banter")
async def api_banter(kind: str = "killer"):
    """Eylem çarkı DALAŞ sayfası: killer (intikam), score (skor lafı), gg."""
    reply = await bot_service.tracker.trigger_banter(kind)
    return {"status": "success" if reply else "skipped", "kind": kind, "reply": reply}

@app.post("/api/macro")
async def api_macro_alias(model: AIMacroModel):
    act = model.get_action()
    reply = await bot_service.trigger_ai_macro(act, from_web=True)
    return {"status": "success", "action": act, "reply": reply}


def _active_game_public() -> dict:
    from game_detector import snapshot
    snap = snapshot()
    return snap.get("active") or {}


@app.get("/api/games")
async def api_games():
    from game_detector import snapshot
    return snapshot()


class GameSelectModel(SafeModel):
    id: str


@app.post("/api/games/select")
async def api_select_game(model: GameSelectModel):
    game = bot_service.apply_game(model.id)
    return {"status": "success", "game": game}


@app.get("/api/soundboard")
async def api_soundboard():
    from game_profiles import get_profile, soundboard_for
    cfg = load_config()
    profile = get_profile()
    lang = cfg.get("ai_language", "tr").lower()
    return {
        "game": profile.id,
        "labels": profile.soundboard_labels,
        "phrases": soundboard_for(profile, lang),
    }


@app.post("/api/hud/toggle")
async def api_hud_toggle():
    from hud_bridge import hud_bridge
    if hud_bridge.toggle:
        hud_bridge.toggle()
    return {"status": "success", "visible": hud_bridge.visible}


@app.post("/api/hud/click_through")
async def api_hud_click_through():
    from hud_bridge import hud_bridge
    enabled = hud_bridge.click_through
    if hud_bridge.toggle_click_through:
        enabled = hud_bridge.toggle_click_through()
    bot_service._broadcast({"type": "hud_click_through", "enabled": enabled})
    return {"status": "success", "enabled": enabled}

@app.get("/api/status")
async def get_status():
    cfg = load_config()
    return {
        "state": bot_service.audio.state,
        "provider": bot_service.brain.active_provider(),
        "auto_mode": bot_service.auto_mode,
        "voice_playback_enabled": bot_service.voice_enabled,
        "text_output_enabled": bot_service.text_enabled,
        "auto_mic_enabled": bot_service.auto_mic_enabled,
        "language": cfg.get("ai_language", "tr"),
        "persona": cfg.get("selected_persona", "troll"),
        "game": cfg.get("active_game", "generic"),
        "hud_enabled": bool(cfg.get("hud_enabled", True)),
    }


if __name__ == "__main__":
    import uvicorn
    port = int(load_config().get("web_port") or 8000)
    uvicorn.run(app, host="127.0.0.1", port=port)
