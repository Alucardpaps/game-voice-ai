"""CS2 oyun sesinden (WASAPI loopback) ayak sesi algılama.

İlke: EMİN DEĞİLSE SUS. Bu modül yalnızca kaba bilgi üretir:
- yön: stereo L/R enerji farkından "solda" / "sağda" / "önde-arkada (belirsiz)"
- mesafe: yalnızca ses çok yüksekse "yakın"; aksi halde mesafe söylenmez
Konum / bölge adı ASLA uydurulmaz.

Yapı:
- `FootstepDetector` saf numpy'dir; ses kaynağından bağımsızdır (testler WAV ile besler).
- `LoopbackCapture` pyaudiowpatch ile varsayılan çıkış aygıtının (kulaklık) loopback'ini açar.

Tüm eşikler `config.json` içindeki `footstep_*` anahtarlarıyla ayarlanabilir (bkz. DEFAULTS).
Eşikler gerçek oyunda kalibre EDİLMEDİ; sentetik sinyalle test edildi. Oyunda
`/api/footsteps/debug` çıktısına bakarak ayarlayın.
"""
from __future__ import annotations

import collections
import threading
import time
from typing import Any, Callable, Deque, Dict, List, Optional

import numpy as np

# config.json anahtarı -> varsayılan. config.DEFAULT_CONFIG bunları içerir.
DEFAULTS: Dict[str, Any] = {
    "footstep_band_hz": [100.0, 2000.0],     # ayak sesi bandı
    "footstep_hf_hz": 4000.0,                # bunun üstü "yüksek frekans" (silah/kırılma)
    "footstep_onset_ratio": 4.0,             # bant enerjisi gürültü tabanının kaç katı olursa darbe başlar (~+6 dB RMS)
    "footstep_min_dbfs": -60.0,              # bundan sessiz darbeler yok sayılır (bant RMS, dBFS)
    "footstep_gun_dbfs": -8.0,               # tepe genliği bunu aşarsa silah/patlama say
    "footstep_gun_hf_ratio": 1.2,            # HF enerjisi / bant enerjisi bunu aşarsa geniş bant (silah) say
    "footstep_max_transient": 0.12,          # darbe en fazla bu kadar sn sürebilir
    "footstep_min_flatness": 0.15,           # spektral düzlük (gürültümsü); düşükse konuşma/müzik (tonal)
    "footstep_step_interval": [0.25, 0.45],  # ardışık adımlar arası sn
    "footstep_min_steps": 3,                 # ritmik dizide en az kaç darbe
    "footstep_lr_threshold": 0.25,           # (L-R)/(L+R) bunu aşarsa sol/sağ, yoksa belirsiz
    "footstep_near_dbfs": -18.0,             # ortalama darbe tepe seviyesi bunu aşarsa "yakın"
    "footstep_cooldown": 8.0,                # aynı yön için tekrar yazma bekleme sn
    "footstep_round_cap": 4,                 # el başına en fazla info
    "footstep_own_move_hold": 0.8,           # GSI konumumuz değiştikten sonra bu kadar sn sus
    "footstep_tts_tail": 0.4,                # bot konuşması bittikten sonra bu kadar sn sus
    "footstep_radar_fresh": 2.0,             # radar bu kadar sn içinde düşman gördüyse sus
    "footstep_voice": False,                 # infoyu mikrofondan da söyle
    "footstep_device_name": None,            # loopback aygıt adı (parça eşleşme); None = varsayılan çıkış
}

# Sanal mikrofon / TTS kabloları: bunları ASLA dinleme (kendi sesimizi duyarız)
VIRTUAL_DEVICE_HINTS = ("voicemod", "cable", "voicemeeter", "vb-audio", "virtual")

FRAME_SEC = 0.02  # analiz çerçevesi (20 ms)


def _cfg(cfg: Optional[Dict[str, Any]], key: str) -> Any:
    if cfg and cfg.get(key) is not None:
        return cfg[key]
    return DEFAULTS[key]


def _db(x: float) -> float:
    return float(20.0 * np.log10(max(x, 1e-9)))


class FootstepDetector:
    """Darbe (transient) bulucu + ritim doğrulayıcı.

    `process(block, now, suppress=None)` stereo float32 blok alır (N x 2, -1..1).
    Dönen liste: doğrulanmış ayak sesi DİZİLERİ (her biri bir info adayı).
    Her darbe ve her karar `self.events` halkasına (debug) yazılır.
    """

    def __init__(self, sample_rate: int, cfg: Optional[Dict[str, Any]] = None, history: int = 400):
        self.sr = int(sample_rate)
        self.frame = max(64, int(round(self.sr * FRAME_SEC)))
        self.window = np.hanning(self.frame).astype(np.float32)
        self.freqs = np.fft.rfftfreq(self.frame, 1.0 / self.sr)
        self.events: Deque[Dict[str, Any]] = collections.deque(maxlen=history)
        self._lock = threading.Lock()
        self.update_config(cfg)
        self.reset()

    # ------------------------------------------------------------------ ayarlar
    def update_config(self, cfg: Optional[Dict[str, Any]]):
        self.cfg = {k: _cfg(cfg, k) for k in DEFAULTS}
        lo, hi = self.cfg["footstep_band_hz"]
        self.band_mask = (self.freqs >= float(lo)) & (self.freqs <= float(hi))
        self.hf_mask = self.freqs >= float(self.cfg["footstep_hf_hz"])

    def reset(self):
        self._buf = np.zeros((0, 2), dtype=np.float32)
        self._t = 0.0                 # akış zamanı (sn), örnek sayısından
        self._floor: Optional[float] = None
        self._ev: Optional[Dict[str, Any]] = None
        self._chain: List[Dict[str, Any]] = []
        self.noise_floor_dbfs = -120.0

    # ------------------------------------------------------------------ debug
    def _log(self, kind: str, **kw):
        item = {"t": round(time.time(), 3), "kind": kind}
        item.update(kw)
        with self._lock:
            self.events.append(item)

    def recent_events(self, seconds: float = 30.0) -> List[Dict[str, Any]]:
        cut = time.time() - float(seconds)
        with self._lock:
            return [dict(e) for e in self.events if e["t"] >= cut]

    # ------------------------------------------------------------------ analiz
    def _frame_features(self, fr: np.ndarray) -> Dict[str, float]:
        L = np.fft.rfft(fr[:, 0] * self.window)
        R = np.fft.rfft(fr[:, 1] * self.window)
        pL, pR = np.abs(L) ** 2, np.abs(R) ** 2
        pM = 0.5 * (pL + pR)
        n = float(self.frame)
        band = pM[self.band_mask]
        e_band = float(band.sum()) / n
        e_hf = float(pM[self.hf_mask].sum()) / n
        eL = float(pL[self.band_mask].sum()) / n
        eR = float(pR[self.band_mask].sum()) / n
        if band.size and band.mean() > 0:
            flat = float(np.exp(np.mean(np.log(band + 1e-20))) / band.mean())
        else:
            flat = 0.0
        return {
            "e_band": e_band, "e_hf": e_hf, "eL": eL, "eR": eR, "flat": flat,
            "peak": float(np.max(np.abs(fr))) if fr.size else 0.0,
        }

    def _band_rms(self, e: float) -> float:
        # Hann penceresi enerjisini kabaca normalize et: sinüs RMS ~ sqrt(2*e/(n*0.375)).
        return float(np.sqrt(max(e, 0.0) * 2.0 / (self.frame * 0.375)))

    def process(self, block: np.ndarray, now: Optional[float] = None,
                suppress: Optional[str] = None) -> List[Dict[str, Any]]:
        """Blok işle. `suppress` verilirse (ör. "tts", "own_move") bu sırada biten darbeler
        o nedenle elenir ve ritim zinciri sıfırlanır."""
        if block is None or len(block) == 0:
            return []
        b = np.asarray(block, dtype=np.float32)
        if b.ndim == 1:
            b = np.stack([b, b], axis=1)
        elif b.shape[1] == 1:
            b = np.repeat(b, 2, axis=1)
        elif b.shape[1] > 2:
            b = b[:, :2]
        self._buf = np.concatenate([self._buf, b]) if self._buf.size else b
        out: List[Dict[str, Any]] = []
        while len(self._buf) >= self.frame:
            fr = self._buf[: self.frame]
            self._buf = self._buf[self.frame:]
            res = self._step(self._frame_features(fr), suppress)
            if res:
                out.append(res)
            self._t += self.frame / self.sr
        return out

    def _step(self, f: Dict[str, float], suppress: Optional[str]) -> Optional[Dict[str, Any]]:
        c = self.cfg
        e = f["e_band"]
        if self._floor is None:
            self._floor = max(e, 1e-12)
        ratio = float(c["footstep_onset_ratio"])
        min_e = (10 ** (float(c["footstep_min_dbfs"]) / 20.0)) ** 2 * (self.frame * 0.375) / 2.0

        if self._ev is None:
            if e > self._floor * ratio and e > min_e:
                self._ev = {"start": self._t, "frames": 0, "eL": 0.0, "eR": 0.0, "e": 0.0,
                            "hf": 0.0, "peak": 0.0, "flat_sum": 0.0, "max_e": 0.0}
            else:
                # Gürültü tabanı: yavaş yükselir, hızlı düşer (darbeler tabanı şişirmesin)
                a = 0.02 if e > self._floor else 0.2
                self._floor = (1 - a) * self._floor + a * max(e, 1e-12)
                self.noise_floor_dbfs = round(_db(self._band_rms(self._floor)), 1)
                return None

        ev = self._ev
        ev["frames"] += 1
        ev["eL"] += f["eL"]
        ev["eR"] += f["eR"]
        ev["e"] += e
        ev["hf"] += f["e_hf"]
        ev["peak"] = max(ev["peak"], f["peak"])
        if e >= ev["max_e"]:
            ev["max_e"] = e
            ev["flat_onset"] = f["flat"]
        dur = ev["frames"] * self.frame / self.sr
        max_t = float(c["footstep_max_transient"])
        ended = e < self._floor * ratio * 0.5
        if not ended and dur <= max_t * 3:
            return None
        self._ev = None
        return self._finish(ev, dur, too_long=not ended, suppress=suppress)

    def _finish(self, ev: Dict[str, Any], dur: float, too_long: bool,
                suppress: Optional[str]) -> Optional[Dict[str, Any]]:
        c = self.cfg
        lr = (ev["eL"] - ev["eR"]) / max(ev["eL"] + ev["eR"], 1e-12)
        peak_db = _db(ev["peak"])
        hf_ratio = ev["hf"] / max(ev["e"], 1e-12)
        info = {
            "at": round(ev["start"], 3),
            "dur": round(dur, 3),
            "level_dbfs": round(peak_db, 1),
            "band_dbfs": round(_db(self._band_rms(ev["max_e"])), 1),
            "floor_dbfs": self.noise_floor_dbfs,
            "lr": round(float(lr), 3),
            "hf_ratio": round(float(hf_ratio), 2),
            "flatness": round(float(ev.get("flat_onset", 0.0)), 3),
        }
        reason = None
        if suppress:
            reason = suppress
        elif too_long or dur > float(c["footstep_max_transient"]):
            reason = "too_long"
        elif peak_db > float(c["footstep_gun_dbfs"]):
            reason = "gun_loud"
        elif hf_ratio > float(c["footstep_gun_hf_ratio"]):
            reason = "gun_broadband"
        elif info["flatness"] < float(c["footstep_min_flatness"]):
            reason = "tonal"
        if reason:
            if reason in ("tts", "own_move", "gun_loud", "gun_broadband"):
                self._chain.clear()  # bu sırada duyulanlar güvenilmez
            self._log("rejected", reason=reason, **info)
            return None
        self._log("transient", **info)
        return self._rhythm({**info, "peak": ev["peak"]})

    def _rhythm(self, tr: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        c = self.cfg
        lo, hi = (float(x) for x in c["footstep_step_interval"])
        need = int(c["footstep_min_steps"])
        if self._chain:
            gap = tr["at"] - self._chain[-1]["at"]
            if gap < 0.1:
                self._log("rejected", reason="echo", at=tr["at"], gap=round(gap, 3))
                return None  # yankı / çift darbe: zincirin parçası sayma
            if gap < lo:
                # Adımdan hızlı darbe dizisi (seri ateş, sekme, kırılma): zinciri boz
                self._log("rejected", reason="too_fast", at=tr["at"], gap=round(gap, 3))
                self._chain = []
                return None
            if gap > hi:
                if len(self._chain) > 1:
                    self._log("rejected", reason="no_rhythm", at=tr["at"], gap=round(gap, 3),
                              chain=len(self._chain))
                self._chain = []
        self._chain.append(tr)
        if len(self._chain) < need:
            return None

        chain, self._chain = self._chain, []
        lrs = np.array([t["lr"] for t in chain])
        thr = float(c["footstep_lr_threshold"])
        mean_lr = float(lrs.mean())
        # Yön yalnızca tüm adımlar aynı taraftaysa söylenir
        if mean_lr > thr and np.all(lrs > thr * 0.5):
            direction = "left"
        elif mean_lr < -thr and np.all(lrs < -thr * 0.5):
            direction = "right"
        else:
            direction = "unclear"
        peaks_db = [_db(t["peak"]) for t in chain]
        near = float(np.mean(peaks_db)) > float(c["footstep_near_dbfs"])
        det = {
            "direction": direction,
            "near": bool(near),
            "steps": len(chain),
            "lr": round(mean_lr, 3),
            "level_dbfs": round(float(np.mean(peaks_db)), 1),
            "intervals": [round(chain[i + 1]["at"] - chain[i]["at"], 3) for i in range(len(chain) - 1)],
        }
        self._log("detected", **det)
        return det

    def log_decision(self, det: Dict[str, Any], outcome: str, **kw):
        """Tracker'ın detection üzerindeki kararı (gönderildi / radar / cooldown ...)."""
        self._log("callout" if outcome == "sent" else "rejected",
                  reason=None if outcome == "sent" else outcome,
                  direction=det.get("direction"), near=det.get("near"), **kw)


_TEXTS = {
    "tr": {"left": "Ayak sesi solda", "right": "Ayak sesi sağda", "unclear": "Ayak sesi önde/arkada", "near": "yakın"},
    "en": {"left": "Steps left", "right": "Steps right", "unclear": "Steps front/back", "near": "close"},
    "ru": {"left": "Шаги слева", "right": "Шаги справа", "unclear": "Шаги спереди/сзади", "near": "близко"},
}


def format_callout(det: Dict[str, Any], lang: str = "tr") -> str:
    t = _TEXTS.get((lang or "tr").lower(), _TEXTS["en"])
    msg = t.get(det.get("direction", "unclear"), t["unclear"])
    if det.get("near"):
        msg = f"{msg}, {t['near']}"
    return msg


# ====================================================================== yakalama
class LoopbackCapture:
    """Varsayılan çıkış aygıtının (kulaklık) WASAPI loopback'i. Sanal kabloları reddeder."""

    def __init__(self, device_hint: Optional[str] = None, fallback_names: Optional[List[str]] = None):
        self.device_hint = (device_hint or "").strip().lower()
        self.fallback_names = [n.lower() for n in (fallback_names or []) if n]
        self.pa = None
        self.stream = None
        self.device_name = ""
        self.sample_rate = 48000
        self.channels = 2
        self._q: Deque[np.ndarray] = collections.deque(maxlen=200)
        self._cv = threading.Condition()

    @staticmethod
    def _is_virtual(name: str) -> bool:
        n = (name or "").lower()
        return any(h in n for h in VIRTUAL_DEVICE_HINTS)

    def _pick_device(self) -> Dict[str, Any]:
        import pyaudiowpatch as pyaudio
        loops = list(self.pa.get_loopback_device_info_generator())
        if self.device_hint:
            for d in loops:
                if self.device_hint in d["name"].lower():
                    return d
            raise RuntimeError(f"footstep_device_name '{self.device_hint}' loopback aygıtı bulunamadı")
        try:
            d = self.pa.get_default_wasapi_loopback()
            if d and not self._is_virtual(d["name"]):
                return d
        except Exception:
            pass
        # Varsayılan çıkış sanal kabloysa kulaklık aynası adını dene
        for name in self.fallback_names:
            for d in loops:
                if name[:20] in d["name"].lower() and not self._is_virtual(d["name"]):
                    return d
        raise RuntimeError("Varsayılan çıkış sanal kablo (Voicemod/CABLE); kulaklık loopback'i bulunamadı. "
                           "config.json footstep_device_name ile kulaklığı belirtin.")

    def open(self):
        import pyaudiowpatch as pyaudio
        self.pa = pyaudio.PyAudio()
        d = self._pick_device()
        self.device_name = d["name"]
        self.sample_rate = int(d["defaultSampleRate"])
        self.channels = max(1, min(2, int(d["maxInputChannels"]) or 2))

        def _cb(in_data, frame_count, time_info, status):
            a = np.frombuffer(in_data, dtype=np.float32).reshape(-1, self.channels)
            with self._cv:
                self._q.append(a.copy())
                self._cv.notify()
            return (None, pyaudio.paContinue)

        self.stream = self.pa.open(
            format=pyaudio.paFloat32, channels=self.channels, rate=self.sample_rate,
            input=True, input_device_index=d["index"],
            frames_per_buffer=int(self.sample_rate * 0.02), stream_callback=_cb,
        )
        self.stream.start_stream()

    def read(self, timeout: float = 0.5) -> Optional[np.ndarray]:
        """Birikmiş blokları birleştirip döndürür. Sessizlikte WASAPI loopback veri vermeyebilir -> None."""
        with self._cv:
            if not self._q:
                self._cv.wait(timeout)
            if not self._q:
                return None
            parts = list(self._q)
            self._q.clear()
        return np.concatenate(parts)

    def close(self):
        try:
            if self.stream:
                self.stream.stop_stream()
                self.stream.close()
        except Exception:
            pass
        try:
            if self.pa:
                self.pa.terminate()
        except Exception:
            pass
        self.stream = None
        self.pa = None
