"""CS2 oynanış mantığı: ekonomi, el bağlamı, kill türleri, kişisel koçluk.

Yalnızca oyuncu modunda GSI'ın GERÇEKTEN gönderdiği verilere dayanır:
  map.round, map.team_ct/team_t.{score, consecutive_round_losses},
  player.state.{money, armor, helmet, defusekit, flashed, smoked, health},
  player.weapons (aktif silah, şarjör, el bombaları).
(allplayers / bomba konumu normal maçta gelmez; onlara güvenilmez.)
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Ekonomi (CS2 değerleri)
# ---------------------------------------------------------------------------

LOSS_BONUS = [1400, 1900, 2400, 2900, 3400]
WIN_REWARD = 3250
FULL_BUY_MIN = {"T": 3700, "CT": 4100}   # tüfek + zırh/kask
FORCE_MIN = 2000

# mod -> (devre başına el, kazanmak için el)
MODE_HALVES = {"competitive": (12, 13), "wingman": (8, 9), "retakes": (0, 0)}


def loss_bonus(consecutive_losses: int) -> int:
    """Bir sonraki kayıpta alınacak para. GSI'daki sayaç bu el kaybedilirse +1 olur."""
    n = max(1, min(len(LOSS_BONUS), int(consecutive_losses or 0)))
    return LOSS_BONUS[n - 1]


def side_key(team: str) -> str:
    t = (team or "").upper()
    return "T" if ("T" in t and "C" not in t) else "CT"


def round_context(mode: str, round_idx: int, score_us: Optional[int], score_them: Optional[int]) -> Dict[str, Any]:
    """map.round (oynanmış el sayısı, 0'dan başlar) -> el bağlamı."""
    half, target = MODE_HALVES.get(mode, (0, 0))
    ctx: Dict[str, Any] = {"idx": round_idx, "number": round_idx + 1, "half": half,
                           "score_us": score_us, "score_them": score_them}
    if not half:
        return ctx
    regulation = 2 * half
    ctx["overtime"] = round_idx >= regulation
    if ctx["overtime"]:
        ot_half = 3
        k = (round_idx - regulation) % (2 * ot_half)
        ctx["pistol"] = False
        ctx["last_of_half"] = k in (ot_half - 1, 2 * ot_half - 1)
    else:
        ctx["pistol"] = round_idx in (0, half)
        ctx["second_round"] = round_idx in (1, half + 1)
        ctx["third_round"] = round_idx in (2, half + 2)
        ctx["last_of_half"] = round_idx in (half - 1, regulation - 1)
    if score_us is not None and score_them is not None and not ctx["overtime"]:
        ctx["match_point_us"] = score_us == target - 1
        ctx["match_point_them"] = score_them == target - 1
    return ctx


def buy_call(money: int, team: str, rctx: Dict[str, Any], losses_us: int, won_last: Optional[bool]) -> Tuple[str, Dict[str, Any]]:
    """(karar, ayrıntı). karar: pistol | full | force | eco | anti_eco"""
    side = side_key(team)
    full = FULL_BUY_MIN[side]
    must_spend = rctx.get("last_of_half") or rctx.get("match_point_us") or rctx.get("match_point_them")
    next_if_lose = money + loss_bonus(losses_us + 1)
    info = {"money": money, "full": full, "next": next_if_lose}
    if rctx.get("pistol"):
        return "pistol", info
    if won_last is None and rctx.get("idx") == 1:
        won_last = rctx.get("score_us") == 1  # ilk yarının 2. eli: skor 1-0 ise pistolü aldık
    if rctx.get("second_round") and won_last and money >= 2500:
        return "anti_eco", info
    if money >= full:
        return "full", info
    if must_spend and money >= 1000:
        return "force", info
    if money < FORCE_MIN or next_if_lose >= full:
        return "eco", info
    return "force", info


def enemy_econ(rctx: Dict[str, Any], losses_them: int, won_last_them: Optional[bool]) -> str:
    """Rakibin muhtemel alımı (tahmin): eco | buy | ''"""
    if rctx.get("pistol") or rctx.get("overtime"):
        return ""
    if rctx.get("second_round") and losses_them >= 1:
        return "eco"
    if rctx.get("third_round") and losses_them >= 2:
        return "buy"
    if losses_them >= 3:
        return "buy"
    return ""


_BUY_TXT = {
    "tr": {
        "pistol": "Pistol eli, zırh ya da util alın, birlikte oynayalım.",
        "full": "Full alıyorum ({money}$).",
        "anti_eco": "Pistolü aldık, SMG ile anti-eco; yakına gelmeyin uzaktan vurun.",
        "force": "Force alıyorum ({money}$), bu el önemli.",
        "eco": "Param {money}$, eco; gelecek el full ({next}$).",
        "eco_broke": "Param {money}$, eco; birikmesi lazım.",
        "last_half": "Devrenin son eli, ne varsa harcayın.",
        "mp_us": "Maç sayısı bizde, kapatıyoruz.",
        "mp_them": "Rakip maç sayısında, her şeyi alın.",
        "enemy_eco": "Rakip pistolü kaybetti, eco/force gelir; açı tutun, yakın sürprize dikkat.",
        "enemy_buy": "Rakip kayıp bonusuyla alım yapabilir; ekipmanları bilinmiyor.",
        "streak_buy": "Rakip {n} el kaybetti, alım yapabilir; ekipmanları bilinmiyor.",
    },
    "en": {
        "pistol": "Pistol round, armor or utility, play together.",
        "full": "Full buying ({money}$).",
        "anti_eco": "Won pistol, SMGs for anti-eco; keep distance.",
        "force": "Force buying ({money}$), this one matters.",
        "eco": "{money}$, I'm saving; full buy next ({next}$).",
        "eco_broke": "{money}$, saving, need to build money.",
        "last_half": "Last round of the half, spend everything.",
        "mp_us": "Match point for us, close it out.",
        "mp_them": "They're on match point, buy everything.",
        "enemy_eco": "They lost pistol, expect eco/force; hold angles, watch close rushes.",
        "enemy_buy": "They may buy with loss bonus; equipment unknown.",
        "streak_buy": "They lost {n} in a row; a buy is possible, equipment unknown.",
    },
    "ru": {
        "pistol": "Пистолетка, броня или граната, играем вместе.",
        "full": "Беру фулл ({money}$).",
        "anti_eco": "Взяли пистолетку, SMG против эко, держим дистанцию.",
        "force": "Форс ({money}$), раунд важный.",
        "eco": "{money}$, эко; следующий фулл ({next}$).",
        "eco_broke": "{money}$, эко, копим.",
        "last_half": "Последний раунд половины, тратим всё.",
        "mp_us": "У нас матч-поинт, закрываем.",
        "mp_them": "У них матч-поинт, покупаем всё.",
        "enemy_eco": "Они слили пистолетку, будет эко/форс; держите углы.",
        "enemy_buy": "Бонус за поражения позволяет закупиться; снаряжение неизвестно.",
        "streak_buy": "Они проиграли {n} подряд; закуп возможен, снаряжение неизвестно.",
    },
}


def round_start_call(lang: str, money: int, team: str, rctx: Dict[str, Any], losses_us: int, losses_them: int,
                     won_last: Optional[bool]) -> Tuple[str, str]:
    """El başı ekonomi + bağlam infosu. (metin, action_type). Söylenecek bir şey yoksa ("", "")."""
    T = _BUY_TXT.get(lang, _BUY_TXT["tr"])
    decision, info = buy_call(money, team, rctx, losses_us, won_last)
    parts: List[str] = []
    if rctx.get("match_point_them"):
        parts.append(T["mp_them"])
    elif rctx.get("match_point_us"):
        parts.append(T["mp_us"])
    elif rctx.get("last_of_half"):
        parts.append(T["last_half"])

    if decision == "eco":
        key = "eco" if info["next"] >= info["full"] else "eco_broke"
        parts.append(T[key].format(**info))
    elif decision in ("full", "force", "anti_eco", "pistol"):
        if not (decision == "force" and parts):  # "son el, harcayın" zaten söylendi
            parts.append(T[decision].format(**info))

    en = enemy_econ(rctx, losses_them, None)
    if en == "eco":
        parts.append(T["enemy_eco"])
    elif en == "buy":
        parts.append(T["streak_buy"].format(n=losses_them) if losses_them >= 3 else T["enemy_buy"])
    if not parts:
        return "", ""
    return " ".join(parts[:2]), f"ROUND_START_{decision.upper()}"


# ---------------------------------------------------------------------------
# Silah / kill türleri
# ---------------------------------------------------------------------------

def active_weapon(weapons: Dict[str, Any]) -> Dict[str, Any]:
    for w in (weapons or {}).values():
        if w.get("state") == "active":
            return w
    return {}


def weapon_short(name: str) -> str:
    n = (name or "").replace("weapon_", "")
    return {"ak47": "AK", "m4a1_silencer": "M4A1-S", "m4a1": "M4A4", "awp": "AWP", "deagle": "Deagle",
            "ssg08": "Scout", "usp_silencer": "USP", "glock": "Glock", "taser": "Zeus", "p250": "P250",
            "tec9": "Tec-9", "fiveseven": "Five-SeveN", "mp9": "MP9", "mac10": "MAC-10", "famas": "FAMAS",
            "galilar": "Galil", "sg556": "SG", "aug": "AUG"}.get(n, n.upper())


def kill_flavor(weapon_name: str, weapon_type: str, flashed: int, smoked: int, health: int,
                headshot: bool, round_kills: int, equip_value: int, rctx: Dict[str, Any]) -> List[str]:
    """Kill'i özel yapan oynanış detayları (laf ve tepki için)."""
    n = (weapon_name or "").lower()
    t = (weapon_type or "").lower()
    tags: List[str] = []
    if "knife" in n or "bayonet" in n or t == "knife":
        tags.append("knife")
    elif "taser" in n:
        tags.append("zeus")
    elif n.endswith("awp") or n.endswith("ssg08"):
        tags.append("sniper")
    elif n.endswith("deagle") and headshot:
        tags.append("deagle_hs")
    if flashed and flashed > 60:
        tags.append("blind")
    if smoked and smoked > 30:
        tags.append("through_smoke")
    if 0 < health <= 15:
        tags.append("low_hp")
    if headshot and "deagle_hs" not in tags:
        tags.append("headshot")
    if round_kills >= 3:
        tags.append(f"{round_kills}k")
    if t == "pistol" and not rctx.get("pistol") and equip_value and equip_value < 1500:
        tags.append("eco_frag")
    return tags


# Laf promptuna giden insan-okur açıklamalar
FLAVOR_TEXT = {
    "tr": {"knife": "bıçakla öldürdü", "zeus": "Zeus ile çarptı", "sniper": "AWP/Scout ile vurdu",
           "deagle_hs": "Deagle ile kafadan", "blind": "flash yemişken kör vurdu", "through_smoke": "dumanın içinden vurdu",
           "low_hp": "neredeyse ölüyken vurdu", "headshot": "kafadan", "eco_frag": "eco'da tabancayla full alımlı adamı indirdi"},
    "en": {"knife": "knifed him", "zeus": "zeused him", "sniper": "sniped him", "deagle_hs": "Deagle headshot",
           "blind": "killed while flashed", "through_smoke": "killed through smoke", "low_hp": "killed on almost no HP",
           "headshot": "headshot", "eco_frag": "pistol on eco vs a full buy"},
}

SPECIAL_TAUNT = {
    "tr": {
        "knife": ["{name} bıçakla gitti, bunu demo'ya koy.", "{name} bıçak yedin, telefonu kapat.", "{name} bıçak, bıçak, bıçak."],
        "zeus": ["{name} elektrik faturası benden.", "{name} Zeus'la gittin, şarjın bitti."],
        "blind": ["{name} gözüm kapalı vurdum, düşün.", "{name} flash'ın işe yaramadı, kör vurdum."],
        "low_hp": ["{name} 1 canla bile yetiyor sana.", "{name} canım bitikti, yine sen gittin."],
        "through_smoke": ["{name} dumanda saklanmak işe yaramadı.", "{name} sis seni korumadı."],
        "eco_frag": ["{name} tabancayla full alımı indirdim, paranı geri iste.", "{name} eco'dayım ve yine de gittin."],
    },
    "en": {
        "knife": ["{name} got knifed, clip it.", "{name} knifed. Log off.", "{name} stabbed, embarrassing."],
        "zeus": ["{name} electricity bill's on me.", "{name} zeused, battery dead."],
        "blind": ["{name} I was blind and still got you.", "{name} your flash didn't save you."],
        "low_hp": ["{name} one HP is enough for you.", "{name} I was dying and you still lost."],
        "through_smoke": ["{name} hiding in smoke didn't work.", "{name} the smoke couldn't save you."],
        "eco_frag": ["{name} pistol on eco beat your full buy, ask for a refund.", "{name} I'm on eco and you still died."],
    },
}


# ---------------------------------------------------------------------------
# Kişisel koçluk (yalnızca HUD'a, takıma asla)
# ---------------------------------------------------------------------------

_COACH = {
    "tr": {"no_armor": "Zırhın yok, al!", "no_kit": "Kit almadın, paran var.", "no_util": "Hiç utility yok, bir flash/smoke al.",
           "low_ammo": "{w} şarjör {c}/{m}, fırsat varken doldur.", "no_helmet": "Kaskın yok, kafadan tek atarlar."},
    "en": {"no_armor": "No armor, buy it!", "no_kit": "No defuse kit and you can afford one.", "no_util": "No utility, grab a flash/smoke.",
           "low_ammo": "{w} mag {c}/{m}, reload when safe.", "no_helmet": "No helmet, you're one-tap bait."},
    "ru": {"no_armor": "Нет брони, купи!", "no_kit": "Нет кита, деньги есть.", "no_util": "Нет гранат, возьми флешку/смок.",
           "low_ammo": "{w} магазин {c}/{m}, перезарядись.", "no_helmet": "Нет шлема."},
}


def buy_phase_hints(lang: str, team: str, state: Dict[str, Any], weapons: Dict[str, Any], rctx: Dict[str, Any]) -> List[str]:
    """Alım süresinde unutulan şeyler (canlı fazın başında, spawn'dayken)."""
    T = _COACH.get(lang, _COACH["tr"])
    money = int(state.get("money") or 0)
    armor = int(state.get("armor") or 0)
    out: List[str] = []
    if rctx.get("pistol"):
        return out
    if armor == 0 and money >= 650:
        out.append(T["no_armor"])
    elif armor > 0 and not state.get("helmet") and money >= 350 and int(state.get("equip_value") or 0) >= 3000:
        out.append(T["no_helmet"])
    if side_key(team) == "CT" and not state.get("defusekit") and money >= 400 and int(state.get("equip_value") or 0) >= 3500:
        out.append(T["no_kit"])
    has_nade = any((w.get("type") or "").lower() == "grenade" for w in (weapons or {}).values())
    if not has_nade and money >= 300 and int(state.get("equip_value") or 0) >= 2500:
        out.append(T["no_util"])
    return out[:2]


def low_ammo_hint(lang: str, weapons: Dict[str, Any]) -> str:
    w = active_weapon(weapons)
    t = (w.get("type") or "").lower()
    if t not in ("rifle", "submachine gun", "machine gun", "pistol", "sniperrifle", "shotgun"):
        return ""
    clip, mx, res = w.get("ammo_clip"), w.get("ammo_clip_max"), w.get("ammo_reserve")
    if not isinstance(clip, int) or not isinstance(mx, int) or mx < 5 or not res:
        return ""
    if clip <= max(2, mx // 5):
        return _COACH.get(lang, _COACH["tr"])["low_ammo"].format(w=weapon_short(w.get("name", "")), c=clip, m=mx)
    return ""
