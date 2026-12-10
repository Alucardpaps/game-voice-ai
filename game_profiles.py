"""Oyun modları: popüler + PC'de kurulu oyunlara göre ses/jargon/kısayol profilleri."""
from __future__ import annotations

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
    flavor_tr="Dota 2 sohbetindesin. Smoke, rosh, pull, stack, bkb, buyback. Kısa call.",
    flavor_en="Dota 2 voice. Smoke, rosh, pull, stack, BKB, buyback. Short calls.",
    soundboard_tr=_fps_sb_tr() | {"call_1": "Smoke çıkıyoruz, grup olun!", "call_8": "Rosh'a bakın!"},
    soundboard_en=_fps_sb_en() | {"call_1": "Smoke up, group!", "call_8": "Check rosh!"},
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="apex",
    name="Apex Legends",
    genre="battle_royale",
    icon="🪂",
    processes=["r5apex.exe", "ApexLegends.exe"],
    window_needles=["apex legends"],
    popular=True,
    flavor_tr="Apex squad sohbeti. Ring, third party, ping, revive, rat. Kısa squad callout.",
    flavor_en="Apex squad chat. Ring, third party, ping, revive. Short calls.",
    soundboard_tr=_fps_sb_tr() | {"call_1": "Third party geliyor, çekilin!", "call_7": "Ring'e dönüyoruz."},
    soundboard_en=_fps_sb_en() | {"call_1": "Third party, pull back!", "call_7": "Rotate to ring."},
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="fortnite",
    name="Fortnite",
    genre="battle_royale",
    icon="🏗️",
    processes=["FortniteClient-Win64-Shipping.exe"],
    window_needles=["fortnite"],
    popular=True,
    flavor_tr="Fortnite squad. Rotate, box fight, reboot, storm. Kısa ve net.",
    flavor_en="Fortnite squad. Rotate, box fight, reboot, storm. Keep it short.",
    soundboard_tr=_fps_sb_tr(),
    soundboard_en=_fps_sb_en(),
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="warzone",
    name="Call of Duty: Warzone",
    genre="battle_royale",
    icon="🪖",
    processes=["cod.exe", "ModernWarfare.exe", "Warzone.exe"],
    window_needles=["warzone", "call of duty"],
    popular=True,
    flavor_tr="Warzone squad. Loadout, gulag, gas, buy station. Kısa call.",
    flavor_en="Warzone squad. Loadout, gulag, gas, buy station. Short calls.",
    soundboard_tr=_fps_sb_tr(),
    soundboard_en=_fps_sb_en(),
    soundboard_labels=FPS_LABELS,
))

_add(GameProfile(
    id="overwatch2",
    name="Overwatch 2",
    genre="hero_shooter",
    icon="🦸",
    processes=["Overwatch.exe", "Overwatch2.exe"],
    window_needles=["overwatch"],
    popular=True,
    flavor_tr="Overwatch takım sohbeti. Group up, ult economy, high ground, support. Kısa.",
    flavor_en="Overwatch team chat. Group up, ult economy, high ground. Short.",
    soundboard_tr=_fps_sb_tr() | {"call_1": "Group up, birlikte basın!", "call_8": "Ultimi sayıyorum, bekleyin."},
    soundboard_en=_fps_sb_en() | {"call_1": "Group up, we go together!", "call_8": "Ult in two, wait."},
    soundboard_labels=FPS_LABELS,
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
    flavor_tr="R6 Siege. Drone, reinforce, plant, roam, execute. Kısa taktik cümle.",
    flavor_en="Siege voice. Drone, reinforce, plant, roam, execute. Short tactics.",
    soundboard_tr=_fps_sb_tr(),
    soundboard_en=_fps_sb_en(),
    soundboard_labels=FPS_LABELS,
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
    flavor_tr="PUBG squad. Circle, compound, third party, drop. Kısa.",
    flavor_en="PUBG squad. Circle, compound, third party, drop. Short.",
    soundboard_tr=_fps_sb_tr(),
    soundboard_en=_fps_sb_en(),
    soundboard_labels=FPS_LABELS,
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

# --- Bu PC'de kurulu oyunlar ---
_add(GameProfile(
    id="poe2",
    name="Path of Exile 2",
    genre="arpg",
    icon="⚔️",
    steam_appids=["2694490"],
    processes=["PathOfExileSteam.exe", "PathOfExile.exe", "PathOfExile_x64.exe"],
    window_needles=["path of exile"],
    install_folders=["Path of Exile 2"],
    flavor_tr="Path of Exile 2 parti/global sohbet. Map, boss, rare, trade, flask, ritual. Kısa ARPG cümleleri.",
    flavor_en="PoE2 party chat. Maps, boss, rares, trade, flasks. Short ARPG lines.",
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
    "generic": {
        "roast": ["Bu play'i anlatınca kimse inanmaz, o kadar kötü.", "Ellerin ayrı takımda oynuyor."],
        "excuse": ["Klavye bir an bağımsızlığını ilan etti.", "Lag değil, kareler bana küstü."],
        "grok": ["Bu hareketten sonra replay bile utanır."],
        "reply": ["Tamam kral, biraz da oynayalım."],
        "hype": ["Hadi, bu el bizim!"],
    },
}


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
            try:
                from fallback_pool import MACRO_POOL
                p.macro_fallbacks_en = {k: list(MACRO_POOL[k]["en"]) for k in ("hype", "roast", "excuse", "grok", "reply")}
            except Exception:
                p.macro_fallbacks_en = {}


seal_profiles()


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


def leaks_fps_jargon(text: str) -> bool:
    lower = (text or "").lower()
    return any(w in lower for w in FPS_LEAK_WORDS)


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
