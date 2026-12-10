"""Oyuncu hafızası: kimlerle, hangi haritada, ne konuşuldu — maçlar arası kalıcı.

<ayar klasörü>/people.json içinde oyuncu başına:
  name, first_seen, last_seen, matches (gördüğümüz maç sayısı), maps, last_match,
  lines (son 20 satır: kim, metin, harita, kanal, zaman), team/enemy sayacı, greeted_match.
Bu hafıza AI cevaplarına bağlam olarak verilir ve önceki bir maçtan tanınan oyuncuya maç başına
bir kez selam verilir. Yalnızca bu bilgisayarda tutulur; panelden silinebilir.
"""
from __future__ import annotations

import json
import random
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any, Deque, Dict, List, Optional, Tuple

import attitude
from conversation_log import log as convo_log

MAX_PEOPLE = 500
MAX_LINES = 20
AUTO_FRIEND_MATCHES = 3   # aynı takımda bu kadar farklı maç = otomatik ekip arkadaşı
_lock = threading.RLock()


def _k(name: str) -> str:
    return " ".join((name or "").strip().lower().split())


class PeopleMemory:
    def __init__(self, path: Optional[Path] = None) -> None:
        self._path = path
        self._data: Optional[Dict[str, Dict[str, Any]]] = None
        self._dirty = False
        self._last_save = 0.0
        self.match_id = f"@{int(time.time())}"   # harita bilinene kadar: bu oturum bir maç sayılır
        self.match_map = ""
        self.match_convo: Deque[Tuple[str, str]] = deque(maxlen=12)   # bu maçtaki konuşma akışı

    # ---- depolama
    def path(self) -> Path:
        if self._path:
            return self._path
        from paths import app_dir
        return app_dir() / "people.json"

    def _load(self) -> Dict[str, Dict[str, Any]]:
        if self._data is None:
            try:
                self._data = json.loads(self.path().read_text(encoding="utf-8"))
                if not isinstance(self._data, dict):
                    self._data = {}
            except Exception:
                self._data = {}
            self._backfill_mood(self._data)
        return self._data

    @staticmethod
    def _backfill_mood(data: Dict[str, Dict[str, Any]]) -> None:
        """Tavır sisteminden önceki kayıtlar: eski konuşmalardan kişiye karşı tavır çıkarılır (bir kez)."""
        from conversation_analysis import analyze_message
        for p in data.values():
            if "mood" in p:
                continue
            p["mood"] = 0.0
            for ln in p.get("lines", []):
                if ln.get("who") == "them":
                    text = ln.get("text", "")
                    ev = attitude.event_for(text, analyze_message(text)["intent"], channel=ln.get("ch") or "team")
                    attitude.apply(p, ev, ln.get("m", ""), text)

    def save(self, force: bool = False) -> None:
        with _lock:
            if not self._dirty or (not force and time.time() - self._last_save < 5.0):
                return
            data = self._load()
            if len(data) > MAX_PEOPLE:  # en eski görülenleri at
                keep = sorted(data.items(), key=lambda kv: kv[1].get("last_seen", 0), reverse=True)[:MAX_PEOPLE]
                self._data = data = dict(keep)
            tmp = self.path().with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.path())
            self._dirty = False
            self._last_save = time.time()

    # ---- maç
    def start_match(self, map_name: str) -> None:
        with _lock:
            self.match_id = f"{map_name}@{int(time.time())}"
            self.match_map = map_name or ""
            self.match_convo.clear()

    # ---- kayıt
    def _person(self, name: str) -> Dict[str, Any]:
        data = self._load()
        key = _k(name)
        p = data.get(key)
        if p is None:
            p = data[key] = {"name": name.strip(), "first_seen": time.time(), "last_seen": 0.0, "matches": 0,
                             "maps": [], "last_match": "", "lines": [], "team": 0, "enemy": 0, "greeted_match": "",
                             "friend": None, "team_matches": [], "mood": 0.0}
        return p

    def known_before(self, name: str) -> bool:
        """Önceki (başka) bir maçtan tanıyor muyuz?"""
        with _lock:
            p = self._load().get(_k(name))
            return bool(p) and p.get("matches", 0) >= 1 and p.get("last_match") != self.match_id

    # ---- tavır
    def stage(self, name: str) -> str:
        """Bu kişiye karşı tavrımız: nemesis | tense | neutral | respect | close."""
        with _lock:
            p = self._load().get(_k(name))
            return attitude.stage_of(p, self._friend_of(p))

    def attitude_prompt(self, name: str, lang: str) -> str:
        with _lock:
            p = self._load().get(_k(name))
            return attitude.prompt(p, lang, self._friend_of(p))

    def note_event(self, name: str, event: str) -> None:
        """Oyun olayı (ör. bizi öldürdü). Yalnızca konuştuğumuz kişiler için; yeni kayıt açmaz."""
        with _lock:
            p = self._load().get(_k(name))
            if not p:
                return
            attitude.apply(p, event, self.match_id)
            self._dirty = True
        self.save()

    def note_voice(self, label: str, text: str, intent: str, lang: str = "") -> None:
        """Sesli söz: oyun konuşanın adını vermediği için kanal tek bir "kişi" sayılır."""
        with _lock:
            p = self._person(label)
            p["voice"] = True
            p["last_seen"] = time.time()
            attitude.apply(p, attitude.event_for(text, intent, channel="team"), self.match_id, text)
            self._dirty = True
        convo_log.heard(label, text, ch="voice", intent=intent, lang=lang, map=self.match_map, match=self.match_id)
        self.save()

    def note_message(self, name: str, text: str, channel: str, is_enemy: Optional[bool] = None,
                     intent: str = "", mentioned: bool = False, lang: str = "") -> Dict[str, Any]:
        """Gelen mesajı kaydeder. Döndürür: {"known": önceki maçtan tanınıyor mu, "first_in_match": bu maçtaki ilk mesajı mı}."""
        if not name or not text:
            return {"known": False, "first_in_match": False}
        with _lock:
            p = self._person(name)
            known = p.get("matches", 0) >= 1 and p.get("last_match") != self.match_id
            first = p.get("last_match") != self.match_id
            if first:
                p["matches"] = p.get("matches", 0) + 1
                p["last_match"] = self.match_id
                if self.match_map and self.match_map not in p["maps"]:
                    p["maps"] = (p["maps"] + [self.match_map])[-10:]
            if is_enemy is True:
                p["enemy"] = p.get("enemy", 0) + 1
            elif channel == "team":
                p["team"] = p.get("team", 0) + 1
                self._mark_teammate(p)
            p["last_seen"] = time.time()
            p["name"] = name.strip()
            p["lines"] = (p["lines"] + [{"who": "them", "text": text[:200], "map": self.match_map, "m": self.match_id,
                                          "ch": channel, "t": int(time.time())}])[-MAX_LINES:]
            self.match_convo.append((name.strip(), text[:200]))
            if intent:
                before = attitude.stage_of(p, self._friend_of(p))
                ev = attitude.event_for(text, intent, channel=channel, mentioned=mentioned)
                score = attitude.apply(p, ev, self.match_id, text)
                after = attitude.stage_of(p, self._friend_of(p))
                if before != after:
                    print(f"[Tavır] {name}: {before} -> {after} ({score:.0f})")
                convo_log.heard(name, text, ch=channel, intent=intent, lang=lang, map=self.match_map, match=self.match_id,
                                side="enemy" if is_enemy else "", stage=after)
            self._dirty = True
        self.save()
        return {"known": known, "first_in_match": first}

    # ---- ekip arkadaşları
    def _mark_teammate(self, p: Dict[str, Any]) -> bool:
        tm = p.setdefault("team_matches", [])
        if not self.match_id or self.match_id in tm:
            return False
        p["team_matches"] = (tm + [self.match_id])[-20:]
        return True

    def note_teammates(self, names: List[str]) -> None:
        """Bu maçta aynı takımdaki oyuncular (oyun verisinden). Maç başına bir kez sayılır."""
        changed = False
        with _lock:
            for name in names:
                if not (name or "").strip():
                    continue
                p = self._person(name)
                if self._mark_teammate(p):
                    p["last_seen"] = time.time()
                    changed = True
            if changed:
                self._dirty = True
        if changed:
            self.save()

    @staticmethod
    def _friend_of(p: Optional[Dict[str, Any]]) -> bool:
        if not p:
            return False
        if p.get("friend") is not None:          # elle seçildiyse o geçerli
            return bool(p["friend"])
        return len(p.get("team_matches", [])) >= AUTO_FRIEND_MATCHES  # gruptan otomatik

    def is_friend(self, name: str) -> bool:
        with _lock:
            return self._friend_of(self._load().get(_k(name)))

    def set_friend(self, name: str, value: Optional[bool]) -> None:
        """True = ekip arkadaşım, False = değil, None = otomatik karar."""
        if not (name or "").strip():
            return
        with _lock:
            self._person(name)["friend"] = value
            self._dirty = True
        self.save(force=True)

    def friends(self) -> List[str]:
        with _lock:
            return [p["name"] for p in self._load().values() if self._friend_of(p)]

    def note_reply(self, name: str, reply: str) -> None:
        if not name or not reply:
            return
        with _lock:
            p = self._person(name)
            p["lines"] = (p["lines"] + [{"who": "me", "text": reply[:200], "map": self.match_map, "m": self.match_id,
                                          "ch": "", "t": int(time.time())}])[-MAX_LINES:]
            self.match_convo.append(("ben", reply[:200]))
            from ai_brain import angle_for
            convo_log.said(name, reply, angle_for(reply), map=self.match_map, match=self.match_id,
                           stage=attitude.stage_of(p, self._friend_of(p)))
            self._dirty = True
        self.save()

    # ---- bağlam
    def history_pairs(self, name: str, n: int = 6) -> List[Tuple[str, str]]:
        """Dalaşma istemi için (kim, metin) çiftleri — önceki maçlar dahil."""
        with _lock:
            p = self._load().get(_k(name)) or {}
            return [(name if ln["who"] == "them" else "me", ln["text"]) for ln in p.get("lines", [])[-n:]]

    def context(self, name: str, lang: str = "tr", n: int = 4) -> str:
        """AI'ye verilecek kısa bağlam: bu kişiyi tanıyor muyuz, önceki maçlarda ne konuşulmuş, bu maçta ne yazılmış."""
        with _lock:
            p = self._load().get(_k(name))
            convo = list(self.match_convo)[-6:]
        parts: List[str] = []
        if self._friend_of(p):
            parts.append({"en": f"{p['name']} is your squad friend: talk like a close buddy ('bro').",
                          "ru": f"{p['name']} — твой друг из пати: говори как с близким другом."}.get(
                lang, f"{p['name']} senin ekip arkadaşın, kankan: çok samimi, 'kanka' diye konuş, ona laf sokma."))
        if p and p.get("matches", 0) > 1:
            maps = ", ".join(m.replace("de_", "") for m in p.get("maps", [])[-3:])
            old = [ln for ln in p.get("lines", []) if ln.get("m") != self.match_id]  # önceki maçlardaki satırlar
            said = " | ".join(f"{'o' if ln['who'] == 'them' else 'sen'}: {ln['text']}" for ln in old[-n:])
            if lang == "en":
                parts.append(f"You know {p['name']} from {p['matches'] - 1} earlier match(es)" + (f" ({maps})" if maps else "")
                             + (f". Earlier: {said}" if said else "") + ". Talk like old friends; don't repeat old lines.")
            elif lang == "ru":
                parts.append(f"Ты знаешь {p['name']} по прошлым матчам ({p['matches'] - 1})" + (f" ({maps})" if maps else "")
                             + (f". Раньше: {said}" if said else "") + ". Говори как со старым знакомым, не повторяй старое.")
            else:
                parts.append(f"{p['name']} ile daha önce {p['matches'] - 1} maçta karşılaştın" + (f" ({maps})" if maps else "")
                             + (f". Önceki konuşmalar: {said}" if said else "") + ". Eski tanıdık gibi samimi konuş, eski cümleleri tekrarlama.")
        mood = attitude.prompt(p, lang, self._friend_of(p))
        if mood:
            parts.append(mood)
        # Botun kendi cevapları akışa konmaz: küçük yerel modeller onları aynen kopyalayıp aynı cümlede takılıyordu
        others = [(who, txt) for who, txt in convo[:-1] if who != "ben"]
        if others:
            flow = " | ".join(f"{who}: {txt}" for who, txt in others)
            parts.append({"en": f"This match's chat so far: {flow}", "ru": f"Чат этого матча: {flow}"}.get(
                lang, f"Bu maçtaki konuşma akışı: {flow}"))
        return "\n".join(parts)

    # ---- selam
    GREETINGS = {
        "friend": {
            "tr": ["selam kanka {name}, ekip toplandı", "{name} kankam gelmiş, bu maç bizim", "ooo kanka {name}, hazır mısın"],
            "en": ["yo {name}, squad is here", "{name} my guy, let's get this one", "ready {name}, let's run it"],
            "ru": ["здарова {name}, пати в сборе", "{name} бро, этот матч наш"],
        },
        "team": {
            "tr": ["selam kanka {name}, yine beraberiz", "ooo {name}, hoş geldin kanka", "{name} kanka, özledik seni"],
            "en": ["yo {name}, good to see you again", "{name} back on the squad, nice", "ayy {name}, good seeing you"],
            "ru": ["здарова {name}, снова вместе", "о {name}, рад видеть бро"],
        },
        "cold": {
            "tr": ["{name} yine mi sen, unutmadım", "ooo {name}, hesabımız vardı", "{name} hâlâ oynuyor musun sen"],
            "en": ["{name}, you again. i remember", "oh {name}, we have unfinished business", "{name} still playing huh"],
            "ru": ["{name}, опять ты. я помню", "о, {name}, у нас счёт не закрыт"],
        },
        "enemy": {
            "tr": ["selam {name}, yine mi sen", "{name} kanka, geçen maçı unutmadık", "ooo {name}, yine karşı karşıyayız"],
            "en": ["hey {name}, you again", "{name}, we remember last game", "oh {name} again, round two"],
            "ru": ["привет {name}, опять ты", "{name}, прошлый матч помним"],
        },
    }

    def greeting(self, name: str, lang: str = "tr", side: str = "team") -> str:
        """Önceki maçtan tanınan ve bu maçta henüz selam verilmemiş oyuncu için selam; yoksa ""."""
        with _lock:
            p = self._load().get(_k(name))
            friend = self._friend_of(p)
            if not p or p.get("greeted_match") == self.match_id or (p.get("matches", 0) < 2 and not friend):
                return ""
            p["greeted_match"] = self.match_id
            self._dirty = True
        self.save()
        lang = lang if lang in ("tr", "en", "ru") else "tr"
        kind = "cold" if attitude.stage_of(p, friend) in ("nemesis", "tense") else "friend" if friend else ("enemy" if side == "enemy" else "team")
        return random.choice(self.GREETINGS[kind][lang]).format(name=p["name"])

    # ---- panel
    def summary(self, limit: int = 30) -> List[Dict[str, Any]]:
        with _lock:
            items = sorted(self._load().values(), key=lambda p: (self._friend_of(p), p.get("last_seen", 0)),
                           reverse=True)[:limit]
            return [{"name": p["name"], "matches": p.get("matches", 0), "maps": p.get("maps", [])[-3:],
                     "last_seen": time.strftime("%Y-%m-%d %H:%M", time.localtime(p.get("last_seen", 0))),
                     "side": "enemy" if p.get("enemy", 0) > p.get("team", 0) else "team",
                     "friend": self._friend_of(p), "friend_set": p.get("friend"),
                     "team_matches": len(p.get("team_matches", [])), "mood": round(float(p.get("mood", 0))),
                     "stage": attitude.stage_of(p, self._friend_of(p)),
                     "stage_label": attitude.LABEL[attitude.stage_of(p, self._friend_of(p))],
                     "grudge": (p.get("grudge") or {}).get("text", ""),
                     "last": (p.get("lines") or [{}])[-1].get("text", "")} for p in items]

    def forget(self, name: Optional[str] = None) -> int:
        with _lock:
            data = self._load()
            if name:
                n = 1 if data.pop(_k(name), None) is not None else 0
            else:
                n = len(data)
                data.clear()
                convo_log.forget()
            self._dirty = True
        self.save(force=True)
        return n


people = PeopleMemory()
