import re
from cs2_util import strip_name_prefix
import io
import os
import time
import asyncio
import threading
import numpy as np
import sounddevice as sd
import soundfile as sf
import edge_tts
import speech_recognition as sr
from typing import Optional, List, Dict, Any, Callable, Tuple
from config import load_config

import random

import fast_tts
import languages

XAI_STT_URL = "https://api.x.ai/v1/stt"
XAI_TTS_URL = "https://api.x.ai/v1/tts"
XAI_VOICES = {"eve", "ara", "leo", "rex", "sal", "mia"}

# Türkçe akıcı konuşabilen çoklu ses havuzu (Erkek & Kadın gerçekçi oyuncu profilleri)
TR_VOICE_PROFILES = [
    ("tr-TR-AhmetNeural", "+12%", "+0Hz"),
    ("en-US-AndrewMultilingualNeural", "+10%", "-2Hz"),
    ("en-US-BrianMultilingualNeural", "+14%", "+2Hz"),
    ("de-DE-FlorianMultilingualNeural", "+10%", "-3Hz"),
    ("it-IT-GiuseppeMultilingualNeural", "+12%", "+0Hz"),
    ("fr-FR-RemyMultilingualNeural", "+10%", "+0Hz"),
    ("tr-TR-EmelNeural", "+12%", "+0Hz"),
    ("en-US-AvaMultilingualNeural", "+12%", "+2Hz"),
    ("en-US-EmmaMultilingualNeural", "+14%", "+0Hz"),
]

# Eski Christopher/Guy/Eric/Jenny sesleri robotik duruyordu; "Multilingual" sesler çok daha doğal/sohbet tonunda.
EN_VOICE_PROFILES = [
    ("en-US-AndrewMultilingualNeural", "+8%", "+0Hz"),
    ("en-US-BrianMultilingualNeural", "+10%", "+0Hz"),
    ("en-US-AvaMultilingualNeural", "+8%", "+0Hz"),
    ("en-US-EmmaMultilingualNeural", "+8%", "+0Hz"),
]

RU_VOICE_PROFILES = [
    ("ru-RU-DmitryNeural", "+10%", "+0Hz"),
    ("ru-RU-SvetlanaNeural", "+12%", "+0Hz"),
    ("en-US-AndrewMultilingualNeural", "+10%", "-2Hz"),
    ("de-DE-FlorianMultilingualNeural", "+10%", "-2Hz"),
]

PERSONA_VOICE_MAP = {
    "troll": {
        "tr": ("en-US-BrianMultilingualNeural", "+14%", "+2Hz"),
        "en": ("en-US-BrianMultilingualNeural", "+10%", "+0Hz"),
        "ru": ("ru-RU-DmitryNeural", "+14%", "+2Hz"),
    },
    "tryhard": {
        "tr": ("tr-TR-AhmetNeural", "+12%", "-2Hz"),
        "en": ("en-US-AndrewMultilingualNeural", "+12%", "-2Hz"),
        "ru": ("ru-RU-DmitryNeural", "+12%", "-2Hz"),
    },
    "coach": {
        "tr": ("fr-FR-RemyMultilingualNeural", "+8%", "-2Hz"),
        "en": ("en-US-AndrewMultilingualNeural", "+4%", "-2Hz"),
        "ru": ("ru-RU-DmitryNeural", "+8%", "-2Hz"),
    },
    "cyborg": {
        "tr": ("de-DE-FlorianMultilingualNeural", "+15%", "-8Hz"),
        "en": ("en-US-AndrewMultilingualNeural", "+12%", "-8Hz"),
        "ru": ("ru-RU-DmitryNeural", "+15%", "-8Hz"),
    },
    "grok": {
        "tr": ("it-IT-GiuseppeMultilingualNeural", "+12%", "-4Hz"),
        "en": ("en-US-BrianMultilingualNeural", "+8%", "-4Hz"),
        "ru": ("ru-RU-DmitryNeural", "+12%", "-4Hz"),
    },
    "custom": {
        "tr": ("tr-TR-EmelNeural", "+12%", "+0Hz"),
        "en": ("en-US-AvaMultilingualNeural", "+8%", "+0Hz"),
        "ru": ("ru-RU-SvetlanaNeural", "+12%", "+0Hz"),
    },
}

try:
    from personas import EXTENDED_PERSONAS as _EXT_PERSONAS
    for _pid, _pspec in _EXT_PERSONAS.items():
        if _pspec.get("voice"):
            PERSONA_VOICE_MAP[_pid] = _pspec["voice"]
except Exception:
    _EXT_PERSONAS = {}


# ---------------------------------------------------------------------------
# TTS ÖNBELLEĞİ — seslendirilen her cümle diske yazılır; tekrarında internet
# beklenmez (eskiden her cümle 2-5 sn edge-tts gecikmesiyle geliyordu).
# ---------------------------------------------------------------------------
import hashlib as _hashlib
from collections import OrderedDict as _OrderedDict

_TTS_MEM: "_OrderedDict[str, Tuple[np.ndarray, int]]" = _OrderedDict()
_TTS_MEM_MAX = 48
_TTS_LOCK = threading.Lock()


def tts_cache_dir():
    from paths import app_dir
    d = app_dir() / "tts_cache"
    try:
        d.mkdir(exist_ok=True)
    except Exception:
        pass
    return d


def tts_cache_key(engine: str, voice: str, rate: str, pitch: str, text: str) -> str:
    raw = f"v1|{engine}|{voice}|{rate}|{pitch}|{text.strip()}"
    return _hashlib.sha1(raw.encode("utf-8")).hexdigest()


def tts_cache_has(key: str) -> bool:
    if key in _TTS_MEM:
        return True
    d = tts_cache_dir()
    return (d / f"{key}.mp3").exists() or (d / f"{key}.wav").exists()


def tts_cache_get(key: str):
    with _TTS_LOCK:
        hit = _TTS_MEM.get(key)
        if hit is not None:
            _TTS_MEM.move_to_end(key)
            return hit
    d = tts_cache_dir()
    for ext in (".mp3", ".wav"):
        p = d / f"{key}{ext}"
        if p.exists():
            try:
                data, fs = sf.read(str(p), dtype="float32")
                with _TTS_LOCK:
                    _TTS_MEM[key] = (data, fs)
                    while len(_TTS_MEM) > _TTS_MEM_MAX:
                        _TTS_MEM.popitem(last=False)
                return data, fs
            except Exception:
                try:
                    p.unlink()
                except Exception:
                    pass
    return None


def tts_cache_put(key: str, raw: bytes, ext: str, decoded=None) -> None:
    try:
        p = tts_cache_dir() / f"{key}{ext}"
        tmp = p.with_suffix(ext + ".tmp")
        tmp.write_bytes(raw)
        os.replace(tmp, p)
    except Exception as e:
        print(f"[!] TTS önbelleğe yazılamadı: {e}")
    if decoded is not None:
        with _TTS_LOCK:
            _TTS_MEM[key] = decoded
            while len(_TTS_MEM) > _TTS_MEM_MAX:
                _TTS_MEM.popitem(last=False)


# Yabancı dilde cevap okunurken Edge yedeği: (erkek, kadın). Listede olmayan dillerde çok dilli sesler okur.
NATIVE_EDGE_VOICES = {
    "tr": ("tr-TR-AhmetNeural", "tr-TR-EmelNeural"),
    "ru": ("ru-RU-DmitryNeural", "ru-RU-SvetlanaNeural"),
    "uk": ("uk-UA-OstapNeural", "uk-UA-PolinaNeural"),
    "pl": ("pl-PL-MarekNeural", "pl-PL-ZofiaNeural"),
    "ro": ("ro-RO-EmilNeural", "ro-RO-AlinaNeural"),
    "cs": ("cs-CZ-AntoninNeural", "cs-CZ-VlastaNeural"),
    "ar": ("ar-EG-ShakirNeural", "ar-EG-SalmaNeural"),
    "el": ("el-GR-NestorasNeural", "el-GR-AthinaNeural"),
    "de": ("de-DE-FlorianMultilingualNeural", "de-DE-SeraphinaMultilingualNeural"),
    "fr": ("fr-FR-RemyMultilingualNeural", "fr-FR-VivienneMultilingualNeural"),
}
_MULTI_EDGE_VOICES = ("en-US-AndrewMultilingualNeural", "en-US-AvaMultilingualNeural")


def native_edge_voice(lang: str, female: bool) -> str:
    return NATIVE_EDGE_VOICES.get(lang, _MULTI_EDGE_VOICES)[1 if female else 0]


def _percent(value: str) -> float:
    try:
        return int(str(value).replace("%", "").replace("+", "")) / 100.0
    except ValueError:
        return 0.0


def _hz(value: str) -> int:
    try:
        return int(str(value).replace("Hz", "").replace("+", ""))
    except ValueError:
        return 0


class AudioEngine:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.is_recording = False
        self.is_speaking = False
        self.recorded_frames = []
        self.record_stream = None
        self.sample_rate = 16000
        self.actual_sample_rate = 16000
        self.current_volume = 0.0
        self.state = "idle"  # "idle", "listening", "thinking", "speaking"

        self.on_state_change: Optional[Callable[[str], None]] = None
        self.on_volume_update: Optional[Callable[[float], None]] = None
        self.on_transcript_ready: Optional[Callable[[str, str], None]] = None
        self._play_lock = threading.Lock()
        self._last_dynamic_voice: str = ""
        self.last_used_voice: str = "tr-TR-AhmetNeural"
        self.last_used_rate: str = "+12%"
        self.last_used_pitch: str = "+0Hz"

    # Playback endpoints that feed a virtual microphone (game/Discord input).
    _VIRTUAL_OUT_NEEDLES = (
        "cable input",
        "vb-audio",
        "dummy output",
        "voicemeeter input",
        "voicemeeter aux input",
        "voicemeeter vaio",
        "cable-a input",
        "cable-b input",
        "cable-c input",
    )
    _VIRTUAL_ANY_NEEDLES = (
        "cable",
        "vb-audio",
        "dummy output",
        "voicemod",
        "voicemeeter",
        "vb-cable",
    )

    def set_state(self, new_state: str):
        self.state = new_state
        if self.on_state_change:
            try:
                self.on_state_change(new_state)
            except Exception as e:
                print(f"State change callback error: {e}")

    @staticmethod
    def _hostapi_name(hostapi_index: int) -> str:
        try:
            hostapis = sd.query_hostapis()
            if 0 <= hostapi_index < len(hostapis):
                return str(hostapis[hostapi_index]["name"] or "")
        except Exception:
            pass
        return ""

    @classmethod
    def _is_virtual_output(cls, name: str) -> bool:
        n = (name or "").lower()
        return any(needle in n for needle in cls._VIRTUAL_OUT_NEEDLES)

    @classmethod
    def _is_virtual_any(cls, name: str) -> bool:
        n = (name or "").lower()
        return any(needle in n for needle in cls._VIRTUAL_ANY_NEEDLES)

    @classmethod
    def _api_bonus(cls, api_name: str) -> int:
        api = (api_name or "").lower()
        if "wasapi" in api:
            return 25
        if "directsound" in api:
            return 10
        if "mme" in api:
            return 5
        if "wdm-ks" in api or "windows wdm" in api:
            return -40
        return 0

    @classmethod
    def _default_input_name(cls) -> str:
        try:
            def_in = sd.default.device[0]
            if def_in is not None and int(def_in) >= 0:
                return str(sd.query_devices(int(def_in)).get("name") or "").lower()
        except Exception:
            pass
        return ""

    @classmethod
    def _virtual_output_score(cls, name: str, api_name: str) -> int:
        n = (name or "").lower()
        score = -1
        if "cable input" in n or ("vb-audio" in n and "input" in n and "16ch" not in n):
            score = 135
        elif "cable in 16ch" in n:
            score = 115
        elif "dummy output" in n:
            score = 120
        elif "voicemeeter" in n and "input" in n:
            score = 95
        elif "voicemeeter vaio" in n:
            score = 90
        elif cls._is_virtual_output(n):
            score = 70
        if score < 0:
            return -1

        # Windows Varsayılan Mikrofon (CS2 #OS_Default_Device) hangi sanal kabloyu dinliyorsa ona +200 öncelik ver!
        def_in = cls._default_input_name()
        if ("cable" in def_in or "vb-audio" in def_in) and ("cable input" in n or ("vb-audio" in n and "16ch" not in n)):
            score += 200
        elif "voicemod" in def_in and "dummy output" in n:
            score += 200
        elif "voicemeeter" in def_in and "voicemeeter" in n:
            score += 200

        return score + cls._api_bonus(api_name)

    @classmethod
    def _headset_score(cls, name: str, api_name: str, is_default: bool, exclude_id: Optional[int], idx: int) -> int:
        if exclude_id is not None and idx == exclude_id:
            return -1
        n = (name or "").lower()
        if cls._is_virtual_any(n):
            return -1
        score = 10
        if is_default:
            score += 25
        if any(x in n for x in ("kulaklık", "headset", "headphone", "corsair", "virtuoso", "hyperx", "steelseries", "logitech", "razer")):
            score += 55
        return score + cls._api_bonus(api_name)

    @classmethod
    def find_physical_input_device(cls) -> Optional[int]:
        """Kullanıcının gerçek fiziksel mikrofonunu bulur (CABLE Output / Voicemod sanal mikrofonlarını hariç tutar)."""
        best_id = None
        best_score = -1
        try:
            devices = sd.query_devices()
            default_in = sd.default.device[0]
        except Exception:
            return None
        for idx, d in enumerate(devices):
            if int(d.get("max_input_channels") or 0) <= 0:
                continue
            n = (d.get("name") or "").lower()
            if cls._is_virtual_any(n) or "stereo" in n or "eşleştirici" in n or "mapper" in n:
                continue
            api = cls._hostapi_name(d["hostapi"])
            score = 20 + cls._api_bonus(api)
            if idx == default_in:
                score += 30
            if any(x in n for x in ("kulaklık", "headset", "corsair", "virtuoso", "hyperx", "steelseries", "logitech", "razer", "mikrofon", "microphone")):
                score += 50
            if score > best_score:
                best_score = score
                best_id = idx
        return best_id

    @classmethod
    def resolve_input_device(cls, config: Optional[Dict[str, Any]] = None) -> Optional[int]:
        """Dinleme için gerçek mikrofonu seçer; yanlışlıkla CABLE Output seçilmişse fiziksel mikrofona düzeltir."""
        config = config or load_config()
        best_mic = cls.find_physical_input_device()
        best_mic_score = 0
        if best_mic is not None:
            try:
                m_info = sd.query_devices(best_mic)
                m_api = cls._hostapi_name(m_info["hostapi"])
                best_mic_score = 20 + cls._api_bonus(m_api)
                m_name = (m_info.get("name") or "").lower()
                if any(x in m_name for x in ("kulaklık", "headset", "corsair", "virtuoso", "hyperx", "steelseries", "logitech", "razer")):
                    best_mic_score += 50
            except Exception:
                best_mic_score = 0

        saved_in_name = config.get("input_device_name")
        if saved_in_name:
            cand = cls._find_device_by_name(str(saved_in_name), want_output=False)
            if cand is not None:
                try:
                    cname = (sd.query_devices(cand).get("name") or "").lower()
                    api = cls._hostapi_name(sd.query_devices(cand)["hostapi"])
                    if not cls._is_virtual_any(cname) and int(sd.query_devices(cand).get("max_input_channels") or 0) > 0:
                        if ("wdm-ks" in api.lower() or "()" in cname) and best_mic is not None and best_mic_score >= 70:
                            return best_mic
                        return cand
                except Exception:
                    pass
        saved_in = config.get("input_device_index")
        if saved_in not in (None, "", False):
            try:
                idx = int(saved_in)
                info = sd.query_devices(idx)
                cname = (info.get("name") or "").lower()
                api = cls._hostapi_name(info["hostapi"])
                if int(info.get("max_input_channels") or 0) > 0 and not cls._is_virtual_any(cname):
                    if len(cname.strip()) > 3 and "mapper" not in cname and "eşleştirici" not in cname:
                        if ("wdm-ks" in api.lower() or "()" in cname) and best_mic is not None and best_mic_score >= 70:
                            return best_mic
                        return idx
            except Exception:
                pass
        return best_mic

    @classmethod
    def _find_device_by_name(cls, name: Optional[str], want_output: bool) -> Optional[int]:
        needle = (name or "").strip().lower()
        if not needle:
            return None
        best_id = None
        best_score = -10_000
        try:
            devices = sd.query_devices()
        except Exception:
            return None
        for idx, d in enumerate(devices):
            if want_output and int(d.get("max_output_channels") or 0) <= 0:
                continue
            if not want_output and int(d.get("max_input_channels") or 0) <= 0:
                continue
            api = cls._hostapi_name(d["hostapi"])
            dname = (d.get("name") or "").lower()
            if dname == needle:
                score = 1000 + cls._api_bonus(api)
            elif needle in dname or dname in needle:
                score = 400 + cls._api_bonus(api) + min(len(dname), 80)
            else:
                prefix = needle[:18]
                if len(prefix) >= 12 and prefix in dname:
                    score = 250 + cls._api_bonus(api)
                else:
                    continue
            if score > best_score:
                best_score = score
                best_id = idx
        return best_id

    @classmethod
    def find_virtual_output_device(cls) -> Optional[int]:
        best_id = None
        best_score = -1
        try:
            devices = sd.query_devices()
        except Exception:
            return None
        for idx, d in enumerate(devices):
            if int(d.get("max_output_channels") or 0) <= 0:
                continue
            score = cls._virtual_output_score(d.get("name") or "", cls._hostapi_name(d["hostapi"]))
            if score > best_score:
                best_score = score
                best_id = idx
        return best_id

    @classmethod
    def find_all_virtual_output_devices(cls) -> List[int]:
        """Sistemdeki tüm sanal mikrofon köprülerini (hem VB-Cable CABLE Input hem Voicemod Dummy Output) bulur."""
        families: Dict[str, Tuple[int, int]] = {}
        try:
            devices = sd.query_devices()
        except Exception:
            return []
        for idx, d in enumerate(devices):
            if int(d.get("max_output_channels") or 0) <= 0:
                continue
            name = (d.get("name") or "").lower()
            api = cls._hostapi_name(d["hostapi"])
            score = cls._virtual_output_score(name, api)
            if score < 0 or "wdm-ks" in api.lower() or "16ch" in name:
                continue
            if "cable input" in name or "vb-audio" in name:
                fam = "vbcable"
            elif "dummy output" in name or "voicemod" in name:
                fam = "voicemod"
            elif "voicemeeter" in name:
                fam = "voicemeeter"
            else:
                fam = name[:16]
            prev = families.get(fam)
            if prev is None or score > prev[0]:
                families[fam] = (score, idx)
        ordered = sorted(families.values(), key=lambda x: x[0], reverse=True)
        return [idx for _, idx in ordered]

    @classmethod
    def find_headset_device(cls, exclude_id: Optional[int] = None) -> Optional[int]:
        best_id = None
        best_score = -1
        try:
            devices = sd.query_devices()
            default_out = sd.default.device[1]
        except Exception:
            return None
        for idx, d in enumerate(devices):
            if int(d.get("max_output_channels") or 0) <= 0:
                continue
            score = cls._headset_score(
                d.get("name") or "",
                cls._hostapi_name(d["hostapi"]),
                idx == default_out,
                exclude_id,
                idx,
            )
            if score > best_score:
                best_score = score
                best_id = idx
        if best_id is not None:
            try:
                needle = (sd.query_devices(best_id)["name"] or "").lower()[:24]
                alias_id = None
                alias_score = -1
                for idx, d in enumerate(sd.query_devices()):
                    if idx == exclude_id or int(d.get("max_output_channels") or 0) <= 0:
                        continue
                    api = cls._hostapi_name(d["hostapi"])
                    if "wasapi" not in api.lower():
                        continue
                    dname = (d.get("name") or "").lower()
                    if needle and (needle in dname or dname[:24] in needle):
                        sc = 10 + min(len(dname), 80)
                        if sc > alias_score:
                            alias_score = sc
                            alias_id = idx
                if alias_id is not None:
                    return alias_id
            except Exception:
                pass
        return best_id

    @classmethod
    def _device_label(cls, device: Optional[int]) -> str:
        if device is None:
            return "varsayılan çıkış"
        try:
            info = sd.query_devices(device)
            api = cls._hostapi_name(info["hostapi"])
            return f"{info['name']} [#{device} {api}]"
        except Exception:
            return f"aygıt #{device}"

    @classmethod
    def resolve_playback_devices(cls, config: Optional[Dict[str, Any]] = None) -> Tuple[Optional[int], Optional[int]]:
        """Oyun mikrofonu için daima Sanal Kabloyu (CABLE Input / Dummy Output), kendin duymak için Kulaklığı seçer."""
        config = config or load_config()
        best_virtual = cls.find_virtual_output_device()

        out_dev: Optional[int] = None
        accidental_headset_dev: Optional[int] = None
        saved_out_name = config.get("output_device_name")
        saved_out_idx = config.get("output_device_index")
        if saved_out_name:
            cand = cls._find_device_by_name(str(saved_out_name), want_output=True)
            if cand is not None:
                try:
                    cname = sd.query_devices(cand).get("name") or ""
                    if cls._is_virtual_output(cname) or best_virtual is None:
                        out_dev = cand
                    else:
                        accidental_headset_dev = cand
                except Exception:
                    pass
        if out_dev is None and saved_out_idx not in (None, "", False):
            try:
                idx = int(saved_out_idx)
                info = sd.query_devices(idx)
                if int(info.get("max_output_channels") or 0) > 0:
                    cname = info.get("name") or ""
                    if cls._is_virtual_output(cname) or best_virtual is None:
                        out_dev = idx
                    elif accidental_headset_dev is None:
                        accidental_headset_dev = idx
            except Exception:
                out_dev = None
        if out_dev is None:
            out_dev = best_virtual

        hs_dev: Optional[int] = None
        saved_hs_name = config.get("headset_device_name")
        saved_hs_idx = config.get("headset_device_index")
        best_headset = cls.find_headset_device(exclude_id=out_dev)
        best_hs_score = 0
        if best_headset is not None:
            try:
                b_info = sd.query_devices(best_headset)
                best_hs_score = cls._headset_score(
                    b_info.get("name") or "",
                    cls._hostapi_name(b_info["hostapi"]),
                    False,
                    out_dev,
                    best_headset,
                )
            except Exception:
                best_hs_score = 0

        if saved_hs_name:
            cand_hs = cls._find_device_by_name(str(saved_hs_name), want_output=True)
            if cand_hs is not None:
                try:
                    cname = (sd.query_devices(cand_hs).get("name") or "").lower()
                    if not cls._is_virtual_any(cname):
                        is_generic_digital = any(x in cname for x in ("dijital", "digital", "spdif", "optical"))
                        if is_generic_digital and best_headset is not None and best_hs_score >= 60:
                            hs_dev = best_headset
                        else:
                            hs_dev = cand_hs
                except Exception:
                    pass
        if hs_dev is None and saved_hs_idx not in (None, "", False):
            try:
                idx = int(saved_hs_idx)
                info = sd.query_devices(idx)
                cname = (info.get("name") or "").lower()
                if int(info.get("max_output_channels") or 0) > 0 and not cls._is_virtual_any(cname):
                    is_generic_digital = any(x in cname for x in ("dijital", "digital", "spdif", "optical"))
                    if is_generic_digital and best_headset is not None and best_hs_score >= 60:
                        hs_dev = best_headset
                    else:
                        hs_dev = idx
            except Exception:
                hs_dev = None
        if hs_dev is None and accidental_headset_dev is not None:
            hs_dev = accidental_headset_dev
        if hs_dev is None or hs_dev == out_dev:
            hs_dev = best_headset

        return out_dev, hs_dev

    @classmethod
    def ensure_audio_routing(cls, persist: bool = True) -> Dict[str, Any]:
        """Oyun mikrofonu için Sanal Kabloyu (CABLE Input / Voicemod), dinleme için fiziksel mikrofonu garanti eder."""
        from config import save_config

        config = load_config()
        out_dev, hs_dev = cls.resolve_playback_devices(config)
        in_dev = cls.resolve_input_device(config)
        updates: Dict[str, Any] = {}

        if out_dev is not None and config.get("output_device_index") != int(out_dev):
            updates["output_device_index"] = int(out_dev)
            try:
                updates["output_device_name"] = sd.query_devices(out_dev)["name"]
            except Exception:
                updates["output_device_name"] = cls._device_label(out_dev)

        if hs_dev is not None and config.get("headset_device_index") != int(hs_dev):
            updates["headset_device_index"] = int(hs_dev)
            try:
                updates["headset_device_name"] = sd.query_devices(hs_dev)["name"]
            except Exception:
                updates["headset_device_name"] = cls._device_label(hs_dev)
            if config.get("mirror_to_headset") is None:
                updates["mirror_to_headset"] = True

        if in_dev is not None:
            if config.get("input_device_index") != int(in_dev):
                updates["input_device_index"] = int(in_dev)
            try:
                iname = sd.query_devices(in_dev)["name"]
                if config.get("input_device_name") != iname:
                    updates["input_device_name"] = iname
            except Exception:
                pass

        if persist and updates:
            save_config(updates)
            config.update(updates)

        virtual_ok = False
        out_name = cls._device_label(out_dev)
        if out_dev is not None:
            try:
                virtual_ok = cls._is_virtual_output(sd.query_devices(out_dev)["name"])
            except Exception:
                virtual_ok = cls._is_virtual_output(out_name)

        hint = (
            f"Oyun Mikrofonuna Aktarılıyor: {out_name}"
            if virtual_ok
            else "Sanal mikrofon bulunamadı — Voicemod veya VB-Cable kurun, Ayarlar'dan Dummy Output / CABLE Input seçin."
        )
        print(f"[AUDIO] {hint}")
        if hs_dev is not None:
            print(f"[AUDIO] Kulaklık aynası: {cls._device_label(hs_dev)}")

        return {
            "output_device_index": out_dev,
            "headset_device_index": hs_dev,
            "input_device_index": in_dev,
            "routing_ok": virtual_ok,
            "routing_label": hint,
            "output_label": out_name,
            "headset_label": cls._device_label(hs_dev) if hs_dev is not None else "",
        }

    @staticmethod
    def get_audio_devices() -> Dict[str, List[Dict[str, Any]]]:
        devices = sd.query_devices()
        hostapis = sd.query_hostapis()

        input_devices = []
        output_devices = []

        for idx, d in enumerate(devices):
            api_name = hostapis[d["hostapi"]]["name"] if d["hostapi"] < len(hostapis) else ""
            name = d["name"]
            is_virtual_out = AudioEngine._is_virtual_output(name)
            is_virtual_any = AudioEngine._is_virtual_any(name)
            device_info = {
                "id": idx,
                "name": name,
                "hostapi": api_name,
                "max_input_channels": d["max_input_channels"],
                "max_output_channels": d["max_output_channels"],
                "is_default_input": idx == sd.default.device[0],
                "is_default_output": idx == sd.default.device[1],
                "is_cable": is_virtual_out or ("cable" in name.lower()) or ("vb-audio" in name.lower()),
                "is_virtual_bridge": is_virtual_out,
                "is_virtual": is_virtual_any,
            }

            if d["max_input_channels"] > 0:
                input_devices.append(device_info)
            if d["max_output_channels"] > 0:
                output_devices.append(device_info)

        routing = AudioEngine.ensure_audio_routing(persist=False)
        return {
            "inputs": input_devices,
            "outputs": output_devices,
            "default_input": sd.default.device[0],
            "default_output": sd.default.device[1],
            "recommended_output_id": routing.get("output_device_index"),
            "recommended_headset_id": routing.get("headset_device_index"),
            "recommended_input_id": routing.get("input_device_index"),
            "routing_ok": routing.get("routing_ok"),
            "routing_label": routing.get("routing_label"),
        }

    def _audio_callback(self, indata, frames, time_info, status):
        if self.is_recording:
            self.recorded_frames.append(indata.copy())
            rms = np.sqrt(np.mean(indata**2))
            level = min(1.0, float(rms * 10.0))
            self.current_volume = level
            if self.on_volume_update:
                try:
                    self.on_volume_update(level)
                except Exception:
                    pass

    def start_listening(self, device_index: Optional[int] = None):
        if self.is_recording:
            return

        config = load_config()
        dev_idx = device_index if device_index is not None else self.resolve_input_device(config)

        self.recorded_frames = []
        self.is_recording = True
        self.set_state("listening")

        # Aygıtın yerel örnekleme hızını al (WASAPI'de 48000 Hz, MME/DirectSound'da 16000 Hz vb.)
        native_sr = 16000
        if dev_idx is not None:
            try:
                info = sd.query_devices(dev_idx)
                native_sr = int(info.get("default_samplerate") or 48000)
            except Exception:
                native_sr = 16000
        self.actual_sample_rate = native_sr

        candidates = [
            (dev_idx, native_sr),
            (dev_idx, 48000),
            (dev_idx, 44100),
            (dev_idx, 16000),
            (None, 48000),
            (None, 16000),
        ]
        opened = False
        last_err = None
        for cand_dev, cand_sr in candidates:
            try:
                bs = int(cand_sr * 0.05) if cand_sr >= 8000 else 1024
                self.record_stream = sd.InputStream(
                    samplerate=cand_sr,
                    channels=1,
                    dtype="float32",
                    device=cand_dev,
                    callback=self._audio_callback,
                    blocksize=bs,
                )
                self.record_stream.start()
                self.actual_sample_rate = cand_sr
                opened = True
                print(f"[*] Dinleme başlatıldı (Aygıt ID: {cand_dev}, SR: {cand_sr} Hz)")
                break
            except Exception as e:
                last_err = e
                continue

        if not opened:
            print(f"[!] Mikrofon akışı başlatılamadı: {last_err}")
            self.is_recording = False
            self.set_state("idle")

    def _wav_bytes_from_frames(self, frames, sample_rate: int) -> bytes:
        audio_data = np.concatenate(frames, axis=0)
        wav_buffer = io.BytesIO()
        sf.write(wav_buffer, audio_data, sample_rate, format="WAV", subtype="PCM_16")
        return wav_buffer.getvalue()

    def _transcribe_xai(self, wav_bytes: bytes, language: str, any_language: bool = False) -> str:
        import requests

        config = load_config()
        key = (config.get("xai_api_key") or os.getenv("XAI_API_KEY") or "").strip()
        if not key:
            return ""
        if language.lower().startswith("tr"):
            lang = "tr"
        elif language.lower().startswith("ru"):
            lang = "ru"
        else:
            lang = "en"
        resp = requests.post(
            XAI_STT_URL,
            headers={"Authorization": f"Bearer {key}"},
            files={"file": ("audio.wav", wav_bytes, "audio/wav")},
            # any_language: dil verilmez, model konuşulan dili kendisi tanır
            data={"model": "grok-voice-transcribe-2.0", **({} if any_language else {"language": lang})},
            timeout=20,
        )
        resp.raise_for_status()
        payload = resp.json() if resp.headers.get("content-type", "").startswith("application/json") else {}
        return (payload.get("text") or "").strip()

    def _transcribe_google(self, wav_bytes: bytes, primary_lang: str, secondary_lang: str) -> str:
        wav_buffer = io.BytesIO(wav_bytes)
        with sr.AudioFile(wav_buffer) as source:
            recorded_audio = self.recognizer.record(source)
        try:
            return self.recognizer.recognize_google(recorded_audio, language=primary_lang)
        except Exception:
            return self.recognizer.recognize_google(recorded_audio, language=secondary_lang)

    def _transcribe_google_any(self, wav_bytes: bytes, own: str) -> str:
        """Önce sistem dilinde dener; sonuç zayıfsa diğer dilleri aynı anda dener ve en güvenilirini seçer."""
        from concurrent.futures import ThreadPoolExecutor
        codes = {"tr": "tr-TR", "en": "en-US", "ru": "ru-RU", "de": "de-DE", "fr": "fr-FR", "es": "es-ES",
                 "pt": "pt-PT", "it": "it-IT", "pl": "pl-PL", "ro": "ro-RO", "cs": "cs-CZ", "uk": "uk-UA"}
        with sr.AudioFile(io.BytesIO(wav_bytes)) as source:
            audio = self.recognizer.record(source)

        def one(lang: str) -> Tuple[float, str]:
            try:
                res = self.recognizer.recognize_google(audio, language=codes[lang], show_all=True)
            except sr.UnknownValueError:
                return 0.0, ""
            except Exception:
                return -1.0, ""  # ağ/servis hatası
            alts = (res or {}).get("alternative") if isinstance(res, dict) else None
            if not alts:
                return 0.0, ""
            text = (alts[0].get("transcript") or "").strip()
            conf = float(alts[0].get("confidence") or 0.5)
            heard = languages.detect(text)
            if heard == lang:
                conf += 0.10   # metin gerçekten o dilde görünüyor
            elif heard:
                conf -= 0.25   # başka dilin kelimeleri çıktı: yanlış tanıma
            return conf, text

        first = one(own)
        if first[0] >= 0.90:
            return first[1]
        others = [c for c in (load_config().get("voice_languages") or ["tr", "en", "ru"]) if c in codes and c != own]
        with ThreadPoolExecutor(max_workers=max(1, len(others))) as pool:
            results = list(pool.map(one, others))
        if first[0] < 0 and all(r[0] < 0 for r in results):
            raise sr.RequestError("Google STT ulaşılamıyor")
        return max([(first[0] + 0.05, first[1]), *results], key=lambda r: r[0] if r[1] else -2.0)[1]

    def transcribe_wav_bytes(self, wav_bytes: bytes, any_language: bool = False) -> str:
        """any_language: konuşan başkasıysa (takım/Discord) sistem dili dışındaki dilleri de tanır."""
        config = load_config()
        if (config.get("stt_engine") or "local").lower() == "local":
            import local_stt
            if local_stt.ensure_loading():
                try:
                    text = local_stt.transcribe(wav_bytes)
                    if text is None and any_language:
                        text = ""   # oyun/Discord sesinde anlamsız alfabe = gürültü
                    if text is not None:
                        print(f"[+] Algılanan Konuşma (yerel, {local_stt.status()['last_ms']} ms): '{text}'")
                        return text
                except Exception as e:
                    print(f"[!] Yerel konuşma tanıma hatası, çevrimiçi tanımaya düşülüyor: {e}")
        any_language = any_language and bool(config.get("multilingual_reply", True))
        lang = config.get("ai_language", "tr").lower()
        persona = config.get("selected_persona", "troll")
        if lang == "ru":
            primary_lang = "ru-RU"
            secondary_lang = "en-US"
        elif lang == "en":
            primary_lang = "en-US"
            secondary_lang = "tr-TR"
        else:
            primary_lang = "tr-TR"
            secondary_lang = "en-US"
        xai_key = (config.get("xai_api_key") or os.getenv("XAI_API_KEY") or "").strip()

        if xai_key:
            try:
                text = self._transcribe_xai(wav_bytes, primary_lang, any_language)
                if text:
                    print(f"[+] Algılanan Konuşma (xAI STT): '{text}'")
                    return text
            except Exception as e:
                print(f"[!] xAI STT hatası, Google'a düşülüyor: {e}")

        try:
            if any_language:
                text = self._transcribe_google_any(wav_bytes, primary_lang[:2])
            else:
                text = self._transcribe_google(wav_bytes, primary_lang, secondary_lang)
            print(f"[+] Algılanan Konuşma ({primary_lang}): '{text}'")
            return text
        except sr.UnknownValueError:
            print("[-] Ses anlaşılamadı veya sessizlik.")
            return ""
        except sr.RequestError as e:
            print(f"[!] STT Servis Hatası: {e}")
            return ""

    def stop_listening_and_transcribe(self) -> str:
        if not self.is_recording:
            return ""

        self.is_recording = False
        if self.record_stream:
            try:
                self.record_stream.stop()
                self.record_stream.close()
            except Exception as e:
                print(f"Kayıt akışı kapatılırken hata: {e}")
            self.record_stream = None

        self.current_volume = 0.0
        if self.on_volume_update:
            self.on_volume_update(0.0)

        if not self.recorded_frames:
            self.set_state("idle")
            return ""

        self.set_state("thinking")
        print("[*] Ses tanıma (STT) yapılıyor...")

        try:
            sr_rate = getattr(self, "actual_sample_rate", self.sample_rate) or self.sample_rate
            audio_data = np.concatenate(self.recorded_frames, axis=0)
            duration = len(audio_data) / sr_rate
            if duration < 0.3:
                print("Ses kaydı çok kısa (<0.3 sn), atlandı.")
                self.set_state("idle")
                return ""

            wav_bytes = self._wav_bytes_from_frames(self.recorded_frames, sr_rate)
            text = self.transcribe_wav_bytes(wav_bytes)
            if not text:
                self.set_state("idle")
            return text
        except Exception as e:
            print(f"[!] Beklenmeyen ses işleme hatası: {e}")
            self.set_state("idle")
            return ""

    def _tts_voice_and_lang(self, text: str = "") -> Tuple[str, str, str, str, str]:
        config = load_config()
        lang = (config.get("ai_language") or "tr").lower()
        voice = (config.get("tts_voice") or "dynamic").strip()
        persona = (config.get("selected_persona") or "troll").lower()
        base_rate = config.get("tts_rate") or "+12%"
        base_pitch = config.get("tts_pitch") or "+0Hz"
        engine = "edge"
        if voice.startswith("fast:"):
            # Yerel hızlı ses seçili: Edge yalnızca yedek, aynı cinsiyette
            voice = native_edge_voice(lang, voice[5:6].upper() == "F")

        if voice.startswith("xai:") or voice.lower() in XAI_VOICES:
            xai_key = (config.get("xai_api_key") or os.getenv("XAI_API_KEY") or "").strip()
            if xai_key:
                engine = "xai"
                v_clean = voice.split(":", 1)[-1] or "eve"
                return engine, v_clean, ("tr" if lang == "tr" else "en"), base_rate, base_pitch
            voice = "dynamic"

        pool = TR_VOICE_PROFILES if lang == "tr" else (RU_VOICE_PROFILES if lang == "ru" else EN_VOICE_PROFILES)

        if not voice or voice.lower() in ("dynamic", "random", "auto"):
            # Ses cümleye göre SABİT seçilir (hash): aynı cümle hep aynı sesle çıkar ->
            # önbellekten anında çalınabilir. Farklı cümleler yine farklı seslerle gelir.
            if text:
                import hashlib
                idx = int(hashlib.md5(text.strip().lower().encode("utf-8")).hexdigest(), 16) % len(pool)
                picked_voice, picked_rate, picked_pitch = pool[idx]
            else:
                choices = [p for p in pool if p[0] != self._last_dynamic_voice] or pool
                picked_voice, picked_rate, picked_pitch = random.choice(choices)
            self._last_dynamic_voice = picked_voice
            self.last_used_voice = picked_voice
            self.last_used_rate = picked_rate
            self.last_used_pitch = picked_pitch
            return engine, picked_voice, lang, picked_rate, picked_pitch

        # Cinsiyet/karakter/meme temalarında varsayılan ses yerine temanın kendi ses profilini kullan
        if voice.lower() == "persona" or (persona in _EXT_PERSONAS and voice.lower() in ("persona", "auto", "tr-tr-ahmetneural")):
            p_map = PERSONA_VOICE_MAP.get(persona, PERSONA_VOICE_MAP["troll"])
            picked_voice, picked_rate, picked_pitch = p_map.get(lang, p_map["tr"])
            self.last_used_voice = picked_voice
            self.last_used_rate = picked_rate
            self.last_used_pitch = picked_pitch
            return engine, picked_voice, lang, picked_rate, picked_pitch

        # Dile uyumsuz eski sabit sesleri otomatik uyumlu sese çevir
        if lang == "en" and (voice.startswith(("tr-TR-", "ru-RU-")) or voice in (
                "en-US-ChristopherNeural", "en-US-GuyNeural", "en-US-EricNeural", "en-US-JennyNeural")):
            voice = "en-US-AndrewMultilingualNeural"
        elif lang == "ru" and (voice.startswith("tr-TR-") or (voice.startswith("en-US-") and "Multilingual" not in voice)):
            voice = "ru-RU-DmitryNeural"
        elif lang == "tr" and voice.startswith("ru-RU-"):
            voice = "tr-TR-AhmetNeural"
        # Kullanıcı sabit bir ses seçtiyse doğrudan o sesi kullan (Emel kilidi kaldırıldı!)
        self.last_used_voice = voice
        self.last_used_rate = base_rate
        self.last_used_pitch = base_pitch
        return engine, voice, lang, base_rate, base_pitch

    def speech_plan(self, text: str, voice: Optional[str] = None) -> Dict[str, Any]:
        """Bu cümle hangi motor, ses ve dille okunacak?

        Metin sistem dilinden başka bir dildeyse o dilin sesi seçilir. "fast" yerel modeldir; hazır değilse
        ya da hata verirse plandaki Edge sesi kullanılır. voice: panelden "aynı sesle tekrar çal" isteği.
        """
        config = load_config()
        own = (config.get("ai_language") or "tr").lower()
        engine, edge_voice, _lang, rate, pitch = self._tts_voice_and_lang(text)
        chosen = (voice or config.get("tts_voice") or "").strip()
        fixed = chosen[5:] if chosen.startswith("fast:") else ""
        if voice and not fixed and "-" in voice:
            engine, edge_voice = "edge", voice
        lang = languages.foreign(text, own) or own
        own_voice = edge_voice  # yabancı dilde de aynı kişi konuşsun: yerel ses bu seçimden türetilir
        if lang != own:
            if engine == "xai":
                engine, edge_voice = "edge", native_edge_voice(lang, edge_voice in ("eve", "ara", "mia"))
            else:
                edge_voice = native_edge_voice(lang, fast_tts.is_female(edge_voice))
        fast_voice = ""
        if fixed or (engine == "edge" and (config.get("tts_engine") or "fast").lower() == "fast"):
            if fast_tts.supports(lang):
                fast_voice = fixed or fast_tts.pick_voice(own_voice)
        return {"engine": engine, "edge_voice": edge_voice, "fast_voice": fast_voice, "lang": lang, "rate": rate, "pitch": pitch}

    def _fast_key(self, plan: Dict[str, Any], text: str) -> str:
        steps = int(load_config().get("fast_tts_steps") or fast_tts.DEFAULT_STEPS)
        return tts_cache_key(f"fast3-{steps}-{plan['lang']}", plan["fast_voice"], plan["rate"], plan["pitch"], text)

    def synth_fast(self, plan: Dict[str, Any], text: str) -> Optional[Tuple[np.ndarray, int]]:
        """Yerel modelle sentez + önbellek (bloklar). Model hazır değilse None."""
        pitch_factor = 1.0 + _hz(plan["pitch"]) / (200.0 if plan["fast_voice"].startswith("F") else 120.0)
        pitch_factor = max(0.85, min(1.15, pitch_factor))
        speed = 1.08 * (1.0 + _percent(plan["rate"]))
        res = fast_tts.synthesize(text, plan["fast_voice"], plan["lang"], speed=speed / pitch_factor,
                                  steps=int(load_config().get("fast_tts_steps") or fast_tts.DEFAULT_STEPS))
        if res is None:
            return None
        # Perde: örnekleme hızı etiketi kaydırılır (hız yukarıda aynı oranda telafi edildi)
        data, fs = res[0], int(round(res[1] * pitch_factor))
        if fs != res[1]:
            data, fs = self._resample(data, fs, res[1]), res[1]
        try:
            buf = io.BytesIO()
            sf.write(buf, data, fs, format="MP3")
            tts_cache_put(self._fast_key(plan, text), buf.getvalue(), ".mp3", (data, fs))
        except Exception as e:
            print(f"[!] Ses önbelleğe alınamadı: {e}")
        return data, fs

    async def generate_speech_audio(self, text: str, voice: Optional[str] = None) -> Optional[Tuple[np.ndarray, int]]:
        text = strip_name_prefix(text)
        if not text.strip():
            return None

        config = load_config()
        plan = self.speech_plan(text, voice)
        engine, lang, rate, pitch = plan["engine"], plan["lang"], plan["rate"], plan["pitch"]
        voice = plan["edge_voice"]
        xai_key = (config.get("xai_api_key") or os.getenv("XAI_API_KEY") or "").strip()

        # 0) Yerel hızlı model: internetsiz, ekran kartı kullanmaz. Yüklenmemişse arka planda yüklenir.
        if plan["fast_voice"]:
            cached = tts_cache_get(self._fast_key(plan, text))
            if cached is None and await fast_tts.wait_ready():
                try:
                    cached = await asyncio.to_thread(self.synth_fast, plan, text)
                except Exception as e:
                    print(f"[!] Yerel ses hatası, Edge-TTS'e düşülüyor: {e}")
            if cached is not None:
                self.last_used_voice = f"fast:{plan['fast_voice']}"
                return cached

        # 1) Önbellek: daha önce seslendirilmiş cümle -> internet beklemeden anında
        key = tts_cache_key(engine, voice, rate, pitch, text)
        cached = tts_cache_get(key)
        if cached is not None:
            self.last_used_voice = voice
            return cached

        if engine == "xai" and xai_key:
            try:
                import requests

                speed = 1.1
                if isinstance(rate, str) and rate.endswith("%"):
                    try:
                        speed = max(0.7, min(1.5, 1.0 + int(rate.replace("%", "").replace("+", "")) / 100.0))
                    except Exception:
                        speed = 1.1
                resp = await asyncio.to_thread(
                    lambda: requests.post(
                        XAI_TTS_URL,
                        headers={"Authorization": f"Bearer {xai_key}", "Content-Type": "application/json"},
                        json={
                            "text": text,
                            "voice_id": voice,
                            "language": lang if lang in ("tr", "ru") else "en",
                            "speed": speed,
                            "output_format": {"codec": "wav", "sample_rate": 24000},
                        },
                        timeout=30,
                    )
                )
                resp.raise_for_status()
                data, fs = sf.read(io.BytesIO(resp.content))
                tts_cache_put(key, bytes(resp.content), ".wav", (data, fs))
                return data, fs
            except Exception as e:
                print(f"[!] xAI TTS hatası, Edge-TTS'e düşülüyor: {e}")

        # Edge-TTS birincil ve yedek deneme
        candidate_voices = [voice]
        if lang == "tr":
            for fb in ("tr-TR-AhmetNeural", "en-US-AndrewMultilingualNeural", "tr-TR-EmelNeural"):
                if fb not in candidate_voices:
                    candidate_voices.append(fb)
        elif lang == "ru":
            for fb in ("ru-RU-DmitryNeural", "ru-RU-SvetlanaNeural"):
                if fb not in candidate_voices:
                    candidate_voices.append(fb)
        elif lang in NATIVE_EDGE_VOICES:
            candidate_voices += [v for v in (*NATIVE_EDGE_VOICES[lang], *_MULTI_EDGE_VOICES) if v not in candidate_voices]
        else:
            for fb in ("en-US-AndrewMultilingualNeural", "en-US-BrianMultilingualNeural"):
                if fb not in candidate_voices:
                    candidate_voices.append(fb)

        for cand_voice in candidate_voices:
            try:
                communicate = edge_tts.Communicate(text, cand_voice, rate=rate, pitch=pitch)
                audio_bytes = bytearray()
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        audio_bytes.extend(chunk["data"])

                if audio_bytes:
                    self.last_used_voice = cand_voice
                    data, fs = sf.read(io.BytesIO(bytes(audio_bytes)))
                    if cand_voice == voice:
                        tts_cache_put(key, bytes(audio_bytes), ".mp3", (data, fs))
                    return data, fs
            except Exception as e:
                print(f"[!] TTS oluşturma hatası ({cand_voice}): {e}")
                continue

        return None

    def _fit_channels(self, data: np.ndarray, device: Optional[int]) -> np.ndarray:
        try:
            info = sd.query_devices(device)
            ch = int(info["max_output_channels"] or 1)
        except Exception:
            ch = 2
        arr = np.asarray(data, dtype=np.float32)
        if arr.ndim == 1:
            if ch >= 2:
                return np.column_stack([arr, arr])
            return arr
        if ch == 1:
            return np.mean(arr, axis=1)
        if arr.shape[1] > ch:
            return arr[:, :ch]
        if arr.shape[1] < ch:
            pad = np.zeros((arr.shape[0], ch - arr.shape[1]), dtype=arr.dtype)
            return np.concatenate([arr, pad], axis=1)
        return arr

    @staticmethod
    def _resample(data: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
        orig_sr = int(orig_sr)
        target_sr = int(target_sr)
        arr = np.asarray(data, dtype=np.float32)
        if orig_sr <= 0 or target_sr <= 0 or orig_sr == target_sr or arr.size == 0:
            return arr
        n = arr.shape[0]
        new_n = max(1, int(round(n * float(target_sr) / float(orig_sr))))
        x_old = np.linspace(0.0, 1.0, n, endpoint=False)
        x_new = np.linspace(0.0, 1.0, new_n, endpoint=False)
        if arr.ndim == 1:
            return np.interp(x_new, x_old, arr).astype(np.float32)
        cols = [np.interp(x_new, x_old, arr[:, c]) for c in range(arr.shape[1])]
        return np.column_stack(cols).astype(np.float32)

    @staticmethod
    def _normalize_peak(data: np.ndarray, peak: float = 0.95) -> np.ndarray:
        arr = np.asarray(data, dtype=np.float32)
        if arr.size == 0:
            return arr
        m = float(np.max(np.abs(arr)))
        if m < 1e-7:
            return arr
        return (arr * (peak / m)).astype(np.float32)

    def _wasapi_settings(self, device: Optional[int]):
        try:
            info = sd.query_devices(device)
            api = self._hostapi_name(info["hostapi"])
            if "wasapi" in api.lower():
                return sd.WasapiSettings(exclusive=False, auto_convert=True)
        except Exception:
            pass
        return None

    def _fallback_output_device(self, device: Optional[int]) -> Optional[int]:
        if device is None:
            return None
        try:
            name = sd.query_devices(device)["name"]
        except Exception:
            return None
        needle = (name or "").lower()
        best_id = None
        best_score = -10_000
        try:
            devices = sd.query_devices()
        except Exception:
            devices = []
        for idx, d in enumerate(devices):
            if idx == device or int(d.get("max_output_channels") or 0) <= 0:
                continue
            dname = (d.get("name") or "").lower()
            if needle not in dname and dname not in needle and needle[:18] not in dname:
                continue
            api = self._hostapi_name(d["hostapi"])
            score = 100 + self._api_bonus(api)
            if score > best_score:
                best_score = score
                best_id = idx
        if best_id is not None:
            return best_id
        virt = self.find_virtual_output_device()
        return virt if virt not in (None, device) else None

    def _play_on_device(self, data: np.ndarray, samplerate: int, device: Optional[int]):
        fitted = self._fit_channels(data, device)
        fitted = self._normalize_peak(fitted)
        native_sr = int(samplerate)
        try:
            info = sd.query_devices(device)
            native_sr = int(info.get("default_samplerate") or samplerate)
        except Exception:
            native_sr = int(samplerate)
        if native_sr != int(samplerate):
            fitted = self._resample(fitted, int(samplerate), native_sr)

        channels = 1 if fitted.ndim == 1 else int(fitted.shape[1])
        extra = self._wasapi_settings(device)
        kwargs: Dict[str, Any] = {
            "samplerate": int(native_sr),
            "device": device,
            "channels": channels,
            "dtype": "float32",
            "latency": "high",
        }
        if extra is not None:
            kwargs["extra_settings"] = extra

        audio = np.asarray(fitted, dtype=np.float32)
        with sd.OutputStream(**kwargs) as stream:
            stream.write(audio)
            time.sleep(0.10)

    def _play_blocking(self, data: np.ndarray, samplerate: int, device: Optional[int]):
        try:
            self._play_on_device(data, samplerate, device)
            return
        except Exception as e:
            print(f"[!] Çıkış aygıtı {device} çalma hatası: {e}")

        alt = self._fallback_output_device(device)
        if alt is None or alt == device:
            return
        try:
            print(f"[AUDIO] Yedek aygıta düşülüyor: {self._device_label(alt)}")
            self._play_on_device(data, samplerate, alt)
        except Exception as e:
            print(f"[!] Yedek çıkış aygıtı {alt} çalma hatası: {e}")

    def play_audio(self, data: np.ndarray, samplerate: int, target_device: Optional[int] = None):
        config = load_config()
        resolved_out, resolved_hs = self.resolve_playback_devices(config)
        out_dev = target_device if target_device is not None else resolved_out
        mirror = config.get("mirror_to_headset", True)
        headset_dev = resolved_hs
        auto_mic = config.get("auto_mic_enabled", True)
        ptt_key = config.get("game_ptt_key", "v")

        # Tüm sanal mikrofon köprülerini (hem VB-Cable CABLE Input hem Voicemod Dummy Output) hedef listesine ekle
        virtual_targets: List[int] = []
        if out_dev is not None:
            virtual_targets.append(int(out_dev))
        for v_id in self.find_all_virtual_output_devices():
            if v_id not in virtual_targets:
                virtual_targets.append(int(v_id))

        out_name = self._device_label(out_dev)
        virtual_ok = False
        if out_dev is not None:
            try:
                virtual_ok = self._is_virtual_output(sd.query_devices(out_dev)["name"])
            except Exception:
                virtual_ok = self._is_virtual_output(out_name)
        if virtual_ok:
            labels = ", ".join(self._device_label(v) for v in virtual_targets)
            print(f"[AUDIO] Oyun Mikrofonu Köprülerine Aktarılıyor: {labels} (Ses: {self.last_used_voice})")
        else:
            print(f"[AUDIO] UYARI: sanal kablo seçilmedi, {out_name} çalınıyor (oyun bunu duymaz)")

        with self._play_lock:
            self.is_speaking = True
            self.set_state("speaking")
            try:
                if auto_mic:
                    try:
                        from ptt_controller import ptt_controller
                        ptt_controller.press(ptt_key)
                        time.sleep(0.16)
                    except Exception as ex:
                        print(f"[!] Otomatik PTT basma hatası: {ex}")

                threads = []
                for v_dev in virtual_targets:
                    t_v = threading.Thread(
                        target=self._play_blocking, args=(data, samplerate, v_dev), daemon=True
                    )
                    threads.append(t_v)
                    t_v.start()

                out_name_clean = (self._device_label(out_dev) or "").lower()
                hs_name_clean = (self._device_label(headset_dev) or "").lower()

                is_out_virtual = self._is_virtual_output(out_name_clean)
                same_hardware = False
                if not is_out_virtual:
                    same_hardware = True
                else:
                    out_base = out_name_clean.split("[#")[0].strip()
                    hs_base = hs_name_clean.split("[#")[0].strip()
                    if out_base and out_base == hs_base:
                        same_hardware = True

                if (
                    mirror
                    and not same_hardware
                    and headset_dev is not None
                    and headset_dev != ""
                    and int(headset_dev) not in virtual_targets
                ):
                    t_hs = threading.Thread(
                        target=self._play_blocking, args=(data, samplerate, int(headset_dev)), daemon=True
                    )
                    threads.append(t_hs)
                    t_hs.start()

                for t in threads:
                    t.join()
            except Exception as e:
                print(f"[!] Ses çalma hatası: {e}")
            finally:
                if auto_mic:
                    try:
                        time.sleep(0.20)
                        from ptt_controller import ptt_controller
                        ptt_controller.release()
                    except Exception as ex:
                        print(f"[!] Otomatik PTT bırakma hatası: {ex}")

                self.is_speaking = False
                self.set_state("idle")

    async def speak_text(self, text: str, target_device: Optional[int] = None):
        res = await self.generate_speech_audio(text)
        if res is not None:
            data, fs = res
            await asyncio.to_thread(self.play_audio, data, fs, target_device)
