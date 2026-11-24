"""CS2 Radar Tarayıcısı — radardaki KIRMIZI düşman noktalarını bulur.

Eski sürümdeki sorunlar ve çözümleri:
- Tüm kırmızı piksellerin ortalaması alınıyordu -> 2 düşman varsa ortadaki boşluk raporlanıyordu.
  Artık her nokta ayrı "blob" olarak bulunur, boyut/şekil filtresinden geçer.
- Konum bulunamayınca "A Site / Mid" uyduruluyordu -> artık uydurma yok; harita/pozisyon
  yoksa yön + mesafe verilir ("sağ ön, yakın").
- mss nesnesi farklı thread'lerden kullanılıyordu (Windows'ta GDI çakılması) -> her thread
  kendi mss nesnesini kullanır (threading.local).
- Radar ölçeği tahminiydi -> CS2'nin kendi ayar dosyasından (cl_radar_scale, cl_radar_rotate,
  cl_hud_radar_scale) okunur; config.json'dan elle de ayarlanabilir.
"""

from __future__ import annotations

import ctypes
import glob
import math
import os
import re
import threading
import time
from ctypes import wintypes
from typing import Any, Dict, List, Optional, Tuple

try:
    # Windows 10 1703+ Per-Monitor DPI V2 (veya V1)
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

import numpy as np

try:
    import mss
except Exception:  # pragma: no cover
    mss = None

# CS2 overview sabitleri (resmi radar .txt dosyalarından): 1024px overview = 1024*scale birim
CS2_RADAR_MAP_SCALES: Dict[str, Dict[str, float]] = {
    "de_dust2": {"pos_x": -2476.0, "pos_y": 3239.0, "scale": 4.4},
    "de_mirage": {"pos_x": -3230.0, "pos_y": 1713.0, "scale": 5.0},
    "de_inferno": {"pos_x": -2087.0, "pos_y": 3870.0, "scale": 4.9},
    "de_nuke": {"pos_x": -3453.0, "pos_y": 2887.0, "scale": 7.0},
    "de_anubis": {"pos_x": -2796.0, "pos_y": 3328.0, "scale": 5.22},
    "de_ancient": {"pos_x": -2953.0, "pos_y": 2164.0, "scale": 5.0},
    "de_vertigo": {"pos_x": -3168.0, "pos_y": 1762.0, "scale": 4.0},
    "de_overpass": {"pos_x": -4831.0, "pos_y": 1781.0, "scale": 5.2},
    "de_train": {"pos_x": -2308.0, "pos_y": 2078.0, "scale": 4.082},
}
DEFAULT_MAP_SCALE = 5.0

# CS2 varsayılanları (ayar dosyasında yoksa)
_CONVAR_DEFAULTS = {
    "cl_radar_scale": 0.7,
    "cl_radar_rotate": 1.0,
    "cl_hud_radar_scale": 1.0,
    "cl_radar_always_centered": 1.0,
    "safezonex": 1.0,
    "safezoney": 1.0,
}

_DIRS = {
    "tr": ["önde", "sağ önde", "sağda", "sağ arkada", "arkada", "sol arkada", "solda", "sol önde"],
    "en": ["ahead", "front right", "right", "back right", "behind", "back left", "left", "front left"],
    "ru": ["впереди", "справа спереди", "справа", "справа сзади", "сзади", "слева сзади", "слева", "слева спереди"],
}
_DIST = {
    "tr": ("dibimde", "yakın", "uzak"),
    "en": ("very close", "close", "far"),
    "ru": ("вплотную", "близко", "далеко"),
}


def _parse_vec(s: str) -> Optional[Tuple[float, float, float]]:
    if not s:
        return None
    try:
        parts = [float(p) for p in str(s).replace(",", " ").split() if p.strip()]
    except Exception:
        return None
    if len(parts) < 2:
        return None
    return parts[0], parts[1], (parts[2] if len(parts) > 2 else 0.0)


def _map_scale(map_name: str) -> float:
    m = (map_name or "").lower()
    for k, v in CS2_RADAR_MAP_SCALES.items():
        if k in m or k.replace("de_", "") in m:
            return v["scale"]
    return DEFAULT_MAP_SCALE


class _ConvarCache:
    """CS2'nin cs2_user_convars_*.vcfg dosyasından radar ayarlarını okur (60 sn cache)."""

    def __init__(self):
        self._values: Dict[str, float] = dict(_CONVAR_DEFAULTS)
        self._ts = 0.0

    def get(self) -> Dict[str, float]:
        now = time.time()
        if now - self._ts < 60.0:
            return self._values
        self._ts = now
        vals = dict(_CONVAR_DEFAULTS)
        try:
            from cs2_util import STEAM_ROOTS
            files: List[str] = []
            for root in STEAM_ROOTS:
                files += glob.glob(str(root / "userdata" / "*" / "730" / "local" / "cfg" / "cs2_*convars*.vcfg"))
            # machine_convars önce, user_convars sonra okunur (user öncelikli)
            files.sort(key=lambda p: (0 if "machine" in os.path.basename(p).lower() else 1, os.path.getmtime(p)))
            for fpath in files:
                try:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        txt = f.read()
                    for key in _CONVAR_DEFAULTS:
                        m = re.search(r'"%s(?:\$\d+)?"\s+"([^"]+)"' % re.escape(key), txt, re.IGNORECASE)
                        if m:
                            raw_v = m.group(1).strip().lower()
                            if raw_v == "true":
                                vals[key] = 1.0
                            elif raw_v == "false":
                                vals[key] = 0.0
                            else:
                                try:
                                    vals[key] = float(raw_v)
                                except ValueError:
                                    pass
                except Exception:
                    pass
        except Exception:
            pass
        self._values = vals
        return vals


class CS2RadarScanner:
    """CS2 radarındaki kırmızı düşman noktalarını algılar."""

    def __init__(self):
        self._tls = threading.local()
        self._user32 = ctypes.windll.user32
        self._convars = _ConvarCache()
        self._lock = threading.Lock()
        self.last_result: Optional[Dict[str, Any]] = None
        self.last_error: str = ""

    # ------------------------------------------------------------------ capture
    def _sct(self):
        s = getattr(self._tls, "sct", None)
        if s is None and mss is not None:
            s = mss.mss()
            self._tls.sct = s
        return s

    def _reset_sct(self):
        s = getattr(self._tls, "sct", None)
        if s is not None:
            try:
                s.close()
            except Exception:
                pass
        self._tls.sct = None

    def get_cs2_client_rect(self) -> Optional[Tuple[int, int, int, int]]:
        """CS2 penceresinin İÇ (client) alanı: (left, top, width, height)."""
        try:
            try:
                from cs2_util import find_cs2_hwnd
                hwnd = find_cs2_hwnd()
            except Exception:
                hwnd = 0
            if not hwnd:
                hwnd = self._user32.FindWindowW("SDL_app", "Counter-Strike 2") or self._user32.FindWindowW(None, "Counter-Strike 2")
            if not hwnd or self._user32.IsIconic(hwnd):
                return None
            rc = wintypes.RECT()
            if not self._user32.GetClientRect(hwnd, ctypes.byref(rc)):
                return None
            pt = wintypes.POINT(0, 0)
            self._user32.ClientToScreen(hwnd, ctypes.byref(pt))
            w, h = rc.right - rc.left, rc.bottom - rc.top
            if w < 320 or h < 240:
                return None
            return pt.x, pt.y, w, h
        except Exception:
            return None

    def radar_geometry(self, client_h: int, client_w: Optional[int] = None) -> Tuple[float, float, float]:
        """Ekran (client) koordinatında radarın (sol, üst, kenar) değeri.

        config.json -> "radar_box": [sol, üst, kenar] (piksel) ile elle ezilebilir.
        """
        try:
            from config import load_config
            box = load_config().get("radar_box")
            if isinstance(box, (list, tuple)) and len(box) == 3 and float(box[2]) > 40:
                return float(box[0]), float(box[1]), float(box[2])
        except Exception:
            pass
        conv = self._convars.get()
        hud = max(0.5, min(1.5, conv.get("cl_hud_radar_scale", 1.0)))
        safezonex = max(0.5, min(1.0, conv.get("safezonex", 1.0)))
        safezoney = max(0.5, min(1.0, conv.get("safezoney", 1.0)))
        size = client_h * 0.268 * hud
        base_margin = client_h * 0.009
        margin_y = base_margin + (client_h * (1.0 - safezoney) * 0.5)

        margin_x = base_margin
        if client_w and client_h > 0:
            margin_x = base_margin + (client_w * (1.0 - safezonex) * 0.5)

        return margin_x, margin_y, size

    # ------------------------------------------------------------------ detect
    @staticmethod
    def _find_blobs(mask: np.ndarray, min_area: int, max_area: int) -> List[Dict[str, float]]:
        """Bağlı bileşen etiketleme (3px hücre ızgarası, 8-komşuluk)."""
        ys, xs = np.nonzero(mask)
        if len(xs) == 0:
            return []
        cell = 3
        cy, cx = ys // cell, xs // cell
        keys = cy.astype(np.int64) * 100000 + cx.astype(np.int64)
        uniq, inverse = np.unique(keys, return_inverse=True)
        idx = {int(k): i for i, k in enumerate(uniq)}
        parent = list(range(len(uniq)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for i, k in enumerate(uniq):
            k = int(k)
            r, c = divmod(k, 100000)
            for dr, dc in ((0, 1), (1, -1), (1, 0), (1, 1)):
                j = idx.get((r + dr) * 100000 + (c + dc))
                if j is not None:
                    ra, rb = find(i), find(j)
                    if ra != rb:
                        parent[rb] = ra

        roots = np.array([find(i) for i in range(len(uniq))])[inverse]
        blobs = []
        for root in np.unique(roots):
            sel = roots == root
            area = int(sel.sum())
            if area < min_area or area > max_area:
                continue
            bx, by = xs[sel], ys[sel]
            w = int(bx.max() - bx.min() + 1)
            h = int(by.max() - by.min() + 1)
            aspect = w / max(1, h)
            fill = area / float(w * h)
            if not (0.4 <= aspect <= 2.5) or fill < 0.3:
                continue
            blobs.append({"x": float(bx.mean()), "y": float(by.mean()), "area": area, "w": w, "h": h})
        return blobs

    def scan(
        self,
        map_name: str = "",
        player_pos: str = "",
        player_forward: str = "",
        lang: str = "tr",
        keep_image: bool = False,
    ) -> Dict[str, Any]:
        """Radarı bir kez tarar. Dönüş: {"ok", "time", "enemies": [...]} (asla istisna fırlatmaz)."""
        now = time.time()
        res: Dict[str, Any] = {"ok": False, "time": now, "enemies": []}
        rect = self.get_cs2_client_rect()
        if not rect:
            self.last_error = "CS2 penceresi yok"
            return res
        left, top, cw, ch = rect
        rx, ry, rs = self.radar_geometry(ch, cw)
        pad = rs * 0.04
        mon = {
            "left": int(left + max(0, rx - pad)),
            "top": int(top + max(0, ry - pad)),
            "width": int(min(cw, rs + 2 * pad)),
            "height": int(min(ch, rs + 2 * pad)),
        }
        off_x = rx - max(0, rx - pad)  # crop içindeki radar başlangıcı
        off_y = ry - max(0, ry - pad)
        try:
            sct = self._sct()
            if sct is None:
                self.last_error = "mss yok"
                return res
            img = np.asarray(sct.grab(mon))
        except Exception as e:
            self._reset_sct()
            self.last_error = f"ekran yakalama: {e}"
            return res

        b = img[:, :, 0].astype(np.int16)
        g = img[:, :, 1].astype(np.int16)
        r = img[:, :, 2].astype(np.int16)
        mask = (r >= 150) & (g <= 110) & (b <= 110) & ((r - np.maximum(g, b)) >= 75)

        # Radar karesi dışını ve tam merkezi (kendi oyuncumuz) at
        H, W = mask.shape
        yy, xx = np.mgrid[0:H, 0:W]
        cx_c, cy_c = off_x + rs / 2.0, off_y + rs / 2.0
        dist = np.hypot(xx - cx_c, yy - cy_c)
        mask &= dist <= rs * 0.52
        mask &= dist >= rs * 0.025

        red_px = int(mask.sum())
        # Ekran kızarması (hasar/flash efekti, el sonu ekranı) -> güvenme
        if red_px > (rs * rs) * 0.06:
            self.last_error = "radar bölgesi tamamen kırmızı (efekt)"
            res["ok"] = True
            res["noisy"] = True
            return res

        min_area = max(5, int((rs * 0.012) ** 2))
        max_area = max(min_area + 1, int((rs * 0.11) ** 2))
        blobs = self._find_blobs(mask, min_area, max_area)

        conv = self._convars.get()
        rotate = conv.get("cl_radar_rotate", 1.0) >= 0.5
        try:
            from config import load_config
            zoom_mult = float(load_config().get("radar_zoom_mult", 1.0) or 1.0)
        except Exception:
            zoom_mult = 1.0
        # cl_radar_scale KÜÇÜLDÜKÇE radar uzaklaşır (daha çok harita görünür). Eskiden çarpılıyordu:
        # düşük zoom'da mesafeler olduğundan kısa çıkıyor, uzak düşman "yakın/dibimde" yazılıyordu.
        # Sabit, varsayılan 0.7'de eski kalibrasyonla aynı sonucu verecek şekilde seçildi.
        radar_scale = max(0.2, min(1.3, conv.get("cl_radar_scale", 0.7)))
        units_across = 1024.0 * _map_scale(map_name) * (0.49 / radar_scale) * zoom_mult
        upp = units_across / rs  # birim / piksel
        # Radar oyuncuya ortalı değilse merkez = oyuncu varsayımı yanlış olur: yön/mesafe/konum verilmez
        centered = conv.get("cl_radar_always_centered", 1.0) >= 0.5

        pos = _parse_vec(player_pos)
        fwd = _parse_vec(player_forward)
        yaw = math.atan2(fwd[1], fwd[0]) if fwd and (fwd[0] or fwd[1]) else None

        import cs2_util

        l_key = lang if lang in _DIRS else "tr"
        enemies = []
        for bl in blobs:
            dx_px = bl["x"] - cx_c
            dy_px = bl["y"] - cy_c
            r_frac = math.hypot(dx_px, dy_px) / (rs / 2.0)  # 0 = merkez, 1 = radar kenarı
            dist_u = math.hypot(dx_px, dy_px) * upp
            screen_ang = math.atan2(dx_px, -dy_px)  # 0 = radarda yukarı, saat yönü +

            if rotate:
                rel = screen_ang
                world = (yaw - screen_ang) if yaw is not None else None
            else:
                world = math.pi / 2 - screen_ang  # yukarı = kuzey (+Y)
                rel = (yaw - world) if yaw is not None else None  # saat yönü +

            direction = ""
            if rel is not None and centered:
                sector = int(((math.degrees(rel) % 360) + 22.5) // 45) % 8
                direction = _DIRS[l_key][sector]
            # "Yakın" demek için hem birim mesafesi hem radardaki konumu yakın olmalı (zoom ayarı
            # yanlış okunsa bile radarın yarısından uzaktaki nokta asla "yakın" sayılmaz).
            if not centered:
                d_lbl = ""
            elif dist_u < 350 and r_frac < 0.18:
                d_lbl = _DIST[l_key][0]
            elif dist_u < 900 and r_frac < 0.4:
                d_lbl = _DIST[l_key][1]
            else:
                d_lbl = _DIST[l_key][2]

            loc_en, loc = "", ""
            ex = ey = None
            if pos and world is not None and map_name and centered:
                ex = pos[0] + math.cos(world) * dist_u
                ey = pos[1] + math.sin(world) * dist_u
                loc_en = cs2_util.resolve_cs2_callout(map_name, f"{ex:.1f} {ey:.1f} {pos[2]:.1f}", lang="canon") or ""
                loc = cs2_util.get_localized_callout(loc_en, lang=lang) if loc_en else ""

            enemies.append({
                "loc_en": loc_en,
                "loc": loc,
                "dir": direction,
                "dist_label": d_lbl,
                "dist_units": round(dist_u),
                "world": (round(ex), round(ey)) if ex is not None else None,
                "px": (round(bl["x"] + mon["left"] - left), round(bl["y"] + mon["top"] - top)),
                "area": bl["area"],
            })

        res.update({"ok": True, "enemies": enemies, "radar_px": round(rs), "units_per_px": round(upp, 2)})
        if keep_image:
            res["_img"] = img
            res["_center"] = (cx_c, cy_c, rs)
            res["_mask"] = mask
        self.last_error = ""
        with self._lock:
            self.last_result = {k: v for k, v in res.items() if not k.startswith("_")}
        return res

    def save_debug_snapshot(self, path: str, **kw) -> Dict[str, Any]:
        """Radar kırpıntısını, tahmini merkez/kare ve bulunan düşmanlarla PNG olarak kaydeder."""
        res = self.scan(keep_image=True, **kw)
        img = res.pop("_img", None)
        center = res.pop("_center", None)
        mask = res.pop("_mask", None)
        if img is None:
            return {"saved": False, "error": self.last_error, **res}
        from PIL import Image, ImageDraw
        rgb = img[:, :, :3][:, :, ::-1].copy()
        if mask is not None:
            rgb[mask] = (0, 255, 0)
        im = Image.fromarray(rgb)
        d = ImageDraw.Draw(im)
        if center:
            cx, cy, rs = center
            d.rectangle([cx - rs / 2, cy - rs / 2, cx + rs / 2, cy + rs / 2], outline=(255, 255, 0))
            d.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], outline=(0, 200, 255), width=2)
        im = im.resize((im.width * 2, im.height * 2))
        im.save(path)
        return {"saved": True, "path": path, **res}


# Singleton
radar_scanner = CS2RadarScanner()
