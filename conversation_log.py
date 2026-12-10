"""Konuşma arşivi ve tepkilerden öğrenme.

- conversations/YYYY-AA.jsonl: gelen her söz ve botun cevabı (kim, kanal, dil, niyet, tavır, cevabın havası).
- reply_learning.json: karşıdakinin cevabımıza tepkisine göre hangi "hava"nın tuttuğu ve hangi cevapların
  ters teptiği. Tutan havalar daha sık seçilir, ters tepen cevaplar bir daha kullanılmaz.
Hepsi yalnızca bu bilgisayarda kalır; panelden "herkesi unut" denince silinir.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

REACTION_WINDOW = 45.0   # cevabımızdan sonra bu kadar saniye içindeki söz tepki sayılır
MAX_BAD = 60
KEEP_MONTHS = 6

_BAD = re.compile(r"(?<!\w)(ne diyo\w*|ne alaka|anlamad[ıi]m|saçmalama|sacmalama|what\?|wdym|huh|nonsense|"
                  r"bot(?: musun)?|yapay zeka|\bai\b|chatgpt|бот|нейросеть|чего\?|что\?|че\?|не понял)(?!\w)", re.I)
_lock = threading.RLock()


class ConversationLog:
    def __init__(self, root: Optional[Path] = None) -> None:
        self._root = root
        self._learn: Optional[Dict[str, Any]] = None
        self._pending: Dict[str, Dict[str, Any]] = {}   # kişi -> tepki beklenen son cevabımız

    def root(self) -> Path:
        if self._root:
            return self._root
        from paths import app_dir
        return app_dir()

    # ---- arşiv
    def _append(self, rec: Dict[str, Any]) -> None:
        d = self.root() / "conversations"
        try:
            d.mkdir(exist_ok=True)
            f = d / f"{time.strftime('%Y-%m')}.jsonl"
            new_month = not f.exists()
            with f.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if new_month:
                for old in sorted(d.glob("*.jsonl"))[:-KEEP_MONTHS]:
                    old.unlink(missing_ok=True)
        except OSError as e:
            print(f"[!] Konuşma kaydı yazılamadı: {e}")

    def heard(self, who: str, text: str, **info: Any) -> Optional[str]:
        """Gelen söz. Az önceki cevabımıza tepkiyse "good" / "bad" döndürür ve öğrenir."""
        with _lock:
            reaction = self._react(who, text, info.get("intent", ""))
            self._append({"t": int(time.time()), "who": who, "text": text, **{k: v for k, v in info.items() if v},
                          **({"reaction": reaction} if reaction else {})})
            return reaction

    def said(self, who: str, reply: str, angle: str = "", **info: Any) -> None:
        with _lock:
            self._append({"t": int(time.time()), "who": "ben", "to": who, "text": reply, "angle": angle,
                          **{k: v for k, v in info.items() if v}})
            self._pending[who.strip().lower()] = {"t": time.time(), "reply": reply, "angle": angle}

    # ---- öğrenme
    def learned(self) -> Dict[str, Any]:
        if self._learn is None:
            try:
                self._learn = json.loads((self.root() / "reply_learning.json").read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._learn = {}
            self._learn.setdefault("angles", {})
            self._learn.setdefault("bad", [])
        return self._learn

    def _save(self) -> None:
        try:
            p = self.root() / "reply_learning.json"
            tmp = p.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._learn, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(p)
        except OSError as e:
            print(f"[!] Öğrenme kaydı yazılamadı: {e}")

    def _react(self, who: str, text: str, intent: str) -> Optional[str]:
        last = self._pending.pop(who.strip().lower(), None)
        if not last or time.time() - last["t"] > REACTION_WINDOW:
            return None
        import attitude
        if _BAD.search(text):
            result = "bad"
        elif intent in ("praise", "thanks") or attitude._LAUGH.search(text):
            result = "good"
        else:
            return None
        data = self.learned()
        if last["angle"]:
            st = data["angles"].setdefault(last["angle"], {"good": 0, "bad": 0})
            st[result] += 1
        if result == "bad" and last["reply"] not in data["bad"]:
            data["bad"] = (data["bad"] + [last["reply"]])[-MAX_BAD:]
        self._save()
        print(f"[Öğrenme] '{last['reply']}' -> {result} ({text})")
        return result

    def angle_weight(self, angle: str) -> float:
        """Havanın tutma oranı (0.15-0.95 arası). Hiç denenmemişse 0.5: yeni havalar da şans bulur."""
        st = self.learned()["angles"].get(angle) or {}
        good, bad = st.get("good", 0), st.get("bad", 0)
        return max(0.15, min(0.95, (good + 1) / (good + bad + 2)))

    def bad_replies(self) -> List[str]:
        return list(self.learned()["bad"])

    def stats(self) -> Dict[str, Any]:
        n = 0
        for f in (self.root() / "conversations").glob("*.jsonl"):
            try:
                with f.open(encoding="utf-8") as fh:
                    n += sum(1 for _ in fh)
            except OSError:
                pass
        data = self.learned()
        ranked = sorted(data["angles"].items(), key=lambda kv: -self.angle_weight(kv[0]))
        return {"lines": n, "angles": [{"angle": a, **s} for a, s in ranked], "bad": len(data["bad"])}

    def forget(self) -> None:
        with _lock:
            for f in (self.root() / "conversations").glob("*.jsonl"):
                f.unlink(missing_ok=True)
            self._learn = {"angles": {}, "bad": []}
            self._pending.clear()
            self._save()


log = ConversationLog()
