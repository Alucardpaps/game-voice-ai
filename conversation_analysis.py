"""Conservative, local classification of CS2 comms; never invent game state."""
from __future__ import annotations
import re
from collections import Counter


def _has(text, phrases):
    return any(re.search(r"(?<!\w)" + re.escape(p) + r"(?!\w)", text) for p in phrases)


def analyze_message(text: str) -> dict:
    text = (text or "").casefold().replace("ı", "i")
    intent, reaction = "conversation", "neutral"
    if _has(text, ("sus", "sessiz", "konuşma", "konusma", "shut up", "stfu", "quiet", "muted", "stop talking", "тихо", "молчи")):
        intent, reaction = "quiet_request", "negative"
    elif _has(text, ("drop", "silah at", "silah ver", "bana al", "buy me", "need gun", "need a gun", "дроп", "дай оружие")):
        intent = "drop_request"
    elif _has(text, ("nerede", "nerde", "nerdeler", "info", "info ver", "where", "callout", "где", "инфа", "инфо")):
        intent = "info_request"
    elif _has(text, ("nt", "nice try", "unlucky", "sağlik olsun", "canin sağolsun", "не повезло")):
        intent, reaction = "encouragement", "supportive"
    elif _has(text, ("helal", "adamsin", "güzel vuruş", "eline sağlik", "nice", "wp", "good job", "красава", "молодец")):
        intent, reaction = "praise", "positive"
    elif _has(text, ("noob", "trash", "kolsuz", "çöp", "salak", "uninstall", "нуб")):
        intent, reaction = "frustration", "negative"
    elif _has(text, ("rush", "rushing", "push", "rotate", "outside", "lobby", "every round", "ramp", "mid", "short", "long", "site", "flash", "smoke", "plant", "defuse", "save", "eco", "bekle", "çikma", "gelin", "раши", "раш", "бомба")) or re.search(r"\b[1-5]\s*(?:a|b|ramp|mid)\b", text):
        intent = "tactical_info"
    elif _has(text, ("gg", "ggwp", "glhf", "gl hf", "selam", "merhaba", "hello", "hi", "привет")):
        intent, reaction = "greeting", "positive"
    return {"intent": intent, "reaction": reaction,
            "tactical": intent in ("drop_request", "info_request", "tactical_info"),
            "should_reply": intent not in ("quiet_request", "tactical_info")}


_REPLIES = {
    "drop_request": ("Silah isteyen var, imkanı olan bırakabilir mi?", "Can someone spare a weapon?", "Кто может скинуть оружие?"),
    "info_request": ("Doğrulanmış konum bilgim yok.", "No confirmed location info yet.", "Подтверждённой информации о позиции нет."),
    "encouragement": ("Sağlık olsun, sonraki ele odaklanalım.", "Good try, focus on the next round.", "Хорошая попытка, следующий раунд наш."),
    "praise": ("Helal, böyle devam edelim.", "Nice work, keep it up.", "Отлично, продолжаем в том же духе."),
    "frustration": ("Sakin kalalım, oyuna odaklanalım.", "Let's reset and focus on the round.", "Спокойно, сосредоточимся на раунде."),
    "greeting": ("İyi oyunlar.", "Have a good game.", "Хорошей игры."),
}


def contextual_reply(text: str, lang: str = "tr") -> str | None:
    analysis = analyze_message(text)
    if not analysis["should_reply"]:
        return ""
    lines = _REPLIES.get(analysis["intent"])
    return lines[{"tr": 0, "en": 1, "ru": 2}.get(lang, 0)] if lines else None


def summarize_messages(items) -> dict:
    counts, reactions = Counter(), Counter()
    total = 0
    for item in items:
        # Generated system events are not human reactions.
        text = item.get("incoming_text", "") if isinstance(item, dict) else ""
        if not text or text.startswith(("[AI Makro:", "[Kill:", "[Çark:", "[GSI", "[Radar")):
            continue
        result = analyze_message(text)
        total += 1
        counts[result["intent"]] += 1
        reactions[result["reaction"]] += 1
    return {"total": total, "n_sentences": total, "scope": "explicit incoming_text only", "intents": dict(counts), "reactions": dict(reactions),
            "method": "keyword_heuristic", "note": "Reactions describe message text, not proven reactions to the bot."}
