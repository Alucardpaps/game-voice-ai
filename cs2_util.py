"""CS2 cfg, GSI, 3B harita callout çözümleyici ve oyun içi komut yürütücü."""
import ctypes
from ctypes import wintypes
from pathlib import Path
import random
import re
import time
from typing import List, Optional

import player_names


_ROLES = {"bot", "ai", "asistan", "assistant", "me", "you", "ben", "sen", "cevap", "cevabın", "yanıt", "reply", "answer", "response",
          "ответ", "я", "ты", "system", "user", "oyuncu", "player", "teammate", "enemy", "takım arkadaşı", "rakip", "игрок"}
_speakers: dict = {}   # sohbette görülen oyuncu adları (anahtar -> 1), en fazla 300


def note_speaker(name: str) -> None:
    """Gerçek oyuncu adı: "Ali: selam" gibi bir model cevabında yalnızca bilinen adlar önek sayılır."""
    k = player_names.key(name)
    if k and k not in _speakers:
        if len(_speakers) >= 300:
            _speakers.pop(next(iter(_speakers)))
        _speakers[k] = 1


def strip_name_prefix(text: str) -> str:
    """Konuşanın ismini, takım etiketini ve konum ön ekini temizler.

    Her "xxx:" önek değildir: "Saat 5:30", "Bomba kuruldu: A Site" ve "Plan şu: ..." olduğu gibi kalır.
    """
    if not text:
        return ""
    cleaned = text.strip()
    for _ in range(3):
        before = cleaned
        cleaned = re.sub(r"^(?:\[[^\]]*\]\s*)?[^:()\n]{0,30}\([^)]*\)\s*:\s*", "", cleaned)   # "Ali (Mid): "
        cleaned = re.sub(r"^\[[^\]]*\]\s*[^:\n]{1,30}:\s*", "", cleaned)                    # "[CT] Ali: "
        m = re.match(r"^([^:\n]{1,30}):\s*", cleaned)
        if m and (m.group(1).strip().lower() in _ROLES or player_names.key(m.group(1)) in _speakers):
            cleaned = cleaned[m.end():]
        cleaned = cleaned.strip().lstrip(" :;-\t\n\r\"'")
        if cleaned == before:
            break
    return cleaned or text


def _safe_key(key: str) -> str:
    """cfg'ye yazılan tuş adı: tırnak/noktalı virgülle konsol komutu sızamaz."""
    return key if re.fullmatch(r"\w{1,12}", key or "") else "v"


STEAM_ROOTS = [
    Path(r"C:\Program Files (x86)\Steam"),
    Path(r"C:\Program Files\Steam"),
    Path(r"D:\Steam"),
    Path(r"D:\SteamLibrary"),
    Path(r"E:\Steam"),
    Path(r"E:\SteamLibrary"),
]


def _extend_steam_roots() -> None:
    """Kayıt defteri ve libraryfolders.vdf üzerinden ek Steam kütüphane klasörlerini ekler."""
    candidates: List[Path] = []
    try:
        import winreg
        for hive, key, val_name in (
            (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam", "SteamPath"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Valve\Steam", "InstallPath"),
        ):
            try:
                with winreg.OpenKey(hive, key) as k:
                    val, _ = winreg.QueryValueEx(k, val_name)
                    if val:
                        candidates.append(Path(str(val)))
            except OSError:
                pass
    except Exception:
        pass
    seen = {p for p in STEAM_ROOTS}
    for c in candidates:
        if c not in seen and c.exists():
            STEAM_ROOTS.append(c)
            seen.add(c)
    for root in list(STEAM_ROOTS):
        vdf = root / "steamapps" / "libraryfolders.vdf"
        if not vdf.exists():
            continue
        try:
            txt = vdf.read_text(encoding="utf-8", errors="ignore")
            for m in re.finditer(r'"path"\s+"([^"]+)"', txt, re.I):
                lib = Path(m.group(1).replace("\\\\", "\\"))
                if lib not in seen and lib.exists():
                    STEAM_ROOTS.append(lib)
                    seen.add(lib)
        except Exception:
            pass


_extend_steam_roots()

GAME_CFG_REL = Path("steamapps/common/Counter-Strike Global Offensive/game/csgo/cfg")
MACRO_CFG_FILES = [
    "ai_j.cfg",
    "ai_k.cfg",
    "ai_l.cfg",
    "ai_reply.cfg",
    "ai_hype.cfg",
    "ai_say.cfg",
    "ai_team.cfg",
]
ACTION_CFG = {
    "roast": "ai_j.cfg",
    "excuse": "ai_k.cfg",
    "grok": "ai_l.cfg",
    "reply": "ai_reply.cfg",
    "hype": "ai_hype.cfg",
    "say": "ai_say.cfg",
    "team": "ai_team.cfg",
}

CS2_KEYBINDINGS = {
    "j": "exec ai_j.cfg",
    "k": "exec ai_k.cfg",
    "l": "exec ai_l.cfg",
    "i": "exec ai_hype.cfg",
    "semicolon": "exec ai_reply.cfg",
    "f5": "exec ai_team.cfg",
    "f11": "exec ai_say.cfg",
}


def find_cs2_cfg_dirs() -> List[Path]:
    found: List[Path] = []
    seen = set()
    for root in STEAM_ROOTS:
        game_cfg = root / GAME_CFG_REL
        if game_cfg.exists() and game_cfg not in seen:
            found.append(game_cfg)
            seen.add(game_cfg)
        userdata = root / "userdata"
        if userdata.exists():
            for p in userdata.glob("*/730/local/cfg"):
                if p not in seen:
                    found.append(p)
                    seen.add(p)
    return found


def make_writable(p: Path) -> None:
    try:
        import os, stat
        if p.exists():
            os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    except Exception:
        pass


def write_all(filename: str, content: str) -> int:
    written = 0
    for d in find_cs2_cfg_dirs():
        target = d / filename
        try:
            make_writable(target)
            target.write_text(content, encoding="utf-8")
            written += 1
        except Exception as e:
            print(f"[!] CS2 cfg yazılamadı ({target}): {e}")
    return written


def clean_for_cfg(text: str) -> str:
    text = strip_name_prefix(text)
    if not text:
        return ""
    tr_map = {
        "ı": "i", "İ": "I",
        "ğ": "g", "Ğ": "G",
        "ü": "u", "Ü": "U",
        "ş": "s", "Ş": "S",
        "ö": "o", "Ö": "O",
        "ç": "c", "Ç": "C",
    }
    cleaned = text
    for tr_char, ascii_char in tr_map.items():
        cleaned = cleaned.replace(tr_char, ascii_char)
    cleaned = cleaned.replace('"', "").replace(";", " ").replace("\r", " ").replace("\n", " ").strip()
    return cleaned


def write_macro_cfgs(text_enabled: bool = True, bind_key: str = "v") -> None:
    """CS2 macro dosyalarını zengin gamer replikleriyle hazırlar."""
    try:
        from config import load_config
        from fallback_pool import (
            ROAST_TR, ROAST_EN, EXCUSE_TR, EXCUSE_EN,
            GROK_TR, GROK_EN, HYPE_TR, HYPE_EN, REPLY_TR, REPLY_EN,
        )
        cfg = load_config()
        lang = (cfg.get("ai_language") or "tr").lower()

        pools = {
            "ai_j.cfg": ROAST_EN if lang == "en" else ROAST_TR,
            "ai_k.cfg": EXCUSE_EN if lang == "en" else EXCUSE_TR,
            "ai_l.cfg": GROK_EN if lang == "en" else GROK_TR,
            "ai_hype.cfg": HYPE_EN if lang == "en" else HYPE_TR,
            "ai_reply.cfg": REPLY_EN if lang == "en" else REPLY_TR,
            "ai_team.cfg": [
                "Toplanip retake giriyoruz sakin!",
                "A acisindayim dikkat edin!",
                "B'ye rush var yardim lazim!",
            ],
            "ai_say.cfg": ["Nice shot!", "GG WP", "Clean round boys!"],
        }

        bind_cmd = f'bind "{_safe_key(bind_key)}" "+voicerecord"; '
        banter = bool(cfg.get("enemy_banter_enabled", True))
        for fname, phrase_list in pools.items():
            phrase = random.choice(phrase_list) if phrase_list else "Nice play!"
            safe = clean_for_cfg(phrase)
            cmd = "say_team" if fname == "ai_team.cfg" else "say"
            # J (roast) / L (grok) genel sohbete karşı takıma laf atar -> dalaşma kapalıysa boş
            silent = fname in ("ai_j.cfg", "ai_l.cfg") and not banter
            content = f"{bind_cmd}{cmd} {safe}\n" if (text_enabled and not silent) else f"{bind_cmd}\n"
            write_all(fname, content)
    except Exception as e:
        print(f"[!] write_macro_cfgs hatasi: {e}")


def write_action_cfg(action: str, text_enabled: bool, reply: str, bind_key: str = "v") -> None:
    """Tekil bir makro için cfg dosyasını anında günceller."""
    filename = ACTION_CFG.get(action)
    if not filename:
        return
    bind_cmd = f'bind "{_safe_key(bind_key)}" "+voicerecord"; '
    say_cmd = "say_team" if action == "team" else "say"
    if reply and reply.strip():
        safe = clean_for_cfg(reply)
    else:
        try:
            from fallback_pool import MACRO_POOL
            from config import load_config
            lang = (load_config().get("ai_language") or "tr").lower()
            pool_dict = MACRO_POOL.get(action, {})
            lst = pool_dict.get(lang) or pool_dict.get("tr") or ["Nice shot!"]
            safe = clean_for_cfg(random.choice(lst))
        except Exception:
            safe = "Nice shot!"

    content = f"{bind_cmd}{say_cmd} {safe}\n" if text_enabled else f"{bind_cmd}\n"
    write_all(filename, content)


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUT(ctypes.Structure):
    class _INPUTunion(ctypes.Union):
        _fields_ = [
            ("mi", _MOUSEINPUT),
            ("ki", _KEYBDINPUT),
            ("hi", _HARDWAREINPUT),
        ]
    _anonymous_ = ("_u",)
    _fields_ = [
        ("type", wintypes.DWORD),
        ("_u", _INPUTunion),
    ]


def find_cs2_hwnd() -> int:
    """Açık olan Counter-Strike 2 penceresinin HWND adresini bulur."""
    try:
        user32 = ctypes.windll.user32
        try:
            hDesk = user32.OpenInputDesktop(0, False, 0x01FF)
            if hDesk:
                user32.SetThreadDesktop(hDesk)
        except Exception:
            pass
        hwnd = user32.FindWindowW("SDL_app", "Counter-Strike 2")
        if hwnd:
            return int(hwnd)
        hwnd = user32.FindWindowW(None, "Counter-Strike 2")
        if hwnd:
            return int(hwnd)
    except Exception:
        pass
    return 0


def focus_cs2_window() -> int:
    """CS2 açıksa ve simge durumunda değilse pencereyi öne getirir ve HWND döndürür."""
    hwnd = find_cs2_hwnd()
    if not hwnd:
        return 0
    try:
        user32 = ctypes.windll.user32
        if user32.IsIconic(hwnd):
            return 0
        fg = user32.GetForegroundWindow()
        if fg != hwnd:
            kernel32 = ctypes.windll.kernel32
            cur_tid = kernel32.GetCurrentThreadId()
            fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
            if fg_tid and fg_tid != cur_tid:
                user32.AttachThreadInput(cur_tid, fg_tid, True)
                user32.SetForegroundWindow(hwnd)
                user32.BringWindowToTop(hwnd)
                user32.AttachThreadInput(cur_tid, fg_tid, False)
            else:
                user32.SetForegroundWindow(hwnd)
            time.sleep(0.035)
    except Exception:
        pass
    return hwnd


def send_scancode_state(scancode: int, vk: int = 0, key_up: bool = False) -> None:
    """Donanım tarama kodunu (scancode) basılı tutar (key_up=False) veya bırakır (key_up=True)."""
    try:
        user32 = ctypes.windll.user32
        try:
            hDesk = user32.OpenInputDesktop(0, False, 0x01FF)
            if hDesk:
                user32.SetThreadDesktop(hDesk)
        except Exception:
            pass

        inp = _INPUT()
        inp.type = 1
        inp.ki.wVk = vk
        inp.ki.wScan = scancode
        inp.ki.dwFlags = (0x0008 | 0x0002) if key_up else 0x0008
        inp.ki.time = 0
        inp.ki.dwExtraInfo = None
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
    except Exception as e:
        print(f"[!] send_scancode_state hatası: {e}")


def send_directinput_scancode(scancode: int, vk: int = 0, hold_sec: float = 0.045) -> None:
    """CS2 gibi DirectInput / Raw Input kullanan oyunlara donanım tarama kodu (scancode) basar."""
    send_scancode_state(scancode, vk=vk, key_up=False)
    time.sleep(hold_sec)
    send_scancode_state(scancode, vk=vk, key_up=True)


def write_say_cfg(text: str, bind_key: str = "v") -> None:
    """Genel chate (say) kutu açmadan yazılması için ai_say.cfg yazar."""
    safe = clean_for_cfg(text)
    content = f"say {safe}\n"
    write_all("ai_say.cfg", content)
    write_all("ai_reply.cfg", content)


def write_team_cfg(text: str, bind_key: str = "v") -> None:
    """Takım chatine (say_team) kutu açmadan yazılması için ai_team.cfg yazar."""
    safe = clean_for_cfg(text)
    content = f"say_team {safe}\n"
    write_all("ai_team.cfg", content)
    write_all("ai_reply.cfg", content)


def execute_in_game(team_only: bool = False) -> None:
    """CS2 içinde sohbet kutucuğu açmadan ilgili say/say_team komutunu çalıştırır."""
    hwnd = find_cs2_hwnd()
    if not hwnd:
        try:
            from game_detector import is_game_focused
            if not is_game_focused("cs2"):
                return
        except Exception:
            return

    time.sleep(0.02)  # cfg dosyası diske otursun

    vk = 0x74 if team_only else 0x7A  # F5 -> say_team / F11 -> say
    scancode = 0x3F if team_only else 0x57

    # 1. PostMessageW: CS2 penceresine doğrudan WM_KEYDOWN / WM_KEYUP mesajı gönderir.
    # UIPI veya yetki engeline takılmadan CS2 tarafından anında işlenir.
    if hwnd:
        user32 = ctypes.windll.user32
        lparam_down = 0x0001 | (scancode << 16)
        lparam_up = 0xC001 | (scancode << 16)
        user32.PostMessageW(hwnd, 0x0100, vk, lparam_down)
        time.sleep(0.025)
        user32.PostMessageW(hwnd, 0x0101, vk, lparam_up)

    # 2. Donanım SendInput ve keyboard press_and_release desteği
    try:
        send_directinput_scancode(scancode, vk=vk)
    except Exception:
        pass
    try:
        import keyboard
        keyboard.press_and_release("f5" if team_only else "f11")
    except Exception:
        pass


# --- CS2 BÖLGE ADLARI (CALLOUTS) VE ÇOKLU DİL DESTEĞİ ---
CS2_CALLOUT_LOCALIZATIONS = {
    # Genel / Bomba Alanları / Doğuş Noktaları
    "A Site": {"tr": "A Site", "en": "A Site", "ru": "Плент А"},
    "B Site": {"tr": "B Site", "en": "B Site", "ru": "Плент Б"},
    "Mid": {"tr": "Mid", "en": "Mid", "ru": "Мид"},
    "Second Mid": {"tr": "İkinci Mid", "en": "Second Mid", "ru": "Второй мид"},
    "CT Spawn": {"tr": "CT Spawn", "en": "CT Spawn", "ru": "КТ спавн"},
    "T Spawn": {"tr": "T Spawn", "en": "T Spawn", "ru": "Т спавн"},

    # Dust 2
    "Goose": {"tr": "Goose", "en": "Goose", "ru": "Гусь"},
    "A Car": {"tr": "A Araba", "en": "A Car", "ru": "Машина А"},
    "Pit": {"tr": "Pit", "en": "Pit", "ru": "Яма"},
    "Long Doors": {"tr": "Long Kapı", "en": "Long Doors", "ru": "Двери лонга"},
    "A Long": {"tr": "Long", "en": "Long", "ru": "Лонг"},
    "Short": {"tr": "Short", "en": "Short", "ru": "Шорт"},
    "Catwalk": {"tr": "Catwalk", "en": "Catwalk", "ru": "Зига"},
    "Xbox": {"tr": "Xbox", "en": "Xbox", "ru": "Иксбокс"},
    "Mid Doors": {"tr": "Mid Kapı", "en": "Mid Doors", "ru": "Мид двери"},
    "B Doors": {"tr": "B Kapı", "en": "B Doors", "ru": "Двери Б"},
    "Lower Tunnels": {"tr": "Alt Tünel", "en": "Lower Tunnels", "ru": "Нижняя тёмка"},
    "Upper Tunnels": {"tr": "B Tünel", "en": "Upper Tunnels", "ru": "Верхняя тёмка"},

    # Mirage
    "Palace": {"tr": "Palas", "en": "Palace", "ru": "Палас"},
    "Ticket": {"tr": "Ticket", "en": "Ticket", "ru": "Тикет"},
    "Stairs": {"tr": "Stairs", "en": "Stairs", "ru": "Ступеньки"},
    "Jungle": {"tr": "Jungle", "en": "Jungle", "ru": "Джангл"},
    "A Ramp": {"tr": "A Rampa", "en": "A Ramp", "ru": "Рампа А"},
    "Connector": {"tr": "Connector", "en": "Connector", "ru": "Коннектор"},
    "Underpass": {"tr": "Alt Geçit", "en": "Underpass", "ru": "Подземка"},
    "Window": {"tr": "Pencere", "en": "Window", "ru": "Окно"},
    "B Apartments": {"tr": "B Apartman", "en": "B Apartments", "ru": "Апартаменты Б"},
    "Market": {"tr": "Market", "en": "Market", "ru": "Маркет"},

    # Inferno
    "Library": {"tr": "Kütüphane", "en": "Library", "ru": "Библиотека"},
    "Arch": {"tr": "Arch", "en": "Arch", "ru": "Арка"},
    "Apartments": {"tr": "Apartman", "en": "Apartments", "ru": "Апартаменты"},
    "Banana": {"tr": "Banana", "en": "Banana", "ru": "Банан"},

    # Nuke
    "Lower Site": {"tr": "B Alt", "en": "Lower Site", "ru": "Нижний плент"},
    "Lower Ramp": {"tr": "Alt Rampa", "en": "Lower Ramp", "ru": "Нижняя рампа"},
    "Secret": {"tr": "Secret", "en": "Secret", "ru": "Сикрет"},
    "Heaven": {"tr": "Heaven", "en": "Heaven", "ru": "Хэвен"},
    "Outside": {"tr": "Dışarı", "en": "Outside", "ru": "Улица"},
    "Ramp": {"tr": "Rampa", "en": "Ramp", "ru": "Рампа"},
    "Lobby": {"tr": "Lobi", "en": "Lobby", "ru": "Лобби"},

    # Ancient
    "Donut": {"tr": "Donut", "en": "Donut", "ru": "Пончик"},
    "A Main": {"tr": "A Main", "en": "A Main", "ru": "Мейн А"},
    "B Main": {"tr": "B Main", "en": "B Main", "ru": "Мейн Б"},
    "Cave": {"tr": "Mağara", "en": "Cave", "ru": "Пещера"},
    "B Ramp": {"tr": "B Rampa", "en": "B Ramp", "ru": "Рампа Б"},

    # Anubis
    "Canals": {"tr": "Su", "en": "Canals", "ru": "Вода"},
    "Bridge": {"tr": "Köprü", "en": "Bridge", "ru": "Мост"},

    # Vertigo
    "Lower Level": {"tr": "Alt Kat", "en": "Lower Level", "ru": "Нижний этаж"},
    "B Stairs": {"tr": "B Merdiven", "en": "B Stairs", "ru": "Лестница Б"},

    # Overpass
    "Monster": {"tr": "Monster", "en": "Monster", "ru": "Монстр"},
}

_CALLOUT_ALIASES: dict[str, str] = {}
for _canonical, _locs in CS2_CALLOUT_LOCALIZATIONS.items():
    _CALLOUT_ALIASES[_canonical.lower()] = _canonical
    _CALLOUT_ALIASES[_canonical.lower().replace(" ", "").replace("_", "")] = _canonical
    for _lcode, _trans in _locs.items():
        _CALLOUT_ALIASES[_trans.lower()] = _canonical
        _CALLOUT_ALIASES[_trans.lower().replace(" ", "").replace("_", "")] = _canonical

_MANUAL_CALLOUT_ALIASES = {
    "long kapı": "Long Doors",
    "b kapı": "B Doors",
    "mid kapı": "Mid Doors",
    "alt tünel": "Lower Tunnels",
    "b tünel": "Upper Tunnels",
    "üst tünel": "Upper Tunnels",
    "a rampa": "A Ramp",
    "b rampa": "B Ramp",
    "alt rampa": "Lower Ramp",
    "b apartman": "B Apartments",
    "ikinci mid": "Second Mid",
    "b alt site": "Lower Site",
    "dışarı": "Outside",
    "su (kanal)": "Canals",
    "su kanalı": "Canals",
    "su": "Canals",
    "kanal": "Canals",
    "köprü": "Bridge",
    "alt kat": "Lower Level",
    "b merdiven": "B Stairs",
    "çukur": "Pit",
    "saray": "Palace",
    "bilet": "Ticket",
    "basamak": "Stairs",
    "alt geçit": "Underpass",
    "pencere": "Window",
    "mutfak": "Market",
    "pazar": "Market",
    "kütüphane": "Library",
    "kemer": "Arch",
    "balkon": "Apartments",
    "muz": "Banana",
    "mağara": "Cave",
    "canavar": "Monster",
    "ct base": "CT Spawn",
    "t base": "T Spawn",
    "ct başlangıç": "CT Spawn",
    "t başlangıç": "T Spawn",
    "orta": "Mid",
    "uzun": "A Long",
    "kısa": "Short",
    "a": "A Site",
    "b": "B Site",
    "плент а": "A Site",
    "плент б": "B Site",
    "мид": "Mid",
    "лонг": "A Long",
    "длина": "A Long",
    "шорт": "Short",
    "зига": "Short",
    "темка": "Upper Tunnels",
    "тёмка": "Upper Tunnels",
    "нижняя темка": "Lower Tunnels",
    "нижняя тёмка": "Lower Tunnels",
    "верхняя темка": "Upper Tunnels",
    "верхняя тёмка": "Upper Tunnels",
    "ковры": "Apartments",
    "ковры а": "Palace",
    "ковры б": "B Apartments",
    "палас": "Palace",
    "яма": "Pit",
    "пески": "Pit",
    "окно": "Window",
    "подземка": "Underpass",
    "андер": "Underpass",
    "банан": "Banana",
    "улица": "Outside",
    "сикрет": "Secret",
    "девять": "Heaven",
    "хэвен": "Heaven",
    "рампа": "Ramp",
    "лобби": "Lobby",
    "пончик": "Donut",
    "пещера": "Cave",
    "вода": "Canals",
    "мост": "Bridge",
    "кт спавн": "CT Spawn",
    "т спавн": "T Spawn",
}
for _k, _v in _MANUAL_CALLOUT_ALIASES.items():
    _CALLOUT_ALIASES[_k.lower()] = _v


def canonical_callout(callout: str) -> str:
    """Herhangi bir dildeki bölge adını dilden bağımsız anahtara çevirir ("A Araba" -> "A Car").

    Bilinmiyorsa "" döner. Konumlar içeride bu anahtarla saklanır, yalnızca yazarken
    seçili dile çevrilir; böylece dil değişince ya da CS2 başka dildeyken karışmaz.
    """
    if not callout:
        return ""
    low = str(callout).strip().lower()
    return _CALLOUT_ALIASES.get(low) or _CALLOUT_ALIASES.get(low.replace(" ", "").replace("_", "")) or ""


def get_localized_callout(callout: str, lang: str = "tr") -> str:
    """CS2 bölge adını (callout) istenilen dile ('tr', 'en', 'ru') çevirir."""
    if not callout:
        return ""
    l_key = (lang or "tr").lower().strip()
    if l_key not in ("tr", "en", "ru"):
        l_key = "tr"

    clean = str(callout).strip()
    clean_lower = clean.lower()
    canonical = _CALLOUT_ALIASES.get(clean_lower) or _CALLOUT_ALIASES.get(clean_lower.replace(" ", "").replace("_", ""))
    if canonical and canonical in CS2_CALLOUT_LOCALIZATIONS:
        return CS2_CALLOUT_LOCALIZATIONS[canonical].get(l_key, clean)
    return clean


def resolve_cs2_callout(map_name: str, pos_str: str, lang: str = "tr") -> str:
    """CS2 harita adı ve 3B koordinat dizesinden (X, Y, Z) dil bazlı bölge adını (callout) tespit eder."""
    if not pos_str:
        return ""
    try:
        parts = [float(p.strip()) for p in pos_str.replace(",", " ").split() if p.strip()]
        if len(parts) < 2:
            return ""
        x, y = parts[0], parts[1]
        z = parts[2] if len(parts) > 2 else 0.0
    except Exception:
        return ""

    m = (map_name or "").lower()
    canonical_key = "Mid"

    if "dust2" in m:
        if x > 950 and y > 2350:
            canonical_key = "Goose"
        elif x > 650 and y > 2050:
            canonical_key = "A Site"
        elif x > 1100 and 1600 <= y <= 2050:
            canonical_key = "A Car"
        elif x > 900 and y < 850:
            canonical_key = "Pit"
        elif x > 450 and 450 <= y < 1150:
            canonical_key = "Long Doors"
        elif x > 450 and 1150 <= y < 2050:
            canonical_key = "A Long"
        elif 50 < x <= 650 and 1400 <= y <= 2050:
            canonical_key = "Short"
        elif -250 <= x <= 150 and 1250 <= y < 1650:
            canonical_key = "Xbox"
        elif -400 <= x <= 250 and 1650 <= y < 2050:
            canonical_key = "Mid Doors"
        elif -400 <= x <= 350 and 650 <= y < 1400:
            canonical_key = "Mid"
        elif x < -1050 and y > 1750:
            canonical_key = "B Site"
        elif -1050 <= x < -550 and y > 1850:
            canonical_key = "B Doors"
        elif x < -400 and 700 <= y <= 1750:
            canonical_key = "Lower Tunnels" if z < -50 else "Upper Tunnels"
        elif -450 <= x <= 650 and y >= 2050:
            canonical_key = "CT Spawn"
        elif y < 650:
            canonical_key = "T Spawn"
        elif x > 400:
            canonical_key = "A Long"
        elif x < -500:
            canonical_key = "Upper Tunnels"
        else:
            canonical_key = "Mid"

    elif "mirage" in m:
        if x > 1050 and -450 < y < 250 and z > -100:
            canonical_key = "Palace"
        elif 850 < x <= 1450 and -750 < y <= -350:
            canonical_key = "Ticket"
        elif 450 < x <= 750 and -250 < y < 150:
            canonical_key = "Stairs"
        elif 150 < x <= 550 and -250 < y < 250:
            canonical_key = "Jungle"
        elif 700 < x <= 1350 and -600 < y < 150:
            canonical_key = "A Site"
        elif 450 < x <= 1050 and y <= -600:
            canonical_key = "A Ramp"
        elif 200 < x <= 650 and -550 < y <= -150:
            canonical_key = "Connector"
        elif -450 < x <= 150 and -450 < y < 250 and z < -180:
            canonical_key = "Underpass"
        elif -450 < x <= -50 and -350 < y < 100:
            canonical_key = "Window"
        elif -400 < x <= 350 and -950 < y < 200:
            canonical_key = "Mid"
        elif -600 < x <= 100 and 200 <= y < 750:
            canonical_key = "Short"
        elif x < -750 and 150 < y < 950:
            canonical_key = "B Apartments"
        elif -750 <= x < -100 and 250 < y < 950:
            canonical_key = "B Site"
        elif -750 <= x < -150 and -250 < y <= 250:
            canonical_key = "Market"
        elif x > 1100 and y < -600:
            canonical_key = "T Spawn"
        elif x < -900 and y < -200:
            canonical_key = "CT Spawn"
        elif x > 400:
            canonical_key = "A Site"
        elif x < -200:
            canonical_key = "B Site"
        else:
            canonical_key = "Mid"

    elif "inferno" in m:
        if x > 1750 and 150 < y < 750:
            canonical_key = "Pit"
        elif 1350 < x <= 1750 and 650 <= y < 1150:
            canonical_key = "Library"
        elif 850 < x <= 1350 and 550 <= y < 1150:
            canonical_key = "Arch"
        elif 1100 < x <= 1850 and 0 < y < 850:
            canonical_key = "A Site"
        elif 450 < x <= 1100 and -350 < y < 400:
            canonical_key = "Apartments"
        elif 150 < x < 850 and y > 1950:
            canonical_key = "B Site"
        elif 0 < x < 750 and 950 < y <= 1950:
            canonical_key = "Banana"
        elif -350 < x <= 450 and 0 < y <= 950:
            canonical_key = "Mid"
        elif -350 < x <= 450 and -600 < y <= 0:
            canonical_key = "Second Mid"
        elif x < -350:
            canonical_key = "T Spawn"
        elif y > 1400 and x >= 850:
            canonical_key = "CT Spawn"
        elif y > 1200:
            canonical_key = "Banana"
        else:
            canonical_key = "A Site"

    elif "nuke" in m:
        if z < -420:
            if -600 < x < 450 and -700 < y < 350:
                canonical_key = "Lower Site"
            elif y > 350:
                canonical_key = "Lower Ramp"
            else:
                canonical_key = "Secret"
        elif z > 110:
            canonical_key = "Heaven"
        elif x < -800:
            canonical_key = "Secret"
        elif x < -350 and -800 < y < 400:
            canonical_key = "Outside"
        elif y > 550:
            canonical_key = "Ramp"
        elif -450 < x < 350 and -550 < y < 350:
            canonical_key = "A Site"
        elif 350 <= x < 900:
            canonical_key = "Lobby"
        else:
            canonical_key = "A Site"

    elif "ancient" in m:
        if x < -850 and y > -200:
            canonical_key = "A Site"
        elif -850 <= x < -400 and -300 < y < 400:
            canonical_key = "Donut"
        elif x < -500 and y <= -200:
            canonical_key = "A Main"
        elif x > 700 and y > -100:
            canonical_key = "B Site"
        elif 350 < x <= 700 and -100 < y < 500:
            canonical_key = "Cave"
        elif x > 500 and y <= -100:
            canonical_key = "B Ramp"
        elif y > 650:
            canonical_key = "CT Spawn"
        elif y < -900:
            canonical_key = "T Spawn"
        else:
            canonical_key = "Mid"

    elif "anubis" in m:
        if x < -550 and y > 400:
            canonical_key = "A Site"
        elif x < -500 and y <= 400:
            canonical_key = "A Main"
        elif x > 550 and y > 300:
            canonical_key = "B Site"
        elif x > 500 and y <= 300:
            canonical_key = "B Main"
        elif -350 <= x <= 350 and -300 <= y <= 350:
            canonical_key = "Canals"
        elif -350 <= x <= 350 and y > 350:
            canonical_key = "Bridge"
        elif y > 1100:
            canonical_key = "CT Spawn"
        elif y < -900:
            canonical_key = "T Spawn"
        else:
            canonical_key = "Mid"

    elif "vertigo" in m:
        if z < 11600:
            canonical_key = "Lower Level"
        elif x > 200 and y > 100:
            canonical_key = "A Site"
        elif x > 100 and y <= 100:
            canonical_key = "A Ramp"
        elif x < -350 and y > 0:
            canonical_key = "B Site"
        elif x < -350 and y <= 0:
            canonical_key = "B Stairs"
        else:
            canonical_key = "Mid"

    elif "overpass" in m:
        if y > 1200:
            canonical_key = "A Site"
        elif y < 200 and x < -500:
            canonical_key = "Monster"
        elif x < -200 and 200 <= y <= 1200:
            canonical_key = "B Site"
        else:
            canonical_key = "Mid"

    elif "train" in m:
        if x > 200:
            canonical_key = "A Site"
        elif x < -300:
            canonical_key = "B Site"
        else:
            canonical_key = "Mid"

    if lang == "canon":  # dilden bağımsız anahtar (içeride saklamak için)
        return canonical_key
    return get_localized_callout(canonical_key, lang)


def resolve_bomb_site(map_name: str, pos_str: str, lang: str = "tr") -> str:
    """Bomba koordinatından A Site mı B Site mı olduğunu çözümler ve dile göre döndürür."""
    callout = resolve_cs2_callout(map_name, pos_str, lang="en")
    if not callout:
        return ""
    c_up = callout.upper()
    if "B " in c_up or c_up.startswith("B") or any(k in c_up for k in ("BANANA", "APARTMENTS", "LOWER SITE", "MONSTER", "CAVE", "MARKET", "TUNNEL")):
        return get_localized_callout("B Site", lang)
    return get_localized_callout("A Site", lang)


def project_forward_callout(
    map_name: str,
    pos_str: str,
    forward_str: str,
    current_callout: str = "",
    lang: str = "tr",
) -> str:
    """Oyuncunun crosshair/bakış yönünde (veya ping attığı doğrultuda) ileriye ışın atarak hedeflenen bölgeyi bulur."""
    if not pos_str or not forward_str:
        return ""
    try:
        pparts = [float(p.strip()) for p in pos_str.replace(",", " ").split() if p.strip()]
        fparts = [float(p.strip()) for p in forward_str.replace(",", " ").split() if p.strip()]
        if len(pparts) < 2 or len(fparts) < 2:
            return ""
        px, py = pparts[0], pparts[1]
        pz = pparts[2] if len(pparts) > 2 else 0.0
        fx, fy = fparts[0], fparts[1]
        f_len = (fx * fx + fy * fy) ** 0.5
        if f_len < 0.001:
            return ""
        fx /= f_len
        fy /= f_len
    except Exception:
        return ""

    my_canon = resolve_cs2_callout(map_name, pos_str, lang="en")
    # 700'den 2600 birime kadar ileri mesafeleri tara
    for dist in (800.0, 1400.0, 2000.0, 2600.0):
        tx = px + fx * dist
        ty = py + fy * dist
        target_pos = f"{tx:.1f} {ty:.1f} {pz:.1f}"
        callout_en = resolve_cs2_callout(map_name, target_pos, lang="en")
        if callout_en and callout_en != my_canon:
            return get_localized_callout(callout_en, lang=lang)

    return ""


def get_contextual_enemy_fallback(map_name: str, my_loc_en: str, lang: str = "tr") -> str:
    """Radarda veya görüşte düşman yoksa haritaya ve pozisyona göre en olası düşman çatışma bölgesini verir."""
    m = (map_name or "").lower()
    loc_clean = (my_loc_en or "").lower()

    if "dust2" in m:
        if any(k in loc_clean for k in ("b", "tunnel", "tünel")):
            return get_localized_callout("B Site", lang)
        if any(k in loc_clean for k in ("long", "pit", "doors")):
            return get_localized_callout("A Long", lang)
        if any(k in loc_clean for k in ("short", "catwalk", "xbox")):
            return get_localized_callout("Short", lang)
        return get_localized_callout("Mid", lang)

    if "mirage" in m:
        if any(k in loc_clean for k in ("b", "apart", "market")):
            return get_localized_callout("B Site", lang)
        if any(k in loc_clean for k in ("palace", "ramp", "stairs")):
            return get_localized_callout("A Site", lang)
        if any(k in loc_clean for k in ("window", "connector", "underpass")):
            return get_localized_callout("Mid", lang)
        return get_localized_callout("A Site", lang)

    if "inferno" in m:
        if any(k in loc_clean for k in ("banana", "b")):
            return get_localized_callout("Banana", lang)
        if any(k in loc_clean for k in ("apart", "boiler", "arch", "library")):
            return get_localized_callout("A Site", lang)
        return get_localized_callout("Mid", lang)

    return get_localized_callout("A Site", lang)


def ensure_user_keys_bound() -> int:
    """CS2'nin cs2_user_keys_*.vcfg dosyalarına makro ve chat tuşlarını yazar."""
    bound_count = 0
    for root in STEAM_ROOTS:
        userdata = root / "userdata"
        if not userdata.exists():
            continue
        for vcfg in userdata.glob("*/730/local/cfg/cs2_user_keys_*.vcfg*"):
            try:
                make_writable(vcfg)
                content = vcfg.read_text(encoding="utf-8")
                changed = False
                for key, cmd in CS2_KEYBINDINGS.items():
                    needle_unbound = f'"{key}"\t\t"<unbound>"'
                    needle_unbound2 = f'"{key}"\t"<unbound>"'
                    needle_unbound3 = f'"{key.upper()}"\t\t"<unbound>"'
                    needle_unbound4 = f'"{key.upper()}"\t"<unbound>"'

                    target_line = f'\t\t"{key}"\t\t"{cmd}"'
                    if needle_unbound in content:
                        content = content.replace(needle_unbound, target_line)
                        changed = True
                        bound_count += 1
                    elif needle_unbound2 in content:
                        content = content.replace(needle_unbound2, target_line)
                        changed = True
                        bound_count += 1
                    elif needle_unbound3 in content:
                        content = content.replace(needle_unbound3, target_line)
                        changed = True
                        bound_count += 1
                    elif needle_unbound4 in content:
                        content = content.replace(needle_unbound4, target_line)
                        changed = True
                        bound_count += 1
                    elif f'"{key}"' not in content and f'"{key.upper()}"' not in content:
                        last_brace = content.rfind("}")
                        second_last = content.rfind("}", 0, last_brace)
                        if second_last != -1:
                            insert_str = target_line + "\n"
                            content = content[:second_last] + insert_str + content[second_last:]
                            changed = True
                            bound_count += 1
                if changed:
                    vcfg.write_text(content, encoding="utf-8")
                    print(f"[*] CS2 vcfg güncellendi: {vcfg.name}")
            except Exception as e:
                print(f"[!] vcfg bind yazma hatası ({vcfg}): {e}")
    return bound_count


def find_cs2_game_dirs() -> List[Path]:
    found: List[Path] = []
    seen = set()
    for root in STEAM_ROOTS:
        game_csgo = root / "steamapps/common/Counter-Strike Global Offensive/game/csgo"
        if game_csgo.exists() and game_csgo not in seen:
            found.append(game_csgo)
            seen.add(game_csgo)
    return found


def find_cs2_console_log() -> Optional[Path]:
    for d in find_cs2_game_dirs():
        p = d / "console.log"
        if p.exists():
            return p
    for d in find_cs2_cfg_dirs():
        p = d.parent / "console.log"
        if p.exists():
            return p
    return None


def ensure_con_logfile() -> None:
    """CS2'nin sohbet ve konsol mesajlarını console.log'a yazmasını garanti eder."""
    for d in find_cs2_cfg_dirs():
        autoexec = d / "autoexec.cfg"
        try:
            raw = autoexec.read_text(encoding="utf-8") if autoexec.exists() else ""
            lines = [l for l in raw.splitlines() if 'bind "["' not in l and 'bind "]"' not in l]
            current = "\n".join(lines)
            if "con_logfile" not in current:
                new_content = (current + '\ncon_logfile "console.log"\n').strip() + "\n"
                make_writable(autoexec)
                autoexec.write_text(new_content, encoding="utf-8")
        except Exception:
            pass


def write_gsi_cfg(port: int = 8000) -> int:
    ensure_con_logfile()
    ensure_user_keys_bound()
    content = f'''"GameVoice AI"
{{
    "uri"           "http://127.0.0.1:{port}/api/gsi"
    "timeout"       "5.0"
    "buffer"        "0.1"
    "throttle"      "0.1"
    "heartbeat"     "15.0"
    "data"
    {{
        "provider"               "1"
        "map"                    "1"
        "round"                  "1"
        "bomb"                   "1"
        "phase_countdowns"       "1"
        "player_id"              "1"
        "player_state"           "1"
        "player_weapons"         "1"
        "player_match_stats"     "1"
        "player_position"        "1"
        "allplayers_id"          "1"
        "allplayers_state"       "1"
        "allplayers_match_stats" "1"
        "allplayers_weapons"     "1"
        "allplayers_position"    "1"
    }}
}}
'''
    return write_all("gamestate_integration_gamevoice.cfg", content)
