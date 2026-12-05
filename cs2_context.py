"""CS2 oyun modu + harita bağlamı: hangi info verilir, nasıl dalaşılır.

GSI `map.mode` alanından modu, `map.name` alanından haritayı çözer ve
auto_tracker'a şunları sağlar:
  - mod profili (ekonomi/bomba/clutch infoları açık mı, dalaşma tonu, soğuma süreleri)
  - haritaya özel bomba sonrası (retake / post-plant) infoları
  - haritaya ve moda göre dalaşma promptu + çevrimdışı laf sokma cümleleri
  - kelime sınırlı anahtar kelime eşleştirme ("sa" artık "salak" ile eşleşmez)
"""
from __future__ import annotations

import math
import random
import re
import time
from collections import deque
from typing import Any, Deque, Dict, Iterable, List, Optional, Tuple

# ---------------------------------------------------------------------------
# Kelime eşleştirme
# ---------------------------------------------------------------------------

_WORD_RE_CACHE: Dict[Tuple[str, ...], "re.Pattern[str]"] = {}


def has_word(text: str, words: Iterable[str]) -> bool:
    """`words` içinden biri metinde TAM kelime/ifade olarak geçiyor mu (Unicode, büyük/küçük harf duyarsız)."""
    key = tuple(words)
    pat = _WORD_RE_CACHE.get(key)
    if pat is None:
        alts = "|".join(re.escape(w) for w in sorted(key, key=len, reverse=True))
        pat = re.compile(rf"(?<!\w)(?:{alts})(?!\w)", re.IGNORECASE | re.UNICODE)
        _WORD_RE_CACHE[key] = pat
    return bool(pat.search(text or ""))


FLAME_WORDS = {
    "tr": ["ez", "ez kafa", "kolay", "noob", "nub", "bot", "çöp", "cop", "kolsuz", "salak", "aptal",
           "gerizekalı", "beceriksiz", "oynamayı bilmiyor", "sil oyunu", "sil", "kötü", "rezalet",
           "hacı", "hile", "hileci", "wh", "wallhack", "aim yok", "elin yok", "lol", "xd", "ağla", "ağlama"],
    "en": ["ez", "easy", "noob", "nub", "bot", "trash", "garbage", "bad", "uninstall", "hacker", "cheater",
           "wh", "walls", "no aim", "dog", "dogwater", "cry", "crying", "cope", "lol", "xd", "l", "get good", "gg ez"],
    "ru": ["изи", "ez", "нуб", "бот", "рак", "удали", "удаляй", "читер", "вх", "лох", "плачь", "слабый", "мусор"],
}


def is_flame(text: str, lang: str) -> bool:
    words = FLAME_WORDS.get(lang, []) + FLAME_WORDS["en"]
    return has_word(text, words)


# ---------------------------------------------------------------------------
# Oyun modları
# ---------------------------------------------------------------------------

_MODE_ALIASES = {
    "competitive": "competitive",
    "premier": "competitive",
    "scrimcomp5v5": "competitive",
    "scrimcomp2v2": "wingman",
    "wingman": "wingman",
    "casual": "casual",
    "deathmatch": "deathmatch",
    "dm": "deathmatch",
    "gungameprogressive": "armsrace",
    "armsrace": "armsrace",
    "arms_race": "armsrace",
    "gungametrbomb": "casual",  # eski demolition
    "retakes": "retakes",
    "survival": "casual",
    "custom": "casual",
}

MODE_PROFILES: Dict[str, Dict[str, Any]] = {
    "competitive": {
        "label": {"tr": "Rekabetçi", "en": "Competitive", "ru": "Соревновательный"},
        "economy": True, "bomb": True, "clutch": True, "man_advantage": True,
        "round_start": True, "death_info": True, "greet": True,
        "chat_cooldown": 8.0, "taunt_chance": 0.30, "taunt_gap": 45.0, "taunts_per_round": 1,
        "tone": {
            "tr": "Rekabetçi maç, skor önemli. Lafı skora, K/D'ye ve oynanışa sok; havalı ve kendinden emin ol.",
            "en": "Ranked match, score matters. Hit them with the scoreboard, K/D and their gameplay; confident and cold.",
            "ru": "Рейтинговый матч. Дави счётом, K/D и их игрой; уверенно и холодно.",
        },
    },
    "wingman": {
        "label": {"tr": "Wingman", "en": "Wingman", "ru": "Напарники"},
        "economy": True, "bomb": True, "clutch": True, "man_advantage": False,
        "round_start": True, "death_info": True, "greet": True,
        "chat_cooldown": 6.0, "taunt_chance": 0.40, "taunt_gap": 35.0, "taunts_per_round": 1,
        "tone": {
            "tr": "2v2 Wingman, birebir kapışma havası. Kişisel ve meydan okuyan laf sok: 'bire bir gel'.",
            "en": "2v2 Wingman, duel energy. Personal and challenging: 'come 1v1 me' vibes.",
            "ru": "Напарники 2 на 2, дуэльный вайб. Лично и с вызовом.",
        },
    },
    "casual": {
        "label": {"tr": "Casual", "en": "Casual", "ru": "Обычный"},
        "economy": False, "bomb": True, "clutch": True, "man_advantage": False,
        "round_start": False, "death_info": False, "greet": True,
        "chat_cooldown": 5.0, "taunt_chance": 0.45, "taunt_gap": 30.0, "taunts_per_round": 2,
        "tone": {
            "tr": "Casual mod, kimse ciddi değil. Bol troll, absürt ve komik ol; dalga geç ama eğlenceli kalsın.",
            "en": "Casual mode, nobody's serious. Max troll, absurd and funny; clown on them but keep it fun.",
            "ru": "Обычный режим, все чилят. Максимум троллинга и абсурда, но весело.",
        },
    },
    "deathmatch": {
        "label": {"tr": "Deathmatch", "en": "Deathmatch", "ru": "Бой насмерть"},
        "economy": False, "bomb": False, "clutch": False, "man_advantage": False,
        "round_start": False, "death_info": False, "greet": False,
        "chat_cooldown": 4.0, "taunt_chance": 0.25, "taunt_gap": 20.0, "taunts_per_round": 99,
        "tone": {
            "tr": "Deathmatch, tek konu aim. Puan tablosu ve kaç kere vurduğun üzerinden laf sok; 'ısınma botu' muhabbeti.",
            "en": "Deathmatch, it's all aim. Roast them on the leaderboard and how often you dropped them; 'warmup bot' energy.",
            "ru": "ДМ, только аим. Подкалывай таблицей и сколько раз ты их убил; 'разминочный бот'.",
        },
    },
    "armsrace": {
        "label": {"tr": "Silah Yarışı", "en": "Arms Race", "ru": "Гонка вооружений"},
        "economy": False, "bomb": False, "clutch": False, "man_advantage": False,
        "round_start": False, "death_info": False, "greet": False,
        "chat_cooldown": 4.0, "taunt_chance": 0.25, "taunt_gap": 20.0, "taunts_per_round": 99,
        "tone": {
            "tr": "Silah Yarışı. Seviye, bıçak ve altın bıçak üzerinden dalga geç; 'hala tabancada mısın' tadında.",
            "en": "Arms Race. Mock their weapon level, knife and golden knife; 'still on pistols?' energy.",
            "ru": "Гонка вооружений. Подкалывай уровнем оружия и ножом.",
        },
    },
    "retakes": {
        "label": {"tr": "Retake", "en": "Retakes", "ru": "Ретейки"},
        "economy": False, "bomb": True, "clutch": True, "man_advantage": True,
        "round_start": False, "death_info": True, "greet": True,
        "chat_cooldown": 6.0, "taunt_chance": 0.30, "taunt_gap": 35.0, "taunts_per_round": 1,
        "tone": {
            "tr": "Retake modu. Site tutamadıkları / retake yapamadıkları üzerinden laf sok.",
            "en": "Retakes. Roast them for failing the hold or the retake.",
            "ru": "Ретейки. Подкалывай за проваленный ретейк.",
        },
    },
}


def normalize_mode(raw: str) -> str:
    key = (raw or "").lower().strip().replace(" ", "")
    return _MODE_ALIASES.get(key, "competitive" if not key else "casual")


def mode_profile(raw_or_canonical: str) -> Dict[str, Any]:
    canonical = raw_or_canonical if raw_or_canonical in MODE_PROFILES else normalize_mode(raw_or_canonical)
    return MODE_PROFILES.get(canonical, MODE_PROFILES["competitive"])


# ---------------------------------------------------------------------------
# Haritalar
# ---------------------------------------------------------------------------

def map_key(map_name: str) -> str:
    m = (map_name or "").lower()
    m = re.sub(r"^(de|cs|ar|dm|gd)_", "", m)
    for k in MAP_PROFILES:
        if m.startswith(k):
            return k
    return m


MAP_PROFILES: Dict[str, Dict[str, Any]] = {
    "dust2": {
        "name": "Dust 2",
        "flavor": {
            "tr": "Long kapı, Mid kapılar, B tüneli, Xbox, Short",
            "en": "Long doors, Mid doors, B tunnels, Xbox, Short",
        },
        "retake": {  # CT bomba kurulduktan sonra
            "A": {"tr": "Bomba A'da: Short ve CT'den birlikte retake, Long'u flashla.",
                  "en": "Bomb A: retake together from Short and CT, flash Long."},
            "B": {"tr": "Bomba B'de: CT'den ve Mid kapıdan aynı anda gir, pencereye duman.",
                  "en": "Bomb B: hit from CT and Mid doors together, smoke window."},
        },
        "postplant": {  # T bomba kurulduktan sonra
            "A": {"tr": "A'da kuruldu: Long ve Short'u tutun, CT'den geleni çapraz alın.",
                  "en": "Planted A: hold Long and Short, crossfire CT."},
            "B": {"tr": "B'de kuruldu: biri tünel biri pencere/kapı, retake'i çapraz alın.",
                  "en": "Planted B: one tunnels, one window/door, crossfire the retake."},
        },
        "taunts": {
            "tr": ["{name} Long kapıda kahve mi içiyordun?", "Dust2'yi 20 yıldır oynuyorlar, sen hala tünelde kayboluyorsun.",
                   "{name} Mid kapıdan geçemedin, gümrük mü var?"],
            "en": ["{name} were you sightseeing at Long doors?", "Two decades of Dust2 and you still get lost in tunnels.",
                   "{name} couldn't cross Mid doors, need a passport?"],
        },
    },
    "mirage": {
        "name": "Mirage",
        "flavor": {"tr": "Mid, Connector, Jungle, Palace, Ramp, Apartman, Market", "en": "Mid, Connector, Jungle, Palace, Ramp, Apartments, Market"},
        "retake": {
            "A": {"tr": "Bomba A'da: CT ve Jungle'dan birlikte gir, Palace ve Ramp'i flashla.",
                  "en": "Bomb A: retake from CT and Jungle together, flash Palace and Ramp."},
            "B": {"tr": "Bomba B'de: Market ve Kısa'dan aynı anda gir, Apartman'ı kontrol et.",
                  "en": "Bomb B: hit from Market and Short together, check Apps."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Palace, Ramp ve Jungle'dan çapraz tutun.",
                  "en": "Planted A: crossfire from Palace, Ramp and Jungle."},
            "B": {"tr": "B'de kuruldu: Apartman ve Kısa'dan çapraz tutun, Market'i dinleyin.",
                  "en": "Planted B: hold from Apps and Short, listen Market."},
        },
        "taunts": {
            "tr": ["{name} Mid'den hiç çıkamadın, orada kira mı ödüyorsun?", "{name} Palace'ta tur atmayı bırak da oyna.",
                   "Mirage'da Connector'ı bulamayan ilk insan olabilirsin."],
            "en": ["{name} you live in Mid now? Paying rent?", "{name} stop touring Palace and play.",
                   "First person ever to get lost finding Connector on Mirage."],
        },
    },
    "inferno": {
        "name": "Inferno",
        "flavor": {"tr": "Banana, Apartman, Mid, Pit, Kilise, CT", "en": "Banana, Apartments, Mid, Pit, Church, CT"},
        "retake": {
            "A": {"tr": "Bomba A'da: Arch ve Library'den gir, Pit ile Apartman'ı flashla.",
                  "en": "Bomb A: retake through Arch and Library, flash Pit and Apps."},
            "B": {"tr": "Bomba B'de: CT'den gir, Kilise ve Dark'a molotof bekle, Banana'yı kes.",
                  "en": "Bomb B: retake from CT, expect molly at Church/Dark, cut Banana."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Pit, Apartman ve Arch'tan çapraz tutun.",
                  "en": "Planted A: crossfire from Pit, Apps and Arch."},
            "B": {"tr": "B'de kuruldu: Banana ve Dark'tan tutun, CT'ye molotof saklayın.",
                  "en": "Planted B: hold from Banana and Dark, save a molly for CT."},
        },
        "taunts": {
            "tr": ["{name} Banana'da yine kaydın, muz kabuğu mu vardı?", "{name} molotofta yanmaya bağımlı oldun galiba.",
                   "Inferno'da Apartman'dan çıkmayı unutmuşsun."],
            "en": ["{name} slipped on Banana again?", "{name} you're addicted to standing in mollies.",
                   "You forgot how to leave Apartments on Inferno."],
        },
    },
    "nuke": {
        "name": "Nuke",
        "flavor": {"tr": "Outside, Ramp, Hut, Heaven, Secret, Vent, B alt", "en": "Outside, Ramp, Hut, Heaven, Secret, Vents, lower B"},
        "retake": {
            "A": {"tr": "Bomba A'da: Heaven'dan bilgi al, Mini ve Squeaky'den birlikte gir.",
                  "en": "Bomb A: get info from Heaven, hit Mini and Squeaky together."},
            "B": {"tr": "Bomba B'de: Vent ve Ramp'ten birlikte in, Secret'ı unutma.",
                  "en": "Bomb B: drop Vents and Ramp together, don't forget Secret."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Hut, Heaven ve Main'den çapraz tutun.",
                  "en": "Planted A: crossfire Hut, Heaven and Main."},
            "B": {"tr": "B'de kuruldu: Double door ve Secret'tan tutun, Vent'i dinleyin.",
                  "en": "Planted B: hold Double doors and Secret, listen Vents."},
        },
        "taunts": {
            "tr": ["{name} Nuke'ta hangi katta olduğunu hala bilmiyorsun.", "{name} Vent'ten düşerken bile ses verdin.",
                   "Outside'da koşu bandı gibi koştun ama yine geldin."],
            "en": ["{name} still don't know which floor you're on, huh.", "{name} you even fell down Vents loudly.",
                   "Ran Outside like a treadmill and still lost."],
        },
    },
    "ancient": {
        "name": "Ancient",
        "flavor": {"tr": "Mid, Donut, Cave, Elbow, Ramp, Temple", "en": "Mid, Donut, Cave, Elbow, Ramp, Temple"},
        "retake": {
            "A": {"tr": "Bomba A'da: Donut ve CT'den birlikte gir, Main'i flashla.",
                  "en": "Bomb A: retake from Donut and CT, flash Main."},
            "B": {"tr": "Bomba B'de: Cave ve CT'den gir, Ramp'i flashla.",
                  "en": "Bomb B: hit from Cave and CT, flash Ramp."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Main ve Donut'tan çapraz tutun.", "en": "Planted A: crossfire Main and Donut."},
            "B": {"tr": "B'de kuruldu: Ramp ve Cave'den çapraz tutun.", "en": "Planted B: crossfire Ramp and Cave."},
        },
        "taunts": {
            "tr": ["{name} Ancient'taki heykeller senden daha çok hareket ediyor.", "{name} Cave'de mağara adamı gibi takıldın."],
            "en": ["{name} the Ancient statues move more than you.", "{name} you went full caveman in Cave."],
        },
    },
    "anubis": {
        "name": "Anubis",
        "flavor": {"tr": "Kanal, Su, Mid, Connector, Palace", "en": "Canal, Water, Mid, Connector, Palace"},
        "retake": {
            "A": {"tr": "Bomba A'da: Connector ve CT'den birlikte gir.", "en": "Bomb A: retake from Connector and CT together."},
            "B": {"tr": "Bomba B'de: Kanal ve CT'den gir, Su'yu flashla.", "en": "Bomb B: hit from Canal and CT, flash Water."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Main ve Connector'ı çapraz tutun.", "en": "Planted A: crossfire Main and Connector."},
            "B": {"tr": "B'de kuruldu: Kanal ve Main'den tutun.", "en": "Planted B: hold from Canal and Main."},
        },
        "taunts": {
            "tr": ["{name} sudan geçerken ayak sesin Mısır'dan duyuldu.", "{name} firavun lanetine mi yakalandın?"],
            "en": ["{name} we heard you splashing from Egypt.", "{name} caught the pharaoh's curse?"],
        },
    },
    "overpass": {
        "name": "Overpass",
        "flavor": {"tr": "Monster, Kanal, Konnektör, Tuvalet, Long, Park", "en": "Monster, Canals, Connector, Bathrooms, Long, Party"},
        "retake": {
            "A": {"tr": "Bomba A'da: Truck ve Bank'tan birlikte gir.", "en": "Bomb A: retake from Truck and Bank together."},
            "B": {"tr": "Bomba B'de: Heaven ve Monster'ı flashlayıp birlikte gir.", "en": "Bomb B: flash Heaven and Monster, go together."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Tuvalet ve Long'dan tutun.", "en": "Planted A: hold from Bathrooms and Long."},
            "B": {"tr": "B'de kuruldu: Monster ve Short'tan çapraz tutun.", "en": "Planted B: crossfire Monster and Short."},
        },
        "taunts": {
            "tr": ["{name} Monster'dan hala çıkamadın mı?", "{name} kanalizasyonda yaşıyorsun galiba."],
            "en": ["{name} still stuck in Monster?", "{name} you live in the sewers now."],
        },
    },
    "train": {
        "name": "Train",
        "flavor": {"tr": "Ivy, Pop dog, Vagonlar, B halls, Upper", "en": "Ivy, Pop dog, Trains, B halls, Upper"},
        "retake": {
            "A": {"tr": "Bomba A'da: Connector ve Ivy'yi temizleyerek vagonlardan gir.", "en": "Bomb A: clear Connector and Ivy, retake through trains."},
            "B": {"tr": "Bomba B'de: Upper ve CT'den birlikte in.", "en": "Bomb B: drop from Upper and CT together."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Ivy ve vagon arasından tutun.", "en": "Planted A: hold Ivy and between trains."},
            "B": {"tr": "B'de kuruldu: B halls ve Upper'ı tutun.", "en": "Planted B: hold B halls and Upper."},
        },
        "taunts": {
            "tr": ["{name} trene bile yetişemedin.", "{name} vagonların arasında kayboldun."],
            "en": ["{name} you missed the train again.", "{name} lost between the wagons."],
        },
    },
    "vertigo": {
        "name": "Vertigo",
        "flavor": {"tr": "Ramp, Mid, Elevator, B stairs", "en": "Ramp, Mid, Elevator, B stairs"},
        "retake": {
            "A": {"tr": "Bomba A'da: Mid ve Elevator'den birlikte gir.", "en": "Bomb A: retake Mid and Elevator together."},
            "B": {"tr": "Bomba B'de: Stairs ve Elevator'den gir.", "en": "Bomb B: hit from Stairs and Elevator."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Ramp ve Elevator'ü tutun.", "en": "Planted A: hold Ramp and Elevator."},
            "B": {"tr": "B'de kuruldu: Stairs ve B arkasını tutun.", "en": "Planted B: hold Stairs and back B."},
        },
        "taunts": {
            "tr": ["{name} binadan düşmeyi taktik mi sandın?", "{name} yükseklik korkun var galiba."],
            "en": ["{name} jumping off the building isn't a strat.", "{name} scared of heights?"],
        },
    },
    "mills": {
        "name": "Mills",
        "flavor": {"tr": "Mid, Meydan, Şarap mahzeni, Kanal, A Main, B Alley", "en": "Mid, Square, Wine cellar, Canal, A Main, B Alley"},
        "retake": {
            "A": {"tr": "Bomba A'da: CT ve Mid tarafından eş zamanlı girin.", "en": "Bomb A: hit from CT and Mid together."},
            "B": {"tr": "Bomba B'de: Şehir tarafından flashlayıp birlikte girin.", "en": "Bomb B: flash from Town and retake together."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Main ve Mid geçişini çapraz tutun.", "en": "Planted A: crossfire Main and Mid rotate."},
            "B": {"tr": "B'de kuruldu: Alley ve kapıları çapraz alın.", "en": "Planted B: crossfire Alley and doors."},
        },
        "taunts": {
            "tr": ["{name} değirmen taşının altında kaldın.", "{name} sokaklarda kayboldun galiba."],
            "en": ["{name} got ground up in Mills.", "{name} lost in the alleys again."],
        },
    },
    "thera": {
        "name": "Thera",
        "flavor": {"tr": "Mid, B Stairs, Cliff, A Main, Fountain", "en": "Mid, B Stairs, Cliff, A Main, Fountain"},
        "retake": {
            "A": {"tr": "Bomba A'da: Mid ve CT kapısından birlikte dönün.", "en": "Bomb A: rotate from Mid and CT together."},
            "B": {"tr": "Bomba B'de: Merdiven ve CT'den çapraz girin.", "en": "Bomb B: hit from Stairs and CT together."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Main ve Mid açısını tutun.", "en": "Planted A: hold Main and Mid angles."},
            "B": {"tr": "B'de kuruldu: Stairs ve Fountain'dan çapraz alın.", "en": "Planted B: crossfire Stairs and Fountain."},
        },
        "taunts": {
            "tr": ["{name} Santorini tatili bitti, maça dön.", "{name} manzaraya bakarken vuruldun."],
            "en": ["{name} Santorini vacation's over, play the game.", "{name} died admiring the view."],
        },
    },
    "basalt": {
        "name": "Basalt",
        "flavor": {"tr": "Mid, Köprü, Tüneller, A Main, B Site", "en": "Mid, Bridge, Tunnels, A Main, B Site"},
        "retake": {
            "A": {"tr": "Bomba A'da: Köprü ve CT'den birlikte girin.", "en": "Bomb A: retake from Bridge and CT."},
            "B": {"tr": "Bomba B'de: Tünel ve CT'yi keserek girin.", "en": "Bomb B: cut Tunnels and retake from CT."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: A Main ve Köprüden tutun.", "en": "Planted A: hold A Main and Bridge."},
            "B": {"tr": "B'de kuruldu: Tünel ve site içinden çapraz alın.", "en": "Planted B: crossfire Tunnels and site."},
        },
        "taunts": {
            "tr": ["{name} buz tutmuşsun, biraz ısın.", "{name} kayalıklarda takılı kaldın."],
            "en": ["{name} frozen solid out there.", "{name} stuck on the rocks."],
        },
    },
    "edin": {
        "name": "Edin",
        "flavor": {"tr": "Mid, Pub, Tram, A Main, B Halls", "en": "Mid, Pub, Tram, A Main, B Halls"},
        "retake": {
            "A": {"tr": "Bomba A'da: Mid ve CT'den birlikte dönün.", "en": "Bomb A: retake from Mid and CT."},
            "B": {"tr": "Bomba B'de: Tram ve CT'den aynı anda girin.", "en": "Bomb B: hit from Tram and CT together."},
        },
        "postplant": {
            "A": {"tr": "A'da kuruldu: Main ve Pub'dan çapraz tutun.", "en": "Planted A: crossfire Main and Pub."},
            "B": {"tr": "B'de kuruldu: B Halls ve Tram'i kapatın.", "en": "Planted B: lock down B Halls and Tram."},
        },
        "taunts": {
            "tr": ["{name} Pub'da çay molası bitti.", "{name} tramvayı yine kaçırdın."],
            "en": ["{name} break time at the Pub is over.", "{name} missed the tram again."],
        },
    },
    "office": {
        "name": "Office",
        "flavor": {"tr": "Kağıt odası, Uzun koridor, Konferans, Garaj, Mutfak", "en": "Paper, Long hall, Conference, Garage, Kitchen"},
        "retake": {},
        "postplant": {},
        "taunts": {
            "tr": ["{name} mesai bitti, ofisten çık artık.", "{name} fotokopi makinesinin başında uyudun."],
            "en": ["{name} shift's over, clock out.", "{name} asleep at the copy machine."],
        },
    },
    "italy": {
        "name": "Italy",
        "flavor": {"tr": "Pazar, Apartman, Şarap mahzeni, Köprü, Uzun", "en": "Market, Apartments, Cellar, Bridge, Long"},
        "retake": {},
        "postplant": {},
        "taunts": {
            "tr": ["{name} pazarda tavukları kovalarken vuruldun.", "{name} İtalya turu erken bitti."],
            "en": ["{name} got caught chasing chickens at Market.", "{name} Italy trip ended early."],
        },
    },
}


def map_display(map_name: str) -> str:
    k = map_key(map_name)
    prof = MAP_PROFILES.get(k)
    return prof["name"] if prof else (k.title() if k else "")


def _lang_pick(d: Dict[str, Any], lang: str) -> Any:
    return d.get(lang) or d.get("en") or d.get("tr")


def site_letter(bomb_loc: str) -> str:
    s = (bomb_loc or "").upper()
    if re.search(r"(?<![A-Z])B(?![A-Z])|B SITE|B BÖLGE|Б", s):
        return "B"
    if re.search(r"(?<![A-Z])A(?![A-Z])|A SITE|A BÖLGE|А", s):
        return "A"
    return ""


def bomb_site_tip(map_name: str, team: str, bomb_loc: str, lang: str) -> str:
    """Bomba kurulunca haritaya özel retake (CT) veya post-plant (T) infosu."""
    prof = MAP_PROFILES.get(map_key(map_name))
    site = site_letter(bomb_loc)
    if not prof or not site:
        return ""
    is_t = "T" in (team or "").upper() and "C" not in (team or "").upper()
    table = prof["postplant" if is_t else "retake"].get(site)
    return _lang_pick(table, lang) if table else ""


# ---------------------------------------------------------------------------
# Kişi bazlı dalaşma hafızası
# ---------------------------------------------------------------------------

class RivalMemory:
    """Her oyuncuyla geçen son konuşmaları ve kim kimi vurdu bilgisini tutar."""

    def __init__(self):
        self._lines: Dict[str, Deque[Tuple[str, str]]] = {}
        self.killed_me: Dict[str, int] = {}
        self.i_killed: Dict[str, int] = {}
        self._reply_times: Dict[str, Deque[float]] = {}

    @staticmethod
    def _k(name: str) -> str:
        return (name or "").strip().lower()

    def add_line(self, name: str, who: str, text: str) -> None:
        self._lines.setdefault(self._k(name), deque(maxlen=6)).append((who, text))

    def lines(self, name: str) -> List[Tuple[str, str]]:
        return list(self._lines.get(self._k(name), []))

    def note_kill(self, victim: str) -> None:
        if victim:
            self.i_killed[self._k(victim)] = self.i_killed.get(self._k(victim), 0) + 1

    def note_death(self, killer: str) -> None:
        if killer:
            self.killed_me[self._k(killer)] = self.killed_me.get(self._k(killer), 0) + 1

    def allow_reply(self, name: str, limit: int = 4, window: float = 60.0) -> bool:
        """Bir oyuncuya dakikada en fazla `limit` cevap (başka bir botla sonsuz döngüye girmeyi önler)."""
        now = time.time()
        q = self._reply_times.setdefault(self._k(name), deque(maxlen=limit))
        while q and now - q[0] > window:
            q.popleft()
        if len(q) >= limit:
            return False
        q.append(now)
        return True

    def reset(self) -> None:
        self.__init__()


# ---------------------------------------------------------------------------
# Dalaşma promptu
# ---------------------------------------------------------------------------

SPICE_RULES = {
    "soft": {"tr": "Küfürsüz, tatlı sert.", "en": "No swearing, playful.", "ru": "Без мата, по-доброму."},
    "normal": {"tr": "Sert ve iğneleyici ol, hafif argo serbest ama küfür yok.",
               "en": "Sharp and cutting, light slang ok, no swearing.",
               "ru": "Жёстко и колко, лёгкий сленг можно, без мата."},
    "spicy": {"tr": "Çok sert ve toxic-komik ol, hafif küfür serbest.",
              "en": "Brutal and toxic-funny, mild swearing allowed.",
              "ru": "Очень жёстко и токсично-смешно, лёгкий мат можно."},
}

# Oyun sohbeti üslubu: gerçek oyuncu gibi kısa, küçük harf, çeviri kokmayan, karşının lafını tekrarlamayan
CHAT_STYLE = {
    "tr": "Gerçek bir Türk CS oyuncusu gibi yaz: kısa, doğal, küçük harfle, sokak ağzıyla.",
    "en": "Type like a real CS player: short, natural, lowercase, casual.",
    "ru": "Пиши как настоящий игрок: коротко, естественно, строчными, по-простому.",
}

# Küçük modeller talimatı en sondaysa dinliyor: cevap isteği mesajın hemen altında
REPLY_HINT = {
    "tr": "Bu mesaja özel cevap ver, onun kelimelerini tekrarlama. Cevap:",
    "en": "Answer this exact message, don't repeat their words. Reply:",
    "ru": "Ответь именно на это, не повторяя его слов. Ответ:",
}

_QUOTES = "\"'“”„«»‘’`´"
_BOT_ACCUSE = re.compile(r"(?<!\w)(bot+|ai|a\.i|yapay ?zeka|robot|hile\w*|cheat\w*|wh|wall\w*|aimbot|бот|чит\w*)(?!\w)", re.I)

_BOT_DEFLECT = {
    "tr": ["skora bak önce, sonra suçla", "tabloda kim üstte o belli", "hileye bağlamak kolay reis",
           "demo izle bi, sonra konuşuruz", "yetenek deniyor buna", "ağlamak yerine bi kill al"],
    "en": ["check the scoreboard before blaming", "easy to call cheats when youre losing", "watch the demo then talk",
           "its called aim", "less crying more fragging"],
    "ru": ["сначала глянь на счёт", "легко валить на читы", "посмотри демку потом говори", "это называется аим"],
}


def _norm_words(text: str) -> List[str]:
    t = (text or "").lower().replace("i̇", "i")
    return [w for w in re.findall(r"[\wçğıöşüа-яё]+", t) if len(w) >= 2]


def repeats_recent(reply: str) -> bool:
    """Bu cevap son yazılanlardan biriyle (neredeyse) aynı mı? Küçük modeller aynı satırı tekrar basabiliyor."""
    try:
        import identity
        prev = identity.recent()[:-1]  # sonuncusu bu cevabın kendisi
    except Exception:
        return False
    a = set(_norm_words(reply))
    for p in prev:
        b = set(_norm_words(p))
        if a and b and len(a & b) / max(len(a), len(b)) >= 0.8:
            return True
    return False


def echoes(reply: str, msg: str) -> bool:
    """Cevap karşının mesajını tekrar mı ediyor? ("ai gibi mk" -> "sen de ai gibi mk")"""
    a, b = _norm_words(reply), _norm_words(msg)
    if len(b) < 2 or not a:
        return False
    common = sum(1 for w in set(b) if w in set(a))
    return common / len(set(b)) >= 0.6


def is_bot_accusation(msg: str) -> bool:
    return bool(_BOT_ACCUSE.search(msg or ""))


def bot_deflect(lang: str) -> str:
    return random.choice(_BOT_DEFLECT.get(lang, _BOT_DEFLECT["tr"]))


def humanize_chat(text: str, lang: str = "tr", max_words: int = 12) -> str:
    """Yazılı sohbet cevabını gerçek oyuncu gibi yapar: tırnak/ünlem yok, küçük harfle başlar, kısa."""
    t = (text or "").strip()
    if not t:
        return ""
    t = t.splitlines()[0].strip()
    for q in _QUOTES:
        t = t.replace(q, "") if q in "\"“”„«»`´" else t
    t = t.strip(" '’‘")
    t = re.sub(r"[!¡]+", "", t)                       # ünlem yok
    t = re.sub(r"\s*,\s*(lan|kanka|reis|mk|bro|aga)\s*,", r" \1", t, flags=re.I)  # "önce, lan, gel" -> "önce lan gel"
    t = re.sub(r"\s{2,}", " ", t).strip()
    t = re.sub(r"[.…]+$", "", t).strip()              # sonda nokta yok (soru işareti kalır)
    words = t.split()
    if len(words) > max_words:
        t = " ".join(words[:max_words]).rstrip(",;:")
    if t and lang == "tr":
        if not re.match(r"^[A-ZÇĞİÖŞÜ]{1,4}(?:['’]|\b)", t) or re.match(r"^[A-ZÇĞİÖŞÜ][a-zçğıöşü]", t):  # "B", "CT'ler", "AWP" kalsın
            t = ("i" if t[0] == "İ" else "ı" if t[0] == "I" else t[0].lower()) + t[1:]
    elif t:
        if not re.match(r"^[A-Z]{1,4}(?:['’]|\b)", t) or re.match(r"^[A-Z][a-z]", t):
            t = t[0].lower() + t[1:]
    return t


_HARD_LIMITS = {
    "tr": "ASLA ırk, din, cinsiyet, engellilik, aile/anne üzerinden hakaret, tehdit veya gerçek hayat kişisel bilgisi kullanma. Sadece oyun, skor ve oynanış.",
    "en": "NEVER use slurs, race/religion/gender/disability, family/mom jokes, threats or real-life personal info. Only the game, score and gameplay.",
    "ru": "НИКОГДА не трогай расу, религию, пол, инвалидность, семью/маму, угрозы или личную жизнь. Только игра, счёт и геймплей.",
}


def build_banter_prompt(
    lang: str,
    sender: str,
    msg: str,
    ctx: Dict[str, Any],
    history: List[Tuple[str, str]],
    is_enemy: bool,
    spice: str = "normal",
) -> Tuple[str, str]:
    """(system_prompt, user_prompt) döndürür."""
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    prof = mode_profile(ctx.get("mode", ""))
    mode_label = _lang_pick(prof["label"], lang)
    tone = _lang_pick(prof["tone"], lang)
    spice_rule = _lang_pick(SPICE_RULES.get(spice, SPICE_RULES["normal"]), lang)
    mprof = MAP_PROFILES.get(map_key(ctx.get("map", "")), {})
    flavor = _lang_pick(mprof.get("flavor", {}), lang) if mprof else ""

    facts_s = chat_facts(ctx, sender, lang)
    hist_s = " | ".join(f"{w}: {t}" for w, t in history[-4:])
    style = CHAT_STYLE[lang]
    return _banter_texts(lang, sender, msg, is_enemy, tone, spice_rule, facts_s, hist_s, style)


def chat_facts(ctx: Dict[str, Any], sender: str = "", lang: str = "tr") -> str:
    """Sohbet istemleri için gerçek oyun bilgileri (skor, K/D, harita, kim kimi vurdu)."""
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    prof = mode_profile(ctx.get("mode", ""))
    mode_label = _lang_pick(prof["label"], lang)
    mprof = MAP_PROFILES.get(map_key(ctx.get("map", "")), {})
    flavor = _lang_pick(mprof.get("flavor", {}), lang) if mprof else ""
    facts: List[str] = []
    if ctx.get("map"):
        facts.append(f"map={map_display(ctx['map'])}" + (f" ({flavor})" if flavor else ""))
    facts.append(f"mode={mode_label}")
    if ctx.get("score_us") is not None and prof.get("economy") is not None and ctx.get("mode") not in ("deathmatch", "armsrace"):
        facts.append(f"score us {ctx['score_us']} - them {ctx['score_them']}")
    if ctx.get("my_kd"):
        facts.append(f"my K/D {ctx['my_kd']}")
    if ctx.get("sender_kd"):
        facts.append(f"{sender} K/D {ctx['sender_kd']}")
    if ctx.get("i_killed"):
        facts.append(f"I killed {sender} {ctx['i_killed']}x")
    if ctx.get("killed_me"):
        facts.append(f"{sender} killed me {ctx['killed_me']}x")
    if ctx.get("my_loc"):
        facts.append(f"my spot {ctx['my_loc']}")
    if ctx.get("their_loss_streak", 0) >= 2:
        facts.append(f"they lost {ctx['their_loss_streak']} rounds in a row")
    if ctx.get("our_loss_streak", 0) >= 3:
        facts.append(f"we lost {ctx['our_loss_streak']} in a row (be self-aware)")
    return "; ".join(facts)


def _banter_texts(lang: str, sender: str, msg: str, is_enemy: bool, tone: str, spice_rule: str,
                  facts_s: str, hist_s: str, style: str) -> Tuple[str, str]:
    if lang == "tr":
        who = "karşı takımdan" if is_enemy else "kendi takım arkadaşın"
        system = (
            "Sen CS2 oynayan, hazırcevap ve iğneleyici bir Türk oyuncusun. Biri sana laf atınca cevap verirsin.\n"
            f"Ton: {tone}\n{spice_rule}\n{_HARD_LIMITS['tr']}\n"
            + ("Takım arkadaşı olduğu için takımı bozma, laf sok ama maça dön.\n" if not is_enemy else "")
            + "Verilen gerçek bilgileri (skor, K/D, harita, bölge) kullan, uydurma. "
            "SADECE oyun sohbetine yazılacak tek cümle yaz, en fazla 10 kelime, tırnak veya isim öneki yok.\n" + style
        )
        user = f"Durum: {facts_s}\n" + (f"Önceki laflar: {hist_s}\n" if hist_s else "") + f"{who} '{sender}' yazdı: \"{msg}\"\n{REPLY_HINT['tr']}"
    elif lang == "ru":
        who = "соперник" if is_enemy else "тиммейт"
        system = (
            "Ты дерзкий остроумный игрок CS2, отвечаешь на подколы в чате.\n"
            f"Тон: {tone}\n{spice_rule}\n{_HARD_LIMITS['ru']}\n"
            "Используй только данные факты (счёт, K/D, карта), не выдумывай. "
            "Одна фраза для чата, максимум 10 слов, без кавычек и имени в начале.\n" + style
        )
        user = f"Факты: {facts_s}\n" + (f"Ранее: {hist_s}\n" if hist_s else "") + f"{who} '{sender}' написал: \"{msg}\"\n{REPLY_HINT['ru']}"
    else:
        who = "enemy" if is_enemy else "teammate"
        system = (
            "You're a quick-witted, cocky CS2 player who fires back when someone talks trash in chat.\n"
            f"Tone: {tone}\n{spice_rule}\n{_HARD_LIMITS['en']}\n"
            + ("It's a teammate: clap back but don't tilt the team.\n" if not is_enemy else "")
            + "Use only the given facts (score, K/D, map, spot), never invent stats. "
            "Write ONE chat line, max 10 words, no quotes, no name prefix.\n" + style
        )
        user = f"Facts: {facts_s}\n" + (f"Earlier: {hist_s}\n" if hist_s else "") + f"{who} '{sender}' typed: \"{msg}\"\n{REPLY_HINT['en']}"
    return system, user


def build_taunt_prompt(lang: str, victim: str, ctx: Dict[str, Any], spice: str = "normal") -> Tuple[str, str]:
    """Kill sonrası all chat'e atılacak laf için prompt."""
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    prof = mode_profile(ctx.get("mode", ""))
    tone = _lang_pick(prof["tone"], lang)
    spice_rule = _lang_pick(SPICE_RULES.get(spice, SPICE_RULES["normal"]), lang)
    bits = [f"map={map_display(ctx.get('map', ''))}", f"mode={_lang_pick(prof['label'], lang)}"]
    if ctx.get("score_us") is not None and ctx.get("mode") not in ("deathmatch", "armsrace"):
        bits.append(f"score us {ctx['score_us']} - them {ctx['score_them']}")
    if ctx.get("my_kd"):
        bits.append(f"my K/D {ctx['my_kd']}")
    if ctx.get("my_loc"):
        bits.append(f"spot={ctx['my_loc']}")
    if ctx.get("headshot"):
        bits.append("headshot")
    if ctx.get("round_kills", 0) >= 2:
        bits.append(f"{ctx['round_kills']} kills this round")
    if ctx.get("i_killed", 0) >= 2:
        bits.append(f"killed {victim} {ctx['i_killed']}x this match")
    from cs2_gameplay import FLAVOR_TEXT
    ft = FLAVOR_TEXT.get(lang, FLAVOR_TEXT["en"])
    for f in ctx.get("flavor") or []:
        if f in ft:
            bits.append(ft[f])
    if ctx.get("their_loss_streak", 0) >= 2:
        bits.append(f"they lost {ctx['their_loss_streak']} in a row")
    facts = "; ".join(bits)
    if lang == "tr":
        system = (f"CS2'de az önce rakibi vurdun, genel sohbete kısa laf sokuyorsun. Ton: {tone} {spice_rule} {_HARD_LIMITS['tr']} "
                  "Tek cümle, en fazla 8 kelime, tırnak yok. " + CHAT_STYLE["tr"])
        user = f"Bilgi: {facts}. " + (f"Vurulan: {victim}. Laf:" if victim else "Kill yok; skor ve tablo üzerinden rakibe hava at. Laf:")
    elif lang == "ru":
        system = f"Ты только что убил соперника в CS2, подколи его в общий чат. Тон: {tone} {spice_rule} {_HARD_LIMITS['ru']} Одна фраза, до 8 слов. " + CHAT_STYLE["ru"]
        user = f"Факты: {facts}. Жертва: {victim or 'соперник'}. Фраза:"
    else:
        system = f"You just fragged someone in CS2; drop a short taunt in all chat. Tone: {tone} {spice_rule} {_HARD_LIMITS['en']} One line, max 8 words, no quotes. " + CHAT_STYLE["en"]
        user = f"Facts: {facts}. " + (f"Victim: {victim}. Taunt:" if victim else "No kill; flex on the enemy using the score. Taunt:")
    return system, user


# ---------------------------------------------------------------------------
# Çevrimdışı yedek cümleler (AI yoksa)
# ---------------------------------------------------------------------------

_OFFLINE_COMEBACK = {
    "tr": {
        "winning": ["Skor {us}-{them}, tabloya bak sonra yaz {name}.", "{us}-{them} öndeyiz {name}, klavyen hızlı elin yavaş.",
                    "{name} skor ortada, sen yazmaya devam et."],
        "losing": ["Maç bitmedi {name}, {them}-{us} sevinme erken.", "{name} skor geçici, rezillik kalıcı, bekle.",
                   "Daha devre bitmedi {name}, sakin."],
        "killed_him": ["{name} seni {n} kere indirdim, hala konuşuyor musun?", "{name} {n}-0 gidiyoruz, yazma oyna."],
        "dm": ["{name} ısınma botu musun, dayanıklılık güzel.", "{name} DM'de bile aim'in tatilde."],
        "generic": ["{name} yazmaya harcadığın enerjiyi aim'e harca.", "Klavye kahramanı {name} sahaya iniş yapsın.",
                    "{name} chat'te Global, oyunda Silver."],
    },
    "en": {
        "winning": ["Score's {us}-{them}, check it before typing {name}.", "{us}-{them}, fast keyboard slow hands {name}.",
                    "{name} the scoreboard already replied."],
        "losing": ["Not over {name}, {them}-{us} isn't a win yet.", "{name} enjoy the lead while it lasts.",
                   "Half's not done {name}, relax."],
        "killed_him": ["{name} I dropped you {n} times and you're still typing?", "{name} it's {n}-0 between us, play instead."],
        "dm": ["{name} are you a warmup bot? Great stamina.", "{name} your aim's on vacation even in DM."],
        "generic": ["{name} put that typing energy into your aim.", "Keyboard warrior {name}, try the actual game.",
                    "{name} Global in chat, Silver in game."],
    },
    "ru": {
        "winning": ["Счёт {us}-{them}, посмотри и пиши {name}.", "{name} табло уже ответило."],
        "losing": ["Ещё не конец {name}, рано радуешься.", "{name} радуйся пока можешь."],
        "killed_him": ["{name} я тебя {n} раз убил, а ты всё пишешь?"],
        "dm": ["{name} ты разминочный бот?"],
        "generic": ["{name} энергию бы в аим.", "{name} в чате глобал, в игре сильвер."],
    },
}

_OFFLINE_TAUNT = {
    "tr": ["{name} yerden selam, kalk gel tekrar.", "{name} bir dahakine bilet al öyle gel.", "Sırada kim var, {name} gitti.",
           "{name} izle ve öğren kanka.", "{name} spawn'a geri dön, ben burdayım."],
    "en": ["{name} say hi to the floor.", "{name} buy a ticket next time.", "Who's next? {name}'s done.",
           "{name} watch and learn.", "{name} back to spawn, I'm still here."],
    "ru": ["{name} привет полу.", "{name} в следующий раз с билетом.", "Кто следующий? {name} всё."],
}


def offline_comeback(lang: str, sender: str, ctx: Dict[str, Any]) -> str:
    lang = lang if lang in _OFFLINE_COMEBACK else "tr"
    pools = _OFFLINE_COMEBACK[lang]
    us, them = ctx.get("score_us"), ctx.get("score_them")
    n = ctx.get("i_killed", 0)
    cands: List[str] = []
    if ctx.get("mode") in ("deathmatch", "armsrace"):
        cands += pools["dm"]
    if n >= 2:
        cands += pools["killed_him"]
    if us is not None and them is not None and ctx.get("mode") not in ("deathmatch", "armsrace"):
        if us > them:
            cands += pools["winning"]
        elif them > us:
            cands += pools["losing"]
    mprof = MAP_PROFILES.get(map_key(ctx.get("map", "")))
    if mprof:
        cands += _lang_pick(mprof["taunts"], lang)
    cands += pools["generic"]
    t = random.choice(cands)
    return t.format(name=sender, us=us, them=them, n=n).replace("  ", " ").strip()


def offline_taunt(lang: str, victim: str, ctx: Dict[str, Any]) -> str:
    lang = lang if lang in _OFFLINE_TAUNT else "tr"
    cands = list(_OFFLINE_TAUNT[lang])
    mprof = MAP_PROFILES.get(map_key(ctx.get("map", "")))
    if mprof:
        cands += _lang_pick(mprof["taunts"], lang)
    name = victim or {"tr": "kanka", "en": "buddy", "ru": "бро"}[lang]
    return random.choice(cands).format(name=name)


def bomb_timer_line(lang: str, team: str, secs_left: int, map_name: str, bomb_loc: str,
                    has_kit: Optional[bool] = None) -> str:
    """10 sn uyarısı. CT'de kendi kit durumumuz biliniyorsa ona göre net karar söyler
    (kitle defuse 5 sn, kitsiz 10 sn: 10 sn kala kitsiz yetişmez)."""
    is_t = "T" in (team or "").upper() and "C" not in (team or "").upper()
    if lang == "en":
        if is_t:
            return f"{secs_left}s on the bomb, hold the angle, don't peek."
        if has_kit is True:
            return f"{secs_left}s left, I have a kit, cover me, I'm defusing."
        if has_kit is False:
            return f"{secs_left}s left, no kit, can't make it; saving."
        return f"{secs_left}s left! Kit can still defuse, no kit save."
    if lang == "ru":
        if is_t:
            return f"{secs_left} сек до взрыва, держите угол, не пикайте."
        if has_kit is True:
            return f"{secs_left} сек, кит есть, прикройте, дефузю."
        if has_kit is False:
            return f"{secs_left} сек, кита нет, не успею, сейв."
        return f"{secs_left} сек! С китом успеешь, без кита сейв."
    if is_t:
        return f"Bombaya {secs_left} saniye, açıyı tutun peek atmayın."
    if has_kit is True:
        return f"{secs_left} saniye, kitim var açıyorum, koruyun!"
    if has_kit is False:
        return f"{secs_left} saniye, kitim yok yetişmez, silahı kurtarıyorum."
    return f"{secs_left} saniye kaldı! Kit varsa açar, yoksa silahı kurtar."


# ---------------------------------------------------------------------------
# Radar takibi (minimap infosu tutarlılığı)
# ---------------------------------------------------------------------------

class RadarTracker:
    """Ham radar noktalarını kareler arası takip eder; tutarlı info üretir.

    - Her nokta bir "track"e bağlanır (dünya koordinatı varsa birim, yoksa piksel mesafesiyle).
    - Bölge (callout) son karelerin ÇOĞUNLUK oyuyla belirlenir; sınırda zıplayan nokta
      Mid/Connector arasında gidip gelmez (histerezis).
    - Track en az `min_hits` karede ve `min_age` sn görülmeden "doğrulanmış" sayılmaz
      (tek karelik parlama / hasar efekti elenir).
    - Görünmeyen track `ttl` sn sonra silinir (kısa kaybolmalarda aynı düşman yeniden sayılmaz).
    """

    def __init__(self, min_hits: int = 3, min_age: float = 0.35, ttl: float = 1.4, votes: int = 7):
        self.min_hits = min_hits
        self.min_age = min_age
        self.ttl = ttl
        self.votes = votes
        self.tracks: List[Dict[str, Any]] = []
        self._next_id = 1

    def reset(self) -> None:
        self.tracks = []
        self._raw_hist = []

    @staticmethod
    def _dist(a: Dict[str, Any], e: Dict[str, Any]) -> Tuple[float, float]:
        """(mesafe, eşik). Dünya koordinatı varsa birim, yoksa piksel."""
        if a.get("world") and e.get("world"):
            return math.hypot(a["world"][0] - e["world"][0], a["world"][1] - e["world"][1]), 320.0
        if a.get("px") and e.get("px"):
            return math.hypot(a["px"][0] - e["px"][0], a["px"][1] - e["px"][1]), 26.0
        return 1e9, 0.0

    def update(self, enemies: List[Dict[str, Any]], now: float) -> List[Dict[str, Any]]:
        """Bu karenin noktalarını işler; doğrulanmış track listesini döndürür."""
        from collections import Counter

        # Expired tracks must not be revived by one new observation after a
        # capture pause (alt-tab, disabled radar, or a new round).
        self.tracks = [t for t in self.tracks if now - t["last_seen"] <= self.ttl]
        self.note_raw_count(len(enemies), now)
        unmatched = list(range(len(enemies)))
        pairs = []
        for ti, t in enumerate(self.tracks):
            for ei in unmatched:
                d, thr = self._dist(t, enemies[ei])
                if d <= thr:
                    pairs.append((d, ti, ei))
        pairs.sort()
        used_t, used_e = set(), set()
        for _, ti, ei in pairs:
            if ti in used_t or ei in used_e:
                continue
            used_t.add(ti)
            used_e.add(ei)
            t, e = self.tracks[ti], enemies[ei]
            t.update({k: e.get(k) for k in ("world", "px", "dir", "dist_label", "dist_units")})
            t["last_seen"] = now
            t["hits"] += 1
            t["zone_votes"].append(e.get("loc_en") or "")
            t["zone_votes"] = t["zone_votes"][-self.votes:]
        for ei in range(len(enemies)):
            if ei in used_e:
                continue
            e = enemies[ei]
            self.tracks.append({
                "id": self._next_id, "first_seen": now, "last_seen": now, "hits": 1,
                "world": e.get("world"), "px": e.get("px"), "dir": e.get("dir"),
                "dist_label": e.get("dist_label"), "dist_units": e.get("dist_units"),
                "zone_votes": [e.get("loc_en") or ""], "zone": "", "reported_zone": None,
            })
            self._next_id += 1

        self.tracks = [t for t in self.tracks if now - t["last_seen"] <= self.ttl]

        for t in self.tracks:
            votes = t["zone_votes"]
            if not votes:
                continue
            best, n = Counter(votes).most_common(1)[0]
            # İlk bölge: basit çoğunluk. Bölge değişimi: oyların %60'ı ve en az 3 oy.
            if not t["zone"] and best and n / len(votes) >= 0.6:
                t["zone"] = best
            elif best != t["zone"] and n >= 3 and n / len(votes) >= 0.6:
                t["prev_zone"] = t["zone"]
                t["zone"] = best
        return self.confirmed(now)

    def confirmed(self, now: float, max_stale: float = 0.6) -> List[Dict[str, Any]]:
        out = [
            t for t in self.tracks
            if t["hits"] >= self.min_hits and now - t["first_seen"] >= self.min_age and now - t["last_seen"] <= max_stale
        ]
        # Hızlı dönüşte eski track kopabilir ve yeni track açılır: aynı düşman iki kez sayılmasın.
        # Son 0.6 sn'deki en yüksek ham nokta sayısından fazla düşman bildirilmez.
        self._raw_hist = [(ts, n) for ts, n in getattr(self, "_raw_hist", []) if now - ts <= max_stale]
        cap = max((n for _, n in self._raw_hist), default=len(out))
        if len(out) > cap:
            out = sorted(out, key=lambda t: -t["last_seen"])[:cap]
        return out

    def note_raw_count(self, n: int, now: float) -> None:
        self._raw_hist = getattr(self, "_raw_hist", []) + [(now, n)]
