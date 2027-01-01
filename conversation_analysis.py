"""Yazılı ve sesli oyun içi konuşmayı türüne göre ayırır ve nasıl cevaplanacağına karar verir.

İki sürümün birleşimi:
- niyet türleri ve ölçüm özeti (CS2 sohbet kaydı analizinden: gerçek taktik mesajları,
  "sus/muted" istekleri, uydurma drop/konum cevapları),
- cevap seçimi (bize hitap, soru, rakip laf atması, gürültü filtresi).

Hiçbir cevap oyun durumu uydurmaz: konum yalnızca `known` içinde verilirse kullanılır.
"""
from __future__ import annotations

import random
import re
from collections import Counter, deque
from typing import Any, Dict, Iterable, Optional


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").replace("İ", "i").casefold().replace("ı", "i")).strip()


_FOLD = str.maketrans("çşğöüâîû", "csgouaiu")


def _fold(text: str) -> str:
    """Türkçe karaktersiz yazanlar da eşleşsin ("tesekkur", "cene")."""
    return text.translate(_FOLD)


def _squash(text: str) -> str:
    """'niceee' -> 'nice', 'noooo' -> 'no', 'shhhh' -> 'shh' gibi uzatmaları normalleştirir."""
    return re.sub(r"(.)\1{2,}", r"\1\1", text)


def _squash1(text: str) -> str:
    return re.sub(r"(.)\1+", r"\1", text)


def _has(text, phrases):
    variants = {text, _squash(text), _squash1(text)}
    for v in variants:
        if any(re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", v) for p in phrases):
            return True
    return False


_LAUGHTER_RE = re.compile(
    r"^(?:[hxj]?a+h+|ah+a+|ha+h*|xa+x*|he+h*|hi+h*|ho+h*|xd+|lo+l+|lma+o+|rofl+|kekw*|з(?:а+х+){2,}[ах]*|з?а+х+а+х+|ах+а*|ха+х*|хе+х*|хи+х*|гы+|хд+)+[hxjaах!?.]*$"
)
_ABBREV_OK = {
    "gl", "hf", "glhf", "gg", "wp", "ggwp", "nt", "ns", "gj", "ty", "thx", "np",
    "stfu", "lmfao", "brb", "wtf", "fps", "dmg", "btw", "pls", "plz", "knk",
    "tmm", "slm", "mrb", "grs", "b", "a", "ct", "t", "wh", "hp", "ez", "kd",
    "afk", "eco", "mid", "aps", "tuns", "con", "cat", "pit", "car", "hut", "ivy",
    "xb", "smg", "awp", "ak", "m4", "deag", "usp", "shh", "ss", "mq", "mk", "aq",
    "amk", "oc", "oç", "sry", "mb", "idk", "ikr", "omw", "gn", "gm",
}


def _is_gibberish(t: str) -> bool:
    """Klavye ezmesi ('g'fdgdgf', 'asdfgh', 'sdfdsf') gibi anlamsız dizeleri yakalar."""
    if _LAUGHTER_RE.match(t.replace(" ", "")):
        return True
    words = re.findall(r"[a-zçğıöşüа-яё]+", t)
    if not words:
        return True
    if all(w in _ABBREV_OK for w in words):
        return False
    # Tek kelimelik uzun ünsüz yığını veya seslisiz 4+ harf klavye ezmesi
    vowels = set("aeiouyöüıİаеёиоуыэюя")
    bad, checked = 0, 0
    for w in words:
        if w in _ABBREV_OK or len(w) <= 1:
            continue
        if len(w) == 2 and any(ch in vowels for ch in w):
            continue
        checked += 1
        if len(set(w)) <= 1:
            bad += 1
        elif not any(ch in vowels for ch in w) and len(w) >= 3:
            bad += 1
        elif re.search(r"[bcdfghjklmnpqrstvwxzçğş]{5,}", w):
            bad += 1
    return checked > 0 and bad == checked


_STT_HALLUCINATION_RE = re.compile(
    r"(?:altyaz[ıi]\s*(?:m\.?k\.?|çeviri|yapan|by)|abone ol(?:may[ıi] unutmay[ıi]n)?|"
    r"izledi[ğg]iniz i[çc]in te[şs]ekk[üu]rler|be[ğg]enmeyi unutmay[ıi]n|kanal[ıi]ma abone|"
    r"thanks? for watching|please subscribe|like and subscribe|subtitles? by|amara\.org|"
    r"субтитры\s+(?:сделал|создал|перевёл)|подписывайтесь на канал|спасибо за просмотр|продолжение следует)",
    re.I,
)


def is_stt_hallucination(text: str) -> bool:
    """Ses tanıma gürültü tekrarı ('kav kav kav ... kavurma') ve bilinen altyazı halüsinasyonları."""
    if _STT_HALLUCINATION_RE.search(text or ""):
        return True
    words = re.findall(r"[\wçğıöşüа-яё]+", (text or "").lower())
    if len(words) < 3:
        return False
    # Ardışık aynı kelime 3+ kez
    run = 1
    for i in range(1, len(words)):
        if words[i] == words[i - 1]:
            run += 1
            if run >= 3:
                return True
        else:
            run = 1
    # 5+ kelimede benzersiz oran çok düşük
    if len(words) >= 5 and len(set(words)) / len(words) <= 0.35:
        return True
    return False


QUIET = ("sus", "susun", "sessizlik", "konuşmayın", "konusmayin",
         "shut up", "stfu", "stfy", "quiet", "silent", "silence", "hush", "shh", "shhh", "şş", "şşş",
         "stop talking", "zip it", "kapat sesini", "kapa çeneni", "kapa ceneni",
         "kes sesini", "bot sus", "тихо", "молчи", "заткнись", "хватит")
DROP = ("drop", "silah at", "silah ver", "bana al", "buy me", "need gun", "need a gun", "drop me", "дроп", "дай оружие", "скинь")
HELP = ("gel", "gelsene", "buraya gel", "yardim", "yardım", "yardim et", "help", "help me", "come here", "need help",
        "backup", "помоги", "сюда")
INFO = ("nerede", "nerde", "nerdeler", "nereye", "info", "info ver", "ses var mi", "where", "callout", "где", "инфа", "инфо")
ENCOURAGE = ("nt", "nice try", "unlucky", "sağlik olsun", "saglik olsun", "canin sağolsun", "canin sagolsun", "не повезло")
PRAISE = ("iyi oynadin", "iyi oynadın", "iyi oynuyorsun", "well played", "good shot", "helal", "adamsin", "güzel vuruş", "guzel vurus",
          "eline sağlik", "eline saglik", "kral", "krall", "nice", "nice shot", "ns", "wp", "good job", "gj", "красава", "молодец", "хорош")
# Ek alan biçimler. Hepsi _fold edilmiş metinde aranır (ı->i, ş->s ...). Açık uçlu önek yok: "sustu", "silah atıyorlar" tutmasın.
_QUIET_RE = re.compile(r"\b(?:sus(?:sana|sanize|ar misin(?:iz)?)|sessiz ol(?:un|sana|ur musun(?:uz)?)?|sesini(?:zi)? (?:kes|kapat)\w*|"
                       r"cenen(?:i|izi) (?:kapat|kapa|tut)\w*|(?:konusma|yazma) artik|artik konusma)\b")
# "sessiz yürü", "boş konuşma", "mikrofonun muted mı" sus isteği değil: bunlar yalnızca tek başına (dolgu sözle) sayılır
_QUIET_ALONE = {"sessiz", "konusma", "mute", "muted"}
_QUIET_FILLER = {"lutfen", "please", "pls", "plz", "bot", "kanka", "knk", "abi", "bro", "beyler", "biraz", "ya", "lan", "be", "artik", "tamam"}
_REQ = r"(?:sana|sene|in|ir misin|ar misin|er misin|abilir misin|ebilir misin)?"
_DROP_RE = re.compile(rf"\b(?:(?:silah|ak|m4|awp|deagle|galil|famas) (?:at|ver|birak){_REQ}|bana (?:silah|ak|m4|awp|deagle) al{_REQ}|drop(?:la(?:sana|r misin)?|lar misin))\b")
_HELP_RE = re.compile(r"\b(?:yardima gel(?:in|sene|ir misin)?|(?:buraya|yanima) gel(?:in|sene|ir misin)?)\b")
_NEG_REQ_RE = re.compile(r"\b(?:drop yok|gerek yok|gerekmez|lazim degil|istemiyorum|istemem|yardim etme(?:yin)?|gelme(?:yin)?|"
                         r"(?:silah|drop|ak|awp|m4) (?:atma|verme|birakma)(?:yin)?|no drop|no need|don'?t need)\b")
_INSULT_RE = re.compile(r"\b(?:(?:salak|aptal|mal|noob|nub|cop|ezik|gerizekali|rezil|beceriksiz|kotu|hileci|trash)(?:s[iu]n(?:[iu]z)?|lar|ler)|orospu\w*)\b")
_PRAISE_RE = re.compile(r"\b(?:(?:super|kral|efsane|harika|mukemmel|muhtesem|adam)s[iu]n(?:[iu]z)?|efsane|cok iyi(?:sin|siniz|ydi|ydin)|"
                        r"iyi oyna(?:din(?:iz)?|dik|diniz)|eller?ine saglik)\b")
_THANKS_RE = re.compile(r"\b(?:tsk(?:ler)?|tesekkur(?:ler| ederim| ederiz)?|sag ol(?:un|asin)?|saol(?:un|asin)?|eyw|eyv)\b")
_GG_RE = re.compile(r"(?:gg ?wp|wp ?gg|gg)(?: (?:all|everyone|everybody|folks|guys|boys|team|chat|beyler|kanka|herkese|arkadaslar|millet|cumleten))?[ !.]*")
_LONG_GREETING_RE = re.compile(
    r"^(?:selam\w*|merhaba|slm|sa\b|what'?s up|hey\b|hi\b|hello\b|всем привет|привет\w*|здарова\w*)\b"
    r".*\b(?:iyi oyunlar|good luck|have fun|let'?s win|let'?s go|gl ?hf|хорошей игры|тащим)\b"
)
_PLACE = (r"(?:rampa|tunel(?:ler)?|mid|orta|kapi|palas|palace|banana|muz|pencere|merdiven|uzun|kisa|long|short|site|apartman|konektor|"
          r"connector|spawn|cukur|kopru|balkon|cati|garaj|koridor|heaven|hell|pit|jungle)")
_CALLOUT_RE = re.compile(
    rf"\b{_PLACE}(?:'?[dt][ae](?:n|ler|lar)?)\b|"
    r"\b[ab] ?'?(?:da|de|dan|den)\b|\b(?:a'? ?ya|b'? ?ye) (?:gid|gir|don|bak|gel|cik|kay)\w*|"
    rf"\b[1-5] (?:kisi|tane|adam) (?:[ab]|var|kaldi|geliyor|{_PLACE})\b|\b(?:[ab]|{_PLACE}) [1-5] (?:kisi|tane|adam)\b|"
    r"\b\d{1,3} (?:vurdum|hasar|cani? (?:var|kaldi))\b|^(?:tam |hemen )?(?:arkan|onun|sagin|solun|ustun|altin)da(?:lar)?(?: \w+)?$")


def _is_quiet(t: str, f: str) -> bool:
    if _has(t, QUIET) or _QUIET_RE.search(f):
        return True
    words = [w for w in re.findall(r"\w+", f) if w not in _QUIET_FILLER]
    return bool(words) and all(w in _QUIET_ALONE for w in words)


def _is_callout(f: str) -> bool:
    return bool(_CALLOUT_RE.search(f)) and "?" not in f and not re.search(r"\bm[iu](?:y[iu]z|s[iu]n)?$", f)


THANKS = ("eyvallah", "eyw", "sağol", "sagol", "tesekkurler", "teşekkürler", "thanks", "thx", "ty", "спасибо")
FLAME = ("noob", "noobs", "nub", "trash", "kolsuz", "çöp", "cop", "salak", "aptal", "gerizekali", "uninstall", "ez",
         "ez noobs", "idiot", "idiots", "stupid", "dumb", "loser", "losers", "clown", "garbage", "bad team", "report",
         "retard", "moron", "dogshit", "braindead", "suck", "fkng", "fucking",
         "mal", "ezik", "rezil", "beceriksiz", "kötü", "kotu", "yarrak", "siktir", "oç", "piç",
         "дебил", "идиот", "лох", "нахуй", "сука", "пидор", "хуй", "даун", "долбоеб", "чмо", "ебать",
         "еблан", "ебан", "ебаные", "ебаный", "пиздец", "пизда", "уебок", "мразь", "тварь", "хуйня",
         "bot", "hileci", "hile", "wallhack", "wh", "elin yok", "aim yok", "нуб", "рак", "бот", "изи")
TACTICAL = ("rush", "rushing", "rotate", "outside", "lobby", "every round", "ramp", "rampa", "mid", "short", "long",
            "site", "flash", "smoke", "molly", "molotov", "plant", "planting", "defuse", "defusing", "saving",
            "eco", "force", "pistol", "bekle", "çikma", "cikma", "gelin",
            "aps", "apps", "apartments", "apartman", "palace", "palas", "banana", "banan", "con", "connector", "jungle",
            "stairs", "merdiven", "window", "pencere", "cat", "catwalk", "xbox", "doors", "kapi", "tunnels", "tunel", "tuns",
            "upper", "lower", "pit", "goose", "heaven", "hell", "hut", "squeaky", "secret", "vent", "vents",
            "garage", "yard", "boiler", "arch", "library", "kutuphane", "church", "kilise", "coffins",
            "moto", "ruins", "sandbags", "donut", "temple", "elbow", "canal", "monster", "bathrooms", "bank",
            "truck", "ivy", "alley", "spawn", "t spawn", "ct spawn", "spwot", "lit", "dink", "dinked", "hp",
            "afk", "flank", "lurk", "split", "exec", "execute", "e afara", "afara",
            "раши", "раш", "бомба", "ротейт", "мид", "лонг", "шорт", "банан", "апсы", "апс", "ковры", "палас",
            "коннектор", "окно", "яма", "спавн", "афк", "лоу", "сейв", "эко", "форс", "дефуз", "пуш", "флеш", "смок", "молик")
# Genel sohbet cümlelerinde de sık geçen kelimeler: yalnızca kısa callout (<=5 kelime) ya da sayı/konumla taktik sayılır
_SOFT_TACTICAL = ("low", "car", "main", "dark", "cave", "spot", "default", "save", "push", "temiz", "boş", "bos", "geliyor", "geliyorlar")
GREETING = ("gg", "ggwp", "gg wp", "glhf", "gl hf", "gl", "hf", "selam", "slm", "sa", "merhaba", "mrb", "hello", "hi", "hey", "привет", "здарова")
QUESTION = ("ne", "neden", "niye", "kim", "nasil", "kaç", "kac", "hangi", "mi", "mı", "mu", "mü", "var mi",
            "what", "why", "who", "how", "which", "when", "anyone", "can you", "should we", "do we",
            "что", "почему", "кто", "как", "сколько", "куда", "когда")
NOISE = {"?", "??", "???", "!", "xd", "xdd", "lol", "lmao", "rofl", "kekw", "k", "ok", "okay", "ok ok",
         "tamam", "tmm", "tmm knk", "peki", "olur", "что", "чё", "хм", "hm", "hmm", "ha", "haha", "jaja",
         ".", "..", "...", "e", "a", "o", "of", "off", "ah", "oh", "bruh", "-", "oy", "oy oy",
         "yes", "no", "noo", "nooo", "yeah", "yea", "nah", "nope", "pls", "plz", "aq", "mk", "amk",
         "he yaa", "he ya", "rip", "oof", "kanka", "knk", "bro", "aga", "reis"}

_CALLOUT_NUM_RE = re.compile(
    r"\b(?:[1-5]|one|two|three|four|five|all|last|bir|iki|uc|üç|dort|dört|bes|beş)\s*"
    r"(?:a|b|mid|ramp|aps|apps|apartments|apartman|palace|palas|banana|short|long|con|connector|"
    r"window|cat|tuns|tunnels|main|hut|heaven|secret|monster|cave|donut|arch|pit|ivy|site|more)\b"
)
_DMG_CALL_RE = re.compile(r"^(?:-?\d{1,3}(?:\s*(?:hp|dmg|in\s*\d+))?|in\s+\d+|lit\s+\d{1,3})$")


def analyze_message(text: str) -> dict:
    """Niyet + tepki. Sırası önemli: sus isteği her şeyden önce gelir."""
    t = _norm(text)
    t_sq = _squash1(t)
    f = _fold(t)
    refused = bool(_NEG_REQ_RE.search(f))   # "drop istemiyorum" istek değil
    intent, reaction = "conversation", "neutral"
    if not t or t in NOISE or t_sq in NOISE or re.fullmatch(r"[\W\d_]+", t) or _LAUGHTER_RE.match(t.replace(" ", "")):
        if _DMG_CALL_RE.match(t):
            intent = "tactical_info"
        else:
            intent = "noise"
    elif _is_quiet(t, f):
        intent, reaction = "quiet_request", "negative"
    elif _DMG_CALL_RE.match(t):
        intent = "tactical_info"
    elif not refused and (_has(t, DROP) or _DROP_RE.search(f)):
        intent = "drop_request"
    elif _has(t, INFO):
        intent = "info_request"
    elif not refused and (_has(t, HELP) or _HELP_RE.search(f)):
        intent = "help_request"
    elif _GG_RE.fullmatch(f):   # "gg wp" vedadır; "wp" yüzünden övgü sanılmasın
        intent, reaction = "greeting", "positive"
    elif _has(t, ENCOURAGE):
        intent, reaction = "encouragement", "supportive"
    elif _has(t, PRAISE) or _PRAISE_RE.search(f):
        intent, reaction = "praise", "positive"
    elif _has(t, THANKS) or _THANKS_RE.search(f):
        intent, reaction = "thanks", "positive"
    elif _has(t, FLAME) or _INSULT_RE.search(f):
        intent, reaction = "frustration", "negative"
    elif _has(t, TACTICAL) or _CALLOUT_NUM_RE.search(t) or _is_callout(f) or (_has(t, _SOFT_TACTICAL) and (len(t.split()) <= 5 or bool(re.search(r"\d", t)))):
        intent = "tactical_info"
    elif (_has(t, GREETING) and len(t.split()) <= 4) or (_LONG_GREETING_RE.search(f) and len(t.split()) <= 10):
        intent, reaction = "greeting", "positive"
    elif _is_gibberish(t):
        intent = "noise"
    elif "?" in t or _has(t, QUESTION):
        intent = "question"
    # Oyuncu dilindeki durumlar kelime listelerine takılıyordu ("sesim geliyor mu" taktik, "where are you from" konum sanılıyordu)
    from dialogue import always_answer, situation
    sit = situation(text) if intent != "quiet_request" else ""
    if sit == "insult":
        intent, reaction = "frustration", "negative"
    elif sit == "apology" and intent == "frustration":
        intent, reaction = "conversation", "neutral"
    elif sit == "bot_talk" and intent == "frustration" and not _has(re.sub(r"\b(?:bot|бот)\w*", " ", t), FLAME):
        intent, reaction = "question", "neutral"
    elif always_answer(sit) and intent in ("tactical_info", "info_request", "help_request", "noise", "question"):
        intent = "conversation"
    return {"intent": intent, "reaction": reaction, "situation": sit,
            "tactical": intent in ("drop_request", "info_request", "help_request", "tactical_info"),
            "should_reply": intent not in ("quiet_request", "tactical_info", "noise", "conversation")}


# ---------------------------------------------------------------- hazır cevaplar (türüne göre, birkaç çeşit)
_TEMPLATES: Dict[str, Dict[str, list]] = {
    "drop_request": {
        "tr": ["Param yetince bırakırım, şu an söz veremem.", "İmkanı olan silah bıraksın, ben bakıyorum."],
        "en": ["Can someone spare a weapon?", "If I have spare cash I'll drop, no promises."],
        "ru": ["Кто может скинуть оружие?", "Если будут деньги, скину."],
    },
    "help_request": {  # gitmediği yere "geliyorum" demez
        "tr": ["Duydum kanka, bakıyorum.", "Tamam, duydum."],
        "en": ["Heard you, checking.", "Got it, heard you."],
        "ru": ["Услышал, смотрю.", "Понял, услышал."],
    },
    "info_request": {
        "tr": ["Doğrulanmış konum bilgim yok.", "Şu an görünen yok, emin değilim."],
        "en": ["No confirmed location info yet.", "Nothing confirmed on my side."],
        "ru": ["Подтверждённой информации о позиции нет.", "Пока ничего точного."],
    },
    "info_known": {
        "tr": ["Düşman {loc}.", "Radarda {loc} görünüyor."],
        "en": ["Enemy {loc}.", "Radar shows {loc}."],
        "ru": ["Враг {loc}.", "На радаре {loc}."],
    },
    "encouragement": {
        "tr": ["Sağlık olsun, sonraki el bizim.", "Takma kafana, toparlarız.", "Olur öyle, devam."],
        "en": ["All good, next one's ours.", "No worries, we reset.", "Happens, keep going."],
        "ru": ["Ничего, следующий наш.", "Бывает, собираемся."],
    },
    "praise": {
        "tr": ["Eyvallah, sen de iyisin!", "Sağol kanka, devam böyle!", "Eyvallah, beraber taşıyoruz!"],
        "en": ["Thanks, you too!", "Appreciate it, keep it up!", "Cheers, we got this!"],
        "ru": ["Спасибо, ты тоже!", "Благодарю, продолжаем!"],
    },
    "thanks": {
        "tr": ["Ne demek kanka!", "Rica ederim, devam!"],
        "en": ["No problem!", "Anytime!"],
        "ru": ["Не за что!", "Всегда пожалуйста!"],
    },
    "team_frustration": {
        "tr": ["Sakin kanka, bir el kafayı toparlayalım.", "Gerilmeyelim, sıradaki ele odak."],
        "en": ["Easy, let's reset and focus.", "Stay calm, next round."],
        "ru": ["Спокойно, сосредоточимся.", "Без нервов, следующий раунд."],
    },
    "greeting_start": {
        "tr": ["gl hf, iyi olan kazansın.", "Selam, iyi oyunlar."],
        "en": ["gl hf, may the better aim win.", "Hey, have a good one."],
        "ru": ["gl hf, пусть победит лучший.", "Привет, хорошей игры."],
    },
    "greeting_end": {
        "tr": ["gg wp, eyvallah.", "gg, iyi maçtı."],
        "en": ["gg wp.", "gg, good game."],
        "ru": ["gg wp.", "gg, хорошая игра."],
    },
}
_recent: Dict[str, deque] = {}


def template(kind: str, lang: str, **kw) -> str:
    lang = lang if lang in ("tr", "en", "ru") else "tr"
    pool = _TEMPLATES.get(kind, {}).get(lang) or _TEMPLATES.get(kind, {}).get("tr") or []
    if not pool:
        return ""
    rec = _recent.setdefault(f"{kind}:{lang}", deque(maxlen=max(1, len(pool) - 1)))
    idx = random.choice([i for i in range(len(pool)) if i not in rec] or list(range(len(pool))))
    rec.append(idx)
    return pool[idx].format(**kw)


def decide_reply(text: str, *, channel: str, lang: str, my_names: Iterable[str] = (),
                 sender_is_enemy: Optional[bool] = None, banter_enabled: bool = True,
                 known: Optional[Dict[str, Any]] = None, reply_mode: str = "most") -> Dict[str, Any]:
    """Bir mesaja nasıl cevap verilecek?

    channel: "all" (genel/rakip sohbet), "team" (takım sohbeti ya da takım sesi), "discord"
    Dönüş: {"intent", "mode", "reply"}; mode:
      "none"     -> cevap yok (panelde görünür)
      "template" -> reply hazır
      "banter"   -> AI ile dalaşma cevabı (rakip/bilinmeyen all chat laf atması)
      "ai"       -> AI ile kısa doğal cevap (soru, hitap)
    reply_mode: "most" (varsayılan) gürültü/taktik/sus dışındaki her mesaja cevap verir;
                "selective" yalnızca soru, istek, laf atma, selam, övgü ve hitaba.
    """
    known = known or {}
    from dialogue import always_answer
    a = analyze_message(text)
    intent = a["intent"]
    t = _norm(text)
    # "Ali" adı "alırsan" içinde geçiyor diye hitap sayılmaz; uzun adlar ek alabilir ("alucarda")
    mentioned = any(n and len(n) >= 3 and re.search(rf"(?<!\w){re.escape(_norm(n))}" + (r"\w{0,4}(?!\w)" if len(n) >= 5 else r"(?!\w)"), t)
                    for n in my_names)
    out = {"intent": intent, "mode": "none", "reply": "", "reaction": a["reaction"]}

    if intent == "frustration" and channel != "all" and a["situation"] == "bot_talk" and not _has(re.sub(r"\b(?:bot|бот)\w*", " ", t), FLAME):
        intent = out["intent"] = "question"   # "sen bot musun?" merak: "sakin ol" diye cevaplanmasın
        out["reaction"] = "neutral"
    if intent in ("quiet_request", "noise"):
        return out
    if intent == "conversation" and always_answer(a["situation"]) and (channel != "all" or banter_enabled):
        out["mode"] = "ai"
        return out
    if channel == "all":
        if intent == "frustration" and banter_enabled:
            out["mode"] = "banter"
        elif intent == "greeting":
            out.update(mode="template", reply=template("greeting_end" if _has(t, ("gg", "wp", "ggwp")) else "greeting_start", lang))
        elif mentioned and banter_enabled:
            out["mode"] = "banter" if sender_is_enemy else "ai"
        elif reply_mode == "most" and banter_enabled and intent != "tactical_info":
            out["mode"] = "ai"  # genel sohbete kısa, esprili katılım
        return out

    # takım sohbeti / takım sesi / Discord
    if intent == "tactical_info":
        if mentioned and ("?" in text or _has(t, QUESTION) or re.search(r"\bm[iuü](?:y[iuü]z|s[iuü]n)?$", t)):
            out["mode"] = "ai"   # adımızla sorulan soru callout değil: "alucard eco mu yapalım?"
        return out  # gerçek callout: araya girme
    if intent == "info_request":
        loc = known.get("enemy_loc")
        out.update(mode="template", reply=template("info_known", lang, loc=loc) if loc else template("info_request", lang))
    elif intent in ("drop_request", "help_request", "encouragement", "praise", "thanks"):
        out.update(mode="template", reply=template(intent, lang))
    elif intent == "frustration":
        out.update(mode="template", reply=template("team_frustration", lang))
    elif intent == "greeting":
        out.update(mode="template", reply=template("greeting_end" if _has(t, ("gg", "wp", "ggwp")) else "greeting_start", lang))
    elif intent == "question" or mentioned:
        out["mode"] = "ai"
    elif reply_mode == "most" and intent == "conversation":
        out["mode"] = "ai"
    return out


# ---------------------------------------------------------------- geriye uyumluluk + ölçüm
def contextual_reply(text: str, lang: str = "tr") -> str | None:
    """Eski arayüz: "" = sessiz kal, None = AI'ye bırak, metin = hazır cevap."""
    d = decide_reply(text, channel="team", lang=lang)
    if d["mode"] == "none":
        return ""
    if d["mode"] == "template":
        return d["reply"]
    return None


def summarize_messages(items) -> dict:
    counts, reactions = Counter(), Counter()
    total = 0
    for item in items:
        # Üretilmiş sistem olayları insan tepkisi değildir.
        text = item.get("incoming_text", "") if isinstance(item, dict) else ""
        if not text or text.startswith(("[AI Makro:", "[Kill:", "[Çark:", "[GSI", "[Radar")):
            continue
        result = analyze_message(text)
        total += 1
        counts[result["intent"]] += 1
        reactions[result["reaction"]] += 1
    return {"total": total, "n_sentences": total, "scope": "explicit incoming_text only", "intents": dict(counts),
            "reactions": dict(reactions), "method": "keyword_heuristic",
            "note": "Reactions describe message text, not proven reactions to the bot."}
