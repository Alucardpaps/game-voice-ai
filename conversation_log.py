"""Konuşma arşivi ve tepkilerden öğrenme.

- conversations/tum_konusmalar.jsonl: bugüne kadarki her söz ve botun cevabı (kim, kime, ne zaman, hangi maç/harita,
  kanal, dil, niyet, tavır). Süresiz saklanır; recall() eski maçlardaki ilgili sözleri cevap istemine taşır.
- reply_learning.json: karşıdakinin cevabımıza tepkisine göre hangi "hava"nın tuttuğu ve hangi cevapların
  ters teptiği. Tutan havalar daha sık seçilir, ters tepen cevaplar bir daha kullanılmaz.
Hepsi yalnızca bu bilgisayarda kalır; panelden kişi ya da herkes unutulunca silinir.
"""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import player_names

REACTION_WINDOW = 45.0   # cevabımızdan sonra bu kadar saniye içindeki söz tepki sayılır
MAX_BAD = 60
_META = {"meta": 1, "imported": True}   # dosyanın ilk satırı: eski kayıtlar aktarıldı
UNKNOWN = "bilinmeyen oyuncu"           # eski kalibrasyon kayıtlarında ad tutulmuyordu

_BAD = re.compile(r"(?<!\w)(ne diyo\w*|ne alaka|anlamad[ıi]m|saçmalama|sacmalama|what\?|wdym|huh|nonsense|"
                  r"bot(?: musun)?|yapay zeka|\bai\b|chatgpt|бот|нейросеть|чего\?|что\?|че\?|не понял)(?!\w)", re.I)
_lock = threading.RLock()


_STOP = {"bir", "için", "ama", "çok", "daha", "var", "yok", "ben", "sen", "ne", "mi", "mı", "bu", "şu", "the", "you", "your", "and", "for", "are",
         "was", "this", "that", "have", "with", "what", "can", "not", "but", "just", "что", "это", "как", "так", "вот", "меня", "тебя"}


def _key(name: str) -> str:
    return player_names.key(name)


def _stems(text: str) -> set:
    """Anlamlı kelimelerin ilk 5 harfi: "İzmir'deyim" ~ "izmirde", "working" ~ "works"."""
    words = re.findall(r"[^\W\d_]+", (text or "").replace("İ", "i").lower())
    return {w[:5] for w in words if len(w) > 2 and w not in _STOP}


def _read(path: Path, need: str = "text") -> tuple:
    """(satırlar, eski kayıtlar aktarılmış mı). Yarım kalmış/bozuk satır atlanır."""
    rows, imported = [], False
    try:
        with path.open(encoding="utf-8-sig", errors="replace") as fh:   # yarım kalmış harf bütün arşivi düşürmesin
            for line in fh:
                try:
                    r = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(r, dict):
                    continue
                if r.get("meta"):
                    imported = bool(r.get("imported"))
                elif r.get(need):
                    rows.append(r)
    except OSError:
        pass
    return rows, imported


def _old_records(root: Path) -> List[Dict[str, Any]]:
    """Arşivden önceki kayıtlar. Adı bilinenler önce gelir ki çiftlerde onlar kalsın."""
    rows: List[Dict[str, Any]] = []
    for f in sorted((root / "conversations").glob("20*.jsonl")):
        rows += _read(f)[0]
    try:
        people = json.loads((root / "people.json").read_text(encoding="utf-8"))
        for p in people.values():
            for ln in p.get("lines", []):
                base = {"t": int(ln.get("t", 0)), "text": ln.get("text", ""), "ch": ln.get("ch", ""), "map": ln.get("map", ""), "match": ln.get("m", "")}
                ids = {"who": p.get("name", "")} if ln.get("who") == "them" else {"who": "ben", "to": p.get("name", "")}
                rows.append({**ids, **{k: v for k, v in base.items() if v}})
    except (OSError, ValueError, AttributeError):
        pass
    for f in sorted((root / "calibration").glob("*.jsonl")):
        found = _read(f, "kind")[0]
        if not any(r.get("kind") in ("radar", "gsi_enemies") for r in found):
            continue   # oyun verisi yok: maç değil, deneme kaydı
        for r in found:
            if r.get("kind") == "chat":
                rows.append({"t": int(r["t"]), "who": UNKNOWN, "text": r["text"], "ch": r.get("channel", ""), "intent": r.get("intent", "")})
            elif r.get("kind") == "voice" and r.get("seconds"):
                rows.append({"t": int(r["t"]), "who": "Discord sesi" if r.get("src") == "discord" else "Takım sesi", "text": r["text"], "ch": "voice"})
    return rows


def _merge(rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aynı sözün farklı dosyalardaki kopyalarını (birkaç saniye farkla) teke indirir, zamana göre sıralar."""
    out: List[Dict[str, Any]] = []
    seen: Dict[tuple, List[tuple]] = {}
    for r in rows:
        k = (r.get("who") == "ben", _key(r.get("text", ""))[:200])
        t, who = float(r.get("t", 0)), _key(r.get("who", "") + "|" + r.get("to", ""))
        # iki ayrı oyuncu aynı anda "gg" diyebilir: yalnızca aynı kişi ya da adsız kopya elenir
        if any(abs(t - x) <= 3 and (who == w or r.get("who") == UNKNOWN) for x, w in seen.get(k, [])):
            continue
        seen.setdefault(k, []).append((t, who))
        out.append(r)
    return sorted(out, key=lambda r: r.get("t", 0))


class ConversationLog:
    def __init__(self, root: Optional[Path] = None) -> None:
        self._root = root
        self._learn: Optional[Dict[str, Any]] = None
        self._rows: Optional[List[Dict[str, Any]]] = None
        self._rows_root: Optional[Path] = None
        self._pending: Dict[str, Dict[str, Any]] = {}   # kişi -> tepki beklenen son cevabımız

    def root(self) -> Path:
        if self._root:
            return self._root
        from paths import app_dir
        return app_dir()

    # ---- arşiv
    def path(self) -> Path:
        return self.root() / "conversations" / "tum_konusmalar.jsonl"

    def _ensure(self) -> List[Dict[str, Any]]:
        """Arşivi belleğe alır. İlk açılışta eski kayıtları (aylık dosyalar, people.json, kalibrasyon) tek dosyada toplar."""
        if self._rows is not None and self._rows_root == self.root():
            return self._rows
        rows, imported = _read(self.path())
        if not imported:
            rows = _merge(rows + _old_records(self.root()))
        self._rows, self._rows_root = rows, self.root()
        if not imported and rows:
            monthly = list(self.path().parent.glob("20*.jsonl"))
            if self._rewrite() and len(_read(self.path())[0]) == len(rows):
                for f in monthly:          # satırları artık tek dosyada
                    f.unlink(missing_ok=True)
                print(f"[*] Konuşma arşivi: {len(rows)} eski söz {self.path().name} dosyasında toplandı")
        return self._rows

    def _rewrite(self) -> bool:
        try:
            p = self.path()
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                fh.write(json.dumps(_META) + "\n")
                fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in self._rows or [])
            tmp.replace(p)
            return True
        except OSError as e:
            print(f"[!] Konuşma arşivi yazılamadı: {e}")
            return False

    def _append(self, rec: Dict[str, Any]) -> None:
        rows = self._ensure()
        rows.append(rec)
        try:
            p = self.path()
            p.parent.mkdir(parents=True, exist_ok=True)
            first = not p.exists()
            torn = False
            if not first and p.stat().st_size:   # uygulama yazarken kapandıysa son satır yarımdır: yenisi ona yapışmasın
                with p.open("rb") as fh:
                    fh.seek(-1, 2)
                    torn = fh.read(1) != b"\n"
            with p.open("a", encoding="utf-8") as fh:
                if torn:
                    fh.write("\n")
                if first:
                    fh.write(json.dumps(_META) + "\n")
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        except OSError as e:
            print(f"[!] Konuşma kaydı yazılamadı: {e}")

    def preload(self) -> None:
        """Arşivi arka planda hazırlar (ilk mesajda beklenmesin)."""
        with _lock:
            self._ensure()

    def with_person(self, name: str) -> List[Dict[str, Any]]:
        """Bir kişiyle geçen her şey: onun sözleri ve ona verdiğimiz cevaplar, eskiden yeniye."""
        key = _key(name)
        with _lock:
            return [r for r in self._ensure() if _key(r.get("who", "")) == key or (r.get("who") == "ben" and _key(r.get("to", "")) == key)]

    def by_person(self) -> Dict[str, List[Dict[str, Any]]]:
        """Kişi anahtarı -> kendi sözleri. Arşiv bir kez taranır (kişi başına taramak binlerce satırda saniyeler alıyordu)."""
        keys: Dict[str, str] = {}
        out: Dict[str, List[Dict[str, Any]]] = {}
        with _lock:
            for r in self._ensure():
                who = r.get("who", "")
                if who != "ben":
                    out.setdefault(keys.setdefault(who, _key(who)), []).append(r)
        return out

    def recall(self, name: str, text: str, skip_match: str = "", n: int = 2, recent: bool = False, ch: str = "") -> List[Dict[str, Any]]:
        """Önceki maçlardan, şu an söylenenle aynı konudaki sözler [{"t","text","reply","map"}].
        recent=True: konu tutmasa da en son konuşulanlar ("beni hatırladın mı")."""
        want = _stems(text)
        found = []
        rows = self.with_person(name)
        for i, r in enumerate(rows):
            if ch and r.get("ch") != ch:
                continue
            if r.get("who") == "ben" or (skip_match and r.get("match") == skip_match):
                continue
            own = _stems(r.get("text", ""))
            if len(own) < 2:
                continue   # "gg", "ok" hatırlanacak söz değil
            common = len(want & own)
            if not common and not recent:
                continue
            nxt = rows[i + 1] if i + 1 < len(rows) else {}
            reply = nxt.get("text", "") if nxt.get("who") == "ben" and nxt.get("t", 0) - r.get("t", 0) < 60 else ""
            found.append((common / (len(want) ** 0.5 * len(own) ** 0.5 or 1), r.get("t", 0),
                          {"t": r.get("t", 0), "text": r["text"], "reply": reply, "map": r.get("map", "")}))
        if not recent:
            found = [f for f in found if f[0] >= 0.3]
        out, seen = [], set()
        for _, _, rec in sorted(found, key=lambda f: (f[0], f[1]), reverse=True):
            if rec["text"].lower() not in seen:
                seen.add(rec["text"].lower())
                out.append(rec)
        return out[:n]

    @staticmethod
    def rank(notes: List[str], text: str) -> List[str]:
        """Söylenenle ilgili notlar önce; ilgisizler elenir (alakasız hatıra cevabı konudan saptırıyor)."""
        want = _stems(text)
        scored = sorted(((len(want & _stems(n)), n) for n in notes), key=lambda x: -x[0])
        return [n for s, n in scored if s]

    def write_readable(self) -> Path:
        """Arşivin kişi kişi okunabilir hali: conversations/konusmalar.txt."""
        with _lock:
            groups: Dict[str, List[Dict[str, Any]]] = {}
            names: Dict[str, str] = {}
            for r in self._ensure():
                who = r.get("to", "") if r.get("who") == "ben" else r.get("who", "")
                names[_key(who)] = who
                groups.setdefault(_key(who), []).append(r)
        lines = [f"GameVoice AI konuşma geçmişi - {time.strftime('%Y-%m-%d %H:%M')}",
                 f"{len(groups)} kişi, {sum(map(len, groups.values()))} söz", ""]
        for key, rows in sorted(groups.items(), key=lambda kv: -kv[1][-1].get("t", 0)):
            lines += ["=" * 60, f"{names[key]}  ({len(rows)} söz)", "=" * 60]
            head = ""
            for r in rows:
                h = time.strftime("%Y-%m-%d", time.localtime(r.get("t", 0))) + (f"  {r['map']}" if r.get("map") else "")
                if h != head:
                    lines.append(f"\n--- {h} ---")
                    head = h
                lines.append(f"{time.strftime('%H:%M', time.localtime(r.get('t', 0)))}  {'BOT' if r.get('who') == 'ben' else names[key]}: {r.get('text', '')}")
            lines.append("")
        out = self.path().parent / "konusmalar.txt"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("\n".join(lines), encoding="utf-8-sig")
        return out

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
            self._pending[_key(who)] = {"t": time.time(), "reply": reply, "angle": angle}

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
        last = self._pending.pop(_key(who), None)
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
        with _lock:
            n = len(self._ensure())
        data = self.learned()
        ranked = sorted(data["angles"].items(), key=lambda kv: -self.angle_weight(kv[0]))
        return {"lines": n, "angles": [{"angle": a, **s} for a, s in ranked], "bad": len(data["bad"])}

    def forget(self, name: str = "") -> int:
        """Bir kişinin (boşsa herkesin) bütün sözlerini dosyadan siler."""
        with _lock:
            before = len(self._ensure())
            (self.path().parent / "konusmalar.txt").unlink(missing_ok=True)   # okunabilir kopyada da kalmasın
            if name:
                key = _key(name)
                told = {r.get("text", "") for r in self._rows if r.get("who") == "ben" and _key(r.get("to", "")) == key}
                data = self.learned()
                kept = [b for b in data["bad"] if b not in told and name.strip().lower() not in b.lower()]
                if len(kept) != len(data["bad"]):   # öğrenme kaydındaki cümlede de adı kalmasın
                    data["bad"] = kept
                    self._save()
                self._rows = [r for r in self._rows if _key(r.get("who", "")) != key and _key(r.get("to", "")) != key]
                self._pending.pop(key, None)
            else:
                self._rows = []
                self._learn = {"angles": {}, "bad": []}
                self._pending.clear()
                self._save()
            self._rewrite()
            return before - len(self._rows)


log = ConversationLog()
