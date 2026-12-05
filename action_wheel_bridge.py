"""Eylem ve Meme Çarkı: seçili kısayol (varsayılan F2) ile açılan masaüstü dairesel pencere
ve panel içi çark için ortak mantık.

İki sayfa içerir:
- tactic: 8 taktik bilgi ve AI makrosu
- meme:   8 popüler internet meme / karakter ses klibi
Oyunda CS2 fareyi kilitlediği için çark görünürken 1-8, 0/Tab (sayfa değiştir) ve ESC
tuşları global olarak dinlenir (oyuna geçmez).
"""
from typing import Callable, Optional, Dict, Any, List
import asyncio
import threading

# Sıra = dilim sırası (saat 12'den saat yönünde) = 1..8 tuşları
WHEEL_ITEMS: List[Dict[str, Any]] = [
    {"kind": "enemy",  "type": "info",  "label": "DÜŞMAN",   "sub": "Radardaki yer",  "desc": "Radarda görünen düşmanı takıma yazar", "c": "#ff4d6d", "icon": "i-enemy"},
    {"kind": "clear",  "type": "info",  "label": "TEMİZ",    "sub": "Burası boş",     "desc": "Bulunduğun yerin temiz olduğunu yazar", "c": "#34d399", "icon": "i-clear"},
    {"kind": "rotate", "type": "info",  "label": "ROTATE",   "sub": "Yardıma gelin",  "desc": "Takımı yardıma çağırır", "c": "#38bdf8", "icon": "i-rotate"},
    {"kind": "bomb",   "type": "info",  "label": "BOMBA",    "sub": "C4 nerede",      "desc": "Bomba konumu (biliniyorsa) ve süresi", "c": "#facc15", "icon": "i-bomb"},
    {"kind": "reply",  "type": "macro", "label": "CEVAP",    "sub": "Son söze",       "desc": "Son duyulan söze anında komik cevap", "c": "#22d3ee", "icon": "i-reply"},
    {"kind": "roast",  "type": "macro", "label": "LAF SOK",  "sub": "Rakibe",         "desc": "Rakibe all chat'te kısa laf sokar", "c": "#fb923c", "icon": "i-fire"},
    {"kind": "excuse", "type": "macro", "label": "BAHANE",   "sub": "Öldüm ama…",     "desc": "Ölümün için komik bahane", "c": "#a78bfa", "icon": "i-shrug"},
    {"kind": "hype",   "type": "macro", "label": "GAZ VER",  "sub": "Takımı coştur",  "desc": "Takımı gazlayan kısa cümle", "c": "#4ade80", "icon": "i-mega"},
]

MEME_WHEEL_ITEMS: List[Dict[str, Any]] = [
    {"kind": "meme:hamam_bocegi",     "type": "meme", "meme_id": "hamam_bocegi",     "label": "BÖCEK",     "sub": "Hamamböceği",   "desc": "Meşhur Türkçe hamamböceği sesi",        "c": "#f97316", "icon": "i-roach"},
    {"kind": "meme:burasi_karisacak", "type": "meme", "meme_id": "burasi_karisacak", "label": "KARIŞACAK", "sub": "Vaziyet alın",  "desc": "Burası karışacak vaziyet alın!",        "c": "#ff4d6d", "icon": "i-fire"},
    {"kind": "meme:bastim_wallahi",   "type": "meme", "meme_id": "bastim_wallahi",   "label": "BASTIM!",   "sub": "Wallahi bastım","desc": "Bastım wallahi bastım!",                "c": "#fb923c", "icon": "i-bolt"},
    {"kind": "meme:aglama_oyna",      "type": "meme", "meme_id": "aglama_oyna",      "label": "AĞLAMA",    "sub": "Hadi oyna",     "desc": "Ağlama hadi oyna!",                     "c": "#22d3ee", "icon": "i-reply"},
    {"kind": "meme:memati_alakadar",  "type": "meme", "meme_id": "memati_alakadar",  "label": "ALAKADAR",  "sub": "Memati racon",  "desc": "Seni hiç alakadar etmez!",              "c": "#facc15", "icon": "i-skull"},
    {"kind": "meme:recep_gulus",      "type": "meme", "meme_id": "recep_gulus",      "label": "RECEP",     "sub": "Kahkaha",       "desc": "Recep İvedik gülüş efekti",             "c": "#a78bfa", "icon": "i-laugh"},
    {"kind": "meme:gollum_precious",  "type": "meme", "meme_id": "gollum_precious",  "label": "GOLLUM",    "sub": "My precious",   "desc": "Gollum: Kıymetlimisss!",                "c": "#ec4899", "icon": "i-ring"},
    {"kind": "meme:random",           "type": "meme", "meme_id": "",                 "label": "RASTGELE",  "sub": "Sürpriz meme",  "desc": "Kütüphaneden rastgele bir meme çalar",  "c": "#4ade80", "icon": "i-shuffle"},
]

ROACH_WHEEL_ITEMS: List[Dict[str, Any]] = [
    {"kind": "meme:doktur_yokmu",     "type": "meme",      "meme_id": "doktur_yokmu",     "label": "DUKTUR!",   "sub": "Hastane yatağı", "desc": "Aaaaa duktur yok mu duktur, adam ölüyor!", "c": "#ef4444", "icon": "i-skull"},
    {"kind": "meme:mirac_lulululu",   "type": "meme",      "meme_id": "mirac_lulululu",   "label": "LÜLÜLÜLÜ", "sub": "Deli gömleği",   "desc": "Akıl hastanesi koridorunda lülülülü zıplama!", "c": "#22d3ee", "icon": "i-rush"},
    {"kind": "meme:lvbel_c5",         "type": "meme",      "meme_id": "lvbel_c5",         "label": "BÖCEK RAP", "sub": "Lvbel C5 yayın", "desc": "Kulaklıklı TikTok canlı yayın rap parodisi!", "c": "#a78bfa", "icon": "i-note"},
    {"kind": "meme:mehter_turkroach", "type": "meme",      "meme_id": "mehter_turkroach", "label": "TURKROACH", "sub": "Mehter & çay 🇹🇷","desc": "Milli forma + çay bardağı mehter marşı!",  "c": "#ff4d6d", "icon": "i-trophy"},
    {"kind": "meme:hamam_bocegi",     "type": "meme",      "meme_id": "hamam_bocegi",     "label": "BÖCEK!",    "sub": "Klasik ses",     "desc": "Meşhur Türkçe 'Hamam böceğiğ!' sesi!",      "c": "#f97316", "icon": "i-roach"},
    {"kind": "roach_say:kavga",       "type": "roach_say", "topic": "kavga",               "label": "KAVGA!",    "sub": "Mahalle atarı",  "desc": "Park bankı el-kol sallamalı mahalle kavgası!", "c": "#fb923c", "icon": "i-fire"},
    {"kind": "roach_say:diva",        "type": "roach_say", "topic": "diva",                "label": "DİVA",      "sub": "Erkolar kapat!", "desc": "Divalar yemek yapmaz, erkolar kapatılsın!",  "c": "#ec4899", "icon": "i-hold"},
    {"kind": "roach_say:meslek",      "type": "roach_say", "topic": "meslek",              "label": "USTA/PATRON","sub": "Meslek skeci", "desc": "İnşaat ustası, berber, okul güvenliği!",    "c": "#4ade80", "icon": "i-shrug"},
]

PAGE_ORDER = ("tactic", "meme", "roach")

WHEEL_PAGES: Dict[str, List[Dict[str, Any]]] = {
    "tactic": WHEEL_ITEMS,
    "meme": MEME_WHEEL_ITEMS,
    "roach": ROACH_WHEEL_ITEMS,
}

_BY_KIND = {it["kind"]: it for it in (WHEEL_ITEMS + MEME_WHEEL_ITEMS + ROACH_WHEEL_ITEMS)}


def get_wheel_pages() -> Dict[str, List[Dict[str, Any]]]:
    """Taktik, Meme ve Böcek çarkı sayfalarını döndürür."""
    return {"tactic": WHEEL_ITEMS, "meme": MEME_WHEEL_ITEMS, "roach": ROACH_WHEEL_ITEMS}


async def fire_wheel_item(kind: str) -> str:
    """Çark dilimini çalıştırır, gönderilen/çalınan metni döndürür ('' = yapılmadı)."""
    from bot_service import bot_service
    from config import load_config
    raw_kind = (kind or "").strip()
    k = raw_kind.lower()
    if k.startswith("meme:"):
        meme_id = raw_kind.split(":", 1)[1].strip()
        if meme_id.lower() == "random":
            meme_id = ""
        res = await bot_service.play_meme(meme_id, auto_download=True, force=True)
        if res:
            return f"🎭 {res.get('title') or res.get('id') or 'Meme'}"
        return ""
    if k.startswith("roach_say:"):
        topic = raw_kind.split(":", 1)[1].strip().lower() or "terlik"
        lang = (load_config().get("ai_language") or "tr").lower()
        from personas import get_persona_macro_pool
        pool = get_persona_macro_pool("hamambocegi", topic, lang)
        if not pool:
            return ""
        text = bot_service.brain._pick_unique_fallback(list(pool), pool[0])
        await bot_service.speak_phrase(text, label=f"[🪳 Böcek: {topic.upper()}]", also_type=True, team_only=True)
        return text
    it = _BY_KIND.get(k)
    if not it:
        return ""
    if it["type"] == "info":
        return await bot_service.tracker.trigger_tactical_info(kind=it["kind"], source="action_wheel") or ""
    return await bot_service.trigger_ai_macro(it["kind"], from_web=True) or ""


class ActionWheelBridge:
    def __init__(self):
        self.toggle_fn: Optional[Callable[[], None]] = None
        self.show_fn: Optional[Callable[[], None]] = None
        self.hide_fn: Optional[Callable[[], None]] = None
        self.visible: bool = False
        self.page: str = "tactic"
        self._hooks: list = []
        self._lock = threading.Lock()

    def set_page(self, page: str) -> str:
        """Aktif çark sayfasını değiştirir ('tactic', 'meme' veya 'roach') ve arayüzleri senkronlar."""
        p = str(page or "").lower().strip()
        new_page = p if p in WHEEL_PAGES else "tactic"
        self.page = new_page
        try:
            from bot_service import bot_service
            bot_service._broadcast({"type": "wheel_page", "page": new_page})
        except Exception:
            pass
        return new_page

    def toggle_page(self) -> str:
        """Taktik -> Meme -> Böcek çarkları arasında sırayla geçiş yapar."""
        try:
            idx = PAGE_ORDER.index(self.page)
        except ValueError:
            idx = 0
        return self.set_page(PAGE_ORDER[(idx + 1) % len(PAGE_ORDER)])

    # ---- global tuşlar (yalnızca masaüstü çark açıkken) ----
    def _install_keys(self):
        with self._lock:
            if self._hooks:
                return
            try:
                import keyboard
            except Exception:
                return
            for i in range(8):
                for key in (str(i + 1), f"num {i + 1}"):
                    try:
                        self._hooks.append(keyboard.add_hotkey(key, self._on_hotkey_fire, args=(i,), suppress=True))
                    except Exception:
                        pass
            for key in ("tab", "0", "num 0"):
                try:
                    self._hooks.append(keyboard.add_hotkey(key, self._on_hotkey_switch, suppress=True))
                except Exception:
                    pass
            try:
                self._hooks.append(keyboard.add_hotkey("esc", self._on_hotkey_esc, suppress=True))
            except Exception:
                pass

    def _on_hotkey_fire(self, idx: int):
        # Hook kilidinden çıkmak için ayrı iş parçacığında çalıştır
        threading.Thread(target=self._key_fire, args=(idx,), daemon=True).start()

    def _on_hotkey_switch(self):
        threading.Thread(target=self.toggle_page, daemon=True).start()

    def _on_hotkey_esc(self):
        threading.Thread(target=self.hide, daemon=True).start()

    def _remove_keys(self):
        with self._lock:
            if not self._hooks:
                return
            try:
                import keyboard
                for h in self._hooks:
                    try:
                        keyboard.remove_hotkey(h)
                    except Exception:
                        pass
            finally:
                self._hooks = []

    def _key_fire(self, idx: int):
        items = WHEEL_PAGES.get(self.page, WHEEL_ITEMS)
        if not (0 <= idx < len(items)):
            return
        kind = items[idx]["kind"]
        self.hide()
        try:
            from bot_service import bot_service
            if bot_service.loop:
                asyncio.run_coroutine_threadsafe(fire_wheel_item(kind), bot_service.loop)
        except Exception as e:
            print(f"[!] Çark tuşu hatası: {e}")

    # ---- pencere ----
    def toggle(self):
        if self.visible:
            self.hide()
        else:
            self.show()

    def show(self):
        self.visible = True
        if self.show_fn:
            try:
                self.show_fn()
            except Exception as e:
                print(f"[!] ActionWheel show error: {e}")
        if self.show_fn:  # yalnızca gerçek masaüstü penceresi varken tuşları yakala
            threading.Thread(target=self._install_keys, daemon=True).start()

    def hide(self):
        was_visible = self.visible
        self.visible = False
        threading.Thread(target=self._remove_keys, daemon=True).start()
        if self.hide_fn:
            try:
                self.hide_fn()
            except Exception as e:
                print(f"[!] ActionWheel hide error: {e}")
        # Odağı CS2'ye geri ver (yalnızca masaüstü çark gerçekten açıktıysa)
        if was_visible and self.show_fn:
            try:
                from cs2_util import focus_cs2_window
                threading.Thread(target=focus_cs2_window, daemon=True).start()
            except Exception:
                pass


action_wheel_bridge = ActionWheelBridge()
