import importlib

import pytest


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.delenv("IG_CACHE_TTL", raising=False)
    import tools.ig._cache as c
    importlib.reload(c)
    return c


def test_miss_then_hit(cache):
    assert cache.cache_get("k1") is None
    cache.cache_set("k1", {"v": 1})
    assert cache.cache_get("k1") == {"v": 1}


def test_ttl_zero_disables(cache, monkeypatch):
    cache.cache_set("k2", {"v": 2})
    assert cache.cache_get("k2", ttl=0) is None


def test_expired_entry(cache):
    cache.cache_set("k3", {"v": 3})
    # negative effective ttl => treated as expired
    assert cache.cache_get("k3", ttl=-1) is None


def test_disabled_via_env(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache2"))
    monkeypatch.setenv("IG_CACHE_TTL", "0")
    import tools.ig._cache as c
    importlib.reload(c)
    c.cache_set("k4", {"v": 4})
    assert c.cache_get("k4") is None
