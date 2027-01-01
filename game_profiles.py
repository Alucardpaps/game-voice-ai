"""Oyun modları: popüler + PC'de kurulu oyunlara göre ses/jargon/kısayol profilleri."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class GameProfile:
    id: str
    name: str
    genre: str
    icon: str
    chat_key: str = "enter"
    ptt_key: str = "v"
    inject_mic: bool = True
    supports_gsi: bool = False
    steam_appids: List[str] = field(default_factory=list)
    processes: List[str] = field(default_factory=list)
    window_needles: List[str] = field(default_factory=list)
    install_folders: List[str] = field(default_factory=list)
    flavor_tr: str = ""
    flavor_en: str = ""
    soundboard_tr: Dict[str, str] = field(default_factory=dict)
    soundboard_en: Dict[str, str] = field(default_factory=dict)
    soundboard_labels: Dict[str, str] = field(default_factory=dict)
    popular: bool = False
    companion: bool = False  # tek oyunculu / kulaklık arkadaşı
    offline_tr: List[str] = field(default_factory=list)
    offline_en: List[str] = field(default_factory=list)
    macro_fallbacks_tr: Dict[str, List[str]] = field(default_factory=dict)
    macro_fallbacks_en: Dict[str, List[str]] = field(default_factory=dict)

    def public(self, installed: bool = False, running: bool = False) -> Dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "genre": self.genre,
            "icon": self.icon,
            "chat_key": self.chat_key,
            "ptt_key": self.ptt_key,
            "inject_mic": self.inject_mic and not self.companion,
            "supports_gsi": self.supports_gsi,
            "companion": self.companion,
            "popular": self.popular,
            "installed": installed,
            "running": running,
            "soundboard_labels": self.soundboard_labels,
        }


def _fps_sb_tr() -> Dict[str, str]:
    return {
        "call_1": "Beyler toplanın, birlikte basıyoruz durmak yok!",
        "call_2": "Eco kalıyoruz, boşuna para harcamayın.",
        "call_3": "Helal olsun, tertemiz vuruş!",
        "call_4": "Arkana bak, arkanda adam var!",
        "call_5": "GG beyler, elinize sağlık.",
        "call_6": "Info verin, ses kasamıyorum.",
        "call_7": "Rotate edin, o site düştü.",
        "call_8": "Utility atıyorum, bas!",
    }


def _fps_sb_en() -> Dict[str, str]:
    return {
        "call_1": "Stack up, we hit together, no stopping!",
        "call_2": "Eco round, don't buy.",
        "call_3": "Clean frag, that's how you do it!",
        "call_4": "Watch your back, he's behind you!",
        "call_5": "GG boys, well played.",
        "call_6": "Call it out, I can't hear a thing.",
        "call_7": "Rotate, that site is gone.",
        "call_8": "Utility out, go!",
    }


FPS_LABELS = {
    "call_1": "🏃 Bas / Rush",
    "call_2": "💰 Eco / Save",
    "call_3": "🔥 Helal",
    "call_4": "⚠️ Arkanda",
    "call_5": "🤝 GG",
    "call_6": "📡 Info",
    "call_7": "↩️ Rotate",
    "call_8": "💥 Utility",
}

GENERIC_LABELS = {
    "call_1": "⚡ Hype",
    "call_2": "🧠 Focus",
    "call_3": "🔥 Helal",
    "call_4": "⚠️ Dikkat",
    "call_5": "🤝 GG",
    "call_6": "📡 Info",
    "call_7": "😂 Espri",
    "call_8": "🛡️ Sakin ol",
}


PROFILES: Dict[str, GameProfile] = {}


def _add(p: GameProfile) -> None:
    PROFILES[p.id] = p


_add(GameProfile(
    id="generic",
    name="Genel / Tüm Oyunlar",
    genre="generic",
    icon="🎮",
    chat_key="enter",
    popular=True,
    flavor_tr="Şu an genel oyun sohbetindesin. Kısa, doğal ve mikrofonluk cümleler kur. Oyuna özel jargon uydurma, evrensel oyuncu dili kullan.",
    flavor_en="You are in generic game voice chat. Keep lines short and spoken. No fake callouts.",
    soundboard_tr={
        "call_1": "Hadi beyler, bu el bizim!",
        "call_2": "Focuslanın, acele etmeyin.",
        "call_3": "Helal, güzel oynadık.",
        "call_4": "Dikkat, bir şeyler ters gidiyor.",
        "call_5": "GG, elinize sağlık.",
        "call_6": "Bir info düşer misiniz?",
        "call_7": "Pingim var ama devam ediyoruz.",
        "call_8": "Sakin olun, çeviririz.",
    },
    soundboard_en={
        "call_1": "Lock in, this one's ours!",
        "call_2": "Slow down and focus.",
        "call_3": "Nice, that's the stuff.",
        "call_4": "Heads up, something's off.",
        "call_5": "GG, well played.",
        "call_6": "Can I get a callout?",
        "call_7": "Lag spike, still in it.",
        "call_8": "Stay calm, we can flip this.",
    },
    soundboard_labels=GENERIC_LABELS,
    offline_tr=[
        "Hadi beyler, bu el bizim!",
        "Focuslanın, acele etmeyin.",
        "Helal, güzel oynadık.",
        "Sakin olun, çeviririz.",
    ],
    offline_en=[
        "Lock in, this one's ours!",
        "Slow down and focus.",
        "Nice, that's the stuff.",
        "Stay calm, we can flip this.",
    ],
))

_add(GameProfile(
    id="cs2",
    name="Counter-Strike 2",
    genre="tactical_fps",
    icon="🔫",
    chat_key="y",
    ptt_key="v",
    supports_gsi=True,
    steam_appids=["730"],
    processes=["cs2.exe"],
    window_needles=["counter-strike"],
    install_folders=["Counter-Strike Global Offensive", "Counter-Strike 2"],
    popular=True,
    flavor_tr="CS2 sohbetindesin. Kısa, doğal ve gerçek oyuncu gibi konuş. Bilmediğin pozisyon veya aksiyon uydurma.",
    flavor_en="You are in CS2 chat. Keep lines short, casual, and real. Never invent positions, money, or unperformed actions.",
    soundboard_tr=_fps_sb_tr() | {"call_8": "Flash atıyorum, girin!"},
    soundboard_en=_fps_sb_en() | {"call_8": "Flashing now, go in!"},
    soundboard_labels={
        "call_1": "🏃 B Rush",
        "call_2": "💰 Eco",
        "call_3": "🔥 Helal",
        "call_4": "⚠️ Arkanda",
        "call_5": "🤝 GG",
        "call_6": "📡 Info",
        "call_7": "🎭 Fake",
        "call_8": "💥 Flash",
    },
))

_add(GameProfile(
    id="valorant",
    name="Valorant",
    genre="tactical_fps",
    icon="🎯",
    chat_key="enter",
    processes=["VALORANT-Win64-Shipping.exe", "VALORANT.exe"],
    window_needles=["valorant"],
    install_folders=["VALORANT"],
    popular=True,
    flavor_tr="Valorant sesli sohbetindesin. Agent, spike, ult, peek, default jargonu kullan. Kısa callout.",
    flavor_en="Valorant voice chat. Use agent/spike/ult/peek jargon. Short callouts only.",
    soundboard_tr=_fps_sb_tr() | {
        "call_1": "Spike'a basıyoruz, ulti hazır olan söylesin!",
        "call_7": "Default oynayın, acele peek atmayın.",
        "call_8": "Ultimi atıyorum, peşimden gelin!",
    },
    soundboard_en=_fps_sb_en() | {
        "call_1": "We plant, call your ults!",
        "call_7": "Play default, no ego peeks.",
        "call_8": "Ult out, swing with me!",
    },
    soundboard_labels={
        "call_1": "Spike",
        "call_2": "Eco",
        "call_3": "Ace vibes",
        "call_4": "Flank",
        "call_5": "GG",
        "call_6": "Info",
        "call_7": "Default",
        "call_8": "Ult",
    },
))

_add(GameProfile(
    id="lol",
    name="League of Legends",
    genre="moba",
    icon="🐉",
    chat_key="enter",
    processes=["League of Legends.exe", "LeagueClient.exe", "LeagueClientUx.exe"],
    window_needles=["league of legends"],
    install_folders=["League of Legends"],
    popular=True,
    flavor_tr="LoL takım sohbetindesin. Gank, objective, drag, baron, freeze, roam jargonu. Tilt etme, kısa ve net ol.",
    flavor_en="LoL team chat. Gank, objective, dragon, baron, freeze, roam. No paragraphs.",
    soundboard_tr={
        "call_1": "Grup olun, objective şimdi!",
        "call_2": "Gank geliyor, geri çekil.",
        "call_3": "Helal, güzel fight!",
        "call_4": "Haritayı izleyin, kayıp var.",
        "call_5": "GG, elinize sağlık.",
        "call_6": "Mavi/kırmızı info verin.",
        "call_7": "Pushlamayın, grup bekleyin.",
        "call_8": "Baron/drag bakın, reset atmayın.",
    },
    soundboard_en={
        "call_1": "Group now, objective is up!",
        "call_2": "Gank incoming, back off.",
        "call_3": "Nice fight, that's the one.",
        "call_4": "Watch map, someone is missing.",
        "call_5": "GG, well played.",
        "call_6": "Call jungle camps please.",
        "call_7": "Don't push, wait for group.",
        "call_8": "Check baron, don't reset.",
    },
    soundboard_labels={
        "call_1": "🎯 Objective",
        "call_2": "⚠️ Gank",
        "call_3": "🔥 Helal",
        "call_4": "🗺️ MIA",
        "call_5": "GG",
        "call_6": "Info",
        "call_7": "Grup",
        "call_8": "Baron",
    },
))

_add(GameProfile(
    id="dota2",
    name="Dota 2",
    genre="moba",
    icon="🛡️",
    steam_appids=["570"],
    processes=["dota2.exe"],
    window_needles=["dota 2"],
    popular=True,
    flavor_tr="Dota 2 sohbetindesin. Smoke gank, Roshan, BKB, buyback, pull, stack, ward, high ground jargonu. Kısa ve net call.",
    flavor_en="Dota 2 voice. Smoke gank, Roshan, BKB, buyback, pull, stack, ward, high ground. Short calls.",
    soundboard_tr={
        "call_1": "Smoke çıkıyoruz, hemen toplanın!",
        "call_2": "Geri çekil, BKB yok fight'a girme.",
        "call_3": "Helal, tertemiz teamfight!",
        "call_4": "Haritada kimse yok, gank geliyor dikkat!",
        "call_5": "GG WP, elinize sağlık.",
        "call_6": "Ward ve vision lazım, destek atın.",
        "call_7": "Buyback saklayın, yüksek zemini tutalım.",
        "call_8": "Roshan zamanı, hemen pit'e toplanın!",
    },
    soundboard_en={
        "call_1": "Smoke up, group right now!",
        "call_2": "Back off, no BKB, don't fight.",
        "call_3": "Clean teamfight, huge play!",
        "call_4": "Everyone's missing, watch for smoke gank!",
        "call_5": "GG WP, well played.",
        "call_6": "Need wards and vision here.",
        "call_7": "Save buyback, hold high ground.",
        "call_8": "Roshan is free, get to the pit!",
    },
    soundboard_labels={
        "call_1": "💨 Smoke",
        "call_2": "🛡️ Geri/BKB",
        "call_3": "🔥 Helal",
        "call_4": "⚠️ MIA/Gank",
        "call_5": "🤝 GG",
        "call_6": "👁️ Ward",
        "call_7": "💰 Buyback",
        "call_8": "👹 Roshan",
    },
))

_add(GameProfile(
    id="apex",
    name="Apex Legends",
    genre="battle_royale",
    icon="🪂",
    processes=["r5apex.exe", "ApexLegends.exe"],
    window_needles=["apex legends"],
    popular=True,
    flavor_tr="Apex Legends squad sohbeti. Ring, third party, cracked, shield bat, ping, revive, high ground. Kısa squad callout.",
    flavor_en="Apex squad chat. Ring, third party, cracked, shield bat, ping, revive, high ground. Short calls.",
    soundboard_tr={
        "call_1": "Biri cracked, hemen üstüne basıyoruz!",
        "call_2": "Third party geliyor, geri çekilin!",
        "call_3": "Helal, squad silindi tertemiz!",
        "call_4": "Arkamızdan squad geliyor, dikkat!",
        "call_5": "GG squad, elinize sağlık.",
        "call_6": "Ping atın, nereden sıkıyorlar?",
        "call_7": "Ring kapanıyor, erken rotate atalım.",
        "call_8": "Shield basıyorum, iki saniye koruyun.",
    },
    soundboard_en={
        "call_1": "One's cracked, ape them now!",
        "call_2": "Third party incoming, pull back!",
        "call_3": "Squad wiped, super clean!",
        "call_4": "Team behind us, watch your back!",
        "call_5": "GG squad, well played.",
        "call_6": "Ping them, where are shots from?",
        "call_7": "Ring's closing, rotate early.",
        "call_8": "Popping a bat, cover me two secs.",
    },
    soundboard_labels={
        "call_1": "⚡ Push/Cracked",
        "call_2": "⚠️ 3rd Party",
        "call_3": "🔥 Wipe",
        "call_4": "👀 Arka",
        "call_5": "🤝 GG",
        "call_6": "📍 Ping",
        "call_7": "⭕ Ring",
        "call_8": "🔋 Bat/Heal",
    },
))

_add(GameProfile(
    id="fortnite",
    name="Fortnite",
    genre="battle_royale",
    icon="🏗️",
    processes=["FortniteClient-Win64-Shipping.exe"],
    window_needles=["fortnite"],
    popular=True,
    flavor_tr="Fortnite squad sohbeti. Storm, rotate, box fight, mats, build, shield, reboot van, third party. Kısa ve net.",
    flavor_en="Fortnite squad chat. Storm, rotate, box fight, mats, build, shield, reboot van, third party. Keep it short.",
    soundboard_tr={
        "call_1": "White vurdum, kutusuna basıyoruz!",
        "call_2": "Mats azaldı, fazla harcamayın geri çekil.",
        "call_3": "Helal, tertemiz box fight!",
        "call_4": "Third party geliyor, box yapın!",
        "call_5": "GG squad, Victory Royale!",
        "call_6": "Shield veya mini olan var mı?",
        "call_7": "Storm geliyor, hemen zone'a rotate!",
        "call_8": "Kartı alıyorum, reboot van'e gidiyoruz.",
    },
    soundboard_en={
        "call_1": "Hit him white, jump in his box!",
        "call_2": "Low on mats, don't overbuild, back up.",
        "call_3": "Clean box fight, nice!",
        "call_4": "Third party incoming, box up!",
        "call_5": "GG squad, Victory Royale!",
        "call_6": "Anyone got minis or big pots?",
        "call_7": "Storm's moving, rotate to zone now!",
        "call_8": "Grabbing your card, heading to reboot.",
    },
    soundboard_labels={
        "call_1": "📦 Box Push",
        "call_2": "🪵 Mats",
        "call_3": "🔥 Helal",
        "call_4": "⚠️ 3rd Party",
        "call_5": "👑 GG",
        "call_6": "🧪 Shield",
        "call_7": "🌪️ Storm",
        "call_8": "🚐 Reboot",
    },
))

_add(GameProfile(
    id="warzone",
    name="Call of Duty: Warzone",
    genre="battle_royale",
    icon="🪖",
    processes=["cod.exe", "ModernWarfare.exe", "Warzone.exe"],
    window_needles=["warzone", "call of duty"],
    popular=True,
    flavor_tr="Warzone squad sohbeti. Loadout, UAV, gulag, gas, buy station, plate, live ping. Kısa call.",
    flavor_en="Warzone squad chat. Loadout, UAV, gulag, gas, buy station, plate, live ping. Short calls.",
    soundboard_tr={
        "call_1": "Birini down ettim, full basıyoruz!",
        "call_2": "Plate basıyorum, bir saniye bekleyin.",
        "call_3": "Helal, takım temizlendi!",
        "call_4": "Çatıda sniper var, kafanı çıkarma!",
        "call_5": "GG squad, temiz maçtı.",
        "call_6": "UAV açın, etrafı görelim.",
        "call_7": "Gaz geliyor, erken rotate atalım.",
        "call_8": "Buy station'a gidiyorum, seni geri alacağım.",
    },
    soundboard_en={
        "call_1": "Got one downed, full send now!",
        "call_2": "Plating up, give me a second.",
        "call_3": "Team wipe, clean work!",
        "call_4": "Sniper on the roof, stay low!",
        "call_5": "GG squad, solid match.",
        "call_6": "Pop a UAV, let's see who's near.",
        "call_7": "Gas is moving, rotate early.",
        "call_8": "Heading to buy station to buy you back.",
    },
    soundboard_labels={
        "call_1": "⚡ Push/Down",
        "call_2": "🛡️ Plate",
        "call_3": "🔥 Wipe",
        "call_4": "🎯 Sniper",
        "call_5": "🤝 GG",
        "call_6": "📡 UAV",
        "call_7": "☁️ Gas",
        "call_8": "🛒 Buy Back",
    },
))

_add(GameProfile(
    id="overwatch2",
    name="Overwatch 2",
    genre="hero_shooter",
    icon="🦸",
    processes=["Overwatch.exe", "Overwatch2.exe"],
    window_needles=["overwatch"],
    popular=True,
    flavor_tr="Overwatch 2 takım sohbeti. Group up, ult economy, high ground, payload, support, peel, stagger yapma. Kısa.",
    flavor_en="Overwatch 2 team chat. Group up, ult economy, high ground, payload, support, peel, no stagger. Short.",
    soundboard_tr={
        "call_1": "Group up, tek tek ölmeyin birlikte basıyoruz!",
        "call_2": "Stagger olmayın, reset atıp toplanın.",
        "call_3": "Helal, tertemiz team kill!",
        "call_4": "Arkada flanker var, support'a peel atın!",
        "call_5": "GG takım, elinize sağlık.",
        "call_6": "High ground'u alın, aşağıda kalmayın.",
        "call_7": "Payload'a dokunun, süre bitiyor!",
        "call_8": "Ultim hazır, kombo yapalım!",
    },
    soundboard_en={
        "call_1": "Group up, stop trickling in!",
        "call_2": "Don't stagger, fall back and reset.",
        "call_3": "Huge team kill, let's go!",
        "call_4": "Flanker in the backline, peel for supports!",
        "call_5": "GG team, well played.",
        "call_6": "Take high ground, don't fight low.",
        "call_7": "Touch payload, overtime is ticking!",
        "call_8": "Ult is ready, let's combo!",
    },
    soundboard_labels={
        "call_1": "🤝 Group Up",
        "call_2": "↩️ Reset",
        "call_3": "🔥 Team Kill",
        "call_4": "🛡️ Peel",
        "call_5": "🤝 GG",
        "call_6": "⛰️ High Ground",
        "call_7": "🛒 Payload",
        "call_8": "💥 Ult Combo",
    },
))

_add(GameProfile(
    id="r6s",
    name="Rainbow Six Siege",
    genre="tactical_fps",
    icon="🧱",
    steam_appids=["359550"],
    processes=["RainbowSix.exe", "RainbowSix_Vulkan.exe"],
    window_needles=["rainbow six"],
    popular=True,
    flavor_tr="R6 Siege. Drone, reinforce, plant, roam, breach, callout. Kısa taktik cümle.",
    flavor_en="Siege voice. Drone, reinforce, plant, roam, breach, callout. Short tactics.",
    soundboard_tr=_fps_sb_tr() | {"call_2": "Duvarları reinforce edin, roam dikkat.", "call_8": "Drone atıyorum, açıyı temizliyorum!"},
    soundboard_en=_fps_sb_en() | {"call_2": "Reinforce walls, watch for roamers.", "call_8": "Droning in now, clearing angles!"},
    soundboard_labels=FPS_LABELS | {"call_2": "🧱 Reinforce", "call_8": "🤖 Drone"},
))

_add(GameProfile(
    id="pubg",
    name="PUBG",
    genre="battle_royale",
    icon="🎒",
    steam_appids=["578080"],
    processes=["TslGame.exe"],
    window_needles=["pubg", "battlegrounds"],
    popular=True,
    flavor_tr="PUBG squad sohbeti. Zone/circle, compound, araç, smoke, knock, third party, drop. Kısa.",
    flavor_en="PUBG squad chat. Zone/circle, compound, vehicle, smoke, knock, third party, drop. Short.",
    soundboard_tr={
        "call_1": "Birini knock ettim, üstlerine basıyoruz!",
        "call_2": "Smoke at, arkadaşımızı kaldıralım.",
        "call_3": "Helal, tertemiz sprey!",
        "call_4": "Karşı compound'da adam var, dikkat!",
        "call_5": "GG beyler, tavuk yemeği bizim!",
        "call_6": "Derece verin, kaç yönünde?",
        "call_7": "Zone daralıyor, araca binip dönelim.",
        "call_8": "Boost ve ilk yardım basıyorum, bekleyin.",
    },
    soundboard_en={
        "call_1": "Got a knock, push them now!",
        "call_2": "Throw smoke, let's get the revive.",
        "call_3": "Clean spray, nice shots!",
        "call_4": "Enemies in the opposite compound!",
        "call_5": "GG boys, Winner Winner Chicken Dinner!",
        "call_6": "Call the bearing, what degree?",
        "call_7": "Zone's shrinking, grab the car and rotate.",
        "call_8": "Popping a first aid and boost, hold on.",
    },
    soundboard_labels={
        "call_1": "⚡ Knock Push",
        "call_2": "💨 Smoke/Rev",
        "call_3": "🔥 Helal",
        "call_4": "🏠 Compound",
        "call_5": "🍗 GG",
        "call_6": "🧭 Yön",
        "call_7": "🚗 Zone",
        "call_8": "💊 Heal",
    },
))

_add(GameProfile(
    id="rust",
    name="Rust",
    genre="survival",
    icon="🦀",
    steam_appids=["252490"],
    processes=["RustClient.exe", "Rust.exe"],
    window_needles=["rust"],
    popular=True,
    flavor_tr="Rust takım/clan sohbeti. Raid, roof, kit, farm, online raid. Kısa ve tetikte.",
    flavor_en="Rust clan chat. Raid, roof, kit, farm. Stay sharp and short.",
    soundboard_tr={
        "call_1": "Online var, acele etmeyin.",
        "call_2": "Farm'a çıkıyoruz, kit alın.",
        "call_3": "Helal, güzel vuruş.",
        "call_4": "Roof'ta adam var!",
        "call_5": "GG, base duruyor.",
        "call_6": "TC ve tool cupboard kontrol.",
        "call_7": "Çekil, sayımız yetmez.",
        "call_8": "Kit drop, bana da bir tane.",
    },
    soundboard_en={
        "call_1": "They're online, slow down.",
        "call_2": "We're farming, grab kits.",
        "call_3": "Nice shot.",
        "call_4": "Roof camper!",
        "call_5": "GG, base is still up.",
        "call_6": "Check TC.",
        "call_7": "Back off, we don't have numbers.",
        "call_8": "Kit drop, one for me too.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="lethal_company",
    name="Lethal Company",
    genre="coop_horror",
    icon="📦",
    steam_appids=["1966720"],
    processes=["Lethal Company.exe"],
    window_needles=["lethal company"],
    popular=True,
    flavor_tr="Lethal Company walkie sohbeti. Quota, coil, bracken, loot, ship. Korku + komedi, kısa.",
    flavor_en="Lethal Company walkie. Quota, coil-head, bracken, loot, ship. Spooky-funny, short.",
    soundboard_tr={
        "call_1": "Gemiye dönün, quota yetti!",
        "call_2": "Ses var, ışığı kapatın.",
        "call_3": "Helal, güzel loot.",
        "call_4": "Arkanda bir şey var, koş!",
        "call_5": "GG, bu geceyi çıkardık.",
        "call_6": "Neredesiniz, ping atın.",
        "call_7": "Coil-head, bakışınızı kaçırmayın.",
        "call_8": "Beni kaldırın, düştüm.",
    },
    soundboard_en={
        "call_1": "Back to the ship, quota is done!",
        "call_2": "I hear it, lights off.",
        "call_3": "Nice loot.",
        "call_4": "Something behind you, run!",
        "call_5": "We made the night.",
        "call_6": "Where are you, ping it.",
        "call_7": "Coil-head, don't look away.",
        "call_8": "I'm down, come get me.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="gta5",
    name="GTA V / FiveM",
    genre="sandbox",
    icon="🚗",
    processes=["GTA5.exe", "FiveM.exe", "FiveM_GTAProcess.exe", "PlayGTAV.exe"],
    window_needles=["grand theft auto", "fivem", "gta v"],
    install_folders=["Grand Theft Auto V", "FiveM"],
    popular=True,
    flavor_tr="GTA / FiveM RP veya kafa sesi. Rol yapabilirsin ama cümleler kısa ve mikrofonluk. Polis, chase, job jargonu.",
    flavor_en="GTA / FiveM voice. Short RP or chaos lines. Cops, chase, jobs.",
    soundboard_tr={
        "call_1": "Arabaya bin, gidiyoruz!",
        "call_2": "Polis arkada, kaybolun.",
        "call_3": "Helal kanka, temiz iş.",
        "call_4": "Arkanda biri var, dönme.",
        "call_5": "İş bitti, dağılın.",
        "call_6": "Konum at, neredesin?",
        "call_7": "Rol bozmayın, in-character kalın.",
        "call_8": "Bana bir araç lazım hemen.",
    },
    soundboard_en={
        "call_1": "Get in the car, we're moving!",
        "call_2": "Cops on us, scatter.",
        "call_3": "Clean work, let's go.",
        "call_4": "Someone behind you.",
        "call_5": "Job's done, split.",
        "call_6": "Drop a pin, where are you?",
        "call_7": "Stay in character.",
        "call_8": "I need a car right now.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="minecraft",
    name="Minecraft",
    genre="sandbox",
    icon="⛏️",
    processes=["javaw.exe", "Minecraft.Windows.exe", "Minecraft.exe"],
    window_needles=["minecraft"],
    popular=True,
    flavor_tr="Minecraft sesli sohbet. Base, nether, raid, diamond, wolf. Kısa ve samimi.",
    flavor_en="Minecraft VC. Base, nether, raid, diamonds. Short and friendly.",
    soundboard_tr={
        "call_1": "Base'e dönün, gece geliyor!",
        "call_2": "Nether kapısı açık, bekleyin.",
        "call_3": "Helal, güzel loot.",
        "call_4": "Arkanda creeper!",
        "call_5": "GG, bu raid bitti.",
        "call_6": "Koordinat atın.",
        "call_7": "Yemek yapalım, açız.",
        "call_8": "Beni kaldır, lava'ya düştüm.",
    },
    soundboard_en={
        "call_1": "Back to base, night is coming!",
        "call_2": "Nether portal is open, wait.",
        "call_3": "Nice loot.",
        "call_4": "Creeper behind you!",
        "call_5": "Raid's done.",
        "call_6": "Drop coords.",
        "call_7": "Let's cook, I'm starving.",
        "call_8": "Help, I fell in lava.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="roblox",
    name="Roblox",
    genre="sandbox",
    icon="🟦",
    processes=["RobloxPlayerBeta.exe", "Roblox.exe"],
    window_needles=["roblox"],
    popular=True,
    flavor_tr="Roblox sesli sohbet. Kısa, eğlenceli, toksik olmadan esprili.",
    flavor_en="Roblox VC. Short, funny, keep it light.",
    soundboard_tr={
        "call_1": "Buraya gelin, şov başlıyor!",
        "call_2": "Bekle, yükleniyor.",
        "call_3": "Helal, nasıl yaptın bunu?",
        "call_4": "Kaç, arkamızdalar!",
        "call_5": "GG, bir el daha.",
        "call_6": "Neredesiniz ya?",
        "call_7": "Takım olun, dağılmayın.",
        "call_8": "Sakin, bu bir oyun.",
    },
    soundboard_en={
        "call_1": "Come here, showtime!",
        "call_2": "Wait, still loading.",
        "call_3": "How did you even do that?",
        "call_4": "Run, they're on us!",
        "call_5": "GG, one more.",
        "call_6": "Where are you?",
        "call_7": "Stick together.",
        "call_8": "Relax, it's a game.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="helldivers2",
    name="Helldivers 2",
    genre="coop",
    icon="🦅",
    steam_appids=["553850"],
    processes=["helldivers2.exe", "Helldivers2.exe"],
    window_needles=["helldivers"],
    popular=True,
    flavor_tr="Helldivers 2. Democracy, stratagem, extract, friendly fire. Askeri-komik kısa emirler.",
    flavor_en="Helldivers 2. Democracy, stratagem, extract, friendly fire. Military-funny short orders.",
    soundboard_tr=_fps_sb_tr() | {"call_1": "Extract'e! Demokrasi bekler.", "call_8": "Stratagem atıyorum, çekilin!"},
    soundboard_en=_fps_sb_en() | {"call_1": "To extract! Democracy waits.", "call_8": "Stratagem inbound, move!"},
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="marvel_rivals",
    name="Marvel Rivals",
    genre="hero_shooter",
    icon="🦸",
    processes=["MarvelRivals.exe"],
    window_needles=["marvel rivals"],
    popular=True,
    flavor_tr="Marvel Rivals. Ult, dive, support, objective. Kısa hero-shooter call.",
    flavor_en="Marvel Rivals. Ult, dive, support, objective. Short hero-shooter calls.",
    soundboard_tr=_fps_sb_tr(),
    soundboard_en=_fps_sb_en(),
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="deadlock",
    name="Deadlock",
    genre="moba_shooter",
    icon="🔮",
    steam_appids=["1422450"],
    processes=["deadlock.exe"],
    window_needles=["deadlock"],
    popular=True,
    flavor_tr="Deadlock. Lane, soul, urn, gank. Kısa.",
    flavor_en="Deadlock. Lane, souls, urn, gank. Short.",
    soundboard_tr=_fps_sb_tr(),
    soundboard_en=_fps_sb_en(),
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="discord",
    name="Discord",
    genre="voice",
    icon="💬",
    processes=["Discord.exe"],
    window_needles=["discord"],
    inject_mic=True,
    popular=True,
    flavor_tr="Discord ses kanalındasın, oyun karışık olabilir. Kısa, doğal sohbet cümleleri. Callout uydurma.",
    flavor_en="Discord voice channel. Natural short banter, don't invent fake in-game callouts.",
    soundboard_tr={
        "call_1": "Sesim geliyor mu?",
        "call_2": "Bir saniye, ayar bakıyorum.",
        "call_3": "Helal, çok iyiydi.",
        "call_4": "Bekle, bir şey oldu.",
        "call_5": "GG, güzel sohbet.",
        "call_6": "Tekrar söyler misin?",
        "call_7": "Şaka maka ciddi konuşayım.",
        "call_8": "Sakin, bağırma.",
    },
    soundboard_en={
        "call_1": "Can you hear me?",
        "call_2": "One sec, checking settings.",
        "call_3": "That was actually good.",
        "call_4": "Hold up, something happened.",
        "call_5": "GG, good talk.",
        "call_6": "Say that again?",
        "call_7": "Jokes aside for a second.",
        "call_8": "Calm down, no yelling.",
    },
    soundboard_labels=GENERIC_LABELS,
))

# --- Popüler ARPG, Extraction, Spor & RPG Oyunları ---
_add(GameProfile(
    id="poe2",
    name="Path of Exile 2",
    genre="arpg",
    icon="⚔️",
    steam_appids=["2694490"],
    processes=["PathOfExileSteam.exe", "PathOfExile.exe", "PathOfExile_x64.exe"],
    window_needles=["path of exile"],
    install_folders=["Path of Exile 2"],
    popular=True,
    flavor_tr="Path of Exile 2 parti/global sohbet. Waystone, Atlas, boss, divine/exalted, rare, trade, flask, breach, ritual. Kısa ARPG cümleleri.",
    flavor_en="PoE2 party chat. Waystones, Atlas, boss, divines/exalted, rares, trade, flasks, breach, ritual. Short ARPG lines.",
    soundboard_tr={
        "call_1": "Boss'a basıyoruz, flaskları doldurun!",
        "call_2": "Loot'u paylaşın, rare kaçmasın.",
        "call_3": "Helal, boss düştü.",
        "call_4": "Kaçın, mekanik geliyor!",
        "call_5": "GG, map bitti.",
        "call_6": "Trade atayım, fiyat söyleyin.",
        "call_7": "Portal açıyorum, çıkın.",
        "call_8": "Bana bir anlık, build ayarlıyorum.",
    },
    soundboard_en={
        "call_1": "Boss now, flasks up!",
        "call_2": "Share loot, don't leave rares.",
        "call_3": "Boss is down, nice.",
        "call_4": "Move, mechanic incoming!",
        "call_5": "GG, map done.",
        "call_6": "Whisper me a price.",
        "call_7": "Portal's up, get out.",
        "call_8": "One sec, tweaking the build.",
    },
    soundboard_labels={
        "call_1": "👹 Boss",
        "call_2": "💎 Loot",
        "call_3": "🔥 Helal",
        "call_4": "⚠️ Mekanik",
        "call_5": "GG",
        "call_6": "Trade",
        "call_7": "Portal",
        "call_8": "Build",
    },
))

_add(GameProfile(
    id="peak",
    name="PEAK",
    genre="coop",
    icon="🏔️",
    steam_appids=["3527290"],
    processes=["PEAK.exe"],
    window_needles=["peak"],
    install_folders=["PEAK"],
    flavor_tr=(
        "PEAK co-op tırmanış sesli sohbetindesin. "
        "Sadece şu dünyadan konuş: stamina, ip, sis, sırt çantası, tutunma, düşme, zirve, scout, pişirme. "
        "YASAK: flash, flaş, eco, rush B, site, spike, AWP, clutch, plant, defuse, B rush. "
        "Bu oyun CS2 veya Valorant değil."
    ),
    flavor_en=(
        "PEAK co-op climbing voice chat. Talk only about stamina, rope, fog, backpack, holds, falling, summit. "
        "FORBIDDEN: flash, eco, rush B, site, spike, AWP, clutch, plant, defuse. This is not CS2."
    ),
    offline_tr=[
        "Stamina bitti kanka, bir saniye bekleyin.",
        "İp at şuraya, takıldım!",
        "Sis geliyor, acele edin tutunun!",
        "Aşağı düşüyorum, biriniz tutun!",
        "Zirve yakın, dağılmayın.",
        "Çantayı bırakma, item lazım.",
    ],
    offline_en=[
        "No stamina, wait up!",
        "Throw a rope, I'm stuck!",
        "Fog's coming, grab on!",
        "I'm slipping, catch me!",
        "Summit's close, stay together.",
        "Don't drop the pack.",
    ],
    macro_fallbacks_tr={
        "roast": [
            "Tırmanışın o kadar kötü ki dağ senin yerine iniyor.",
            "Stamina'yı ayaklarınla mı harcıyorsun kardeşim?",
            "İpi tutacağına boşluğa selam çakıyorsun.",
        ],
        "excuse": [
            "Stamina barı tam o anda tatile çıktı yemin ederim.",
            "Sis gözüme kaçtı, uçurumu merdiven sandım.",
            "Sırt çantası birden 40 kilo oldu, fizik bozuldu.",
        ],
        "grok": [
            "Dağ bile senin düşüşünü izleyip not aldı.",
            "Zirveye değil merkeze, yerçekimine koçluk yapıyorsun.",
        ],
        "reply": [
            "Tamam kral, sen söyle ama ipi de at.",
            "Konuşma stamina yakıyor, tırman.",
        ],
        "hype": [
            "Hadi zirveye, ipi atın durmak yok!",
            "Sis gelse de çıkıyoruz, tutunun!",
            "Stamina doldu, basıyoruz tepeye!",
        ],
    },
    macro_fallbacks_en={
        "roast": ["Your climbing is so bad the mountain is walking down for you."],
        "excuse": ["My stamina bar went on vacation mid-jump."],
        "grok": ["Gravity just filed a restraining order against you."],
        "reply": ["Cool story, now throw the rope."],
        "hype": ["Summit now, ropes out, we climb!"],
    },
    soundboard_tr={
        "call_1": "İp at, burada takıldım!",
        "call_2": "Stamina bitti, bekleyin.",
        "call_3": "Helal, güzel tutunma.",
        "call_4": "Sis geliyor, acele edin!",
        "call_5": "Zirve, GG.",
        "call_6": "Aşağıdayım, konumuma bakın.",
        "call_7": "Çantayı bırakma, item lazım.",
        "call_8": "Düşüyorum, tutun!",
    },
    soundboard_en={
        "call_1": "Throw a rope, I'm stuck!",
        "call_2": "No stamina, wait up.",
        "call_3": "Nice hold.",
        "call_4": "Fog's coming, hurry!",
        "call_5": "Summit, GG.",
        "call_6": "I'm below you, look down.",
        "call_7": "Don't drop the pack.",
        "call_8": "I'm slipping, grab me!",
    },
    soundboard_labels={
        "call_1": "🪢 İp",
        "call_2": "💨 Stamina",
        "call_3": "🔥 Helal",
        "call_4": "🌫️ Sis",
        "call_5": "GG",
        "call_6": "Konum",
        "call_7": "Çanta",
        "call_8": "Düşme",
    },
))

_add(GameProfile(
    id="gow",
    name="God of War",
    genre="action",
    icon="🪓",
    steam_appids=["1593500"],
    processes=["GoW.exe", "godofwar.exe"],
    window_needles=["god of war"],
    install_folders=["GodOfWar", "God of War"],
    companion=True,
    inject_mic=False,
    flavor_tr="God of War için kulaklık arkadaşı gibi konuş. Mimir tadında kısa, mitolojik ve iğneleyici yorumlar. Savaş/keşif ipucu ver, nutuk yok.",
    flavor_en="Companion for God of War. Mimir-like short, mythic, dry remarks. Combat/explore tips, no speeches.",
    soundboard_tr={
        "call_1": "Kalkanı hazırla, combo'yu kaçırma.",
        "call_2": "Etrafı kolaçan et, bir sır var.",
        "call_3": "Güzel vuruş, tanrılar bile alkışlar.",
        "call_4": "Arkadan geliyor, dön!",
        "call_5": "Bu savaş bitti.",
        "call_6": "Rune'lara bak, kapı açılır.",
        "call_7": "Atreus'u açıkta bırakma.",
        "call_8": "Nefes al, öfkeni zamanla.",
    },
    soundboard_en={
        "call_1": "Shield up, don't drop the combo.",
        "call_2": "Scout the room, there's a secret.",
        "call_3": "Clean hit. Even the gods noticed.",
        "call_4": "Behind you, turn!",
        "call_5": "That fight is done.",
        "call_6": "Check the runes.",
        "call_7": "Don't leave the boy exposed.",
        "call_8": "Breathe. Time the rage.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="ff7r",
    name="FINAL FANTASY VII REMAKE",
    genre="jrpg",
    icon="🌟",
    steam_appids=["1462040"],
    processes=["ff7re.exe", "ff7remake.exe"],
    window_needles=["final fantasy vii"],
    install_folders=["FINAL FANTASY VII REMAKE"],
    companion=True,
    inject_mic=False,
    flavor_tr="FF7 Remake parti arkadaşı. Kısa savaş/keşif yorumu, materia, stagger, limit. Midgar esprisi serpiştir.",
    flavor_en="FF7 Remake party companion. Short combat/explore lines, materia, stagger, limit. Light Midgar flavor.",
    soundboard_tr={
        "call_1": "Stagger'a bas, limit biriksin!",
        "call_2": "Materia değiştir, element tutmuyor.",
        "call_3": "Helal, güzel rotation.",
        "call_4": "İyileştir, can düşük.",
        "call_5": "Bu fight bitti.",
        "call_6": "Sandık var, kaçırma.",
        "call_7": "Takımı değiştir, synergy dene.",
        "call_8": "Bir saniye, menüye bakıyorum.",
    },
    soundboard_en={
        "call_1": "Push stagger, build limit!",
        "call_2": "Swap materia, element is wrong.",
        "call_3": "Clean rotation.",
        "call_4": "Heal up, HP is low.",
        "call_5": "Fight's over.",
        "call_6": "Chest there, don't miss it.",
        "call_7": "Switch party, try synergy.",
        "call_8": "One sec, checking the menu.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="dmc5",
    name="Devil May Cry 5",
    genre="action",
    icon="😈",
    steam_appids=["601150"],
    processes=["DevilMayCry5.exe", "dmc5.exe"],
    window_needles=["devil may cry"],
    install_folders=["Devil May Cry 5"],
    companion=True,
    inject_mic=False,
    flavor_tr="DMC5 stil koçu. SSS, style switch, devil trigger. Kısa, havalı, iğneleyici.",
    flavor_en="DMC5 style coach. SSS, style switch, devil trigger. Short, cocky, stylish.",
    soundboard_tr={
        "call_1": "Style değiştir, SSS kaçmasın!",
        "call_2": "Jump cancel, yerde kalma.",
        "call_3": "Helal, bu SSS'likti.",
        "call_4": "Arkadan geliyor, enemy step!",
        "call_5": "Mission clear, stylish.",
        "call_6": "Kırmızı orb'ları kaçırma.",
        "call_7": "Devil Trigger şimdi.",
        "call_8": "Daha havalı ol, buton ezme.",
    },
    soundboard_en={
        "call_1": "Switch styles, don't drop SSS!",
        "call_2": "Jump cancel, don't sit there.",
        "call_3": "That's SSS material.",
        "call_4": "Enemy step, behind you!",
        "call_5": "Mission clear, stylish.",
        "call_6": "Don't miss the red orbs.",
        "call_7": "Devil Trigger now.",
        "call_8": "Be cooler. Stop mashing.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="bioshock_infinite",
    name="BioShock Infinite",
    genre="fps_story",
    icon="🕊️",
    processes=["BioshockInfinite.exe"],
    window_needles=["bioshock"],
    install_folders=["BioShock Infinite"],
    companion=True,
    inject_mic=False,
    flavor_tr="BioShock Infinite için kısa, atmosferik yoldaş yorumları. Columbia, vigors, Elizabeth. Spoiler sıkma.",
    flavor_en="BioShock Infinite companion. Short atmospheric remarks. Columbia, vigors, Elizabeth. No spoilers.",
    soundboard_tr={
        "call_1": "Vigor'ı değiştir, bu düşmana tutmuyor.",
        "call_2": "Sky-line'a bin, yükseklik al.",
        "call_3": "Güzel vuruş.",
        "call_4": "Arkanda, kapağı al.",
        "call_5": "Bu oda bitti.",
        "call_6": "Kilitli kapı, kod/anahtar bak.",
        "call_7": "Cephanen az, israf etme.",
        "call_8": "Bir nefes, hikayeyi kaçırma.",
    },
    soundboard_en={
        "call_1": "Swap vigor, this one's wrong.",
        "call_2": "Hit the sky-line, take height.",
        "call_3": "Clean shot.",
        "call_4": "Behind you, take cover.",
        "call_5": "Room's clear.",
        "call_6": "Locked door, look for a code.",
        "call_7": "Low ammo, don't spray.",
        "call_8": "Breathe. Don't skip the story.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="nms",
    name="No Man's Sky",
    genre="exploration",
    icon="🚀",
    processes=["NMS.exe", "NoMansSky.exe"],
    window_needles=["no man's sky"],
    install_folders=["No Man's Sky"],
    flavor_tr="No Man's Sky. Warp, sentinel, base, anomaly, multiplayer. Kısa kaşif sohbeti.",
    flavor_en="No Man's Sky. Warp, sentinels, base, anomaly, multiplayer. Short explorer chat.",
    soundboard_tr={
        "call_1": "Gemiye, sentinel geliyor!",
        "call_2": "Warp atmadan önce yakıt bak.",
        "call_3": "Güzel keşif, işaretledim.",
        "call_4": "Fırtına var, sığınak ara.",
        "call_5": "Anomaly'ye gidiyoruz.",
        "call_6": "Koordinat / glyph paylaş.",
        "call_7": "Base'i kur, salvaged data lazım.",
        "call_8": "Envanter doldu, boşalt.",
    },
    soundboard_en={
        "call_1": "Ship, now — sentinels inbound!",
        "call_2": "Check fuel before warp.",
        "call_3": "Nice find, I pinged it.",
        "call_4": "Storm coming, find shelter.",
        "call_5": "Heading to the Anomaly.",
        "call_6": "Share glyphs.",
        "call_7": "Drop a base, we need data.",
        "call_8": "Inventory's full, dump it.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="contra",
    name="Contra Anniversary Collection",
    genre="arcade",
    icon="🎮",
    steam_appids=["1018020"],
    processes=["ContraAnniversaryCollection.exe"],
    window_needles=["contra"],
    install_folders=["Contra Anniversary Collection"],
    companion=True,
    inject_mic=False,
    flavor_tr="Contra arcade koçu. Kısa, abartılı, run-and-gun. Spread gun esprisi serpiştir.",
    flavor_en="Contra arcade coach. Short, over-the-top run-and-gun lines.",
    soundboard_tr={
        "call_1": "Spread gun'ı alma, efsane ol!",
        "call_2": "Zıpla, mermi yağmuru geliyor.",
        "call_3": "Helal, boss'u yedik.",
        "call_4": "Altta tuzak var!",
        "call_5": "Stage clear!",
        "call_6": "1-up kaçırma.",
        "call_7": "Koop'ta dağılmayın.",
        "call_8": "Konami kodunu aklından çıkar.",
    },
    soundboard_en={
        "call_1": "Grab the spread, become legend!",
        "call_2": "Jump, bullet hell incoming.",
        "call_3": "Boss is toast.",
        "call_4": "Trap below!",
        "call_5": "Stage clear!",
        "call_6": "Don't miss the 1-up.",
        "call_7": "Stay together in co-op.",
        "call_8": "Forget the Konami code. Skill issue.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="rv_there_yet",
    name="RV There Yet?",
    genre="coop",
    icon="🚐",
    steam_appids=["3949040"],
    processes=["Ride.exe", "RVThereYet.exe"],
    window_needles=["rv there yet", "ride"],
    install_folders=["Ride"],
    flavor_tr="RV There Yet? co-op yolculuk. Direksiyon, kamp, uçurum, kaza. Kısa ve komik yol arkadaşı cümleleri.",
    flavor_en="RV There Yet? co-op road trip. Driving, camp, cliffs, crashes. Short funny passenger lines.",
    soundboard_tr={
        "call_1": "Fren yap, uçurum var!",
        "call_2": "Ben direksiyona geçeyim.",
        "call_3": "Helal park, nasıl sığdırdın?",
        "call_4": "Arkadan kamyon geliyor!",
        "call_5": "Kamp kurduk, GG.",
        "call_6": "Haritaya bak, kaybolduk.",
        "call_7": "Yakıt bitiyor, dur.",
        "call_8": "Düşme, beni de götürme.",
    },
    soundboard_en={
        "call_1": "Brake, cliff!",
        "call_2": "Let me drive.",
        "call_3": "How did you even park that?",
        "call_4": "Truck behind us!",
        "call_5": "Camp is up, GG.",
        "call_6": "Check the map, we're lost.",
        "call_7": "Fuel's almost gone, stop.",
        "call_8": "Don't fall and take me with you.",
    },
    soundboard_labels=GENERIC_LABELS,
))

_add(GameProfile(
    id="wow",
    name="World of Warcraft",
    genre="mmorpg",
    icon="🐺",
    processes=["Wow.exe", "WowClassic.exe"],
    window_needles=["world of warcraft"],
    popular=True,
    flavor_tr="WoW parti/raid sohbeti. Kick, interrupt, stack, spread, loot. Kısa.",
    flavor_en="WoW party/raid. Kick, interrupt, stack, spread, loot. Short.",
    soundboard_tr={
        "call_1": "Stack olun, AOE geliyor!",
        "call_2": "Kick kaçmasın, interrupt sayın.",
        "call_3": "Helal, boss düştü.",
        "call_4": "Spread, mekanik var.",
        "call_5": "GG raid.",
        "call_6": "Ready check atın.",
        "call_7": "Loot kurallarına uyun.",
        "call_8": "Wipe, tekrar setup.",
    },
    soundboard_en={
        "call_1": "Stack, AOE incoming!",
        "call_2": "Don't miss kicks.",
        "call_3": "Boss down, nice.",
        "call_4": "Spread for the mechanic.",
        "call_5": "GG raid.",
        "call_6": "Ready check.",
        "call_7": "Follow loot rules.",
        "call_8": "Wipe, reset.",
    },
    soundboard_labels=GENERIC_LABELS,
))


GENRE_MACROS_TR: Dict[str, Dict[str, List[str]]] = {
    "coop": {
        "roast": ["Takım oyununu tek başına batırıyorsun kanka.", "O hareketten sonra fizik motoru istifa etti."],
        "excuse": ["Kontrolcüm tam o anda kahve molasına çıktı.", "Ekran bir an dondu, ben değilim."],
        "grok": ["Bu play'den sonra takım sohbeti sessizliği seçti."],
        "reply": ["Tamam reis, sen söyle ama işi de yap."],
        "hype": ["Birlikte basıyoruz, dağılmak yok!"],
    },
    "arpg": {
        "roast": ["Build'in o kadar boş ki vendor bile acıyor.", "Boss seni görünce skip etmek istedi."],
        "excuse": ["Flask tam o anda tatile çıktı.", "Loot patladı, skill'i unuttum."],
        "grok": ["DPS'in ambient damage'dan düşük."],
        "reply": ["Trade sonra, önce boss bitsin."],
        "hype": ["Boss'a bas, flasklar dolu!"],
    },
    "action": {
        "roast": ["Combo'yu mutfakta mı kuruyorsun?", "Stil puanın yerlerde geziyor."],
        "excuse": ["Buton tam o anda yapıştı, donanımsal.", "Kamera bir an sinema moduna geçti."],
        "grok": ["Bu combo tutorial'ı bile kırardı."],
        "reply": ["Konuşma, combo'yu kaçırma."],
        "hype": ["Ritmi tut, şov şimdi!"],
    },
    "moba": {
        "roast": ["Haritayı duvar sanıyorsun kanka.", "Gank haberi sana postayla geliyor."],
        "excuse": ["Ward'ı kedi kapattı yemin ederim.", "Ping değil, kader."],
        "grok": ["Scoreboard senin aleyhine tanıklık ediyor."],
        "reply": ["Grup ol, nutuk sonra."],
        "hype": ["Objective şimdi, grup!"],
    },
    "battle_royale": {
        "roast": ["Rotate'in o kadar geç ki ring seni evlat edindi.", "Third party senin uzmanlık alanın, kendi takımına."],
        "excuse": ["Paraşüt birden turist moduna geçti.", "Loot menüsü savaş ilan etti."],
        "grok": ["Gulag bile seni geri istemez."],
        "reply": ["Pin at, konuşma."],
        "hype": ["Squad basıyor, dağılmayın!"],
    },
    "survival": {
        "roast": ["Base'in kartondan daha az dayanıklı.", "Farm'ın verimi sıfır, tilki bile geçti."],
        "excuse": ["Açlık barı mikrofonu kesti.", "Ayı kapıya geldi, taktiksel geri çekildim."],
        "grok": ["Doğa sana karşı kişisel almış."],
        "reply": ["Kit al, nutuk sonra."],
        "hype": ["Toplanın, bu raid bizim!"],
    },
    "sandbox": {
        "roast": ["Haritada kaybolmak senin ana görev.", "O hareket roleplay değil, kesinti."],
        "excuse": ["Araç fizik motoru bana küsmüş.", "GPS tam o anda şiir yazdı."],
        "grok": ["Ana görev: kaybolmak. Başarılısın."],
        "reply": ["Konum at, destan sonra."],
        "hype": ["Binin, gidiyoruz!"],
    },
    "arpg": {
        "roast": ["Boss mekaniğini yüzünle tanklamak yeni meta mı?", "Build rehberini tersten okumuşsun kanka."],
        "excuse": ["Flask'a bastım ama karakter susamamış.", "Ekran efektlerinden boss'u göremedim yeminle."],
        "grok": ["O kadar loot kastın hâlâ tek yiyorsun."],
        "reply": ["Portal aç, hikaye sonra."],
        "hype": ["Flaskları doldurun, boss'u eritiyoruz!"],
    },
    "extraction": {
        "roast": ["Extract kapısında çalıya kurban gitmek senin imzan.", "O kadar loot toplayıp Scav'e hediye ettin."],
        "excuse": ["Ağır kanama yüzünden ekran karardı, ses duyamadım.", "Çanta 60 kilo olunca adım atamadım."],
        "grok": ["Sigortadan bile dönmez o kit."],
        "reply": ["Ses kes, adım var."],
        "hype": ["Çantalar dolu, extract'a yürüyelim!"],
    },
    "sports": {
        "roast": ["Boş kaleye direği bulmak ayrı yetenek ister.", "Pas tuşu klavyeden söküldü herhalde."],
        "excuse": ["Topa dokunacaktım, boost tam o an bitti.", "Hakem net karşı takımdan, ofsayt yoktu."],
        "grok": ["Kendi kalene atsan daha şık olurdu."],
        "reply": ["Pas at, sonra konuş."],
        "hype": ["Önde pres, gol geliyor!"],
    },
    "generic": {
        "roast": ["Bu play'i anlatınca kimse inanmaz, o kadar kötü.", "Ellerin ayrı takımda oynuyor."],
        "excuse": ["Klavye bir an bağımsızlığını ilan etti.", "Lag değil, kareler bana küstü."],
        "grok": ["Bu hareketten sonra replay bile utanır."],
        "reply": ["Tamam kral, biraz da oynayalım."],
        "hype": ["Hadi, bu el bizim!"],
    },
}


_add(GameProfile(
    id="diablo4",
    name="Diablo IV",
    genre="arpg",
    icon="🔥",
    processes=["Diablo IV.exe"],
    window_needles=["diablo iv", "diablo 4"],
    popular=True,
    flavor_tr="Diablo IV parti sohbeti. Pit, Nightmare Dungeon, Helltide, World Boss, mythic/unique loot, aspect. Kısa ARPG dili.",
    flavor_en="Diablo IV party chat. Pit, Nightmare Dungeon, Helltide, World Boss, mythic loot, aspect. Short ARPG lines.",
    soundboard_tr={
        "call_1": "Pit'e giriyoruz, iksirleri basın!",
        "call_2": "Helltide açıldı, cinders toplayalım.",
        "call_3": "Helal, boss saniyede eridi!",
        "call_4": "Tek atan mekanik geliyor, kaçın!",
        "call_5": "GG, tertemiz run oldu.",
        "call_6": "Unique düştü mü, statlar nasıl?",
        "call_7": "Kasabaya portal açtım, çanta doldu.",
        "call_8": "World Boss başlıyor, toplanın!",
    },
    soundboard_en={
        "call_1": "Pushing Pit now, pop elixirs!",
        "call_2": "Helltide is up, let's farm cinders.",
        "call_3": "Boss melted in seconds, nice!",
        "call_4": "One-shot mechanic incoming, dodge!",
        "call_5": "GG, super clean run.",
        "call_6": "Any mythic or good unique drops?",
        "call_7": "Portaling to town, bags are full.",
        "call_8": "World Boss spawning, group up!",
    },
    soundboard_labels={"call_1": "🌀 Pit", "call_2": "🔥 Helltide", "call_3": "💥 Melt", "call_4": "⚠️ Dodge", "call_5": "🤝 GG", "call_6": "💎 Loot", "call_7": "🚪 Town", "call_8": "👹 Boss"},
))

_add(GameProfile(
    id="tarkov",
    name="Escape from Tarkov",
    genre="extraction",
    icon="🎒",
    processes=["EscapeFromTarkov.exe"],
    window_needles=["escapefromtarkov", "escape from tarkov"],
    popular=True,
    flavor_tr="Escape from Tarkov takım sohbeti. PMC, Scav, extract, loot, heavy bleed, ses kas, dorms. Kısa ve gergin callout.",
    flavor_en="Escape from Tarkov squad comms. PMC, Scav, extract, loot, heavy bleed, audio, dorms. Short tense comms.",
    soundboard_tr={
        "call_1": "Susun, yakında ayak sesi var!",
        "call_2": "Benim, ateş etme, zıplıyorum!",
        "call_3": "Helal, PMC düştü, etrafı temizle.",
        "call_4": "Ağır kanamam var, iki saniye sarıyorum.",
        "call_5": "GG, sağ salim extract olduk!",
        "call_6": "Çanta doldu, extract'a çıkalım artık.",
        "call_7": "Scav değil, full kitli PMC geliyor!",
        "call_8": "Neredesin, pozisyon söyle dost ateşi olmasın.",
    },
    soundboard_en={
        "call_1": "Quiet, footsteps right near us!",
        "call_2": "That's me, don't shoot, wiggling!",
        "call_3": "PMC down, clear the area first.",
        "call_4": "Heavy bleed, patching up, cover me.",
        "call_5": "GG, made it to extract alive!",
        "call_6": "Bags are full, let's head to extract.",
        "call_7": "Not a Scav, juiced PMC pushing!",
        "call_8": "Call your position, don't teamkill.",
    },
    soundboard_labels={"call_1": "👂 Ses", "call_2": "🙋 Benim!", "call_3": "💀 PMC Down", "call_4": "🩹 Bleed", "call_5": "🚪 Extract", "call_6": "🎒 Dolu", "call_7": "⚠️ Juiced", "call_8": "📍 Konum"},
))

_add(GameProfile(
    id="rocket_league",
    name="Rocket League",
    genre="sports",
    icon="🚗",
    steam_appids=["252950"],
    processes=["RocketLeague.exe"],
    window_needles=["rocket league"],
    popular=True,
    flavor_tr="Rocket League takım sohbeti. Kickoff, boost, pas, orta, rotation, aerial, save. Çok kısa hızlı call.",
    flavor_en="Rocket League comms. Kickoff, boost, pass, center, rotation, aerial, save. Super short fast calls.",
    soundboard_tr={
        "call_1": "Ben gidiyorum, top bende!",
        "call_2": "Boost yok, arkaya dönüyorum!",
        "call_3": "Ne goldü be, helal!",
        "call_4": "Orta açıyorum, hazır ol vur!",
        "call_5": "GG beyler, güzel maçtı.",
        "call_6": "Senin topun, ben kaledeyim.",
        "call_7": "Efsane kurtarış, helal!",
        "call_8": "Sakin, rotation'ı bozmayalım.",
    },
    soundboard_en={
        "call_1": "I got it, ball's mine!",
        "call_2": "Zero boost, rotating back!",
        "call_3": "What a banger, nice shot!",
        "call_4": "Centering it now, be ready!",
        "call_5": "GG boys, fun game.",
        "call_6": "All yours, I'm back post.",
        "call_7": "What a save, insane!",
        "call_8": "Calm down, keep the rotation clean.",
    },
    soundboard_labels={"call_1": "⚽ Bende", "call_2": "⛽ Boost Yok", "call_3": "🔥 Gol!", "call_4": "🎯 Orta", "call_5": "🤝 GG", "call_6": "🥅 Kaledeyim", "call_7": "🧤 Kurtarış", "call_8": "🔄 Rotate"},
))

_add(GameProfile(
    id="eafc",
    name="EA Sports FC",
    genre="sports",
    icon="⚽",
    processes=["FC25.exe", "FC24.exe", "FC26.exe"],
    window_needles=["ea sports fc", "fc 25", "fc 24", "fc 26"],
    popular=True,
    flavor_tr="EA Sports FC Pro Clubs/Co-op sohbeti. Pas, ara pas, orta, pres, ofsayt, kontra, defans. Kısa futbol dili.",
    flavor_en="EA Sports FC Pro Clubs/Co-op comms. Pass, through ball, cross, press, offside, counter, defense. Short football comms.",
    soundboard_tr={
        "call_1": "Boşum, ara pas at kaçıyorum!",
        "call_2": "Geri gelin, kontra yiyoruz!",
        "call_3": "Gooool, harika bitirdin!",
        "call_4": "Ofsayta düşme, çizgiye bak!",
        "call_5": "GG, temiz galibiyet.",
        "call_6": "Önde pres yapalım, hata yapacaklar.",
        "call_7": "Arka direğe orta kes!",
        "call_8": "Sakin çevirelim, topu kaybetme.",
    },
    soundboard_en={
        "call_1": "I'm open, send the through ball!",
        "call_2": "Track back, counter incoming!",
        "call_3": "What a finish, goal!",
        "call_4": "Watch the line, stay onside!",
        "call_5": "GG, clean win.",
        "call_6": "High press now, force the mistake.",
        "call_7": "Whip it to the back post!",
        "call_8": "Keep possession, don't force it.",
    },
    soundboard_labels={"call_1": "🏃 Ara Pas", "call_2": "🛡️ Kontra", "call_3": "⚽ Gol!", "call_4": "🚩 Ofsayt", "call_5": "🤝 GG", "call_6": "⚡ Pres", "call_7": "🎯 Orta", "call_8": "🧠 Sakin"},
))

_add(GameProfile(
    id="elden_ring",
    name="Elden Ring",
    genre="action_rpg",
    icon="💍",
    steam_appids=["1245620"],
    processes=["eldenring.exe"],
    window_needles=["elden ring"],
    popular=True,
    companion=True,
    flavor_tr="Elden Ring oynayan arkadaşının kulaklığındasın. Boss, dodge, flask, rune, Site of Grace, summon. Kısa, esprili yoldaş tepkisi.",
    flavor_en="Headset buddy watching Elden Ring. Boss, dodge roll, flask, runes, Site of Grace, summon. Short witty reactions.",
    soundboard_tr={
        "call_1": "Açgözlülük yapma, tek vuruş at kaç!",
        "call_2": "Flask iç, canın yarıda kaldı!",
        "call_3": "Helal, boss sonunda devrildi!",
        "call_4": "İkinci faz geliyor, hazır ol!",
        "call_5": "GG, bu boss'u da geçtik.",
        "call_6": "Rune'ları almayı unutma sakın!",
        "call_7": "Yine mi yuvarlanırken yakalandın?",
        "call_8": "Sakin, hareket setini ezberledin artık.",
    },
    soundboard_en={
        "call_1": "Don't get greedy, one hit and roll!",
        "call_2": "Heal up, pop a flask!",
        "call_3": "Boss felled, finally!",
        "call_4": "Phase two incoming, lock in!",
        "call_5": "GG, another boss down.",
        "call_6": "Don't forget to grab your runes!",
        "call_7": "Caught mid-roll again, classic.",
        "call_8": "Stay calm, you know the moveset now.",
    },
    soundboard_labels={"call_1": "🗡️ Açgözlü Olma", "call_2": "🧪 Flask", "call_3": "🔥 Boss Düştü", "call_4": "⚠️ Faz 2", "call_5": "🤝 GG", "call_6": "✨ Runes", "call_7": "😂 Roll", "call_8": "🧠 Sakin"},
))

_add(GameProfile(
    id="bg3",
    name="Baldur's Gate 3",
    genre="rpg",
    icon="🎲",
    steam_appids=["1086940"],
    processes=["bg3.exe", "bg3_dx11.exe"],
    window_needles=["baldur's gate 3"],
    popular=True,
    flavor_tr="Baldur's Gate 3 co-op/parti sohbeti. Zar (d20/Nat 1/Nat 20), spell slot, short/long rest, initiative, crit. Kısa RPG dili.",
    flavor_en="Baldur's Gate 3 party chat. Dice (Nat 1/Nat 20), spell slots, short/long rest, initiative, crit. Short RPG banter.",
    soundboard_tr={
        "call_1": "Hadi Nat 20 gelsin, zar at!",
        "call_2": "Spell slot bitti, long rest lazım.",
        "call_3": "Kritik vurdun, efsane hasar!",
        "call_4": "Sakın o tuzağa basma, dur!",
        "call_5": "GG, bu fight temiz bitti.",
        "call_6": "Quick save al, konuşmaya girmeden!",
        "call_7": "Nat 1 geldi yine, geçmiş olsun.",
        "call_8": "Önce büyücüyü indiriyoruz, odaklan.",
    },
    soundboard_en={
        "call_1": "Manifesting a Nat 20, roll it!",
        "call_2": "Out of spell slots, need a long rest.",
        "call_3": "Massive crit, huge damage!",
        "call_4": "Stop, don't step on that trap!",
        "call_5": "GG, clean encounter.",
        "call_6": "Quicksave before starting that dialogue!",
        "call_7": "Critical miss Nat 1, classic.",
        "call_8": "Focus the caster first.",
    },
    soundboard_labels={"call_1": "🎲 Nat 20", "call_2": "⛺ Rest", "call_3": "💥 Crit", "call_4": "⚠️ Tuzak", "call_5": "🤝 GG", "call_6": "💾 Quicksave", "call_7": "💀 Nat 1", "call_8": "🎯 Odak"},
))

_add(GameProfile(
    id="cyberpunk2077",
    name="Cyberpunk 2077",
    genre="action_rpg",
    icon="🌃",
    steam_appids=["1091500"],
    processes=["Cyberpunk2077.exe"],
    window_needles=["cyberpunk 2077"],
    popular=True,
    companion=True,
    flavor_tr="Cyberpunk 2077 oynayan arkadaşının kulaklığındasın. Night City, choom, cyberware, quickhack, Sandevistan, gig. Kısa yoldaş yorumu.",
    flavor_en="Headset buddy watching Cyberpunk 2077. Night City, choom, cyberware, quickhack, Sandevistan, gig. Short reactions.",
    soundboard_tr={
        "call_1": "Sandevistan'ı aç, zamanı durdur choom!",
        "call_2": "Önce kameraları quickhack ile kapat.",
        "call_3": "Helal choom, tertemiz gig oldu!",
        "call_4": "MaxTac geliyor, hemen uzayalım!",
        "call_5": "GG, Night City'de bir gün daha.",
        "call_6": "Ripperdoc'a uğrayıp chrome güncelle.",
        "call_7": "Gizlilik bitti, artık kurşun konuşur.",
        "call_8": "Sakin, siperden çıkma can bas.",
    },
    soundboard_en={
        "call_1": "Pop the Sandevistan, slow time choom!",
        "call_2": "Quickhack the cameras first.",
        "call_3": "Clean gig choom, preem work!",
        "call_4": "MaxTac incoming, delta out of there!",
        "call_5": "GG, another night in Night City.",
        "call_6": "Hit a ripperdoc and upgrade that chrome.",
        "call_7": "Stealth is blown, go loud!",
        "call_8": "Stay in cover and heal up.",
    },
    soundboard_labels={"call_1": "⚡ Sandevistan", "call_2": "💻 Quickhack", "call_3": "🔥 Preem", "call_4": "🚨 MaxTac", "call_5": "🌃 GG", "call_6": "🦾 Chrome", "call_7": "💥 Loud", "call_8": "🛡️ Siper"},
))


def seal_profiles() -> None:
    """Eksik offline/makro havuzlarını oyunun kendi cümleleriyle doldur — CS2 sızmasın."""
    for p in list(PROFILES.values()):
        sb = list((p.soundboard_tr or {}).values())
        genre_macros = GENRE_MACROS_TR.get(p.genre) or GENRE_MACROS_TR["generic"]
        if not p.offline_tr:
            p.offline_tr = sb[:6] or list(GENRE_MACROS_TR["generic"]["hype"])
        if not p.offline_en:
            p.offline_en = list((p.soundboard_en or {}).values())[:6] or p.offline_tr
        if not p.macro_fallbacks_tr:
            merged = {k: list(v) for k, v in genre_macros.items()}
            if sb:
                merged["hype"] = sb[:3] + merged.get("hype", [])
            p.macro_fallbacks_tr = merged
        if not p.macro_fallbacks_en:
            p.macro_fallbacks_en = {k: _shared_macros(p, k, "en") for k in ("hype", "roast", "excuse", "grok", "reply")}


def _shared_macros(profile: GameProfile, cat: str, lang: str) -> List[str]:
    """Ortak (CS2 ağırlıklı) makro havuzundan bu oyuna uyan satırlar."""
    from fallback_pool import MACRO_POOL
    lines = list((MACRO_POOL.get(cat) or {}).get(lang) or [])
    if is_tactical_fps(profile):
        return lines
    lines = [x for x in lines if not leaks_fps_jargon(x)]
    if profile.genre not in _SHOOTER_GENRES:
        lines = [x for x in lines if not _SHOOTER_TALK.search(x)]
    return lines


def get_profile(game_id: Optional[str] = None) -> GameProfile:
    from config import load_config
    gid = game_id or load_config().get("active_game") or "generic"
    return PROFILES.get(gid, PROFILES["generic"])


def list_catalog() -> List[GameProfile]:
    return list(PROFILES.values())


def make_generic_installed(name: str, folder: str = "", appid: str = "") -> GameProfile:
    slug = "steam_" + "".join(ch.lower() if ch.isalnum() else "_" for ch in name).strip("_")
    slug = "_".join(filter(None, slug.split("_")))[:40] or "steam_game"
    g = PROFILES["generic"]
    p = GameProfile(
        id=slug,
        name=name,
        genre="generic",
        icon="🎮",
        steam_appids=[appid] if appid else [],
        install_folders=[folder] if folder else [],
        flavor_tr=f"Şu an {name} oynanıyor. Kısa, doğal mikrofon cümleleri. CS2/Valorant jargonu (flash, eco, rush B) YASAK.",
        flavor_en=f"Currently playing {name}. Short spoken lines. No CS2 jargon (flash, eco, rush B).",
        soundboard_tr=g.soundboard_tr.copy(),
        soundboard_en=g.soundboard_en.copy(),
        soundboard_labels=GENERIC_LABELS.copy(),
        offline_tr=list(g.offline_tr or []),
        offline_en=list(g.offline_en or []),
        macro_fallbacks_tr={k: list(v) for k, v in (g.macro_fallbacks_tr or {}).items()},
        macro_fallbacks_en={k: list(v) for k, v in (g.macro_fallbacks_en or {}).items()},
    )
    return p


def soundboard_for(profile: GameProfile, lang: str) -> Dict[str, str]:
    table = profile.soundboard_en if lang == "en" else profile.soundboard_tr
    return table or PROFILES["generic"].soundboard_tr


FPS_LEAK_WORDS = (
    "flash", "flaş", "flas", "eco", "rush b", "rush a", "spike", "awp",
    "defuse", "plant the", "b rush", "a site", "b site",
)


def is_tactical_fps(profile: GameProfile) -> bool:
    return profile.genre == "tactical_fps"


# Türkçe ekler de yakalanır ("flashla", "ecoda"); "flask" ya da "economy" yakalanmaz
_TR_SUFFIX = r"(?:(?:[yn]?[ıiuüae]|[yn]?[ıiuü]n|[dt][ae]n?|l[ae]|l[ae]r\w*|l[ıiuü]|s[ıiuü]z?)(?!\w))?"
_FPS_LEAK_RE = re.compile(rf"(?<!\w)(?:{'|'.join(map(re.escape, FPS_LEAK_WORDS))}){_TR_SUFFIX}(?!\w)")
_SHOOTER_GENRES = {"tactical_fps", "battle_royale", "hero_shooter", "extraction"}
_SHOOTER_TALK = re.compile(
    r"crosshair|headshot|spray|recoil|bullet|sniper|scope|molotov|smoke|bomb|\baim|\bshoot|\bshot|\bpeek|\bsite\b|\bgun|\brifle|\bdeagle|\bknife|"
    r"флеш|патрон|прицел|хедшот|спре|отдач|пул[ьяиюе]|снайпер|молотов|смок|бомб|стрел|выстрел|\bаим|\bпик|плент|ножом|\bнож\b|дигл|калаш|\bголов", re.I)


def leaks_fps_jargon(text: str) -> bool:
    return bool(_FPS_LEAK_RE.search((text or "").lower()))


def jargon_guard(profile: GameProfile, lang: str = "tr") -> str:
    if is_tactical_fps(profile):
        return ""
    if lang == "en":
        return (
            f"You are in {profile.name} voice chat, NOT CS2/Valorant. "
            "NEVER say flash, eco, rush B, site, spike, AWP, clutch, plant, defuse. "
            "Use only this game's own words."
        )
    return (
        f"Şu an {profile.name} oynuyorsun, CS2 veya Valorant DEĞİL. "
        "ASLA şu kelimeleri kullanma: flash, flaş, eco, rush B, site, spike, AWP, clutch, plant, defuse. "
        "Sadece bu oyunun kendi jargonuyla konuş."
    )


def offline_lines(profile: GameProfile, lang: str) -> List[str]:
    if lang == "ru":
        try:
            from fallback_pool import OFFLINE_RU
            return OFFLINE_RU
        except Exception:
            return profile.offline_en or profile.offline_tr
    lines = profile.offline_en if lang == "en" else profile.offline_tr
    if lines:
        return lines
    return PROFILES["generic"].offline_tr or [
        "Hadi beyler, bu el bizim!",
        "Focuslanın, acele etmeyin.",
        "Helal, güzel oynadık.",
    ]


def macro_fallback_pool(profile: GameProfile, lang: str, cat: str) -> List[str]:
    # Taktik FPS dışı oyunlarda (LoL, Dota, Fortnite, PoE2...) önce oyunun kendi havuzu kullanılır ki CS2 jargonu sızmasın
    if not is_tactical_fps(profile):
        if lang == "ru":   # oyuna özel Rusça tablo yok: ortak havuzun uyan satırları
            return _shared_macros(profile, cat, "ru") or _shared_macros(profile, "hype", "ru") or offline_lines(profile, lang)
        table = profile.macro_fallbacks_en if lang == "en" else profile.macro_fallbacks_tr
        pool = (table or {}).get(cat) or (table or {}).get("hype") or []
        if pool:
            return pool
        return offline_lines(profile, lang)
    try:
        from fallback_pool import MACRO_POOL
        pool = MACRO_POOL.get(cat, {}).get(lang)
        if pool and len(pool) > 5:
            return pool
    except Exception:
        pass
    table = profile.macro_fallbacks_en if lang == "en" else profile.macro_fallbacks_tr
    pool = (table or {}).get(cat) or (table or {}).get("hype") or []
    if pool and len(pool) > 5:
        return pool
    return offline_lines(profile, lang)


# En sonda: yukarıdaki yardımcıların hepsine ihtiyaç duyar
seal_profiles()
