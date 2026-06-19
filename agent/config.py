"""Persistent configuration & credential store (OpenCode-style).

Layout:
  ~/.config/agent-x/config.json     — non-secret: provider choice + model per provider
  ~/.local/share/agent-x/auth.json  — secrets: API keys, IG credentials, GitHub token (chmod 600)

`load_into_env()` injects stored values into os.environ WITHOUT overriding anything
already set by the real environment or a project .env, so explicit env vars always win.
The rest of the codebase keeps reading from os.environ unchanged.
"""
import os
import json
import stat
import time
from pathlib import Path


def _config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or os.path.join(Path.home(), ".config")
    return Path(base) / "agent-x"


def _data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(Path.home(), ".local", "share")
    return Path(base) / "agent-x"


CONFIG_FILE = _config_dir() / "config.json"
AUTH_FILE = _data_dir() / "auth.json"

# provider -> (model env var, api key env var, default model)
PROVIDERS = {
    "gemini": ("GEMINI_MODEL", "GEMINI_API_KEY", "gemini-2.5-flash"),
    "openrouter": ("OPENROUTER_MODEL", "OPENROUTER_API_KEY", "opencode/big-pickle"),
    "zen": ("ZEN_MODEL", "ZEN_API_KEY", "big-pickle"),
}


def _read_json(path: Path) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return {}


def _write_json(path: Path, data: dict, secret: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)
    if secret:
        try:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)  # 0600
        except OSError:
            pass


def read_config() -> dict:
    return _read_json(CONFIG_FILE)


def read_auth() -> dict:
    return _read_json(AUTH_FILE)


def write_config(cfg: dict) -> None:
    _write_json(CONFIG_FILE, cfg)


def write_auth(auth: dict) -> None:
    _write_json(AUTH_FILE, auth, secret=True)


def default_model(provider: str) -> str:
    return PROVIDERS.get(provider, PROVIDERS["gemini"])[2]


def save_provider(provider: str, api_key: str | None = None, model: str | None = None) -> None:
    """Persist provider selection + model to config.json, key to auth.json."""
    cfg = read_config()
    cfg["provider"] = provider
    models = cfg.get("models")
    if not isinstance(models, dict):
        models = {}
    models[provider] = model or models.get(provider) or default_model(provider)
    cfg["models"] = models
    write_config(cfg)

    if api_key is not None:
        auth = read_auth()
        entry = auth.get(provider)
        if not isinstance(entry, dict):
            entry = {}
        entry["api_key"] = api_key
        auth[provider] = entry
        write_auth(auth)


def set_active_model(provider: str, model: str) -> None:
    cfg = read_config()
    models = cfg.get("models")
    if not isinstance(models, dict):
        models = {}
    models[provider] = model
    cfg["models"] = models
    cfg.setdefault("provider", provider)
    write_config(cfg)


def save_instagram(username: str = "", password: str = "", sessionid: str = "") -> None:
    auth = read_auth()
    ig = {}
    if username:
        ig["username"] = username
    if password:
        ig["password"] = password
    if sessionid:
        ig["sessionid"] = sessionid
    if ig:
        auth["instagram"] = ig
        write_auth(auth)


def save_github(token: str) -> None:
    if not token:
        return
    auth = read_auth()
    auth["github"] = {"token": token}
    write_auth(auth)


def get_api_key(provider: str) -> str:
    entry = read_auth().get(provider)
    if isinstance(entry, dict):
        return entry.get("api_key", "") or ""
    return ""


def mask_key(key: str) -> str:
    if not key:
        return ""
    if len(key) <= 8:
        return "*" * len(key)
    return f"{key[:4]}…{key[-4:]}"


def save_connection_status(provider: str, model: str, ok: bool) -> None:
    """Persist the result of the last connection test for banner display."""
    cfg = read_config()
    cfg["status"] = {
        "provider": provider,
        "model": model,
        "ok": bool(ok),
        "checked_at": int(time.time()),
    }
    write_config(cfg)


def get_connection_status() -> dict:
    st = read_config().get("status")
    return st if isinstance(st, dict) else {}


def list_providers() -> list[dict]:
    """List providers that have a stored API key, with masked key + model."""
    auth = read_auth()
    cfg = read_config()
    models = cfg.get("models") if isinstance(cfg.get("models"), dict) else {}
    active = cfg.get("provider")
    out = []
    for prov in PROVIDERS:
        entry = auth.get(prov)
        key = entry.get("api_key", "") if isinstance(entry, dict) else ""
        if key:
            out.append({
                "provider": prov,
                "model": models.get(prov) or default_model(prov),
                "key_masked": mask_key(key),
                "active": prov == active,
            })
    return out


def logout(provider: str) -> bool:
    """Remove a provider's stored credentials. Returns True if something was removed."""
    auth = read_auth()
    if provider not in auth:
        return False
    del auth[provider]
    write_auth(auth)
    cfg = read_config()
    if cfg.get("provider") == provider:
        cfg.pop("provider", None)
        cfg.pop("status", None)
        write_config(cfg)
    return True


def is_configured() -> bool:
    """True if there's a selected provider with an API key available
    (either in the stored auth file or the live environment)."""
    cfg = read_config()
    provider = cfg.get("provider") or os.environ.get("AI_PROVIDER", "gemini")
    _, key_var, _ = PROVIDERS.get(provider, PROVIDERS["gemini"])
    return bool(os.environ.get(key_var) or get_api_key(provider))


def _setenv(name: str, value) -> None:
    """Set env var only if not already present (env/.env take precedence)."""
    if value and not os.environ.get(name):
        os.environ[name] = str(value)


def load_into_env() -> None:
    """Inject stored config + credentials into os.environ without overriding
    anything already set. Safe to call at every startup."""
    cfg = read_config()
    auth = read_auth()

    provider = cfg.get("provider")
    _setenv("AI_PROVIDER", provider)

    models = cfg.get("models") if isinstance(cfg.get("models"), dict) else {}
    for prov, (model_var, key_var, _) in PROVIDERS.items():
        _setenv(model_var, models.get(prov))
        entry = auth.get(prov)
        if isinstance(entry, dict):
            _setenv(key_var, entry.get("api_key"))

    ig = auth.get("instagram")
    if isinstance(ig, dict):
        _setenv("IG_USERNAME", ig.get("username"))
        _setenv("IG_PASSWORD", ig.get("password"))
        _setenv("IG_SESSIONID", ig.get("sessionid"))

    gh = auth.get("github")
    if isinstance(gh, dict):
        _setenv("GITHUB_TOKEN", gh.get("token"))
