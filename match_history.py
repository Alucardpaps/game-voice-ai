"""Maç geçmişi: her maç özeti diske kaydedilir; son maçlar ve trend hesaplanır."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

KEEP = 50
_lock = threading.Lock()
_FIELDS = ("map", "score_us", "score_them", "result", "kills", "assists", "deaths", "kd", "adr", "rounds",
           "mvp_rounds", "longest_streak", "moments", "minutes")


def _path() -> Path:
    from paths import app_dir
    return app_dir() / "match_history.json"


def load() -> List[Dict[str, Any]]:
    p = _path()
    if not p.exists():
        return []
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save(summary: Dict[str, Any], when: Optional[float] = None) -> None:
    """Maç özetini kaydeder (en fazla son 50 maç). Hiç el oynanmadıysa kaydetmez."""
    if not summary or not summary.get("rounds"):
        return
    entry = {k: summary.get(k) for k in _FIELDS}
    entry["date"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(when or time.time()))
    with _lock:
        items = load()
        items.append(entry)
        items = items[-KEEP:]
        tmp = _path().with_suffix(".tmp")
        tmp.write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(_path())


def _avg(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not items:
        return {"matches": 0}
    k = sum(i.get("kills") or 0 for i in items)
    d = sum(i.get("deaths") or 0 for i in items)
    adrs = [i["adr"] for i in items if i.get("adr") is not None]
    decided = [i for i in items if i.get("result") in ("win", "loss")]
    return {
        "matches": len(items),
        "kd": round(k / max(1, d), 2),
        "adr": round(sum(adrs) / len(adrs)) if adrs else None,
        "winrate": round(100 * sum(1 for i in decided if i["result"] == "win") / len(decided)) if decided else None,
    }


def stats(limit: int = 10) -> Dict[str, Any]:
    items = load()
    recent, prev = items[-5:], items[-10:-5]
    a_recent, a_prev = _avg(recent), _avg(prev)
    trend = {}
    if prev:
        for key in ("kd", "adr", "winrate"):
            if a_recent.get(key) is not None and a_prev.get(key) is not None:
                trend[key] = round(a_recent[key] - a_prev[key], 2)
    return {"matches": list(reversed(items[-limit:])), "overall": _avg(items), "last5": a_recent,
            "prev5": a_prev, "trend": trend}


def text(lang: str = "tr", limit: int = 8) -> str:
    s = stats(limit)
    if not s["matches"]:
        return {"en": "📈 No matches recorded yet. A summary is saved when a match ends.",
                "ru": "📈 Матчей пока нет. Итог сохраняется в конце матча."}.get(
            lang, "📈 Henüz kayıtlı maç yok. Maç bitince özet otomatik kaydedilir.")
    res = {"tr": {"win": "G", "loss": "M", "draw": "B"}, "en": {"win": "W", "loss": "L", "draw": "D"},
           "ru": {"win": "П", "loss": "П-", "draw": "Н"}}.get(lang, {})
    head = {"en": "📈 Match history", "ru": "📈 История матчей"}.get(lang, "📈 Maç geçmişi")
    lines = [head]
    for m in s["matches"]:
        score = f"{m['score_us']}-{m['score_them']}" if m.get("score_us") is not None else "—"
        lines.append(f"{m['date'][5:]} · {m.get('map') or '?'} · {score} {res.get(m.get('result') or '', '')} · "
                     f"{m.get('kills', 0)}/{m.get('deaths', 0)} · ADR {m.get('adr') if m.get('adr') is not None else '—'}")
    o = s["overall"]
    avg_l = {"en": "Average", "ru": "Среднее"}.get(lang, "Ortalama")
    lines.append(f"{avg_l} ({o['matches']}): K/D {o['kd']} · ADR {o['adr'] if o['adr'] is not None else '—'}"
                 + (f" · %{o['winrate']}" if o.get("winrate") is not None else ""))
    if s["trend"]:
        arrow = lambda v: "▲" if v > 0 else ("▼" if v < 0 else "■")  # noqa: E731
        tl = {"en": "Last 5 vs previous 5", "ru": "Посл. 5 к пред. 5"}.get(lang, "Son 5 / önceki 5")
        parts = [f"{k.upper().replace('WINRATE', 'Kazanma')} {arrow(v)} {v:+g}" for k, v in s["trend"].items()]
        lines.append(f"{tl}: " + " · ".join(parts))
    return "\n".join(lines)
