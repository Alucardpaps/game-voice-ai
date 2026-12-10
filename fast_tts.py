"""Yerel, hızlı seslendirme: Supertonic 3 (ONNX, 31 dil, yalnızca işlemci).

Ekran kartı belleğine dokunmaz, internet beklemez. Model (~385 MB) ilk kullanımda bir kez
~/.cache/supertonic3 içine iner; inene/yüklenene kadar ve her hatada çağıran Edge-TTS'e düşer.
"""
from __future__ import annotations

import os
import threading
import time
from typing import Optional, Tuple

import numpy as np

LANGS = {"en", "ko", "ja", "ar", "bg", "cs", "da", "de", "el", "es", "et", "fi", "fr", "hi", "hr", "hu", "id", "it",
         "lt", "lv", "nl", "pl", "pt", "ro", "ru", "sk", "sl", "sv", "tr", "uk", "vi"}
VOICES = ("M1", "M2", "M3", "M4", "M5", "F1", "F2", "F3", "F4", "F5")
DEFAULT_STEPS = 5  # 5: en hızlı · 8: biraz daha pürüzsüz ama ~%50 yavaş

# Seçili/karakter Edge sesinin cinsiyeti korunur: kadın seslerin ad kökleri
_FEMALE = ("emel", "ava", "emma", "svetlana", "jenny", "aria", "seraphina", "vivienne", "michelle", "ana", "sonia")

_engine = None
_styles: dict = {}
_lock = threading.Lock()       # aynı anda tek sentez: oyuna çekirdek kalsın
_load_lock = threading.Lock()
_state = {"status": "idle", "error": "", "last_ms": 0}
_retry_at = 0.0


def is_female(edge_voice: str) -> bool:
    name = (edge_voice or "").rsplit("-", 1)[-1].lower()
    return name.startswith(_FEMALE)


def pick_voice(edge_voice: str, seed: str = "") -> str:
    """Edge ses adı / karakter sesi -> aynı cinsiyette yerel ses. Aynı ad hep aynı sese gider."""
    import zlib
    family = "F" if is_female(edge_voice) else "M"
    return f"{family}{zlib.crc32((edge_voice + seed).encode('utf-8')) % 5 + 1}"


def supports(lang: str) -> bool:
    return (lang or "").lower() in LANGS


def is_ready() -> bool:
    return _engine is not None


def status() -> dict:
    return {**_state, "ready": is_ready()}


def _threads() -> int:
    return max(2, min(4, (os.cpu_count() or 8) // 4))


def _load() -> None:
    global _engine, _retry_at
    with _load_lock:
        if _engine is not None:
            return
        try:
            from supertonic import TTS
            from supertonic.config import get_model_cache_dir
            from supertonic.loader import has_all_onnx_modules
            local = has_all_onnx_modules(get_model_cache_dir("supertonic-3"))
            _state.update(status="loading" if local else "downloading", error="")
            if not local:
                print("[*] Hızlı ses modeli (Supertonic 3, ~385 MB) indiriliyor; bu sırada Edge sesleri kullanılır.")
            t0 = time.time()
            eng = TTS(model="supertonic-3", auto_download=True, intra_op_num_threads=_threads(), inter_op_num_threads=1)
            eng.synthesize("ok", voice_style=eng.get_voice_style(voice_name="M1"), total_steps=2, lang="en")  # ilk çağrı ısınması
            _engine = eng
            _state.update(status="ready", error="")
            print(f"[*] Hızlı yerel ses hazır ({time.time() - t0:.1f} sn)")
        except Exception as e:
            _retry_at = time.time() + 300.0
            _state.update(status="error", error=f"{type(e).__name__}: {e}"[:200])
            print(f"[!] Hızlı yerel ses yüklenemedi, Edge-TTS kullanılacak: {e}")


def ensure_loading() -> bool:
    """Hazırsa True. Değilse yüklemeyi arka planda başlatır ve False döner (çağıran beklemez)."""
    if _engine is not None:
        return True
    if _state["status"] not in ("loading", "downloading") and time.time() >= _retry_at:
        _state["status"] = "loading"
        threading.Thread(target=_load, daemon=True, name="fast-tts-load").start()
    return False


async def wait_ready(timeout: float = 5.0) -> bool:
    """Model diskteyse yüklenmesi ~1-3 sn: ilk cümlede Edge'i beklemek yerine yüklenmesini bekler.
    İnternetten iniyorsa beklemez."""
    import asyncio
    end = time.monotonic() + timeout
    while not ensure_loading():
        if _state["status"] in ("downloading", "error") or time.monotonic() > end:
            return False
        await asyncio.sleep(0.05)
    return True


def synthesize(text: str, voice: str, lang: str, speed: float = 1.1, steps: int = DEFAULT_STEPS) -> Optional[Tuple[np.ndarray, int]]:
    """(ses, örnekleme hızı) ya da None. Bloklar: asyncio.to_thread ile çağırın."""
    eng = _engine
    if eng is None or not supports(lang) or not (text or "").strip():
        return None
    voice = voice if voice in VOICES else "M1"
    t0 = time.time()
    with _lock:
        style = _styles.get(voice)
        if style is None:
            style = _styles[voice] = eng.get_voice_style(voice_name=voice)
        wav, _dur = eng.synthesize(text.strip(), voice_style=style, total_steps=max(4, min(12, int(steps))),
                                   speed=max(0.8, min(1.6, speed)), lang=lang.lower())
    _state["last_ms"] = int((time.time() - t0) * 1000)
    data = np.asarray(wav, dtype=np.float32).reshape(-1)
    if data.size == 0 or not np.isfinite(data).all():
        return None
    return data, int(eng.sample_rate)
