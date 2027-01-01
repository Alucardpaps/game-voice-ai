"""Maç sonu özet raporu: skor, K/A/D, ADR, MVP elleri, en iyi anlar, seri, iletişim."""
from __future__ import annotations

import time
from collections import Counter
from typing import Any, Dict, List, Optional

_MOMENT_LABELS = {
    "multi":          {"tr": "çoklu kill", "en": "multi-kill", "ru": "мульти-килл"},
    "onetap":         {"tr": "tek mermi kafa", "en": "one-tap", "ru": "ван-тап"},
    "sniper":         {"tr": "tek atış sniper", "en": "one-shot sniper", "ru": "снайпер с одного"},
    "efficient_kill": {"tr": "3 mermiden az kill", "en": "kill in ≤3 bullets", "ru": "килл за ≤3 пули"},
    "lowhp":          {"tr": "düşük canla kill", "en": "low-HP kill", "ru": "килл на лоу ХП"},
    "entry":          {"tr": "açılış killi", "en": "entry frag", "ru": "открывашка"},
    "headshot":       {"tr": "kafadan", "en": "headshot", "ru": "хедшот"},
}


class MatchReport:
    def __init__(self) -> None:
        self.start("")

    def start(self, map_name: str, mode: str = "") -> None:
        self.map = map_name
        self.mode = mode or ""
        self.started = time.time()
        self.match_id = f"{map_name or 'match'}@{int(self.started)}"
        self.side = ""                      # başladığımız taraf (T / CT)
        self.teammates: List[str] = []
        self.talked_to: List[str] = []
        self.rounds: List[Dict[str, Any]] = []
        self.moments: Counter = Counter()
        self.stats: Dict[str, int] = {}
        self.chat_in = 0
        self.chat_replied = 0
        self.voice_in = 0
        self.voice_replied = 0
        self.done = False

    # ---- veri toplama
    def note_stats(self, match_stats: Dict[str, Any]) -> None:
        if match_stats:
            self.stats = {k: int(match_stats.get(k, 0) or 0) for k in ("kills", "assists", "deaths", "mvps", "score")}

    def on_round(self, kills: int, dmg: int, won: Optional[bool], hs: int = 0, side: str = "") -> None:
        side = (side or "").upper()
        if side and not self.side:
            self.side = side
        self.rounds.append({"kills": int(kills or 0), "dmg": int(dmg or 0), "won": won, "hs": int(hs or 0),
                            "side": side})

    def note_teammates(self, names: List[str]) -> None:
        for n in names:
            n = (n or "").strip()
            if n and n not in self.teammates and len(self.teammates) < 10:
                self.teammates.append(n)

    def note_person(self, name: str) -> None:
        name = (name or "").strip()
        if name and name not in self.talked_to and len(self.talked_to) < 20:
            self.talked_to.append(name)

    def add_moment(self, kind: Optional[str]) -> None:
        if kind:
            self.moments[kind] += 1

    def note_chat(self, replied: bool) -> None:
        self.chat_in += 1
        self.chat_replied += int(bool(replied))

    def note_voice(self, replied: bool) -> None:
        self.voice_in += 1
        self.voice_replied += int(bool(replied))

    # ---- rapor
    def build(self, lang: str = "tr", score_us: Optional[int] = None, score_them: Optional[int] = None,
              map_label: str = "") -> Dict[str, Any]:
        lang = lang if lang in ("tr", "en", "ru") else "tr"
        n = len(self.rounds)
        dmg = sum(r["dmg"] for r in self.rounds)
        # Hasar verisi hiç gelmediyse (0) ADR "bilinmiyor" sayılır; sahte 0 kaydedilmez
        adr = round(dmg / n) if n and (dmg or not self.stats.get("kills")) else None
        mvp_rounds = sum(1 for r in self.rounds if r["kills"] >= 2 or r["dmg"] >= 200)
        best = max(self.rounds, key=lambda r: (r["kills"], r["dmg"]), default=None)
        streak = cur = 0
        for r in self.rounds:
            cur = cur + 1 if r["kills"] > 0 else 0
            streak = max(streak, cur)
        k, a, d = (self.stats.get(x, 0) for x in ("kills", "assists", "deaths"))
        result = None
        if score_us is not None and score_them is not None:
            result = "win" if score_us > score_them else ("loss" if score_us < score_them else "draw")
        moments = [(_MOMENT_LABELS.get(m, {}).get(lang, m), c) for m, c in self.moments.most_common()]
        hs = sum(r.get("hs", 0) for r in self.rounds)
        seen_k = sum(r["kills"] for r in self.rounds)
        # el akışı: K=kill sayısı, W/L/-=sonuç, taraf — ör. "T:2W" (kısa, diskte az yer)
        timeline = [f"{r.get('side') or '?'}:{r['kills']}{'W' if r['won'] else ('L' if r['won'] is False else '-')}"
                    for r in self.rounds]
        data = {
            "map": map_label or self.map, "score_us": score_us, "score_them": score_them, "result": result,
            "kills": k, "assists": a, "deaths": d, "kd": round(k / max(1, d), 2), "adr": adr, "rounds": n,
            "mvp_rounds": mvp_rounds, "best_round": best, "longest_streak": streak, "moments": moments,
            "chat_in": self.chat_in, "chat_replied": self.chat_replied,
            "voice_in": self.voice_in, "voice_replied": self.voice_replied,
            "minutes": round((time.time() - self.started) / 60),
            "map_id": self.map, "mode": self.mode, "side": self.side, "hs": hs,
            # payda izlediğimiz ellerdeki kill: maça geç girince eski kill'ler oranı düşürmesin
            "hs_pct": round(100 * hs / seen_k) if seen_k else None, "mvps": self.stats.get("mvps", 0),
            "score": self.stats.get("score", 0), "rounds_won": sum(1 for r in self.rounds if r["won"]),
            # maça sonradan girildiyse skordaki el sayısı izlenenden fazladır
            "rounds_total": max(n, (score_us or 0) + (score_them or 0)),
            "joined_late": bool(score_us is not None and (score_us + (score_them or 0)) > n + 1),
            "teammates": list(self.teammates), "talked_to": list(self.talked_to), "timeline": timeline,
        }
        data["text"] = self._text(data, lang)
        data["spoken"] = self._spoken(data, lang)
        return data

    @staticmethod
    def _text(d: Dict[str, Any], lang: str) -> str:
        T = {
            "tr": ("Maç özeti", "Skor", "Kazandık", "Kaybettik", "Berabere", "K/A/Ö", "ADR", "El", "MVP eli",
                   "En iyi el", "kill", "hasar", "En uzun seri", "el", "Anlar", "İletişim", "yazılı mesaj", "sesli",
                   "cevaplandı"),
            "en": ("Match summary", "Score", "Win", "Loss", "Draw", "K/A/D", "ADR", "Rounds", "MVP rounds",
                   "Best round", "kills", "dmg", "Longest streak", "rounds", "Moments", "Comms", "text msgs", "voice",
                   "answered"),
            "ru": ("Итоги матча", "Счёт", "Победа", "Поражение", "Ничья", "У/П/С", "ADR", "Раунды", "MVP-раунды",
                   "Лучший раунд", "киллов", "урона", "Лучшая серия", "раундов", "Моменты", "Общение", "сообщений",
                   "голос", "отвечено"),
        }[lang]
        res = {"win": T[2], "loss": T[3], "draw": T[4]}.get(d["result"] or "", "")
        lines = [f"📊 {T[0]}" + (f" — {d['map']}" if d["map"] else "")]
        if d["score_us"] is not None:
            lines.append(f"{T[1]}: {d['score_us']}-{d['score_them']}" + (f" ({res})" if res else ""))
        lines.append(f"{T[5]}: {d['kills']}/{d['assists']}/{d['deaths']} (K/D {d['kd']})"
                     + (f" · {T[6]} {d['adr']}" if d["adr"] is not None else ""))
        if d["rounds"]:
            lines.append(f"{T[7]}: {d['rounds']} · {T[8]}: {d['mvps']}")
        if d["best_round"] and d["best_round"]["kills"]:
            lines.append(f"{T[9]}: {d['best_round']['kills']} {T[10]}, {d['best_round']['dmg']} {T[11]}")
        if d["longest_streak"] >= 2:
            lines.append(f"{T[12]}: {d['longest_streak']} {T[13]}")
        if d["moments"]:
            lines.append(f"{T[14]}: " + ", ".join(f"{c}× {m}" for m, c in d["moments"]))
        if d["chat_in"] or d["voice_in"]:
            lines.append(f"{T[15]}: {d['chat_in']} {T[16]} ({d['chat_replied']} {T[18]}), "
                         f"{d['voice_in']} {T[17]} ({d['voice_replied']} {T[18]})")
        return "\n".join(lines)

    @staticmethod
    def _spoken(d: Dict[str, Any], lang: str) -> str:
        adr = f", ADR {d['adr']}" if d["adr"] is not None else ""
        top = d["moments"][0] if d["moments"] else None
        if lang == "en":
            kw = "kill" if d["kills"] == 1 else "kills"
            dw = "death" if d["deaths"] == 1 else "deaths"
            s = f"Match over: {d['kills']} {kw}, {d['deaths']} {dw}{adr}."
            return s + (f" {top[1]} {top[0]}." if top else "")
        if lang == "ru":
            s = f"Матч окончен: {d['kills']} убийств, {d['deaths']} смертей{adr}."
            return s + (f" {top[1]} раз {top[0]}." if top else "")
        s = f"Maç bitti: {d['kills']} kill, {d['deaths']} ölüm{adr}."
        return s + (f" {top[1]} kez {top[0]}." if top else "")
