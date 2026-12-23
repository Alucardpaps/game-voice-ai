"""Hangi yerel model çalışsın? Seçilen model ekran kartına sığmıyorsa hafif olana düşer, oyun donmaz.

Yalnızca Ollama + NVIDIA ekran kartında karar verir; ölçülemeyen her durumda seçilen modele dokunmaz.
Maç sırasında bir kez hafife düşüldüyse maç boyunca öyle kalır (ikide bir model değiştirmek asıl takılmayı yaratır).
"""
from __future__ import annotations

import subprocess
import threading
import time
from typing import Any, Dict, List, Optional

RECOMMENDED = "gemma4:e4b"
LIGHT = ("gemma3:4b", "gemma4:e2b", "qwen3.5:4b", "gemma3:1b")
NEED_MB = {"gemma4:e4b": 4600, "gemma3:4b": 3760, "gemma3:12b": 8900}   # 2048 bağlamla ölçülen ekran kartı belleği
MARGIN_MB = 700      # oyunun doku yüklemesine pay
PRESSURE_MB = 350    # model yüklüyken boş bellek bunun altına inerse sıkışıyor demektir
RECHECK = 120.0

_lock = threading.Lock()
_choice: Dict[str, Any] = {}


def free_vram_mb() -> Optional[int]:
    """Boş ekran kartı belleği; NVIDIA değilse/ölçülemezse None."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                             timeout=3, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return max(int(x) for x in out.stdout.split())
    except Exception:
        return None


def _names(root: str, path: str) -> Dict[str, int]:
    import requests
    r = requests.get(root + path, timeout=2)
    r.raise_for_status()
    return {m["name"]: int(m.get("size") or 0) for m in r.json().get("models", [])}


def need_mb(model: str, size: int = 0) -> int:
    return NEED_MB.get(model) or int(size / 1e6 * 1.1)


def decide(model: str, installed: Dict[str, int], loaded: List[str], free: Optional[int], in_game: bool, current: str = "") -> str:
    if free is None or model not in installed:
        return model
    need = need_mb(model, installed[model])
    light = next((m for m in LIGHT if m in installed and m != model and need_mb(m, installed[m]) < need), "")
    if not light:
        return model
    if in_game and current == light:
        return light
    if model in loaded:
        return light if in_game and free < PRESSURE_MB else model
    if light in loaded:
        free += need_mb(light, installed[light])   # hafif model çıkınca boşalacak yer
    return model if free >= need + MARGIN_MB else light


def active(cfg: Dict[str, Any], root: str, in_game: bool = False) -> str:
    """Bu istekte kullanılacak model adı (karar 2 dk saklanır)."""
    model = (cfg.get("local_ai_model") or "").strip()
    if not model or not cfg.get("local_ai_auto_light", True) or (cfg.get("local_ai_device") or "gpu").lower() == "cpu":
        return model
    with _lock:
        now = time.monotonic()
        if _choice.get("for") == (root, model) and now - _choice["at"] < RECHECK:
            return _choice["use"]
        before = _choice.get("use", "") if _choice.get("for") == (root, model) else ""
        try:
            use = decide(model, _names(root, "/api/tags"), list(_names(root, "/api/ps")), free_vram_mb(), in_game, before)
        except Exception:
            use = model   # Ollama değil ya da kapalı
        _choice.update({"for": (root, model), "at": now, "use": use})
    if before and before != use:
        print(f"[*] Yerel model: {before} -> {use}")
        _unload(root, before)
    elif use != model and not before:
        print(f"[*] Ekran kartında yer az: {model} yerine {use} kullanılıyor")
    return use


def _unload(root: str, model: str) -> None:
    import requests
    try:
        requests.post(root + "/api/generate", json={"model": model, "keep_alive": 0}, timeout=5)
    except Exception:
        pass


def in_use(root: str) -> str:
    """Bu sunucuda son seçilen model (başka sunucu için verilmiş karar sayılmaz)."""
    return _choice.get("use", "") if (_choice.get("for") or ("",))[0] == root else ""
