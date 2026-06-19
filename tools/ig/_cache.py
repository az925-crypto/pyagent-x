"""Lightweight disk cache for IG read operations (profile/followers/following).

Keyed by a stable string; entries expire after a TTL (env IG_CACHE_TTL, default
3600s). Cache lives under ~/.cache/agent-x/ig/. Set IG_CACHE_TTL=0 to disable.
"""
import os
import json
import time
import hashlib
from pathlib import Path


def _cache_dir() -> Path:
    base = os.environ.get("XDG_CACHE_HOME") or os.path.join(Path.home(), ".cache")
    return Path(base) / "agent-x" / "ig"


def default_ttl() -> int:
    try:
        return int(os.environ.get("IG_CACHE_TTL", "3600"))
    except ValueError:
        return 3600


def _key_path(key: str) -> Path:
    h = hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]
    return _cache_dir() / f"{h}.json"


def cache_get(key: str, ttl: int | None = None):
    if ttl is None:
        ttl = default_ttl()
    if ttl <= 0:
        return None
    path = _key_path(key)
    try:
        if time.time() - path.stat().st_mtime > ttl:
            return None
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, OSError, json.JSONDecodeError):
        return None


def cache_set(key: str, data) -> None:
    if default_ttl() <= 0:
        return
    try:
        d = _cache_dir()
        d.mkdir(parents=True, exist_ok=True)
        with open(_key_path(key), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
    except OSError:
        pass
