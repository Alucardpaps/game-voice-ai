"""Masaüstü HUD penceresini kısayol ve API'den kontrol etmek için köprü."""
from typing import Callable, Optional


class HudBridge:
    toggle: Optional[Callable[[], None]] = None
    show: Optional[Callable[[], None]] = None
    hide: Optional[Callable[[], None]] = None
    set_click_through: Optional[Callable[[bool], None]] = None
    toggle_click_through: Optional[Callable[[], bool]] = None
    visible: bool = True
    click_through: bool = True


hud_bridge = HudBridge()
