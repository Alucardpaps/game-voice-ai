"""Masaüstü Action Wheel (Eylem Çarkı) penceresini Alt+Z kısayolu ve API'den kontrol eden köprü."""
from typing import Callable, Optional
import threading

class ActionWheelBridge:
    def __init__(self):
        self.toggle_fn: Optional[Callable[[], None]] = None
        self.show_fn: Optional[Callable[[], None]] = None
        self.hide_fn: Optional[Callable[[], None]] = None
        self.visible: bool = False

    def toggle(self):
        if self.toggle_fn:
            try:
                self.toggle_fn()
            except Exception as e:
                print(f"[!] ActionWheel toggle error: {e}")
        elif self.visible:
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

    def hide(self):
        self.visible = False
        if self.hide_fn:
            try:
                self.hide_fn()
            except Exception as e:
                print(f"[!] ActionWheel hide error: {e}")
        # CS2 penceresine anında odak geri ver
        try:
            from cs2_util import focus_cs2_window
            threading.Thread(target=focus_cs2_window, daemon=True).start()
        except Exception:
            pass

action_wheel_bridge = ActionWheelBridge()
