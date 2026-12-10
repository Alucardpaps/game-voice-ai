"""Mermi ve hasar verisine dayalı övgü (CS2 GSI).

GSI her pakette aktif silahın şarjörünü (ammo_clip) ve el içi toplam hasarı
(round_totaldmg) verir. Buradan:
- bir kill için kaç mermi harcandığı (tek mermi kafa, 3 mermide indirme...),
- kill olmayan bir çatışmada kaç mermiyle ne kadar hasar verildiği
hesaplanır. Övgü yalnızca kayda değer bir şey olduğunda üretilir; sıradan kill
sessiz geçer (eskiden her kill'de konuşuyordu). Cümleler sayı içerdiği için
kendini tekrar etmez; ayrıca son kullanılan kalıplar tekrar seçilmez.
"""
from __future__ import annotations

import random
from collections import deque
from typing import Any, Dict, Optional

# Mermi sayılmayan silahlar
_NO_AMMO_TYPES = {"knife", "grenade", "c4", "taser", "stackableitem", "breachcharge", "fists", "melee", "tablet"}
_SNIPERS = {"awp", "ssg08", "g3sg1", "scar20"}
ENGAGEMENT_GAP = 2.5  # bu kadar sn ateş/hasar yoksa çatışma bitti sayılır


def active_weapon(weapons: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    """GSI weapons -> {"name": "ak47", "type": "rifle", "clip": 27} (aktif silah yoksa {})."""
    for w in (weapons or {}).values():
        if w.get("state") == "active":
            return {
                "name": (w.get("name") or "").replace("weapon_", "").lower(),
                "type": (w.get("type") or "").lower(),
                "clip": w.get("ammo_clip"),
            }
    return {}


class ShotTracker:
    """El içinde atılan mermileri ve verilen hasarı çatışma bazında sayar."""

    def __init__(self) -> None:
        self.reset_round()

    def reset_round(self) -> None:
        self.prev_weapon = ""
        self.prev_clip: Optional[int] = None
        self.prev_dmg = 0
        self.round_fired = 0
        self.eng_fired = 0
        self.eng_dmg = 0
        self.eng_kills = 0
        self.eng_last = 0.0
        self.eng_open = False
        self.since_kill = 0  # son kill'den (ya da çatışma başından) beri atılan mermi

    def update(self, weapon: Dict[str, Any], round_totaldmg: Optional[int], now: float) -> None:
        fired = 0
        name, clip, wtype = weapon.get("name", ""), weapon.get("clip"), weapon.get("type", "")
        counts = bool(name) and wtype not in _NO_AMMO_TYPES and isinstance(clip, int)
        if counts and name == self.prev_weapon and isinstance(self.prev_clip, int) and clip < self.prev_clip:
            fired = self.prev_clip - clip  # şarjör azaldı = ateş (dolum artırır, sayılmaz)
        self.prev_weapon, self.prev_clip = (name, clip) if counts else ("", None)

        dmg_delta = 0
        if isinstance(round_totaldmg, int):
            if round_totaldmg >= self.prev_dmg:
                dmg_delta = round_totaldmg - self.prev_dmg
            self.prev_dmg = round_totaldmg

        if fired or dmg_delta:
            if not self.eng_open or now - self.eng_last > ENGAGEMENT_GAP:
                self.eng_fired = self.eng_dmg = self.eng_kills = 0
                self.since_kill = 0
                self.eng_open = True
            self.eng_fired += fired
            self.eng_dmg += dmg_delta
            self.since_kill += fired
            self.round_fired += fired
            self.eng_last = now

    def on_kill(self) -> Dict[str, int]:
        facts = {"bullets": self.since_kill, "eng_dmg": self.eng_dmg}
        self.since_kill = 0
        self.eng_kills += 1
        return facts

    def pop_finished_engagement(self, now: float) -> Optional[Dict[str, int]]:
        """Kill'siz biten çatışmayı bir kez döndürür (yoksa None)."""
        if not self.eng_open or now - self.eng_last <= ENGAGEMENT_GAP:
            return None
        self.eng_open = False
        if self.eng_kills:
            return None
        return {"bullets": self.eng_fired, "dmg": self.eng_dmg}


# ---------------------------------------------------------------- cümleler
LINES: Dict[str, Dict[str, list]] = {
    "multi": {
        "tr": ["{k}. kill! Bu el {dmg} hasar, durdurun şunu!", "{k} tane indirdin, lobi seni konuşuyor!",
               "{k}'ledin kanka, el senin!", "Bu el {k} kill, {dmg} hasar, MVP hazır!", "{k} kill oldu bu el, aynen devam!"],
        "en": ["That's {k}! {dmg} damage this round, someone stop this guy!", "{k} down, the lobby is talking about you!",
               "{k} kills, this round is yours!", "{k} kills, {dmg} damage, MVP loading!", "{k} down this round, keep rolling!"],
        "ru": ["Уже {k}! {dmg} урона за раунд, остановите его!", "{k} фрага, лобби в шоке!", "{k} килла, раунд твой!"],
    },
    "onetap": {
        "tr": ["Tek mermi, tek kafa! Temiz.", "Bir mermi yetti, kafadan!", "Tek tık, adam gitti!",
               "Tek mermiyle kafadan, kalibre nişan!"],
        "en": ["One bullet, one head. Clean.", "One tap, he's gone!", "Single bullet to the head, crisp!"],
        "ru": ["Одна пуля, одна голова!", "Ван тап, чисто!", "Одним выстрелом в голову!"],
    },
    "sniper": {
        "tr": ["Tek atış, {w} konuştu!", "{w} ile tek mermi, tertemiz!", "Tek atışta yolladın, keskin nişancı!"],
        "en": ["One shot, the {w} speaks!", "Single {w} shot, clean!", "One and done with the {w}!"],
        "ru": ["Один выстрел, {w} решает!", "С {w} с одного, чисто!"],
    },
    "efficient_kill": {
        "tr": ["{n} mermide indirdin, temiz!", "Sadece {n} mermi harcadın, nişan sağlam!", "{n} mermi, bir leş. Ekonomik!"],
        "en": ["Down in {n} bullets, clean!", "Only {n} bullets, aim is locked in!", "{n} bullets, one kill. Efficient!"],
        "ru": ["Уложил за {n} пули, чисто!", "Всего {n} пули, прицел огонь!"],
    },
    "lowhp": {
        "tr": ["{hp} canla aldın ya, sinir sağlam!", "{hp} HP ile kill, soğukkanlı!", "Canın {hp}, yine de indirdin!"],
        "en": ["Got it on {hp} HP, ice cold!", "{hp} HP and still won the duel!", "Kill on {hp} HP, nerves of steel!"],
        "ru": ["С {hp} ХП забрал, хладнокровно!", "{hp} ХП и всё равно выиграл дуэль!"],
    },
    "entry": {
        "tr": ["Açılışı sen yaptın, 5'e 4!", "İlk kan senden, yüklenin!", "Giriş killi senden, önümüz açık!"],
        "en": ["Opening kill is yours, 5 v 4!", "First blood, let's go!", "Entry frag, we're up a man!"],
        "ru": ["Открывашка твоя, 5 на 4!", "Первая кровь, давим!"],
    },
    "headshot": {
        "tr": ["Kafadan, temiz!", "Kafaya oturttun!", "Headshot, oha!"],
        "en": ["Headshot, clean!", "Right in the head!", "Head, nice!"],
        "ru": ["В голову, чисто!", "Хедшот, красиво!"],
    },
    "efficient_hit": {
        "tr": ["{n} mermiyle {dmg} hasar, nişan sağlam! Biri bitirsin.", "{dmg} hasar attım, {n} mermide! Adam az canlı.",
               "{n} mermi, {dmg} hasar. Ucunda kaldı!"],
        "en": ["{dmg} damage in {n} bullets, he's one shot!", "Tagged for {dmg} with {n} bullets, finish him!",
               "{n} bullets, {dmg} damage. He's low!"],
        "ru": ["{dmg} урона за {n} пули, он лоу!", "Прошил на {dmg} за {n} выстрела, добивайте!"],
    },
    "round_mvp": {
        "tr": ["Bu el {k} kill, {dmg} hasar. MVP sensin!", "{dmg} hasar, {k} leş. El seninle geldi!",
               "Bu el {k} kill, MVP sensin!", "{k} leş aldın, eli sen getirdin!"],
        "en": ["{k} kills, {dmg} damage this round. MVP!", "{dmg} damage, {k} kills, you won us that one!",
               "{k} kills this round, MVP!", "{k} frags, you closed that one out!"],
        "ru": ["{k} фрага, {dmg} урона. MVP раунда!", "{dmg} урона и {k} килла, раунд твой!",
               "{k} килла за раунд, ты затащил!"],
    },
    "round_loss_dmg": {
        "tr": ["{dmg} hasar attın, sen yaptın üstüne düşeni.", "Kaybettik ama {dmg} hasar senden, sağlam."],
        "en": ["{dmg} damage from you, you did your part.", "Lost it, but {dmg} damage is solid."],
        "ru": ["{dmg} урона от тебя, ты сделал своё.", "Проиграли, но {dmg} урона это мощно."],
    },
    "form_streak": {
        "tr": ["{r} eldir üst üste kill alıyorsun, formdasın!", "{r}. el üst üste leş, el sıcak!", "Seri {r} ele çıktı, bırakma!"],
        "en": ["{r} rounds in a row with a kill, you're on fire!", "Kill streak: {r} rounds straight, keep it going!"],
        "ru": ["{r} раунда подряд с фрагом, ты в форме!", "Серия {r} раунда подряд, не сбавляй!"],
    },
    "form_summary": {
        "tr": ["Maçta {k}/{d}, ADR {adr}. Bugün sendesin!", "{k} kill {d} ölüm, el başı {adr} hasar. Taşıyorsun!",
               "ADR {adr}, skor {k}/{d}. Bu formu bozma!", "Skor {k}/{d}, bugün çok iyisin!", "{k} kill {d} ölüm, taşıyorsun!"],
        "en": ["{k}/{d} with {adr} ADR, you're carrying!", "{adr} ADR and {k} kills, today's your day!",
               "Sitting at {k}/{d}, {adr} ADR. Keep it up!", "Sitting at {k}/{d}, you're carrying today!", "{k}/{d}, keep up this form!"],
        "ru": ["{k}/{d}, ADR {adr}. Сегодня твой день!", "{k} фрагов, ADR {adr}, тащишь!", "{k}/{d}, отличная игра!"],
    },
    "mate_multi": {
        "tr": ["{name} {k}. kill, taşı bizi!", "{name} durmuyor, {k} oldu!", "Helal {name}, {k} tane!"],
        "en": ["{name} with {k}, carry us!", "{name} won't stop, that's {k}!", "Nice {name}, {k} down!"],
        "ru": ["{name} уже {k}, тащи!", "{name} не останавливается, {k}!"],
    },
    "mate_hs": {
        "tr": ["{name} kafadan aldı, temiz!", "Kafaya oturttu {name}, helal!"],
        "en": ["{name} with the headshot, clean!", "Head from {name}, nice!"],
        "ru": ["{name} в голову, красиво!", "Хедшот от {name}!"],
    },
}


class PraiseWriter:
    """Kalıp seçer; son kullanılanları tekrar seçmez."""

    def __init__(self, memory: int = 6) -> None:
        self._recent: Dict[str, deque] = {}
        self._memory = memory

    def line(self, kind: str, lang: str, **kw: Any) -> str:
        lang = lang if lang in ("tr", "en", "ru") else "tr"
        pool = LINES.get(kind, {}).get(lang) or LINES.get(kind, {}).get("tr") or []
        if not pool:
            return ""
        indices = list(range(len(pool)))
        # GSI hasar göndermediyse ("0 damage" / "0 ADR") sayısız kalıpları seç; hasar varsa hasarlı kalıpları tercih et
        if "dmg" in kw and kind in ("multi", "round_mvp"):
            if (kw.get("dmg") or 0) <= 0:
                indices = [i for i in indices if "{dmg}" not in pool[i]] or indices
            else:
                indices = [i for i in indices if "{dmg}" in pool[i]] or indices
        if "adr" in kw and kind == "form_summary":
            if (kw.get("adr") or 0) <= 0:
                indices = [i for i in indices if "{adr}" not in pool[i]] or indices
            else:
                indices = [i for i in indices if "{adr}" in pool[i]] or indices
        recent = self._recent.setdefault(f"{kind}:{lang}", deque(maxlen=max(1, min(self._memory, len(indices) - 1))))
        choices = [i for i in indices if i not in recent] or indices
        i = random.choice(choices)
        recent.append(i)
        try:
            return pool[i].format(**kw)
        except (KeyError, IndexError):
            return ""


def kill_praise_kind(facts: Dict[str, Any]) -> Optional[str]:
    """Kill kayda değer mi? Değerse kalıp türü, değilse None (sessiz geç).

    facts: bullets, hs, weapon, round_kills, hp, entry
    """
    k = facts.get("round_kills", 0)
    n = facts.get("bullets", 0)
    weapon = facts.get("weapon", "")
    if k >= 3:
        return "multi"
    if n == 1 and weapon in _SNIPERS:
        return "sniper"
    if n == 1 and facts.get("hs"):
        return "onetap"
    if 0 < facts.get("hp", 100) <= 30:
        return "lowhp"
    if facts.get("entry"):
        return "entry"
    if 1 <= n <= 3 and weapon not in _SNIPERS:
        return "efficient_kill"
    if facts.get("hs") and random.random() < 0.4:
        return "headshot"
    return None  # sıradan kill: konuşma


def engagement_praise_ok(bullets: int, dmg: int) -> bool:
    """Kill'siz çatışma övgüye değer mi: az mermiyle çok hasar."""
    return dmg >= 60 and 0 < bullets <= 5 and dmg / bullets >= 20


WEAPON_LABEL = {"ak47": "AK", "m4a1_silencer": "M4A1-S", "m4a1": "M4", "awp": "AWP", "deagle": "Deagle",
                "ssg08": "Scout", "usp_silencer": "USP", "glock": "Glock", "g3sg1": "oto-sniper", "scar20": "oto-sniper"}


def form_kind(rounds: int, kills: int, deaths: int, adr: float, streak: int, last_summary_round: int) -> Optional[str]:
    """Genel performans övgüsü: el başında, yalnızca gerçekten iyiyken ve seyrek."""
    if streak >= 3 and streak in (3, 5, 7, 10):
        return "form_streak"
    kd = kills / max(1, deaths)
    if rounds >= 5 and rounds - last_summary_round >= 5 and (kd >= 1.4 or adr >= 90) and kills >= 5:
        return "form_summary"
    return None
