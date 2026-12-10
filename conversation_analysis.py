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
    return re.sub(r"\s+", " ", (text or "").casefold().replace("ı", "i")).strip()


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


def is_stt_hallucination(text: str) -> bool:
    """Ses tanıma gürültü tekrarı ('kav kav kav ... kavurma', 'biga biga biga biga')."""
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


QUIET = ("sus", "susun", "sessiz", "sessizlik", "konuşma", "konusma", "konuşmayın", "konusmayin",
         "shut up", "stfu", "stfy", "quiet", "silent", "silence", "hush", "shh", "shhh", "şş", "şşş",
         "muted", "mute", "stop talking", "zip it", "kapat sesini", "kapa çeneni", "kapa ceneni",
         "kes sesini", "bot sus", "тихо", "молчи", "заткнись", "хватит")
DROP = ("drop", "silah at", "silah ver", "bana al", "buy me", "need gun", "need a gun", "drop me", "дроп", "дай оружие", "скинь")
HELP = ("gel", "gelsene", "buraya gel", "yardim", "yardım", "yardim et", "help", "help me", "come here", "need help",
        "backup", "помоги", "сюда")
INFO = ("nerede", "nerde", "nerdeler", "nereye", "info", "info ver", "ses var mi", "where", "callout", "где", "инфа", "инфо")
ENCOURAGE = ("nt", "nice try", "unlucky", "sağlik olsun", "saglik olsun", "canin sağolsun", "canin sagolsun", "не повезло")
PRAISE = ("iyi oynadin", "iyi oynadın", "iyi oynuyorsun", "well played", "good shot", "helal", "adamsin", "güzel vuruş", "guzel vurus",
          "eline sağlik", "eline saglik", "kral", "krall", "nice", "nice shot", "ns", "wp", "good job", "gj", "красава", "молодец", "хорош")
THANKS = ("eyvallah", "eyw", "sağol", "sagol", "tesekkurler", "teşekkürler", "thanks", "thx", "ty", "спасибо")
FLAME = ("noob", "noobs", "nub", "trash", "kolsuz", "çöp", "cop", "salak", "aptal", "gerizekali", "uninstall", "ez",
         "ez noobs", "idiot", "idiots", "stupid", "dumb", "loser", "losers", "clown", "garbage", "bad team", "report",
         "retard", "moron", "dogshit", "braindead", "suck", "fkng", "fucking",
         "mal", "ezik", "rezil", "beceriksiz", "kötü", "kotu", "yarrak", "siktir", "oç", "piç",
         "дебил", "идиот", "лох", "нахуй", "сука", "пидор", "хуй", "даун", "долбоеб", "чмо", "ебать",
         "еблан", "ебан", "ебаные", "ебаный", "пиздец", "пизда", "уебок", "мразь", "тварь", "хуйня",
         "bot", "hileci", "hile", "wallhack", "wh", "elin yok", "aim yok", "нуб", "рак", "бот", "изи")
TACTICAL = ("rush", "rushing", "push", "rotate", "outside", "lobby", "every round", "ramp", "rampa", "mid", "short", "long",
            "site", "flash", "smoke", "molly", "molotov", "plant", "planting", "defuse", "defusing", "save", "saving",
            "eco", "force", "pistol", "bekle", "çikma", "cikma", "gelin", "geliyorlar", "geliyor", "temiz", "boş", "bos",
            "aps", "apps", "apartments", "apartman", "palace", "palas", "banana", "banan", "con", "connector", "jungle",
            "stairs", "merdiven", "window", "pencere", "cat", "catwalk", "xbox", "doors", "kapi", "tunnels", "tunel", "tuns",
            "upper", "lower", "pit", "car", "goose", "heaven", "hell", "hut", "squeaky", "secret", "vent", "vents",
            "main", "garage", "yard", "boiler", "arch", "library", "kutuphane", "church", "kilise", "dark", "coffins",
            "moto", "ruins", "sandbags", "donut", "cave", "temple", "elbow", "canal", "monster", "bathrooms", "bank",
            "truck", "ivy", "alley", "spawn", "t spawn", "ct spawn", "spot", "spwot", "lit", "dink", "dinked", "low", "hp",
            "afk", "flank", "lurk", "split", "exec", "execute", "default", "e afara", "afara",
            "раши", "раш", "бомба", "ротейт", "мид", "лонг", "шорт", "банан", "апсы", "апс", "ковры", "палас",
            "коннектор", "окно", "яма", "спавн", "афк", "лоу", "сейв", "эко", "форс", "дефуз", "пуш", "флеш", "смок", "молик")
GREETING = ("gg", "ggwp", "gg wp", "glhf", "gl hf", "gl", "hf", "selam", "slm", "sa", "merhaba", "mrb", "hello", "hi", "hey", "привет", "здарова")
QUESTION = ("ne", "neden", "niye", "kim", "nasil", "kaç", "kac", "hangi", "mi", "mı", "mu", "mü", "var mi",
            "what", "why", "who", "how", "which", "when", "anyone", "can you", "should we", "do we",
            "что", "почему", "кто", "как", "сколько", "куда", "когда")
NOISE = {"?", "??", "???", "!", "xd", "xdd", "lol", "lmao", "rofl", "kekw", "k", "ok", "okay", "ok ok",
         "tamam", "tmm", "tmm knk", "peki", "olur", "что", "чё", "хм", "hm", "hmm", "ha", "haha", "jaja",
         ".", "..", "...", "e", "a", "o", "of", "off", "ah", "oh", "bruh", "-", "oy", "oy oy",
         "yes", "no", "noo", "nooo", "yeah", "yea", "nah", "nope", "pls", "plz", "aq", "mk", "amk",
         "he yaa", "he ya", "eyw", "rip", "oof", "kanka", "knk", "bro", "aga", "reis"}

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
    intent, reaction = "conversation", "neutral"
    if not t or t in NOISE or t_sq in NOISE or re.fullmatch(r"[\W\d_]+", t) or _LAUGHTER_RE.match(t.replace(" ", "")):
        if _DMG_CALL_RE.match(t):
            intent = "tactical_info"
        else:
            intent = "noise"
    elif _has(t, QUIET):
        intent, reaction = "quiet_request", "negative"
    elif _DMG_CALL_RE.match(t):
        intent = "tactical_info"
    elif _has(t, DROP):
        intent = "drop_request"
    elif _has(t, INFO):
        intent = "info_request"
    elif _has(t, HELP):
        intent = "help_request"
    elif _has(t, ENCOURAGE):
        intent, reaction = "encouragement", "supportive"
    elif _has(t, PRAISE):
        intent, reaction = "praise", "positive"
    elif _has(t, THANKS):
        intent, reaction = "thanks", "positive"
    elif _has(t, FLAME):
        intent, reaction = "frustration", "negative"
    elif _has(t, TACTICAL) or _CALLOUT_NUM_RE.search(t):
        intent = "tactical_info"
    elif _has(t, GREETING) and len(t.split()) <= 4:
        intent, reaction = "greeting", "positive"
    elif _is_gibberish(t):
        intent = "noise"
    elif "?" in t or _has(t, QUESTION):
        intent = "question"
    return {"intent": intent, "reaction": reaction,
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
    a = analyze_message(text)
    intent = a["intent"]
    t = _norm(text)
    mentioned = any(n and len(n) >= 3 and _norm(n) in t for n in my_names)
    out = {"intent": intent, "mode": "none", "reply": "", "reaction": a["reaction"]}

    if intent in ("quiet_request", "noise"):
        return out
    if channel == "all":
        if intent == "frustration" and banter_enabled:
            out["mode"] = "banter"
        elif intent == "greeting":
            end = any(w in t for w in ("gg", "wp"))
            out.update(mode="template", reply=template("greeting_end" if end else "greeting_start", lang))
        elif mentioned and banter_enabled:
            out["mode"] = "banter" if sender_is_enemy else "ai"
        elif reply_mode == "most" and banter_enabled and intent != "tactical_info":
            out["mode"] = "ai"  # genel sohbete kısa, esprili katılım
        return out

    # takım sohbeti / takım sesi / Discord
    if intent == "tactical_info":
        return out  # gerçek callout: araya girme
    if intent == "info_request":
        loc = known.get("enemy_loc")
        out.update(mode="template", reply=template("info_known", lang, loc=loc) if loc else template("info_request", lang))
    elif intent in ("drop_request", "help_request", "encouragement", "praise", "thanks"):
        out.update(mode="template", reply=template(intent, lang))
    elif intent == "frustration":
        out.update(mode="template", reply=template("team_frustration", lang))
    elif intent == "greeting":
        out.update(mode="template", reply=template("greeting_start", lang))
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
