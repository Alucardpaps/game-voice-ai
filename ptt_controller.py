import ctypes
import time
import threading
from typing import Optional, Dict, Tuple
import keyboard
import mouse
import cs2_util

# Yaygın PTT tuşları için (VirtualKey, HardwareScanCode) tablosu
KEY_VK_SCAN: Dict[str, Tuple[int, int]] = {
    "alt": (0x12, 0x38),
    "ctrl": (0x11, 0x1D),
    "shift": (0x10, 0x2A),
    "space": (0x20, 0x39),
    "tab": (0x09, 0x0F),
    "caps_lock": (0x14, 0x3A),
    "f11": (0x7A, 0x57),
    "f12": (0x7B, 0x58),
    **{f"f{i}": (0x6F + i, 0x3A + i) for i in range(1, 11)},
    **{d: (ord(d), 2 + i) for i, d in enumerate("1234567890")},
}
for _row, _first in (("qwertyuiop", 0x10), ("asdfghjkl", 0x1E), ("zxcvbnm", 0x2C)):
    for _i, _ch in enumerate(_row):
        KEY_VK_SCAN[_ch] = (ord(_ch.upper()), _first + _i)
_ALIASES = {"capslock": "caps_lock", "caps lock": "caps_lock", "left alt": "alt", "left ctrl": "ctrl", "left shift": "shift",
            "control": "ctrl", "mouse_4": "mouse4", "xbutton1": "mouse4", "mouse_5": "mouse5", "xbutton2": "mouse5", "x2": "mouse5",
            "v+mouse4": "both"}


class PTTController:
    """
    Oyun içi Bas-Konuş (Push-to-Talk) tuşunu otomatik yöneten denetleyici.
    Hem DirectInput donanım tarama kodu (KEYEVENTF_SCANCODE), hem CS2 pencere mesajı (PostMessageW),
    hem de standart klavye kancası ile +voicerecord tuşunu 100% güvenilir şekilde basılı tutar.
    """
    def __init__(self):
        self._lock = threading.Lock()
        self.is_pressed = False
        self._pressed_target: Optional[str] = None
        self._cs2_hwnd: int = 0

    def _press_key_lowlevel(self, key_name: str):
        if key_name not in KEY_VK_SCAN:   # tabloda yok: V'ye basma, yalnızca adıyla dene
            keyboard.press(key_name)
            return
        vk, scan = KEY_VK_SCAN[key_name]
        hwnd = cs2_util.focus_cs2_window()
        self._cs2_hwnd = hwnd
        if hwnd:
            try:
                lparam = (scan << 16) | 1
                ctypes.windll.user32.PostMessageW(hwnd, 0x0100, vk, lparam)  # WM_KEYDOWN
            except Exception:
                pass
        cs2_util.send_scancode_state(scan, vk=vk, key_up=False)
        try:
            keyboard.press(key_name.replace("_", " "))
        except Exception:
            pass

    def _release_key_lowlevel(self, key_name: str):
        if key_name not in KEY_VK_SCAN:
            keyboard.release(key_name)
            return
        vk, scan = KEY_VK_SCAN[key_name]
        cs2_util.send_scancode_state(scan, vk=vk, key_up=True)
        hwnd = self._cs2_hwnd or cs2_util.find_cs2_hwnd()
        if hwnd:
            try:
                lparam_up = (1 << 31) | (1 << 30) | (scan << 16) | 1
                ctypes.windll.user32.PostMessageW(hwnd, 0x0101, vk, lparam_up)  # WM_KEYUP
            except Exception:
                pass
        try:
            keyboard.release(key_name.replace("_", " "))
        except Exception:
            pass

    def press(self, key: Optional[str] = None):
        """Oyun içi bas-konuş tuşunu basılı tutar."""
        with self._lock:
            if self.is_pressed:
                return

            target = (key or "v").strip().lower()
            target = _ALIASES.get(target, target)
            try:
                if target == "mouse3":
                    cs2_util.focus_cs2_window()
                    mouse.press(mouse.MIDDLE)
                    self._pressed_target = "mouse3"
                elif target == "mouse4":
                    cs2_util.focus_cs2_window()
                    mouse.press(mouse.X)
                    self._pressed_target = "mouse4"
                elif target == "mouse5":
                    cs2_util.focus_cs2_window()
                    mouse.press(mouse.X2)
                    self._pressed_target = "mouse5"
                elif target == "both":
                    self._pressed_target = "v"   # fare hata verirse bırakılacak tuş
                    self._press_key_lowlevel("v")
                    mouse.press(mouse.X)
                    self._pressed_target = "both"
                else:
                    self._pressed_target = target
                    self._press_key_lowlevel(target)

                self.is_pressed = True
                print(f"[PTT] Oyun mikrofonu AÇILDI ({self._pressed_target})")
            except Exception as e:
                print(f"[!] PTT tuşuna basma hatası ({target}): {e}")
                if self._pressed_target and not self._pressed_target.startswith("mouse"):
                    try:   # yarıda kaldı: basılmış tuş takılı kalmasın
                        self._release_key_lowlevel(self._pressed_target)
                    except Exception:
                        pass
                self._pressed_target = None

    def release(self):
        """Oyun içi bas-konuş tuşunu serbest bırakır."""
        with self._lock:
            if not self.is_pressed:
                return

            target = self._pressed_target
            try:
                if target == "mouse3":
                    mouse.release(mouse.MIDDLE)
                elif target == "mouse4":
                    mouse.release(mouse.X)
                elif target == "mouse5":
                    mouse.release(mouse.X2)
                elif target == "both":
                    self._release_key_lowlevel("v")
                    mouse.release(mouse.X)
                elif target:
                    self._release_key_lowlevel(target)

                print(f"[PTT] Oyun mikrofonu KAPATILDI ({target})")
            except Exception as e:
                print(f"[!] PTT tuşunu bırakma hatası ({target}): {e}")
            finally:
                self.is_pressed = False
                self._pressed_target = None
                self._cs2_hwnd = 0

    def emergency_release(self):
        """Olası kilitlenmelere karşı tüm olası PTT tuşlarını serbest bırakır."""
        with self._lock:
            held = self._pressed_target
            extra = [held] if held and not held.startswith("mouse") and held not in ("both", "v", "k", "c") else []
            for k in ["v", "k", "c"] + extra:
                try:
                    self._release_key_lowlevel(k)
                except Exception:
                    pass
            for m in [mouse.X, mouse.X2] + ([mouse.MIDDLE] if held == "mouse3" else []):
                try:
                    mouse.release(m)
                except Exception:
                    pass
            self.is_pressed = False
            self._pressed_target = None
            self._cs2_hwnd = 0


# Global singleton
ptt_controller = PTTController()
