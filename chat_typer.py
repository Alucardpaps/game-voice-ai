import time
import random
import threading
import pyperclip
import keyboard
from typing import Optional, List, Dict

FUNNY_TURKISH_TEXTS = {
    "roasts": [
        "Aim'in o kadar kötü ki arkandaki duvar senden daha çok korktu.",
        "Seni tutorial botu sanıp bıçaklamaya çalışıyordum pardon.",
        "Gözlerin monitöre mi bağlı yoksa Bluetooth ile tost makinesine mi?",
        "Kardeşim fareyi ayak parmaklarınla mı tutuyorsun?",
        "Report sebebine duygusal hasar yazdım, o nasıl vuruştu öyle.",
    ],
    "excuses": [
        "Beyler vuramadım çünkü kedim tam kafasını fareye sürttü.",
        "Pingim şu an kredi notumdan daha yüksek, göremedim adamı.",
        "Monitöre sinek kondu crosshair sandım sıktım ya.",
        "Klavyenin pili bitti tam zıplarken, kesin donanımsal arıza.",
        "Lag yedim, beynimde 500ms packet loss var.",
    ],
    "memes": [
        "GG WP monitörüme, o clutch denemesinden sonra hâlâ açık.",
        "Biri bana skill drop atabilir mi, bütçem bitti.",
        "Feedlemiyorum, ihtiyacı olan oyunculara kill bağışlıyorum.",
        "Kanka ana karakter sandı kendini, anime açılışı yaptı.",
        "Ambulans çağırın, onlara değil benim rankıma.",
    ],
    "trolls": [
        "Takım arkadaşlarımı kapatacak bir ayar var mı?",
        "Sakin olun, 2027'deki maça ısınıyoruz.",
        "Hareketsiz hedefi ıskalama tekniğini bana da öğret.",
        "Bu round eco ama moralimiz global.",
        "Crosshair yerde, aim gökte, moral yeraltı.",
    ],
    "movies": [
        "Dostum küçük silahıma selam söyle!",
        "Neden bu kadar ciddisin?",
        "I'll be back... daha iyi aim ile.",
        "Bana bak. Artık kaptan benim.",
        "Kaşık yok. Skill de yok.",
    ],
    "hamambocegi": [
        "Aaaaa duktur yok mu duktur, B Site'da adam ölüyor yetişin!",
        "Lülülülüüü! Deli gömleğini giydik hastane koridorunda rushlıyoruz!",
        "Divalar yemek yapmaz, erkolar kapatılsın; çantamı alıp B'ye gidiyorum!",
        "Güneş gözlüğümü taktım kahvemi içiyorum, divalar eco elde entry girmez!",
        "Gel lan buraya park bankının arkasına, el kol yapma kırarım o antenini!",
        "Mahalle bizim aslanım, sen kimsin de bizim sokakta AWP çekiyorsun?",
        "Kulaklıklar takılı fonda Blok3 ve Lvbel C5: abiler şu yayına bi aslan atın!",
        "Keşfetten gelen böcekler ekrana çift tıklasın, 1000 jetona rushlıyoruz!",
        "İnşaatın harcını karıyordum ustam, kim A Site duvarına sprey sıktı?",
        "Berber böcek konuşuyor: kanka yanları kısalt üstler kalsın yakışıklı ölelim!",
        "Okul güvenliği geldi delikanlı! Kimlik göster, o AK-47 ruhsatlı mı?",
        "Sırtımda milli forma elimde çay bardağı: Turkroach mehteriyle geliyoruz!",
        "2balkan4you'nun gururu Turkroach çayını dökmeden one-tap atıyor!",
        "Patron çıldırdı, bu roundu kaybeden stajyer böceklerin maaşını kesiyorum!",
    ],
}

FUNNY_ENGLISH_TEXTS = {
    "roasts": [
        "I'd roast your aim, but honestly your positioning beat me to it.",
        "Did you buy your hands on Wish or is missing shots your personal aesthetic?",
        "I've seen bots in tutorial mode with better crosshair placement.",
        "Bro is playing like his monitor is connected via Bluetooth to his toaster.",
        "Uninstalling is completely free and your teammates will genuinely thank you.",
        "Are you playing with a steering wheel or a Guitar Hero controller?",
        "Nice shot! The wall behind him never stood a chance.",
        "My grandma plays on a trackpad and she still has better game sense."
    ],
    "excuses": [
        "Sorry team, my cat walked across my keyboard and ate my grenade.",
        "I wasn't missing, I was just warning the wall behind him.",
        "My ping is officially higher than my credit score right now.",
        "I lagged in real life, my brain had a 500ms packet loss.",
        "My mouse suddenly decided to look at the ceiling, definitely hardware issue.",
        "I was checking my horoscope and it said today was not my round."
    ],
    "memes": [
        "GG WP to my monitor for surviving that clutch attempt.",
        "Shots 1-5: Clearly missed. Shots 6-9: Missed due to recoil.",
        "Can someone drop me some skill? I ran out of budget.",
        "I'm not feeding, I'm just donating kills to players in need.",
        "Bro thought he was the main character in an anime.",
        "Call an ambulance, but not for them, for my rank."
    ],
    "trolls": [
        "Report reason: Emotional damage from spectating that play.",
        "Is there a setting to turn off my teammates?",
        "I need a massage after carrying all this emotional baggage.",
        "Don't worry guys, we are just warming up for the next game in 2027.",
        "Teach me your secret technique of missing stationary targets."
    ],
    "movies": [
        "Say hello to my little friend!",
        "Why so serious?",
        "I'll be back... with better aim.",
        "I'm gonna make them an offer they can't refuse.",
        "May the Force be with you, because your crosshair certainly isn't.",
        "You talkin' to me? Because I don't see anyone else whiffing this hard.",
        "English, do you speak it?!",
        "Houston, we have a problem. My team is completely lost.",
        "Here's Johnny!",
        "Look at me. I'm the captain now.",
        "There is no spoon. Just like there is no skill.",
        "I feel the need... the need for better teammates!",
        "You either die a hero, or live long enough to become the bottom fragger.",
        "I am inevitable."
    ],
    "hamambocegi": [
        "Aaaaa doctor help man dying! Rush B immediately!",
        "Lulululu! Escaped the asylum in a straitjacket!",
        "Divas don't cook or defuse, sunglasses on coffee ready!",
        "Pull up behind the park bench bro, don't wave those antennae at me!",
        "Send a lion gift to the TikTok stream, Lvbel C5 is blasting!",
        "School security check! Show ID and drop that unlicensed AWP!",
        "National jersey on, tea glass in hand: Turkroach Mehter rush!",
    ],
    "series": [
        "I am the one who knocks!",
        "By order of the Peaky Blinders!",
        "Winter is coming... but my team is already frozen.",
        "Say my name.",
        "Bazinga!",
        "You know nothing, Jon Snow."
    ],
    "anime": [
        "Omae wa mou shindeiru... NANI?!",
        "Domain Expansion: Infinite Whiff!",
        "I will take a potato chip... and EAT IT!",
        "Yare yare daze...",
        "Tatakae... Tatakae...",
        "Dattebayo! Believe it!"
    ]
}

def _active_pool() -> Dict[str, List[str]]:
    try:
        from config import load_config
        lang = load_config().get("ai_language", "tr").lower()
    except Exception:
        lang = "tr"
    return FUNNY_ENGLISH_TEXTS if lang == "en" else FUNNY_TURKISH_TEXTS


def get_all_funny_texts() -> Dict[str, List[str]]:
    return _active_pool()


def get_random_funny_text(category: Optional[str] = None) -> str:
    pool = _active_pool()
    if category and category in pool:
        return random.choice(pool[category])
    if category and category in FUNNY_ENGLISH_TEXTS:
        return random.choice(FUNNY_ENGLISH_TEXTS[category])
    all_texts = []
    for texts in pool.values():
        all_texts.extend(texts)
    return random.choice(all_texts)

_TYPE_LOCK = threading.Lock()


def type_text_into_game(text: str, chat_key: Optional[str] = None, auto_enter: bool = True):
    """
    Oyunun chatini açar, metni anında yapıştırır ve Enter'a basıp gönderir.
    CS2 için standart: chat_key 'y' (Genel Chat) veya 'u' (Takım Chat).
    """
    if chat_key is None:
        try:
            from config import load_config
            chat_key = load_config().get("game_chat_key", "y")
        except Exception:
            chat_key = "y"

    # CS2 için chat_key yanlışlıkla 'k' (bahane tuşu) kalmışsa CS2 standardı olan 'y' yap
    try:
        from config import load_config
        cfg = load_config()
        if cfg.get("active_game") == "cs2" and str(chat_key).lower() == "k":
            chat_key = "y"
    except Exception:
        pass

    def _run():
        # Aynı anda iki yazma thread'i pano/tuşları karıştırmasın
        with _TYPE_LOCK:
            _run_locked()

    def _run_locked():
        try:
            clean_text = text.replace("\r", " ").replace("\n", " ").strip()
            if not clean_text:
                return

            # Önceki pano içeriğini yedekle
            try:
                old_clip = pyperclip.paste()
            except Exception:
                old_clip = ""

            pyperclip.copy(clean_text)
            time.sleep(0.04)

            # Oyun chatini aç (CS2 için y veya u)
            effective_key = (chat_key or "y").lower().strip()
            if effective_key not in ("none", ""):
                keyboard.press_and_release(effective_key)
                time.sleep(0.18)  # CS2 sohbet arayüzünün açılıp odaklanması için 180ms

            # Metni güvenli yapıştır (Ctrl basılı tut, V bas-çek, Ctrl bırak)
            keyboard.press("ctrl")
            time.sleep(0.04)
            keyboard.press_and_release("v")
            time.sleep(0.04)
            keyboard.release("ctrl")
            time.sleep(0.12)

            # Gönder (Enter)
            if auto_enter:
                keyboard.press_and_release("enter")

            # Panoyu eski haline getir
            time.sleep(0.25)
            try:
                if old_clip:
                    pyperclip.copy(old_clip)
            except Exception:
                pass
            print(f"[ChatTyper] Oyuna yazıldı (Tuş: {effective_key}): {clean_text}")
        except Exception as e:
            print(f"[!] ChatTyper hatası: {e}")

    threading.Thread(target=_run, daemon=True).start()

async def generate_funny_text_with_ai(brain, topic: Optional[str] = None) -> str:
    """Anlık, kısa ve taze bir oyun içi chat cümlesi üretir."""
    try:
        from config import load_config
        lang = load_config().get("ai_language", "tr").lower()
    except Exception:
        lang = "tr"
    try:
        from game_profiles import get_profile, jargon_guard
        game = get_profile()
        gname = game.name
        guard = jargon_guard(game, lang)
    except Exception:
        gname = "the current game"
        guard = ""
    if lang == "en":
        prompt = (
            f"Generate a single short hilarious in-game chat line for {gname} only. "
            f"{guard} Max 15 words. No quotes, no emojis, raw text only."
        )
    else:
        prompt = (
            f"{gname} oyun içi sohbetine uygun tek cümlelik komik Türkçe laf üret. "
            f"{guard} En fazla 15 kelime. Tırnak/emoji yok, sadece cümle."
        )
    if topic:
        prompt += f" Context/Topic: {topic}"

    try:
        reply = await brain.generate_response(prompt)
        # Tırnakları ve gereksizleri temizle
        clean = reply.strip().strip('"').strip("'")
        return clean
    except Exception as e:
        print(f"AI yazı üretme hatası: {e}")
        return get_random_funny_text()
