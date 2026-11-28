"""Native masaüstü uygulama: konsolsuz pencere + overlay HUD + .exe desteği."""
from __future__ import annotations

import os
import sys
import time
import threading
import ctypes
import ctypes.wintypes
from pathlib import Path

from paths import app_dir, resource_dir, is_frozen

ROOT = app_dir()
os.chdir(ROOT)
if str(resource_dir()) not in sys.path:
    sys.path.insert(0, str(resource_dir()))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from config import load_config, save_config
from hud_bridge import hud_bridge

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        user32.SetProcessDPIAware()
    except Exception:
        pass

GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_FRAMECHANGED = 0x0020
HWND_TOPMOST = -1
LWA_ALPHA = 0x02


def hide_console() -> None:
    if sys.platform != "win32":
        return
    try:
        kernel32.FreeConsole()
    except Exception:
        pass


def free_port(port: int) -> None:
    try:
        import psutil
        mine = os.getpid()
        for c in psutil.net_connections(kind="inet"):
            if not c.laddr or c.laddr.port != port:
                continue
            if c.status != "LISTEN" or not c.pid or c.pid == mine:
                continue
            try:
                psutil.Process(c.pid).kill()
            except Exception:
                pass
    except Exception:
        pass


def _find_hwnd(title: str) -> int:
    return int(user32.FindWindowW(None, title) or 0)


def apply_hud_style(click_through: bool) -> None:
    hwnd = _find_hwnd("GameVoice HUD")
    if not hwnd:
        return
    style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
    style |= WS_EX_LAYERED | WS_EX_TOOLWINDOW
    if click_through:
        style |= WS_EX_TRANSPARENT | WS_EX_NOACTIVATE
    else:
        style &= ~WS_EX_TRANSPARENT
        style &= ~WS_EX_NOACTIVATE
    user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
    try:
        user32.SetLayeredWindowAttributes(hwnd, 0, 230, LWA_ALPHA)
    except Exception:
        pass
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED)
    hud_bridge.click_through = click_through


def force_foreground(hwnd: int) -> None:
    """Pencereyi oyunun önüne zorla getirir ve fareyi serbest bırakır.

    Windows, arka plandaki bir sürecin SetForegroundWindow çağrısını engeller; CS2 de fareyi
    pencereye kilitler (ClipCursor). Bu yüzden çark görünse bile tıklanamıyordu. Çözüm:
    ön plandaki iş parçacığına bağlan, sahte Alt bas-bırak (kilit açma), sonra odağı al,
    imleç kilidini kaldır ve imleci çarkın ortasına koy.
    """
    try:
        fg = user32.GetForegroundWindow()
        cur_tid = kernel32.GetCurrentThreadId()
        fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        attached = bool(fg_tid and fg_tid != cur_tid and user32.AttachThreadInput(cur_tid, fg_tid, True))
        try:
            user32.keybd_event(0x12, 0, 0, 0)        # VK_MENU down
            user32.keybd_event(0x12, 0, 0x0002, 0)   # VK_MENU up
            user32.ShowWindow(hwnd, 5)               # SW_SHOW
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            user32.SetFocus(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(cur_tid, fg_tid, False)
        user32.ClipCursor(None)
        rect = ctypes.wintypes.RECT()
        if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            user32.SetCursorPos((rect.left + rect.right) // 2, (rect.top + rect.bottom) // 2)
        for _ in range(3):  # oyun imleci gizlediyse görünür yap
            if user32.ShowCursor(True) >= 0:
                break
    except Exception as e:
        print(f"[!] Çark odak alınamadı: {e}")


HUD_W, HUD_H, HUD_H_OPEN = 360, 90, 122
WHEEL_SIZE = 560


def apply_window_shape(title: str, shape: str) -> None:
    """Pencereyi tam boyutuna getirir ve Windows 11 yuvarlak köşesini açar.

    Not: SetWindowRgn / renk anahtarı WebView2 içeriğini kırpmıyor (denendi: köşede
    gri kare kalıyor). Ayrıca pywebview çerçevesiz pencereyi istenenden ~16x39 px
    küçük açıyor; bu yüzden boyut burada fiziksel piksele göre düzeltilir.
    shape="wheel": eylem çarkı (kare) · shape="hud": mini HUD.
    """
    hwnd = _find_hwnd(title)
    if not hwnd:
        return
    try:
        if shape == "wheel":
            lw, lh = WHEEL_SIZE, WHEEL_SIZE
        else:
            lw, lh = HUD_W, (HUD_H if hud_bridge.click_through else HUD_H_OPEN)
        try:
            scale = user32.GetDpiForWindow(hwnd) / 96.0 or 1.0
        except Exception:
            scale = 1.0
        user32.SetWindowRgn(hwnd, None, True)
        # NOMOVE | NOZORDER | NOACTIVATE
        user32.SetWindowPos(hwnd, 0, 0, 0, int(lw * scale), int(lh * scale), 0x0002 | 0x0004 | 0x0010)
        pref = ctypes.c_int(2)  # DWMWCP_ROUND
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(pref), 4)
    except Exception as e:
        print(f"[!] Pencere şekli uygulanamadı ({title}): {e}")


def _hud_screen_pos() -> tuple[int, int]:
    cfg = load_config()
    x = cfg.get("hud_x")
    y = cfg.get("hud_y")
    sw = user32.GetSystemMetrics(0)
    if x is None or y is None:
        return max(24, sw - HUD_W - 20), 18
    return int(x), int(y)


def run() -> None:
    hide_console()
    cfg = load_config()
    port = int(cfg.get("web_port") or 8000)
    free_port(port)

    import webview
    import uvicorn
    import requests
    from server import app

    url = f"http://127.0.0.1:{port}"
    uv_cfg = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=port,
        log_level="error",
        loop="asyncio",
        access_log=False,
    )
    server = uvicorn.Server(uv_cfg)

    def _run_server():
        try:
            server.run()
        except (KeyboardInterrupt, SystemExit):
            pass
        except Exception as e:
            if getattr(server, "should_exit", False):
                return
            err_str = str(e).lower()
            if "invalidstate" in err_str or "cancellederror" in err_str:
                return
            import traceback
            with open("crash.log", "a", encoding="utf-8") as f:
                traceback.print_exc(file=f)

    threading.Thread(target=_run_server, daemon=True).start()

    for _ in range(100):
        try:
            if requests.get(f"{url}/api/status", timeout=0.35).ok:
                break
        except Exception:
            time.sleep(0.12)
    else:
        with open("crash.log", "a", encoding="utf-8") as f:
            f.write(f"Server at {url}/api/status did not respond within timeout\n")
        return

    hud_x, hud_y = _hud_screen_pos()
    hud_enabled = cfg.get("hud_enabled", True)
    click_through = cfg.get("hud_click_through", True)

    webview.create_window(
        "GameVoice AI",
        url,
        width=1280,
        height=840,
        min_size=(960, 620),
        background_color="#06090e",
        text_select=True,
    )

    # 1. Action Wheel (Eylem Çarkı - Alt+Z ile CS2 üzerinde açılan dairesel hızlı menü)
    from action_wheel_bridge import action_wheel_bridge
    sw = user32.GetSystemMetrics(0)
    sh = user32.GetSystemMetrics(1)
    wheel_w = WHEEL_SIZE
    wheel_h = WHEEL_SIZE
    wheel_x = max(0, (sw - wheel_w) // 2)
    wheel_y = max(0, (sh - wheel_h) // 2)
    wheel_kwargs = dict(
        width=wheel_w,
        height=wheel_h,
        x=wheel_x,
        y=wheel_y,
        frameless=True,
        on_top=True,
        hidden=True,
        background_color="#070a10",
    )
    # Not: transparent=True kullanılmıyor; WinForms saydamlık anahtarı tıklamaları alttaki
    # pencereye (oyuna) geçirebiliyordu. Çarkın arka planı zaten opak.
    try:
        wheel_win = webview.create_window("GameVoice Action Wheel", f"{url}/wheel", shadow=False, **wheel_kwargs)
    except TypeError:
        wheel_win = webview.create_window("GameVoice Action Wheel", f"{url}/wheel", **wheel_kwargs)

    def show_wheel():
        try:
            wheel_win.show()
            action_wheel_bridge.visible = True
            hwnd_w = _find_hwnd("GameVoice Action Wheel")
            if hwnd_w:
                user32.SetWindowPos(hwnd_w, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_FRAMECHANGED)
                apply_window_shape("GameVoice Action Wheel", "wheel")
                force_foreground(hwnd_w)
        except Exception as e:
            print(f"[!] show_wheel error: {e}")

    def hide_wheel():
        try:
            wheel_win.hide()
            action_wheel_bridge.visible = False
        except Exception:
            pass

    def toggle_wheel():
        hide_wheel() if action_wheel_bridge.visible else show_wheel()

    action_wheel_bridge.show_fn = show_wheel
    action_wheel_bridge.hide_fn = hide_wheel
    action_wheel_bridge.toggle_fn = toggle_wheel

    # 2. Üst/Köşe Mini HUD
    hud_kwargs = dict(
        width=HUD_W,
        height=HUD_H if click_through else HUD_H_OPEN,
        x=hud_x,
        y=hud_y,
        frameless=True,
        on_top=True,
        easy_drag=True,
        hidden=not hud_enabled,
        background_color="#0b0f17",
        transparent=True,
    )
    try:
        hud = webview.create_window("GameVoice HUD", f"{url}/hud", shadow=False, **hud_kwargs)
    except TypeError:
        hud_kwargs.pop("transparent", None)
        try:
            hud = webview.create_window("GameVoice HUD", f"{url}/hud", shadow=False, **hud_kwargs)
        except TypeError:
            hud = webview.create_window("GameVoice HUD", f"{url}/hud", **hud_kwargs)

    def show_hud():
        try:
            hud.show()
            hud.resize(HUD_W, HUD_H if hud_bridge.click_through else HUD_H_OPEN)
            hud_bridge.visible = True
            save_config({"hud_enabled": True})
            threading.Timer(0.15, lambda: (apply_hud_style(hud_bridge.click_through), apply_window_shape("GameVoice HUD", "hud"))).start()
        except Exception:
            pass

    def hide_hud():
        try:
            hud.hide()
            hud_bridge.visible = False
            save_config({"hud_enabled": False})
        except Exception:
            pass

    def toggle_hud():
        hide_hud() if hud_bridge.visible else show_hud()

    def set_ct(enabled: bool):
        apply_hud_style(bool(enabled))
        save_config({"hud_click_through": bool(enabled)})
        try:
            hud.resize(HUD_W, HUD_H_OPEN if not enabled else HUD_H)
            threading.Timer(0.12, lambda: apply_window_shape("GameVoice HUD", "hud")).start()
        except Exception:
            pass

    def toggle_ct() -> bool:
        set_ct(not hud_bridge.click_through)
        return hud_bridge.click_through

    hud_bridge.show = show_hud
    hud_bridge.hide = hide_hud
    hud_bridge.toggle = toggle_hud
    hud_bridge.set_click_through = set_ct
    hud_bridge.toggle_click_through = toggle_ct
    hud_bridge.visible = bool(hud_enabled)
    hud_bridge.click_through = bool(click_through)

    def on_hud_shown():
        apply_hud_style(hud_bridge.click_through)
        apply_window_shape("GameVoice HUD", "hud")
        threading.Timer(0.35, lambda: (apply_hud_style(hud_bridge.click_through), apply_window_shape("GameVoice HUD", "hud"))).start()
        threading.Timer(1.0, lambda: apply_hud_style(hud_bridge.click_through)).start()
        if not hud_enabled:
            try:
                hud.hide()
            except Exception:
                pass

    try:
        hud.events.shown += on_hud_shown
    except Exception:
        threading.Timer(0.7, on_hud_shown).start()

    def on_closed():
        # Ana pencere kapanınca TÜM uygulama kapansın (eskiden gizli çark penceresi
        # süreci askıda bırakıyordu: sunucu kapalı, uygulama "açık" görünüyordu)
        try:
            server.should_exit = True
        except Exception:
            pass
        try:
            from ptt_controller import ptt_controller
            ptt_controller.emergency_release()
        except Exception:
            pass
        try:
            from ai_brain import unload_local_model
            threading.Thread(target=unload_local_model, daemon=True).start()  # yerel modeli bellekten çıkar
        except Exception:
            pass
        threading.Timer(1.2, lambda: os._exit(0)).start()

    try:
        webview.windows[0].events.closed += on_closed
    except Exception:
        pass

    webview.start(gui="edgechromium")
    server.should_exit = True


if __name__ == "__main__":
    try:
        run()
    except Exception as e:
        import traceback
        with open("crash.log", "w", encoding="utf-8") as f:
            traceback.print_exc(file=f)
