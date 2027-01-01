"""Oyun sesinden (kulaklık loopback) takım arkadaşlarının konuşmasını ayırır.

Mikrofon VAD'ı yalnızca kullanıcının kendi sesini duyar; takım arkadaşları oyunun
ses çıkışından gelir ve orada silah/ayak/patlama sesleriyle karışıktır. Burada her
30 ms'lik kare için üç basit ölçüt kullanılır:
- seviye gürültü tabanının belirgin üstünde,
- enerjinin çoğu insan sesi bandında (85-4000 Hz),
- spektrum "düz" değil (konuşma harmoniktir; silah/patlama geniş bant gürültüdür).
Ardışık konuşma kareleri bir parça (segment) oluşturur; parça bitince yazıya
çevrilmek üzere döner. Yanlış parçaları konuşma tanıma da eler (boş metin döner).
"""
from __future__ import annotations

import difflib
import io
import re
from collections import deque
from typing import Any, Dict, List, Optional

import numpy as np

DEFAULTS: Dict[str, Any] = {
    "team_voice_listen": False,          # oyunun kendi sesindeki konuşmayı dinle ve cevap ver
    "team_voice_discord": False,         # Discord'daki konuşmayı dinle ve cevap ver
    "team_voice_min_dbfs": -52.0,        # bundan sessiz kare konuşma sayılmaz
    "team_voice_snr_db": 9.0,            # gürültü tabanının en az bu kadar üstü
    "team_voice_band_ratio": 0.70,       # 85-4000 Hz (insan sesi) enerjisi / toplam
    "team_voice_max_flatness": 0.42,     # spektral düzlük (0 = ton, 1 = beyaz gürültü)
    "team_voice_min_seconds": 0.7,       # bundan kısa parça atılır
    "team_voice_max_seconds": 9.0,       # bundan uzun parça kesilip gönderilir
    "team_voice_cooldown": 6.0,          # iki cevap arası en az sn
    "team_voice_tts_tail": 1.0,          # bot konuştuktan sonra bu kadar sn dinleme (kendi yankısı)
}

FRAME_S = 0.03
START_FRAMES = 6      # son 10 karenin 6'sı konuşma -> başla
WINDOW = 10
END_FRAMES = 20       # 0.6 sn konuşmasız -> bitir
PREROLL = 10          # başlangıçtan önceki 0.3 sn de eklenir


def _cfg(cfg: Optional[Dict[str, Any]], key: str) -> float:
    v = (cfg or {}).get(key)
    return float(DEFAULTS[key] if v is None else v)


class SpeechSegmenter:
    def __init__(self, sample_rate: int, cfg: Optional[Dict[str, Any]] = None):
        self.sr = int(sample_rate)
        self.n = max(64, int(self.sr * FRAME_S))
        freqs = np.fft.rfftfreq(self.n, 1.0 / self.sr)
        self._band = (freqs >= 85) & (freqs <= 4000)
        self._win = np.hanning(self.n).astype(np.float32)
        self.update_config(cfg)
        self.reset()

    def update_config(self, cfg: Optional[Dict[str, Any]]) -> None:
        self.min_dbfs = _cfg(cfg, "team_voice_min_dbfs")
        self.snr_db = _cfg(cfg, "team_voice_snr_db")
        self.band_ratio = _cfg(cfg, "team_voice_band_ratio")
        self.max_flat = _cfg(cfg, "team_voice_max_flatness")
        self.min_s = _cfg(cfg, "team_voice_min_seconds")
        self.max_s = _cfg(cfg, "team_voice_max_seconds")

    def reset(self) -> None:
        self._buf = np.zeros(0, dtype=np.float32)
        self._recent: deque = deque(maxlen=WINDOW)
        self._pre: deque = deque(maxlen=PREROLL)
        self._seg: List[np.ndarray] = []
        self._in_speech = False
        self._silent = 0
        self.noise_db = -70.0
        self.last_frame: Dict[str, float] = {}

    # ---- kare sınıflandırma ----
    def frame_is_speech(self, x: np.ndarray) -> bool:
        rms = float(np.sqrt(np.mean(x * x)) + 1e-12)
        db = 20.0 * np.log10(rms)
        spec = np.abs(np.fft.rfft(x * self._win)) ** 2 + 1e-12
        band = float(spec[self._band].sum() / spec.sum())
        s = spec[1:]
        flat = float(np.exp(np.mean(np.log(s))) / np.mean(s))
        loud = db > self.min_dbfs and db > self.noise_db + self.snr_db
        speech = loud and band >= self.band_ratio and flat <= self.max_flat
        if not speech:
            # gürültü tabanı: aşağı hızlı, yukarı yavaş iner/çıkar
            k = 0.2 if db < self.noise_db else 0.02
            self.noise_db = (1 - k) * self.noise_db + k * db
        self.last_frame = {"db": round(db, 1), "band": round(band, 2), "flat": round(flat, 2),
                           "noise_db": round(self.noise_db, 1), "speech": float(speech)}
        return speech

    # ---- akış ----
    def push(self, mono: np.ndarray) -> List[np.ndarray]:
        """Ses ekler, biten konuşma parçalarını (mono float32) döndürür."""
        out: List[np.ndarray] = []
        self._buf = np.concatenate([self._buf, mono.astype(np.float32, copy=False)])
        while len(self._buf) >= self.n:
            fr, self._buf = self._buf[: self.n], self._buf[self.n:]
            sp = self.frame_is_speech(fr)
            self._recent.append(sp)
            if not self._in_speech:
                self._pre.append(fr)
                if sum(self._recent) >= START_FRAMES:
                    self._in_speech = True
                    self._seg = list(self._pre)
                    self._silent = 0
                continue
            self._seg.append(fr)
            self._silent = 0 if sp else self._silent + 1
            dur = len(self._seg) * FRAME_S
            if self._silent >= END_FRAMES or dur >= self.max_s:
                seg = np.concatenate(self._seg[: len(self._seg) - min(self._silent, END_FRAMES - 4)])
                self._in_speech = False
                self._seg = []
                self._recent.clear()
                self._pre.clear()
                if len(seg) / self.sr >= self.min_s:
                    out.append(seg)
        return out


def to_wav16k(mono: np.ndarray, sr: int) -> bytes:
    """Konuşma tanıma için 16 kHz mono 16-bit WAV."""
    import soundfile as sf
    target = 16000
    if sr != target and len(mono):
        t_old = np.arange(len(mono)) / sr
        t_new = np.arange(int(len(mono) * target / sr)) / target
        mono = np.interp(t_new, t_old, mono).astype(np.float32)
    peak = float(np.max(np.abs(mono))) if len(mono) else 0.0
    if peak > 0:
        mono = mono * min(8.0, 0.9 / peak)  # kısık takım sesini tanıma için yükselt
    buf = io.BytesIO()
    sf.write(buf, mono, target, format="WAV", subtype="PCM_16")
    return buf.getvalue()


# Oyunun kendi spikeri ve karakter telsizleri (İngilizce seslendirme): oyuncu konuşması değildir
_RADIO = re.compile(
    r"(throwing (?:a )?(?:grenade|smoke|flash\w*|fire|decoy|molotov)|(?:counter[- ]?)?terrorists? wins?|"
    r"(?:the )?bomb has been (?:planted|defused)|fire in the hole|flashbang out|smoke out|grenade out|"
    r"let'?s (?:roll|move out|do this)|(?:go,? )+(?:go)|sector clear|area secure|enemy (?:spotted|down)|need backup|"
    r"affirmative|negative|roger that|cover me|hold this position|planting the bomb|defusing the bomb|"
    r"i'?m planting the bomb|i'?m defusing the bomb|watch out|reloading)", re.I)


# Kısa emirler: tanıma bunları biraz bozuk yazabiliyor ("Brenade out", "Tornado out"), o yüzden yaklaşık eşlenir
_RADIO_LINES = (
    "grenade out", "smoke out", "flash out", "decoy out", "molotov out", "deploying smoke", "deploy smoke", "deploy flashbang",
    "deploying flashbang", "throw the decoy", "throwing fire", "throwing decoy", "throwing incendiary", "turn it on fire",
    "let's roll", "let's go", "let's move", "let's move out", "lock and load", "move it", "move it up", "move up", "move out", "ready up",
    "go go go", "clear", "clear out", "all clear", "sector clear", "in position", "i'm in position", "taking fire", "need backup",
    "enemy down", "target down", "contact", "hold position", "follow me", "cover me", "regroup", "fall back", "stick together",
    "i'm bringing the hostages out", "hostage secured", "i have the hostage", "bomb site clear", "planting", "defusing", "counter terrorists win",
    "terrorists win", "laying down fire", "for a fire", "smoke", "flashbang", "fire in the hole",
    # karakterlerin kendi replikleri ve tanımanın bozduğu halleri (gerçek maç kayıtlarından)
    "the bomb has been planted", "bob has been planted", "all has been planted", "the bomb has been defused", "all has been defused",
    "activated in the bulb", "i planted the bomb", "lay down smoke", "laying down smoke", "throw in a grenade", "throw in a flashbang",
    "throw in the flashback", "i throw a flashbang", "i'm doing a flashback", "there is a flashback", "tornado out", "in century out",
    "throw fire", "let's call my brother", "let's call", "we must win", "gear up", "create up", "turn it out", "carists win",
    "remember this is bandit country", "poison moves", "this is real life", "remember this isn't the killing house anymore",
    "remove any doubts in your head", "it's us or them", "these fellas are gonna regret waking up this morning",
    "these boys have got a ball in arsenal", "and they don't mind using it", "open my box", "full box",
)
_ADDRESS = re.compile(r"\b(?:son|boys|team|my brother|brothers|fellas|squad|everyone|now)\b", re.I)


def _is_radio_clause(clause: str) -> bool:
    c = " ".join(_ADDRESS.sub(" ", clause.lower()).split())
    if not c:
        return True
    # tek kelimede yaklaşık eşleme yapılmaz ("smoke" ~ "spoke")
    need = 1.0 if " " not in c else 0.82
    return any(difflib.SequenceMatcher(None, c, r).ratio() >= need for r in _RADIO_LINES)


def is_game_radio(text: str) -> bool:
    """Cümlenin yarısından fazlası bilinen telsiz kalıbıysa oyunun kendi sesidir."""
    clauses = [c.strip() for c in re.split(r"[.,!?;]+", text or "") if c.strip()]
    total = sum(len(c.split()) for c in clauses)
    if clauses and sum(len(c.split()) for c in clauses if _is_radio_clause(c)) >= 0.75 * total:
        return True
    t = re.sub(r"[^\w' -]+", " ", (text or "")).strip()
    if not t:
        return False
    left = " ".join(_RADIO.sub(" ", t).split())
    return len(left.split()) < 0.5 * len(t.split())


def looks_like_echo(text: str, recent_bot_lines: List[str]) -> bool:
    """Botun kendi söylediği cümle kulaklıktan geri duyulduysa cevaplama."""
    def words(s: str) -> set:
        return set(re.findall(r"\w+", (s or "").replace("İ", "i").lower()))   # noktalama eşleşmeyi bozmasın

    t = words(text)
    if not t:
        return True
    for line in recent_bot_lines:
        b = words(line)
        if b and len(t & b) / max(1, min(len(t), len(b))) >= 0.6:
            return True
    return False
