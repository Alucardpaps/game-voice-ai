"""Hazır cümleleri arka planda ÖNCEDEN seslendirir (tts_cache/ klasörüne).

Böylece maçta olay olduğunda ses internetten beklenmeden anında çalar.
Yer tutuculu cümleler ({loc}, {victim}...) burada atlanır; onlar ilk kullanımda
önbelleğe girer ve sonraki seferlerde anında çalar. {name} oyuncu adıyla doldurulur.
"""
from __future__ import annotations

import asyncio
import re
import time
from typing import Iterable, List, Set

# Sesli söylenen olaylar önce (en çok kullanılanlar), sonra butonlar, sonra makro havuzları
_PRIORITY_POOLS = [
    "SELF_KILL_POOL", "HEADSHOT_POOL", "TRIPLE_KILL_POOL", "QUAD_KILL_POOL", "ACE_POOL",
    "DEATH_EVENT_POOL", "FIRST_BLOOD_US_POOL", "FIRST_BLOOD_THEM_POOL", "CRITICAL_HP_POOL",
    "ROUND_WIN_POOL", "ROUND_LOSS_POOL", "BOMB_DEFUSED_POOL", "BOMB_PLANTED_POOL",
    "ROUND_START_PISTOL_POOL", "ROUND_START_BUY_POOL", "ROUND_START_FORCE_POOL",
    "GENERIC_CT_POOL", "GENERIC_T_POOL",
]
_LATER_POOLS = ["HYPE_TR", "HYPE_EN", "EXCUSE_TR", "EXCUSE_EN", "REPLY_TR", "REPLY_EN", "OFFLINE_POOL"]

_running = False
status = {"total": 0, "done": 0, "skipped": 0, "failed": 0, "lang": "", "running": False}


def _lines_for(obj, lang: str) -> List[str]:
    out: List[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == lang and isinstance(v, list):
                out.extend(s for s in v if isinstance(s, str))
            elif k not in ("tr", "en", "ru"):
                out.extend(_lines_for(v, lang))
    return out


def collect_phrases(lang: str, my_name: str = "Alucard", soundboard: dict | None = None) -> List[str]:
    import fallback_pool as fp
    seen: Set[str] = set()
    result: List[str] = []

    def add(lines: Iterable[str]):
        for s in lines:
            s = (s or "").replace("{name}", my_name).strip()
            if not s or "{" in s:
                continue  # başka yer tutucu var -> çalışma anında önbelleğe girer
            k = s.lower()
            if k not in seen:
                seen.add(k)
                result.append(s)

    for name in _PRIORITY_POOLS:
        add(_lines_for(getattr(fp, name, {}), lang))
    for v in ((soundboard or {}).get(lang, {}) or {}).values():
        add(v)
    greet = {
        "tr": "Selam beyler, mikrofon açık iyi oyunlar herkese!",
        "en": "What's up team, mic is active, let's win this!",
        "ru": "Всем привет пацаны, микрофон работает, тащим игру!",
    }
    add([greet.get(lang, greet["tr"])])
    for name in _LATER_POOLS:
        obj = getattr(fp, name, None)
        if isinstance(obj, list):
            if (name.endswith("_EN") and lang == "en") or (name.endswith("_TR") and lang == "tr"):
                add(obj)
        elif isinstance(obj, dict):
            add(_lines_for(obj, lang))
    return result


async def prewarm(audio, lang: str, my_name: str = "Alucard", soundboard: dict | None = None,
                  concurrency: int = 5, limit: int = 700) -> dict:
    """audio: AudioEngine. Eksik cümleleri edge-tts ile üretip önbelleğe yazar."""
    global _running
    if _running:
        return status
    _running = True
    import edge_tts
    import soundfile as sf
    import io
    from audio_engine import tts_cache_key, tts_cache_has, tts_cache_put

    phrases = collect_phrases(lang, my_name, soundboard)[:limit]
    status.update(total=len(phrases), done=0, skipped=0, failed=0, lang=lang, running=True)
    sem = asyncio.Semaphore(concurrency)
    t0 = time.time()

    async def one(text: str):
        saved = (audio.last_used_voice, audio.last_used_rate, audio.last_used_pitch)
        engine, voice, _l, rate, pitch = audio._tts_voice_and_lang(text)
        audio.last_used_voice, audio.last_used_rate, audio.last_used_pitch = saved
        if engine != "edge":
            status["skipped"] += 1
            return
        key = tts_cache_key(engine, voice, rate, pitch, text)
        if tts_cache_has(key):
            status["skipped"] += 1
            return
        async with sem:
            # Bot konuşurken ağ/CPU'yu ona bırak
            while audio.is_speaking:
                await asyncio.sleep(0.3)
            try:
                buf = bytearray()
                async for chunk in edge_tts.Communicate(text, voice, rate=rate, pitch=pitch).stream():
                    if chunk["type"] == "audio":
                        buf.extend(chunk["data"])
                if buf:
                    sf.info(io.BytesIO(bytes(buf)))  # bozuk dosyayı önbelleğe koyma
                    tts_cache_put(key, bytes(buf), ".mp3")
                    status["done"] += 1
                else:
                    status["failed"] += 1
            except Exception:
                status["failed"] += 1
                await asyncio.sleep(1.0)

    try:
        await asyncio.gather(*(one(p) for p in phrases))
    finally:
        _running = False
        status["running"] = False
    print(
        f"[*] TTS ön ısıtma ({lang}): {status['done']} yeni, {status['skipped']} zaten hazır, "
        f"{status['failed']} hata, {time.time() - t0:.0f} sn"
    )
    return status
