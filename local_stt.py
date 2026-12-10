"""Yerel konuşma tanıma: Qwen3-ASR 0.6B (ONNX int8, yalnızca işlemci, Apache-2.0).

Dili kendisi algılar (Türkçe, Rusça, İngilizce dahil 30 dil), internet ve anahtar istemez, ses
bilgisayardan çıkmaz. Model (~1 GB) ilk kullanımda bir kez ~/.cache/qwen3-asr-0.6b içine iner;
hazır olana kadar ve hata olursa çağıran Google/xAI tanımaya düşer.
"""
from __future__ import annotations

import hashlib
import io
import os
import re
import threading
import time
from pathlib import Path
from typing import Optional

import numpy as np

REPO = "csukuangfj2/sherpa-onnx-qwen3-asr-0.6B-int8-2026-03-25"
REVISION = "68818b2313fe77bd06f6a7c5068ff3ef59d02b8a"
# dosya -> (bayt, sha256): yarım ya da değişmiş dosya yüklenmez
FILES = {
    "conv_frontend.onnx": (44148281, "d22dc4423e0940e49884e903d2ea2f7e5567c14fc1aed97e4e26d6b8f208ef9e"),
    "encoder.int8.onnx": (182491662, "60748d3e6744a57c9c91e1b17424a6c2990567e8adceb0783940c03ed98fa9d9"),
    "decoder.int8.onnx": (755914231, "4f6885be5959ae26af3089d38ee7972c5fafbeeb1cf8d5e76eab6d8b61ca5771"),
    "tokenizer/merges.txt": (1671853, "8831e4f1a044471340f7c0a83d7bd71306a5b867e95fd870f74d0c5308a904d5"),
    "tokenizer/tokenizer_config.json": (12487, "4942d005604266809309cabc9f4e9cb89ce855d59b14681fdc0e1cc62ea26c4c"),
    "tokenizer/vocab.json": (2776833, "ca10d7e9fb3ed18575dd1e277a2579c16d108e32f27439684afa0e10b1440910"),
}
DOWNLOAD_BPS = 2_500_000   # maçtayken ping bozulmasın diye indirme hızı sınırı

# Gürültülü Türkçe bazen Korece/Japonca/Çince harflerle çıkıyor: o sonuç yanlış tanımadır
_WRONG_SCRIPT = re.compile(r"[ᄀ-ᇿ぀-ヿ㄰-㆏一-鿿가-힯]")

_engine = None
_lock = threading.Lock()
_load_lock = threading.Lock()
_state = {"status": "idle", "error": "", "last_ms": 0, "progress": 0}
_retry_at = 0.0


def model_dir() -> Path:
    return Path(os.getenv("GAMEVOICE_STT_DIR") or Path.home() / ".cache" / "qwen3-asr-0.6b")


def has_model() -> bool:
    return all((model_dir() / f).is_file() and (model_dir() / f).stat().st_size == size for f, (size, _) in FILES.items())


def is_ready() -> bool:
    return _engine is not None


def status() -> dict:
    return {**_state, "ready": is_ready(), "downloaded": has_model()}


def _download() -> None:
    import httpx
    total = sum(s for s, _ in FILES.values())
    done = 0
    for name, (size, sha) in FILES.items():
        dest = model_dir() / name
        if dest.is_file() and dest.stat().st_size == size:
            done += size
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        part = dest.with_name(dest.name + ".part")
        have = part.stat().st_size if part.exists() else 0
        if have >= size:
            part.unlink()
            have = 0
        url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
        headers = {"Range": f"bytes={have}-"} if have else {}
        with httpx.stream("GET", url, headers=headers, follow_redirects=True, timeout=60.0) as r:
            r.raise_for_status()
            if have and r.status_code != 206:
                have = 0   # sunucu kaldığı yerden vermedi: baştan
            t0, got = time.monotonic(), 0
            with part.open("ab" if have else "wb") as fh:
                for chunk in r.iter_bytes(256 * 1024):
                    fh.write(chunk)
                    got += len(chunk)
                    _state["progress"] = int(100 * (done + have + got) / total)
                    ahead = got / DOWNLOAD_BPS - (time.monotonic() - t0)
                    if ahead > 0:
                        time.sleep(ahead)
        h = hashlib.sha256()
        with part.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                h.update(block)
        if h.hexdigest() != sha:
            part.unlink()
            raise RuntimeError(f"{name} bozuk indi, yeniden denenecek")
        part.replace(dest)
        done += size


def _load() -> None:
    global _engine, _retry_at
    with _load_lock:
        if _engine is not None:
            return
        try:
            import sherpa_onnx
            if not has_model():
                _state.update(status="downloading", error="")
                print("[*] Yerel konuşma tanıma modeli (Qwen3-ASR, ~1 GB) indiriliyor; bu sırada çevrimiçi tanıma kullanılır.")
                _download()
            _state.update(status="loading", error="", progress=100)
            t0, d = time.time(), model_dir()
            eng = sherpa_onnx.OfflineRecognizer.from_qwen3_asr(
                conv_frontend=str(d / "conv_frontend.onnx"), encoder=str(d / "encoder.int8.onnx"),
                decoder=str(d / "decoder.int8.onnx"), tokenizer=str(d / "tokenizer"),
                num_threads=max(2, min(4, (os.cpu_count() or 8) // 4)), max_new_tokens=80)
            _engine = eng
            _state.update(status="ready", error="")
            print(f"[*] Yerel konuşma tanıma hazır ({time.time() - t0:.1f} sn)")
        except Exception as e:
            _retry_at = time.time() + 300.0
            _state.update(status="error", error=f"{type(e).__name__}: {e}"[:200])
            print(f"[!] Yerel konuşma tanıma yüklenemedi, çevrimiçi tanıma kullanılacak: {e}")


def ensure_loading() -> bool:
    """Hazırsa True; değilse arka planda yükler/indirir ve False döner."""
    if _engine is not None:
        return True
    if _state["status"] not in ("loading", "downloading") and time.time() >= _retry_at:
        _state["status"] = "loading"
        threading.Thread(target=_load, daemon=True, name="local-stt-load").start()
    return False


def transcribe(wav_bytes: bytes) -> Optional[str]:
    """Metin; konuşma yoksa "". Motor hazır değilse None (çağıran çevrimiçi tanımaya düşer)."""
    eng = _engine
    if eng is None:
        return None
    import soundfile as sf
    data, rate = sf.read(io.BytesIO(wav_bytes), dtype="float32")
    if data.ndim > 1:
        data = data.mean(axis=1)
    if len(data) < rate * 0.2:
        return ""
    t0 = time.time()
    with _lock:
        stream = eng.create_stream()
        stream.accept_waveform(rate, np.ascontiguousarray(data))
        eng.decode_stream(stream)
        text = (stream.result.text or "").strip()
    _state["last_ms"] = int((time.time() - t0) * 1000)
    if _WRONG_SCRIPT.search(text):
        return None   # çağıran karar verir: kendi mikrofonunda çevrimiçi tanıma, oyun sesinde gürültü say
    return text
