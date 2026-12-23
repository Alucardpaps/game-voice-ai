"""Oyuncu adını tek biçime getirir: aynı kişi sohbet satırında ve oyun verisinde (GSI) farklı yazılıyor."""
from __future__ import annotations

import re
from functools import lru_cache

_INVISIBLE = re.compile(r"[\u2000-\u200f\u2028-\u202f\u205f-\u206f\ufeff\ufffd\x00-\x1f]")
_TAGS = re.compile(r"\[[^\]]*\]|\([^)]*\)|\*[^*]*\*")


def clean(name: str) -> str:
    """Görünmez karakter, [klan], (etiket) ve @konum eki olmadan ad. Geriye bir şey kalmıyorsa adın kendisi."""
    raw = " ".join(_INVISIBLE.sub("", name or "").split())
    s = re.split(r"[@\ufe6b\uff20]", _TAGS.sub("", raw).replace("?", ""), maxsplit=1)[0]
    return " ".join(s.split()) or raw


@lru_cache(maxsize=4096)
def key(name: str) -> str:
    """Karşılaştırma anahtarı. İ/I/ı/i aynı sayılır ("IŞIK" = "ışık", "İlker" = "ilker")."""
    return clean(name).replace("İ", "i").replace("I", "i").lower().replace("ı", "i")


def core(name: str) -> str:
    """Yalnızca harf/rakam: "alucard ツ" ile "alucard" aynı kişi, "al" ile "alucard" değil."""
    k = key(name)
    return re.sub(r"[^a-z0-9çğöşüа-яё]", "", k) or k
