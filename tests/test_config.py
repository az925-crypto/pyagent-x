import os
import importlib
import stat

import pytest


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    """Fresh config module pointed at a temp XDG home, with a clean env."""
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    for var in ("AI_PROVIDER", "GEMINI_API_KEY", "GEMINI_MODEL",
                "OPENROUTER_API_KEY", "OPENROUTER_MODEL",
                "ZEN_API_KEY", "ZEN_MODEL",
                "IG_USERNAME", "IG_PASSWORD", "IG_SESSIONID", "GITHUB_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    import agent.config as c
    importlib.reload(c)
    return c


def test_not_configured_by_default(cfg):
    assert cfg.is_configured() is False


def test_save_and_is_configured(cfg):
    cfg.save_provider("gemini", api_key="k-123", model="gemini-2.5-flash")
    assert cfg.is_configured() is True
    assert cfg.get_api_key("gemini") == "k-123"


def test_save_provider_persists_model(cfg):
    cfg.save_provider("openrouter", api_key="sk-x", model="vendor/model")
    conf = cfg.read_config()
    assert conf["provider"] == "openrouter"
    assert conf["models"]["openrouter"] == "vendor/model"


def test_default_model_fallback(cfg):
    cfg.save_provider("zen", api_key="z-1")
    assert cfg.read_config()["models"]["zen"] == cfg.default_model("zen")


def test_load_into_env_injects(cfg):
    cfg.save_provider("openrouter", api_key="sk-abc", model="a/b")
    cfg.save_instagram(sessionid="sid-1")
    cfg.save_github("ghp_1")
    cfg.load_into_env()
    assert os.environ["AI_PROVIDER"] == "openrouter"
    assert os.environ["OPENROUTER_API_KEY"] == "sk-abc"
    assert os.environ["OPENROUTER_MODEL"] == "a/b"
    assert os.environ["IG_SESSIONID"] == "sid-1"
    assert os.environ["GITHUB_TOKEN"] == "ghp_1"


def test_load_into_env_does_not_override(cfg, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    cfg.save_provider("zen", api_key="z-1")
    cfg.load_into_env()
    # explicit env wins over stored config
    assert os.environ["AI_PROVIDER"] == "gemini"


def test_set_active_model(cfg):
    cfg.save_provider("gemini", api_key="k", model="m1")
    cfg.set_active_model("gemini", "m2")
    assert cfg.read_config()["models"]["gemini"] == "m2"


def test_auth_file_permissions(cfg):
    cfg.save_provider("gemini", api_key="secret")
    mode = stat.S_IMODE(os.stat(cfg.AUTH_FILE).st_mode)
    assert mode == 0o600
