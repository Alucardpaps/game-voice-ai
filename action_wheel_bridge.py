"""Eylem Çarkı: Alt+Z ile açılan masaüstü penceresi ve panel içi çark için ortak mantık.

Çark eylemleri burada tek yerde tanımlıdır (wheel.js /api/wheel/items'dan okur).
Oyunda CS2 fareyi kilitlediği için pencereye tıklama her zaman ulaşmaz; bu yüzden
çark görünürken 1-8 ve ESC tuşları global olarak dinlenir (oyuna geçmez).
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
_BY_KIND = {it["kind"]: it for it in WHEEL_ITEMS}


async def fire_wheel_item(kind: str) -> str:
    """Çark dilimini çalıştırır, gönderilen metni döndürür ('' = gönderilmedi)."""
    from bot_service import bot_service
    it = _BY_KIND.get((kind or "").lower())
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
        self._hooks: list = []
        self._lock = threading.Lock()

    # ---- global tuşlar (yalnızca masaüstü çark açıkken) ----
    def _install_keys(self):
        with self._lock:
            if self._hooks:
                return
            try:
                import keyboard
            except Exception:
                return
            for i in range(len(WHEEL_ITEMS)):
                for key in (str(i + 1), f"num {i + 1}"):
                    try:
                        self._hooks.append(keyboard.add_hotkey(key, self._key_fire, args=(i,), suppress=True))
                    except Exception:
                        pass
            try:
                self._hooks.append(keyboard.add_hotkey("esc", self.hide, suppress=True))
            except Exception:
                pass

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
        kind = WHEEL_ITEMS[idx]["kind"]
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
