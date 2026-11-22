import ctypes
import time
import threading
from typing import Optional, Dict, Tuple
import keyboard
import mouse
import cs2_util

# Yaygın PTT tuşları için (VirtualKey, HardwareScanCode) tablosu
KEY_VK_SCAN: Dict[str, Tuple[int, int]] = {
    "v": (0x56, 0x2F),
    "k": (0x4B, 0x25),
    "c": (0x43, 0x2E),
    "x": (0x58, 0x2D),
    "z": (0x5A, 0x2C),
    "b": (0x42, 0x30),
    "n": (0x4E, 0x31),
    "alt": (0x12, 0x38),
    "caps_lock": (0x14, 0x3A),
}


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
        vk, scan = KEY_VK_SCAN.get(key_name, (0x56, 0x2F))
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
            keyboard.press(key_name)
        except Exception:
            pass

    def _release_key_lowlevel(self, key_name: str):
        vk, scan = KEY_VK_SCAN.get(key_name, (0x56, 0x2F))
        cs2_util.send_scancode_state(scan, vk=vk, key_up=True)
        hwnd = self._cs2_hwnd or cs2_util.find_cs2_hwnd()
        if hwnd:
            try:
                lparam_up = (1 << 31) | (1 << 30) | (scan << 16) | 1
                ctypes.windll.user32.PostMessageW(hwnd, 0x0101, vk, lparam_up)  # WM_KEYUP
            except Exception:
                pass
        try:
            keyboard.release(key_name)
        except Exception:
            pass

    def press(self, key: Optional[str] = None):
        """Oyun içi bas-konuş tuşunu basılı tutar."""
        with self._lock:
            if self.is_pressed:
                return

            target = (key or "v").strip().lower()
            try:
                if target in ["mouse4", "xbutton1", "mouse_4"]:
                    cs2_util.focus_cs2_window()
                    mouse.press(mouse.X)
                    self._pressed_target = "mouse4"
                elif target in ["mouse5", "x2", "mouse_5", "xbutton2"]:
                    cs2_util.focus_cs2_window()
                    mouse.press(mouse.X2)
                    self._pressed_target = "mouse5"
                elif target in ["both", "v+mouse4"]:
                    self._press_key_lowlevel("v")
                    mouse.press(mouse.X)
                    self._pressed_target = "both"
                else:
                    self._press_key_lowlevel(target)
                    self._pressed_target = target

                self.is_pressed = True
                print(f"[PTT] Oyun mikrofonu AÇILDI ({self._pressed_target})")
            except Exception as e:
                print(f"[!] PTT tuşuna basma hatası ({target}): {e}")

    def release(self):
        """Oyun içi bas-konuş tuşunu serbest bırakır."""
        with self._lock:
            if not self.is_pressed:
                return

            target = self._pressed_target
            try:
                if target == "mouse4":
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
            for k in ["v", "k", "c"]:
                try:
                    self._release_key_lowlevel(k)
                except Exception:
                    pass
            for m in [mouse.X, mouse.X2]:
                try:
                    mouse.release(m)
                except Exception:
                    pass
            self.is_pressed = False
            self._pressed_target = None
            self._cs2_hwnd = 0


# Global singleton
ptt_controller = PTTController()
