"""Interactive first-run setup wizard (OpenCode-style).

Flow: dependency check -> pick provider -> enter API key -> pick model
(live list from provider) -> test connection -> optional IG creds -> persist.

Uses synchronous httpx so it can run before/outside the asyncio loop.
"""
import sys
import subprocess
import importlib.util

import httpx
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box
from prompt_toolkit import prompt as pt_prompt

from . import config as cfg

# import name -> pip/distribution name (for the dependency check)
REQUIRED_MODULES = {
    "flask": "flask",
    "httpx": "httpx",
    "rich": "rich",
    "prompt_toolkit": "prompt-toolkit",
    "instagrapi": "instagrapi",
    "dotenv": "python-dotenv",
}

PROVIDER_LABELS = {
    "gemini": "Google Gemini",
    "openrouter": "OpenRouter",
    "zen": "OpenCode Zen",
}

KEY_HINTS = {
    "gemini": "https://aistudio.google.com/apikey",
    "openrouter": "https://openrouter.ai/keys",
    "zen": "https://opencode.ai/auth",
}


# ── Dependency check ────────────────────────────────────────────────────────
def missing_dependencies() -> list[str]:
    missing = []
    for mod, dist in REQUIRED_MODULES.items():
        if importlib.util.find_spec(mod) is None:
            missing.append(dist)
    return missing


def ensure_dependencies(console: Console) -> None:
    missing = missing_dependencies()
    if not missing:
        return
    console.print(Panel(
        "Dependency berikut belum terpasang:\n  " + "\n  ".join(missing),
        title="[yellow]Dependency hilang[/yellow]", box=box.ROUNDED, border_style="yellow",
    ))
    ans = pt_prompt("Install sekarang via pip install -r requirements.txt? (Y/n): ").strip().lower()
    if ans in ("", "y", "yes"):
        console.print("[cyan]Menjalankan pip install...[/cyan]")
        try:
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
                check=True,
            )
            console.print("[green]Dependency terpasang.[/green]")
        except subprocess.CalledProcessError as e:
            console.print(f"[red]pip install gagal ({e.returncode}). Pasang manual lalu jalankan ulang.[/red]")
    else:
        console.print("[dim]Lewati install. Beberapa fitur mungkin tidak jalan.[/dim]")


# ── Provider model listing / key test ───────────────────────────────────────
def fetch_models(provider: str, api_key: str) -> list[str]:
    """Return available model ids for a provider. Empty list on failure."""
    try:
        with httpx.Client(timeout=20) as client:
            if provider == "gemini":
                r = client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    params={"key": api_key},
                )
                r.raise_for_status()
                out = []
                for m in r.json().get("models", []):
                    if "generateContent" in (m.get("supportedGenerationMethods") or []):
                        out.append(m.get("name", "").replace("models/", ""))
                return [m for m in out if m]
            else:
                base = "https://openrouter.ai/api/v1" if provider == "openrouter" else "https://opencode.ai/zen/v1"
                r = client.get(
                    f"{base}/models",
                    headers={"Authorization": f"Bearer {api_key}"},
                )
                r.raise_for_status()
                data = r.json().get("data", [])
                return [m.get("id", "") for m in data if m.get("id")]
    except Exception:
        return []


_CATALOG: dict | None = None


def fetch_catalog() -> dict:
    """Fetch models.dev catalog → flat dict[model_id] = {context, input, output}.
    Cached per process; best-effort (empty on failure)."""
    global _CATALOG
    if _CATALOG is not None:
        return _CATALOG
    flat: dict = {}
    try:
        with httpx.Client(timeout=20) as client:
            r = client.get("https://models.dev/api.json")
            r.raise_for_status()
            raw = r.json()
        for _prov_id, prov in (raw or {}).items():
            for mid, m in ((prov or {}).get("models") or {}).items():
                cost = m.get("cost") or {}
                limit = m.get("limit") or {}
                flat[mid] = {
                    "context": limit.get("context"),
                    "input": cost.get("input"),
                    "output": cost.get("output"),
                }
    except Exception:
        flat = {}
    _CATALOG = flat
    return _CATALOG


def model_annotation(model_id: str, catalog: dict) -> str:
    """Return a dim '(ctx 1000k, $0.3/2.5 per Mtok)' suffix for a model id."""
    info = catalog.get(model_id) or catalog.get(model_id.split("/")[-1])
    if not info:
        return ""
    bits = []
    ctx = info.get("context")
    if ctx:
        bits.append(f"ctx {ctx // 1000}k" if ctx >= 1000 else f"ctx {ctx}")
    inp, out = info.get("input"), info.get("output")
    if inp is not None and out is not None:
        bits.append(f"${inp}/{out} per Mtok")
    return f"  [dim]({', '.join(bits)})[/dim]" if bits else ""


def test_key(provider: str, api_key: str) -> tuple[bool, str]:
    """Validate a key by hitting the provider's models endpoint."""
    try:
        with httpx.Client(timeout=20) as client:
            if provider == "gemini":
                r = client.get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    params={"key": api_key},
                )
            else:
                base = "https://openrouter.ai/api/v1" if provider == "openrouter" else "https://opencode.ai/zen/v1"
                r = client.get(f"{base}/models", headers={"Authorization": f"Bearer {api_key}"})
            if r.is_success:
                return True, "ok"
            return False, f"HTTP {r.status_code}: {r.text[:120]}"
    except Exception as e:
        return False, str(e)


# ── Small interactive helpers ───────────────────────────────────────────────
def _choose(console: Console, title: str, options: list[tuple[str, str]]) -> str:
    """Render a numbered menu and return the chosen key. options = [(key, label)]."""
    table = Table(box=box.ROUNDED, title=title, show_header=False)
    table.add_column("#", style="cyan", justify="right")
    table.add_column("Option", style="white")
    for i, (_, label) in enumerate(options, 1):
        table.add_row(str(i), label)
    console.print(table)
    while True:
        ans = pt_prompt("Pilih nomor: ").strip()
        if ans.isdigit() and 1 <= int(ans) <= len(options):
            return options[int(ans) - 1][0]
        console.print("[red]Input tidak valid.[/red]")


def _pick_model(console: Console, provider: str, api_key: str) -> str:
    console.print("[cyan]Mengambil daftar model dari provider...[/cyan]")
    models = fetch_models(provider, api_key)
    default = cfg.default_model(provider)

    if not models:
        console.print("[yellow]Gagal mengambil daftar model (atau kosong). Ketik manual.[/yellow]")
        ans = pt_prompt(f"Model id [{default}]: ").strip()
        return ans or default

    # Large lists (OpenRouter): let the user filter first.
    if len(models) > 40:
        console.print(f"[dim]{len(models)} model tersedia. Ketik kata kunci untuk memfilter (kosong = teratas).[/dim]")
        term = pt_prompt("Filter: ").strip().lower()
        if term:
            filtered = [m for m in models if term in m.lower()]
            models = filtered or models
        models = models[:40]

    catalog = fetch_catalog()
    options = []
    for m in models:
        label = m + ("  [dim](default)[/dim]" if m == default else "") + model_annotation(m, catalog)
        options.append((m, label))
    options.append(("__manual__", "Ketik manual"))
    choice = _choose(console, "Pilih model", options)
    if choice == "__manual__":
        ans = pt_prompt(f"Model id [{default}]: ").strip()
        return ans or default
    return choice


# ── Main wizard ─────────────────────────────────────────────────────────────
def run_setup(console: Console, install_deps: bool = True) -> bool:
    """Run the full interactive setup. Returns True if a provider was configured."""
    console.print(Panel(
        "Selamat datang di [bold]OSINT Agent-X[/bold] setup.\n"
        "Konfigurasi disimpan di ~/.config/agent-x/ dan ~/.local/share/agent-x/.",
        title="[bold cyan]Setup[/bold cyan]", box=box.DOUBLE, border_style="cyan",
    ))

    if install_deps:
        ensure_dependencies(console)

    # 1. provider
    provider = _choose(
        console, "Pilih AI provider",
        [(k, PROVIDER_LABELS[k]) for k in ("gemini", "openrouter", "zen")],
    )

    # 2. api key (with validation loop)
    key_ok = False
    while True:
        console.print(f"[dim]Dapatkan API key di: {KEY_HINTS[provider]}[/dim]")
        api_key = pt_prompt(f"{PROVIDER_LABELS[provider]} API key: ", is_password=True).strip()
        if not api_key:
            console.print("[red]API key wajib diisi.[/red]")
            continue
        console.print("[cyan]Memvalidasi key...[/cyan]")
        key_ok, msg = test_key(provider, api_key)
        if key_ok:
            console.print("[green]Key valid.[/green]")
            break
        console.print(f"[red]Key gagal divalidasi: {msg}[/red]")
        retry = pt_prompt("Coba key lain? (Y/n): ").strip().lower()
        if retry in ("n", "no"):
            break  # simpan apa adanya, biar user perbaiki nanti

    # 3. model
    model = _pick_model(console, provider, api_key)

    # 4. persist provider config + connection status
    cfg.save_provider(provider, api_key=api_key, model=model)
    cfg.save_connection_status(provider, model, key_ok)
    cfg.load_into_env()

    # 5. optional Instagram credentials
    console.print()
    if pt_prompt("Set kredensial Instagram sekarang? (y/N): ").strip().lower() in ("y", "yes"):
        method = _choose(
            console, "Metode login Instagram",
            [("userpass", "Username + Password"), ("session", "Session ID (dari cookie browser)")],
        )
        if method == "session":
            sid = pt_prompt("IG sessionid: ", is_password=True).strip()
            cfg.save_instagram(sessionid=sid)
        else:
            user = pt_prompt("IG username: ").strip()
            pw = pt_prompt("IG password: ", is_password=True).strip()
            cfg.save_instagram(username=user, password=pw)
        cfg.load_into_env()

    console.print(Panel(
        f"Provider : [bold]{PROVIDER_LABELS[provider]}[/bold]\n"
        f"Model    : [bold]{model}[/bold]\n\n"
        "Selesai. Gunakan perintah [cyan]model[/cyan] untuk ganti model, "
        "[cyan]provider[/cyan] untuk ganti provider, [cyan]setup[/cyan] untuk ulang.",
        title="[green]Konfigurasi tersimpan[/green]", box=box.ROUNDED, border_style="green",
    ))
    return True
