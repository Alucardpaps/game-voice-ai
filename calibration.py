"""Kalibrasyon kaydı: gerçek maçta ölçüm toplar, eşikleri gerçek veriye göre ayarlamak için.

Panelde "🧪 Kalibrasyon kaydı" açıkken (config: calibration_record) olaylar
<ayar klasörü>/calibration/kalibrasyon-YYYYMMDD-HHMM.jsonl dosyasına satır satır yazılır:
  radar        — radarın gördüğü noktalar (mesafe birimi, radar içi konum, yön, etiket, tahmini dünya konumu)
  gsi_enemies  — GSI'ın verdiği GERÇEK düşman konumları (yalnızca ölü/izleyiciyken gelir) + kendi konumumuz
  voice        — takım sesi/Discord parçası: süre, yazıya çevrilen metin, tür, cevap verildi mi
  chat         — yazılı mesaj: kanal, tür, cevap şekli
  emit         — botun söylediği/yazdığı her şey (etiket, metin, ses/yazı)
Ses kaydı TUTULMAZ; yalnızca ölçümler ve metin. Dosya 20 MB'ı aşınca yenisine geçilir.
"""
from __future__ import annotations

import json
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any, Dict, List, Optional

MAX_BYTES = 20 * 1024 * 1024
_THROTTLE = {"radar": 0.5, "gsi_enemies": 1.0}


class CalibrationRecorder:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._enabled = False
        self._cfg_ts = 0.0
        self._file: Optional[Path] = None
        self._last: Dict[str, float] = {}
        self.counts: Counter = Counter()

    def _dir(self) -> Path:
        from paths import app_dir
        d = app_dir() / "calibration"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def enabled(self) -> bool:
        now = time.time()
        if now - self._cfg_ts > 2.0:
            self._cfg_ts = now
            try:
                from config import load_config
                on = bool(load_config().get("calibration_record", False))
            except Exception:
                on = False
            if on and not self._enabled:
                self._file = self._dir() / time.strftime("kalibrasyon-%Y%m%d-%H%M.jsonl")
                self.counts.clear()
            self._enabled = on
        return self._enabled

    def log(self, kind: str, **data: Any) -> None:
        if not self.enabled():
            return
        now = time.time()
        gap = _THROTTLE.get(kind)
        if gap and now - self._last.get(kind, 0.0) < gap:
            return
        self._last[kind] = now
        rec = {"t": round(now, 2), "kind": kind, **data}
        try:
            with self._lock:
                if self._file is None:
                    self._file = self._dir() / time.strftime("kalibrasyon-%Y%m%d-%H%M.jsonl")
                if self._file.exists() and self._file.stat().st_size > MAX_BYTES:
                    self._file = self._dir() / time.strftime("kalibrasyon-%Y%m%d-%H%M%S.jsonl")
                with open(self._file, "a", encoding="utf-8") as f:
                    f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
                self.counts[kind] += 1
        except Exception as e:
            print(f"[!] Kalibrasyon kaydı yazılamadı: {e}")

    def status(self) -> Dict[str, Any]:
        return {"enabled": self.enabled(), "file": str(self._file) if self._file else "", "counts": dict(self.counts)}


recorder = CalibrationRecorder()


# ---------------------------------------------------------------- özet
def _read(path: Path) -> List[Dict[str, Any]]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def summarize(path: Optional[Path] = None) -> Dict[str, Any]:
    """Son (ya da verilen) kayıt dosyasının özeti: eşik ayarı için gereken sayılar."""
    if path is None:
        files = sorted(recorder._dir().glob("kalibrasyon-*.jsonl"), key=lambda p: p.stat().st_mtime)
        if not files:
            return {"file": "", "note": "Henüz kayıt yok. Paneldeki 🧪 Kalibrasyon kaydı'nı açıp bir maç oynayın."}
        path = files[-1]
    rows = _read(path)
    by = defaultdict(list)
    for r in rows:
        by[r.get("kind")].append(r)

    def pct(vals, q):
        if not vals:
            return None
        v = sorted(vals)
        return v[min(len(v) - 1, int(q * (len(v) - 1)))]

    radar_d = [e.get("dist_units") for r in by["radar"] for e in r.get("enemies", []) if e.get("dist_units") is not None]
    labels = Counter(e.get("dist_label") for r in by["radar"] for e in r.get("enemies", []))
    voice = by["voice"]
    emits = by["emit"]
    span = (rows[-1]["t"] - rows[0]["t"]) / 60 if len(rows) > 1 else 0
    return {
        "file": str(path),
        "minutes": round(span, 1),
        "radar": {"scans_with_enemy": len(by["radar"]), "dist_units_p10_p50_p90": [pct(radar_d, q) for q in (0.1, 0.5, 0.9)],
                  "labels": dict(labels)},
        "gsi_truth_samples": len(by["gsi_enemies"]),
        "voice": {"segments": len(voice),
                  "transcribed": sum(1 for v in voice if v.get("text")),
                  "replied": sum(1 for v in voice if v.get("replied")),
                  "seconds_p50": pct([v.get("seconds", 0) for v in voice], 0.5),
                  "by_source": dict(Counter(v.get("src") for v in voice)),
                  "intents": dict(Counter(v.get("intent") for v in voice if v.get("intent")))},
        "chat": {"messages": len(by["chat"]), "intents": dict(Counter(c.get("intent") for c in by["chat"])),
                 "modes": dict(Counter(c.get("mode") for c in by["chat"]))},
        "bot_output": {"total": len(emits), "per_minute": round(len(emits) / span, 1) if span else None,
                       "by_label": dict(Counter(e.get("label") for e in emits).most_common(12))},
    }
