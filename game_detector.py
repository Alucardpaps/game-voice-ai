"""Steam / Xbox / process taraması: kurulu ve çalışan oyunlar."""
from __future__ import annotations

import os
import re
import time
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from game_profiles import PROFILES, GameProfile, get_profile, list_catalog, make_generic_installed

_STEAM_APPS_RE = re.compile(r'"path"\s+"([^"]+)"', re.I)
_ACF_NAME_RE = re.compile(r'"name"\s+"([^"]+)"')
_ACF_APPID_RE = re.compile(r'"appid"\s+"(\d+)"')
_ACF_DIR_RE = re.compile(r'"installdir"\s+"([^"]+)"')

SKIP_STEAM = {
    "228980",  # redistributables
    "Steamworks Common Redistributables",
    "Steam Controller Configs",
    "Steamworks Shared",
}

_cache: Dict[str, Any] = {"ts": 0.0, "installed_ids": set(), "extra": [], "running": None}
_lock = threading.Lock()
_stop = threading.Event()
_thread: Optional[threading.Thread] = None


def _steam_roots() -> List[Path]:
    roots: List[Path] = []
    candidates = [
        Path(r"C:\Program Files (x86)\Steam"),
        Path(r"C:\Program Files\Steam"),
        Path(os.path.expandvars(r"%PROGRAMFILES(X86)%\Steam")),
    ]
    try:
        import winreg
        for hive, key in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam"),
        ):
            try:
                with winreg.OpenKey(hive, key) as k:
                    val, _ = winreg.QueryValueEx(k, "SteamPath" if hive == winreg.HKEY_CURRENT_USER else "InstallPath")
                    if val:
                        candidates.append(Path(str(val)))
            except OSError:
                pass
    except Exception:
        pass
    seen = set()
    for c in candidates:
        try:
            p = c.resolve()
        except Exception:
            p = c
        if p.exists() and p not in seen:
            roots.append(p)
            seen.add(p)
    extra_libs: List[Path] = []
    for root in list(roots):
        vdf = root / "steamapps" / "libraryfolders.vdf"
        if not vdf.exists():
            continue
        try:
            text = vdf.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        for m in _STEAM_APPS_RE.finditer(text):
            lib = Path(m.group(1).replace("\\\\", "\\"))
            if lib.exists() and lib.resolve() not in seen:
                extra_libs.append(lib)
                seen.add(lib.resolve())
    return roots + extra_libs


def _parse_acf(path: Path) -> Optional[Dict[str, str]]:
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return None
    m_id = _ACF_APPID_RE.search(text)
    m_name = _ACF_NAME_RE.search(text)
    m_dir = _ACF_DIR_RE.search(text)
    if not m_name:
        return None
    appid = m_id.group(1) if m_id else ""
    if appid in SKIP_STEAM:
        return None
    name = m_name.group(1)
    if name in SKIP_STEAM:
        return None
    return {"appid": appid, "name": name, "installdir": m_dir.group(1) if m_dir else ""}


def _scan_installed() -> tuple[Set[str], List[GameProfile]]:
    installed: Set[str] = set()
    extras: List[GameProfile] = []
    known_appids = {}
    known_folders = {}
    for p in PROFILES.values():
        for aid in p.steam_appids:
            known_appids[aid] = p.id
        for folder in p.install_folders:
            known_folders[folder.lower()] = p.id

    for root in _steam_roots():
        apps = root / "steamapps"
        if not apps.exists():
            continue
        for acf in apps.glob("appmanifest_*.acf"):
            info = _parse_acf(acf)
            if not info:
                continue
            gid = known_appids.get(info["appid"])
            if gid:
                installed.add(gid)
                continue
            folder = info["installdir"]
            gid = known_folders.get(folder.lower())
            if gid:
                installed.add(gid)
                continue
            extras.append(make_generic_installed(info["name"], folder, info["appid"]))

        common = apps / "common"
        if common.exists():
            for d in common.iterdir():
                if not d.is_dir() or d.name in SKIP_STEAM:
                    continue
                gid = known_folders.get(d.name.lower())
                if gid:
                    installed.add(gid)

    xbox = Path(r"C:\XboxGames")
    if xbox.exists():
        for d in xbox.iterdir():
            if not d.is_dir() or d.name.lower() in ("gamesave",):
                continue
            matched = False
            for p in PROFILES.values():
                if any(d.name.lower() == f.lower() for f in p.install_folders) or d.name.lower() in p.name.lower():
                    installed.add(p.id)
                    matched = True
                    break
            if not matched and "no man" in d.name.lower():
                installed.add("nms")
            elif not matched:
                extras.append(make_generic_installed(d.name, d.name))

    # Riot / Discord / Battle.net presence
    riot_guess = [
        Path(r"C:\Riot Games\VALORANT"),
        Path(os.path.expandvars(r"%LOCALAPPDATA%\Riot Games")),
    ]
    if any(p.exists() for p in riot_guess):
        installed.add("valorant")

    if Path(os.path.expandvars(r"%LOCALAPPDATA%\Discord")).exists():
        installed.add("discord")

    if Path(r"C:\Program Files (x86)\Battle.net").exists() or Path(os.path.expandvars(r"%LOCALAPPDATA%\Battle.net")).exists():
        installed.add("wow")
        installed.add("overwatch2")
        installed.add("warzone")

    # Always consider generic available
    installed.add("generic")
    return installed, extras


def _running_processes() -> Set[str]:
    names: Set[str] = set()
    try:
        import psutil
        for proc in psutil.process_iter(["name"]):
            n = (proc.info.get("name") or "").lower()
            if n:
                names.add(n)
    except Exception:
        try:
            import subprocess
            out = subprocess.check_output(["tasklist", "/fo", "csv", "/nh"], text=True, errors="ignore")
            for line in out.splitlines():
                if line.startswith('"'):
                    names.add(line.split('","')[0].strip('"').lower())
        except Exception:
            pass
    return names


def _foreground_title() -> str:
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        return (buf.value or "").lower()
    except Exception:
        return ""


def is_game_focused(game_id: Optional[str] = "cs2") -> bool:
    """Verilen oyunun (veya None/'generic' ise tanımlı herhangi bir oyunun) şu anda ön plandaki aktif pencere olup olmadığını kontrol eder.
    Hem pencere başlığını hem de ön plandaki işlem (process) adını kontrol eder."""
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False

        # 1. Pencere başlığı kontrolü
        length = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = (buf.value or "").lower()

        # 2. Ön plandaki pencerenin process adını kontrol et
        pname = ""
        pid = ctypes.c_ulong()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value:
            try:
                import psutil
                pname = psutil.Process(pid.value).name().lower()
            except Exception:
                pname = ""

        if game_id == "cs2":
            if "counter-strike 2" in title or "cs2" in title:
                return True
            if pname in ("cs2.exe", "csgo.exe"):
                return True

        if game_id and game_id != "generic":
            try:
                from game_profiles import get_profile
                p = get_profile(game_id)
                if any(needle and needle.lower() in title for needle in p.window_needles):
                    return True
                if pname and any(proc and proc.lower() == pname for proc in p.processes):
                    return True
            except Exception:
                pass
        else:
            # game_id None veya "generic": Tanımlı herhangi bir oyun penceresi mi?
            try:
                from game_profiles import PROFILES
                for p in PROFILES.values():
                    if p.id in ("generic", "discord"):
                        continue
                    if any(needle and needle.lower() in title for needle in p.window_needles):
                        return True
                    if pname and any(proc and proc.lower() == pname for proc in p.processes):
                        return True
            except Exception:
                pass
    except Exception:
        pass
    return False


def is_typing_app_focused() -> bool:
    """Kullanıcının tarayıcıda veya metin editöründe yazı yazıp yazmadığını kontrol eder.
    Böylece CS2 oynarken otomatik tuş basımı asla engellenmez."""
    try:
        title = _foreground_title()
        skip_apps = ("chrome", "edge", "firefox", "brave", "opera", "discord", "notepad", "code", "terminal", "powershell", "cmd", "slack", "telegram")
        if any(app in title for app in skip_apps):
            return True
    except Exception:
        pass
    return False


def detect_running(installed_ids: Optional[Set[str]] = None) -> Optional[str]:
    procs = _running_processes()
    title = _foreground_title()
    # Prefer a real game over Discord
    ranked: List[tuple[int, str]] = []
    for p in PROFILES.values():
        if p.id == "generic":
            continue
        score = 0
        for exe in p.processes:
            if exe.lower() in procs:
                score += 3
        for needle in p.window_needles:
            if needle and needle in title:
                score += 2
        if p.id == "discord":
            continue  # Discord asla oyunun yerini çalmasın
        if score:
            ranked.append((score, p.id))
    if not ranked:
        return None
    ranked.sort(reverse=True)
    return ranked[0][1]


def snapshot() -> Dict[str, Any]:
    now = time.time()
    with _lock:
        if now - _cache["ts"] > 8:
            installed, extras = _scan_installed()
            running = detect_running(installed)
            _cache.update({"ts": now, "installed_ids": installed, "extra": extras, "running": running})
        installed = set(_cache["installed_ids"])
        extras: List[GameProfile] = list(_cache["extra"])
        running = _cache["running"]

    games = []
    seen = set()
    for p in list_catalog():
        pub = p.public(installed=p.id in installed, running=(p.id == running))
        games.append(pub)
        seen.add(p.id)
    for extra in extras:
        if extra.id in seen:
            continue
        pub = extra.public(installed=True, running=False)
        games.append(pub)
        PROFILES.setdefault(extra.id, extra)
        seen.add(extra.id)

    def sort_key(g: Dict[str, Any]):
        return (
            0 if g.get("running") else 1,
            0 if g.get("installed") else 1,
            0 if g.get("popular") else 1,
            g["name"].lower(),
        )

    games.sort(key=sort_key)
    return {
        "games": games,
        "running": running,
        "installed_count": sum(1 for g in games if g.get("installed")),
        "active": get_profile().public(installed=True, running=(get_profile().id == running)),
    }


def start_auto_switch(on_switch=None):
    global _thread
    if _thread and _thread.is_alive():
        return

    def _loop():
        last = None
        while not _stop.is_set():
            try:
                from config import load_config, save_config
                cfg = load_config()
                if cfg.get("auto_switch_game", True):
                    snap = snapshot()
                    running = snap.get("running")
                    # Not: burada "continue" kullanılmaz — aşağıdaki 6 sn beklemeyi atlayıp döngüyü
                    # durmadan çalıştırıyordu (oyun kapalıyken bir çekirdek %100 meşgul oluyordu).
                    if running not in (None, "discord", "generic") and running != last and running != cfg.get("active_game"):
                        last = running
                        if on_switch:
                            on_switch(running)
                        else:
                            save_config({"active_game": running})
                            print(f"[*] Oyun algılandı, moda geçildi: {running}")
            except Exception as e:
                print(f"[!] Oyun algılama hatası: {e}")
            _stop.wait(6)

    _stop.clear()
    _thread = threading.Thread(target=_loop, daemon=True)
    _thread.start()


def stop_auto_switch():
    _stop.set()
