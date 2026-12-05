"""İnternet meme ses kütüphanesi: indirilmiş .mp3 klipleri, canlı arama, indirme ve doğrulama."""
from __future__ import annotations

import html
import io
import json
import random
import re
import threading
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import soundfile as sf

from paths import app_dir, resource_dir

_LOCK = threading.RLock()
_SEARCH_PAT = re.compile(
    r"onclick=\"play\('(/media/sounds/[^']+)'.*?class=\"instant-link[^\"]*\">([^<]+)<",
    re.S,
)
_TR_TRANS = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")


def _norm(text: str) -> str:
    return " ".join((text or "").translate(_TR_TRANS).lower().split())


def _slugify(text: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", _norm(text)).strip("_")
    return s[:48] or "meme"


def bundled_dir() -> Path:
    return resource_dir() / "meme_sounds"


def user_dir() -> Path:
    d = app_dir() / "meme_sounds"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _read_manifest(folder: Path) -> List[Dict[str, Any]]:
    mf = folder / "manifest.json"
    if not mf.exists():
        return []
    try:
        raw = json.loads(mf.read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            return []
        out = []
        for item in raw:
            if not isinstance(item, dict) or not item.get("id") or not item.get("file"):
                continue
            fpath = folder / item["file"]
            if fpath.exists():
                out.append({**item, "_path": fpath})
        return out
    except Exception:
        return []


def list_memes(category: str = "") -> List[Dict[str, Any]]:
    """Yerelde hazır (indirilmiş) tüm meme seslerini döndürür."""
    with _LOCK:
        by_id: Dict[str, Dict[str, Any]] = {}
        for folder in (bundled_dir(), user_dir()):
            for item in _read_manifest(folder):
                by_id[item["id"]] = item
        cat = (category or "").strip().lower()
        res: List[Dict[str, Any]] = []
        for item in by_id.values():
            if cat and (item.get("category") or "").lower() != cat:
                continue
            pub = {k: v for k, v in item.items() if k != "_path"}
            pub["audio_url"] = f"/api/memes/file/{urllib.parse.quote(item['id'])}"
            res.append(pub)
        return res


def get_meme_path(meme_id: str) -> Optional[Path]:
    with _LOCK:
        for folder in (user_dir(), bundled_dir()):
            for item in _read_manifest(folder):
                if item["id"] == meme_id:
                    return item["_path"]
    return None


def find_meme(query_or_id: str) -> Optional[Dict[str, Any]]:
    """ID, anahtar kelime veya persona adına göre yerel meme seçer."""
    q = _norm(query_or_id)
    if not q:
        return None
    items = list_memes()
    # 1) Birebir id eşleşmesi
    for it in items:
        if _norm(it["id"]) == q:
            return it
    # 2) Persona meme eşleşmesi
    try:
        from personas import EXTENDED_PERSONAS, resolve_alias
        pid = resolve_alias(query_or_id) or q
        mids = (EXTENDED_PERSONAS.get(pid) or {}).get("meme_ids") or []
        cands = [it for it in items if it["id"] in mids]
        if cands:
            return random.choice(cands)
    except Exception:
        pass
    # 3) Başlık / etiket eşleşmesi
    matches = []
    for it in items:
        hay = " ".join([it.get("id", ""), it.get("title", ""), *(it.get("tags") or [])])
        hn = _norm(hay)
        if q in hn or all(w in hn for w in q.split() if len(w) >= 2):
            matches.append(it)
    return random.choice(matches) if matches else None


def load_audio(meme_id: str, max_seconds: float = 12.0) -> Optional[Tuple[np.ndarray, int, Dict[str, Any]]]:
    """Meme ses dosyasını okur, yüksekliği dengeler ve çok uzunsa yumuşak kısaltır."""
    path = get_meme_path(meme_id)
    if not path or not path.exists():
        return None
    meta = next((m for m in list_memes() if m["id"] == meme_id), {"id": meme_id, "title": meme_id, "text": meme_id})
    data, sr = sf.read(str(path), dtype="float32")
    if data.ndim > 1:
        data = np.mean(data, axis=1)
    max_samples = int(max_seconds * sr)
    if max_seconds > 0 and len(data) > max_samples:
        data = data[:max_samples].copy()
        fade = min(int(0.35 * sr), len(data) // 4)
        if fade > 0:
            data[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)
    peak = float(np.max(np.abs(data))) if len(data) else 0.0
    if peak > 0:
        data = data * (0.82 / peak)
    return data, int(sr), meta


def search_online(query: str, limit: int = 12) -> List[Dict[str, Any]]:
    """MyInstants üzerinde internet meme sesi arar (boş sorguda Türkiye trendleri)."""
    import requests
    q = (query or "").strip()
    if not q or q.lower() in ("tr", "trend", "popüler"):
        url = "https://www.myinstants.com/en/index/tr/"
    else:
        url = f"https://www.myinstants.com/en/search/?name={urllib.parse.quote(q)}"
    r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    if r.status_code == 404:
        return []
    r.raise_for_status()
    local_urls = {m.get("source_url") for m in list_memes()}
    out: List[Dict[str, Any]] = []
    seen = set()
    for rel_path, raw_title in _SEARCH_PAT.findall(r.text):
        full_url = f"https://www.myinstants.com{rel_path}"
        if full_url in seen:
            continue
        seen.add(full_url)
        title = " ".join(html.unescape(raw_title).split())
        out.append({
            "title": title,
            "url": full_url,
            "slug": _slugify(title),
            "downloaded": full_url in local_urls,
        })
        if len(out) >= limit:
            break
    return out


def download_meme(url: str, title: str = "", category: str = "downloaded",
                  tags: Optional[List[str]] = None) -> Dict[str, Any]:
    """İnternetten meme sesini indirir, soundfile ile doğrular ve yerel kütüphaneye kaydeder."""
    import requests
    clean_url = (url or "").strip()
    if not clean_url.startswith(("https://", "http://")):
        raise ValueError("Geçersiz ses adresi")
    if clean_url.startswith("/media/sounds/"):
        clean_url = "https://www.myinstants.com" + clean_url
    parsed = urllib.parse.urlparse(clean_url)
    if parsed.netloc not in ("www.myinstants.com", "myinstants.com") or not parsed.path.startswith("/media/sounds/"):
        raise ValueError("Yalnızca doğrulanmış MyInstants ses adresleri indirilebilir")

    r = requests.get(clean_url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    r.raise_for_status()
    raw = r.content
    if len(raw) < 400 or len(raw) > 5 * 1024 * 1024 or b"<html" in raw[:200].lower():
        raise ValueError("İndirilen dosya geçerli ses değil")
    info = sf.info(io.BytesIO(raw))
    if info.duration < 0.08 or info.duration > 60.0:
        raise ValueError(f"Ses süresi uygun değil ({info.duration:.1f} sn)")

    label = (title or Path(parsed.path).stem.replace("-", " ")).strip()[:80]
    meme_id = _slugify(label)
    ext = Path(parsed.path).suffix.lower()
    if ext not in (".mp3", ".wav", ".ogg"):
        ext = ".mp3"
    filename = f"{meme_id}{ext}"

    with _LOCK:
        udir = user_dir()
        udir.mkdir(parents=True, exist_ok=True)
        existing = _read_manifest(udir)
        # Çakışan id varsa benzersiz yap (aynı URL ise güncelle)
        same_url = next((x for x in existing if x.get("source_url") == clean_url), None)
        if same_url:
            meme_id = same_url["id"]
            filename = same_url["file"]
        elif any(x["id"] == meme_id for x in existing) or (bundled_dir() / filename).exists():
            meme_id = f"{meme_id}_{abs(hash(clean_url)) % 10000}"
            filename = f"{meme_id}{ext}"

        dest = udir / filename
        tmp = dest.with_suffix(ext + ".tmp")
        tmp.write_bytes(raw)
        tmp.replace(dest)

        entry = {
            "id": meme_id,
            "title": label,
            "category": category or "downloaded",
            "tags": list(tags or [w for w in _norm(label).split() if len(w) >= 2]),
            "file": filename,
            "duration": round(info.duration, 2),
            "text": label,
            "source_url": clean_url,
        }
        clean_manifest = [{k: v for k, v in x.items() if k != "_path"} for x in existing if x["id"] != meme_id]
        clean_manifest.append(entry)
        mf = udir / "manifest.json"
        mf_tmp = mf.with_suffix(".tmp")
        mf_tmp.write_text(json.dumps(clean_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        mf_tmp.replace(mf)

    return {**entry, "audio_url": f"/api/memes/file/{urllib.parse.quote(meme_id)}"}
