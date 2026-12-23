"""Maç geçmişi: her maç diske kaydedilir; son maçlar, harita bazında istatistik ve trend hesaplanır.

Maç sürerken her el sonunda kayıt güncellenir (status "incomplete"), böylece oyundan erken çıkılsa,
uygulama kapansa ya da çökse bile maç kaybolmaz. Maç bitince (gameover) kayıt "finished" olur.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

KEEP = 200
_lock = threading.Lock()
_FIELDS = ("map", "map_id", "mode", "side", "score_us", "score_them", "result", "kills", "assists", "deaths", "kd",
           "adr", "hs", "hs_pct", "mvps", "score", "rounds", "rounds_total", "joined_late", "rounds_won", "mvp_rounds", "longest_streak",
           "best_round", "moments", "minutes", "chat_in", "chat_replied", "voice_in", "voice_replied",
           "teammates", "friends", "talked_to", "timeline")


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


def _write(items: List[Dict[str, Any]]) -> None:
    tmp = _path().with_suffix(".tmp")
    tmp.write_text(json.dumps(items[-KEEP:], ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_path())


def save(summary: Dict[str, Any], when: Optional[float] = None, match_id: str = "", status: str = "finished") -> None:
    """Maç kaydını ekler ya da (aynı match_id varsa) günceller. Hiç el oynanmadıysa kaydetmez.

    status: "finished" maç bitti · "incomplete" sürüyor / yarıda bırakıldı (sonuç sayılmaz).
    """
    if not summary or not summary.get("rounds"):
        return
    entry = {k: summary.get(k) for k in _FIELDS if k in summary}
    entry["status"] = status
    if status != "finished":
        entry["result"] = None  # yarım maç kazanma oranına girmez
    entry["id"] = match_id or f"m{uuid.uuid4().hex[:12]}"  # kimliksiz kayıt her zaman yeni maç
    with _lock:
        items = load()
        old = next((i for i in items if i.get("id") == entry["id"]), None)
        entry["date"] = (old or {}).get("date") or time.strftime("%Y-%m-%d %H:%M", time.localtime(
            (when or time.time()) - 60 * float(summary.get("minutes") or 0)))
        entry["ended"] = time.strftime("%Y-%m-%d %H:%M", time.localtime(when or time.time()))
        if old is not None:
            items[items.index(old)] = entry
        else:
            items.append(entry)
        _write(items)


def forget_person(name: str = "") -> None:
    """Unutulan kişinin (boşsa herkesin) adı eski maç kayıtlarında da kalmaz."""
    import player_names
    gone = player_names.key(name)
    with _lock:
        items = load()
        for i in items:
            for f in ("teammates", "friends", "talked_to"):
                if i.get(f):
                    i[f] = [n for n in i[f] if name and player_names.key(n) != gone]
        if items:
            _write(items)


def clear() -> int:
    with _lock:
        n = len(load())
        _write([])
        return n


def delete(match_id: str) -> bool:
    """Kimliği verilen tek maç kaydını siler; bulunduysa True."""
    if not match_id:
        return False
    with _lock:
        items = load()
        kept = [i for i in items if i.get("id") != match_id]
        if len(kept) == len(items):
            return False
        _write(kept)
        return True


def _avg(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    if not items:
        return {"matches": 0}
    k = sum(i.get("kills") or 0 for i in items)
    d = sum(i.get("deaths") or 0 for i in items)
    adrs = [i["adr"] for i in items if i.get("adr")]  # eski kayıtlardaki sahte 0'lar ortalamayı bozmasın
    hs = [i["hs_pct"] for i in items if i.get("hs_pct") is not None]
    decided = [i for i in items if i.get("result") in ("win", "loss")]
    return {
        "matches": len(items),
        "kd": round(k / max(1, d), 2),
        "adr": round(sum(adrs) / len(adrs)) if adrs else None,
        "hs_pct": round(sum(hs) / len(hs)) if hs else None,
        "winrate": round(100 * sum(1 for i in decided if i["result"] == "win") / len(decided)) if decided else None,
        "wins": sum(1 for i in decided if i["result"] == "win"),
        "losses": sum(1 for i in decided if i["result"] == "loss"),
    }


def _streak(items: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Bitmiş maçlardaki güncel seri: {"kind": "win"/"loss", "n": 3}."""
    kind, n = "", 0
    for i in reversed([x for x in items if x.get("result") in ("win", "loss")]):
        if not kind:
            kind = i["result"]
        if i["result"] != kind:
            break
        n += 1
    return {"kind": kind, "n": n}


def stats(limit: int = 10) -> Dict[str, Any]:
    items = load()
    recent, prev = items[-5:], items[-10:-5]
    a_recent, a_prev = _avg(recent), _avg(prev)
    trend = {}
    if prev:
        for key in ("kd", "adr", "winrate"):
            if a_recent.get(key) is not None and a_prev.get(key) is not None:
                trend[key] = round(a_recent[key] - a_prev[key], 2)
    by_map: Dict[str, Dict[str, Any]] = {}
    for m in {i.get("map") or "?" for i in items}:
        by_map[m] = _avg([i for i in items if (i.get("map") or "?") == m])
    best = max(items, key=lambda i: (i.get("kd") or 0, i.get("adr") or 0), default=None)
    return {"matches": list(reversed(items[-limit:])), "overall": _avg(items), "last5": a_recent,
            "prev5": a_prev, "trend": trend, "by_map": by_map, "streak": _streak(items),
            "best": best, "total": len(items)}


def text(lang: str = "tr", limit: int = 8) -> str:
    s = stats(limit)
    if not s["matches"]:
        return {"en": "📈 No matches recorded yet. Matches are saved every round.",
                "ru": "📈 Матчей пока нет. Матч сохраняется каждый раунд."}.get(
            lang, "📈 Henüz kayıtlı maç yok. Maç her el sonunda otomatik kaydedilir.")
    res = {"tr": {"win": "G", "loss": "M", "draw": "B"}, "en": {"win": "W", "loss": "L", "draw": "D"},
           "ru": {"win": "П", "loss": "П-", "draw": "Н"}}.get(lang, {})
    L = {"tr": ("📈 Maç geçmişi", "yarım", "Ortalama", "Haritalar", "Seri", "galibiyet", "mağlubiyet", "En iyi maç",
                "Son 5 / önceki 5", "Kazanma", "ekip"),
         "en": ("📈 Match history", "unfinished", "Average", "Maps", "Streak", "wins", "losses", "Best match",
                "Last 5 vs previous 5", "Winrate", "squad"),
         "ru": ("📈 История матчей", "не доигран", "Среднее", "Карты", "Серия", "побед", "поражений", "Лучший матч",
                "Посл. 5 к пред. 5", "Винрейт", "пати")}.get(lang) or ()
    if not L:
        L = ("📈 Maç geçmişi", "yarım", "Ortalama", "Haritalar", "Seri", "galibiyet", "mağlubiyet", "En iyi maç",
             "Son 5 / önceki 5", "Kazanma", "ekip")
    lines = [f"{L[0]} ({s['total']})"]
    for m in s["matches"]:
        score = f"{m['score_us']}-{m['score_them']}" if m.get("score_us") is not None else "—"
        tag = res.get(m.get("result") or "", "") if m.get("status", "finished") == "finished" else f"⏸ {L[1]}"
        hs = f" · HS %{m['hs_pct']}" if m.get("hs_pct") is not None else ""
        if m.get("joined_late"):
            hs += {"en": " · joined late", "ru": " · зашёл позже"}.get(lang, " · sonradan girdin")
        squad = f" · {L[10]}: {', '.join(m['friends'][:3])}" if m.get("friends") else ""
        lines.append(f"{(m.get('date') or '')[5:]} · {m.get('map') or '?'}{(' ' + m['side']) if m.get('side') else ''} · "
                     f"{score} {tag} · {m.get('kills', 0)}/{m.get('assists', 0) or 0}/{m.get('deaths', 0)} · "
                     f"ADR {m.get('adr') if m.get('adr') is not None else '—'}{hs}{squad}")
    o = s["overall"]
    lines.append(f"{L[2]} ({o['matches']}): K/D {o['kd']} · ADR {o['adr'] if o['adr'] is not None else '—'}"
                 + (f" · HS %{o['hs_pct']}" if o.get("hs_pct") is not None else "")
                 + (f" · %{o['winrate']} ({o['wins']}-{o['losses']})" if o.get("winrate") is not None else ""))
    maps = sorted(s["by_map"].items(), key=lambda kv: -kv[1]["matches"])[:5]
    if len(maps) > 1 or (maps and maps[0][1]["matches"] > 1):
        lines.append(f"{L[3]}: " + " · ".join(
            f"{name} {a['matches']}m K/D {a['kd']}" + (f" %{a['winrate']}" if a.get("winrate") is not None else "")
            for name, a in maps))
    st = s["streak"]
    if st["n"] >= 2:
        lines.append(f"{L[4]}: {st['n']} {L[5] if st['kind'] == 'win' else L[6]}")
    b = s["best"]
    if b and s["total"] > 2:
        lines.append(f"{L[7]}: {(b.get('date') or '')[5:]} {b.get('map') or '?'} · K/D {b.get('kd')} · ADR {b.get('adr')}")
    if s["trend"]:
        arrow = lambda v: "▲" if v > 0 else ("▼" if v < 0 else "■")  # noqa: E731
        parts = [f"{L[9] if k == 'winrate' else k.upper()} {arrow(v)} {v:+g}" for k, v in s["trend"].items()]
        lines.append(f"{L[8]}: " + " · ".join(parts))
    return "\n".join(lines)
