import os
import sys
import json
import asyncio
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.layout import Layout
from rich.text import Text
from rich import box
from prompt_toolkit import PromptSession
from prompt_toolkit.history import InMemoryHistory
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.key_binding import KeyBindings

from agent.provider import create_provider, get_model, get_provider_info, recreate_provider
from agent.shared import analyze_with_ai_stream
from agent import config as agent_config
from tools.orchestrator import run_ig, run_sherlock, run_scan, run_ig_followers, run_ig_following, run_ig_media, run_ig_download

console = Console()
COMMANDS = ["ig", "similar", "scan", "followers", "following", "media", "download", "chat",
            "model", "provider", "setup", "auth", "igstatus", "export", "reconnect",
            "help", "clear", "exit"]

_ai = None
_chat_agent = None
_invest_findings = []
_invest_entities = 0
_invest_depth = 2
_last_result = None


def get_ai():
    global _ai
    if _ai is None:
        _ai = create_provider()
    return _ai


def print_banner():
    banner = """
  █████╗  ██████╗ ███████╗███╗   ██╗████████╗    ██╗  ██╗
 ██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝    ╚██╗██╔╝
 ███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║        ╚███╔╝
 ██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║        ██╔██╗
 ██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║       ██╔╝ ██╗
 ╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝       ╚═╝  ╚═╝
  Tools OSINT AI Base — Author: zaaam
"""
    console.print(f"[bold blue]{banner}[/bold blue]")


def show_help():
    table = Table(box=box.ROUNDED, title="Commands")
    table.add_column("Command", style="cyan")
    table.add_column("Description", style="white")
    cmds = [
        ("ig <user>", "Instagram profile + AI analysis"),
        ("similar <user>", "Cross-platform username search"),
        ("scan <target>", "DNS/GeoIP + AI analysis"),
        ("followers <user>", "Instagram followers list"),
        ("following <user>", "Instagram following list"),
        ("media <user> [n] [likers]", "Instagram posts + comments (+likers opt-in)"),
        ("download <user> [n]", "Download Instagram media"),
        ("chat", "Agentic AI mode"),
        ("model", "Switch active AI model"),
        ("provider", "Switch AI provider (setup)"),
        ("setup", "Re-run configuration wizard"),
        ("auth [list|logout <p>]", "List / remove stored provider keys"),
        ("igstatus", "Check Instagram session health"),
        ("export <fmt> [path]", "Export last result (json/csv/md)"),
        ("reconnect", "Reload AI provider from config"),
        ("clear", "Clear screen"),
        ("exit", "Exit"),
    ]
    for cmd, desc in cmds:
        table.add_row(cmd, desc)
    console.print(table)


async def cmd_ig(username: str):
    ai = get_ai()
    with console.status(f"[bold cyan]Fetching Instagram profile @{username}...", spinner="dots"):
        result = await run_ig(username)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Tool failed')}[/red]")
        return
    data = result.get("data", {})
    profile = data.get("profile", {})
    if not profile:
        console.print("[red]No profile data returned[/red]")
        return
    console.print(f"[green]Profile: [bold]{profile.get('fullName')}[/bold] (@{profile.get('username')})[/green]")
    console.print(f"  Followers: {profile.get('followerCount')}  Following: {profile.get('followingCount')}")
    if profile.get("publicEmail"):
        console.print(f"  Email: {profile['publicEmail']}")
    if profile.get("externalUrl"):
        console.print(f"  URL: {profile['externalUrl']}")
    if profile.get("biography"):
        console.print(f"  Bio: {profile['biography'][:180]}")
    followers = data.get("followerList", [])
    following = data.get("followingList", [])
    if followers:
        console.print(f"  Followers ({len(followers)} shown):")
        for f in followers[:10]:
            console.print(f"    @{f.get('username')}  {f.get('fullName', '')}{' ✓' if f.get('isVerified') else ''}")
        if len(followers) > 10:
            console.print(f"    ... +{len(followers)-10} more")
    if following:
        console.print(f"  Following ({len(following)} shown):")
        for f in following[:10]:
            console.print(f"    @{f.get('username')}  {f.get('fullName', '')}{' ✓' if f.get('isVerified') else ''}")
        if len(following) > 10:
            console.print(f"    ... +{len(following)-10} more")
    console.print(f"[bold cyan]AI analysis for @{username}:[/bold cyan]")
    prompt = f"Intelligence analysis for @{username}.\nData: {json.dumps(data, indent=2)}\nReturn JSON with fields: username, aiBioAnalysis, followingAnalysis, threatOrRiskLevel"
    response = await analyze_with_ai_stream(ai, prompt, on_token=lambda t: console.print(t, end=""))
    print()
    try:
        parsed = json.loads(response)
        console.print(f"[yellow]Threat:[/yellow] {parsed.get('threatOrRiskLevel', 'N/A')}")
        console.print(f"[yellow]Bio:[/yellow] {str(parsed.get('aiBioAnalysis', 'N/A'))[:160]}")
        console.print(f"[yellow]Network:[/yellow] {str(parsed.get('followingAnalysis', 'N/A'))[:160]}")
    except Exception:
        console.print(response)


async def cmd_similar(username: str):
    with console.status(f"[bold cyan]Checking username @{username} across platforms...", spinner="dots"):
        result = await run_sherlock(username)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Tool failed')}[/red]")
        return
    platforms = result.get("data", {}).get("foundPlatforms", [])
    console.print(f"[green]Found on {len(platforms)} platforms:[/green]")
    for p in platforms:
        console.print(f"  [cyan]✓[/cyan] {p}")
    if not platforms:
        console.print("  [dim]No platforms found[/dim]")


async def cmd_scan(target: str):
    with console.status(f"[bold cyan]Scanning {target}...", spinner="dots"):
        result = await run_scan(target)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Scan failed')}[/red]")
        return
    data = result.get("data", {})
    ips = data.get("resolvedIPs", [])
    geo = data.get("geoData", {})
    if ips:
        console.print(f"[green]Resolved IPs: {', '.join(ips)}[/green]")
    if geo.get("organization_name") or geo.get("organization"):
        org = geo.get("organization_name") or geo.get("organization", "")
        loc = f", {geo.get('city', '')}" if geo.get("city") else ""
        country = f", {geo.get('country', '')}" if geo.get("country") else ""
        console.print(f"  [cyan]Org:[/cyan] {org}{loc}{country}")
    if geo.get("asn"):
        console.print(f"  [cyan]ASN:[/cyan] {geo['asn']}")


async def cmd_followers(username: str):
    with console.status(f"[bold cyan]Fetching followers of @{username}...", spinner="dots"):
        result = await run_ig_followers(username)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Tool failed')}[/red]")
        return
    data = result.get("data", {})
    total = data.get("total_followers", 0)
    followers = data.get("followers", [])
    console.print(f"[green]Total followers: {total}[/green]")
    for f in followers:
        priv = " 🔒" if f.get("is_private") else ""
        console.print(f"  @{f.get('username')}  {f.get('full_name', '')}{priv}")


async def cmd_following(username: str):
    with console.status(f"[bold cyan]Fetching following of @{username}...", spinner="dots"):
        result = await run_ig_following(username)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Tool failed')}[/red]")
        return
    data = result.get("data", {})
    total = data.get("total_following", 0)
    following = data.get("following", [])
    console.print(f"[green]Total following: {total}[/green]")
    for f in following:
        priv = " 🔒" if f.get("is_private") else ""
        console.print(f"  @{f.get('username')}  {f.get('full_name', '')}{priv}")


async def cmd_media(username: str, amount: int = 5, include_likers: bool = False):
    note = " + likers" if include_likers else ""
    with console.status(f"[bold cyan]Fetching {amount} posts of @{username}{note}...", spinner="dots"):
        result = await run_ig_media(username, amount, include_likers)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Tool failed')}[/red]")
        return
    posts = result.get("data", {}).get("posts", [])
    labels = {1: "photo", 2: "video", 8: "album"}
    console.print(f"[green]Posts: {len(posts)}[/green]")
    for post in posts:
        label = labels.get(post.get("media_type"), "?")
        console.print(f"  [{label}] {post.get('code')}  ❤ {post.get('like_count')}  💬 {post.get('comment_count')}")
        if post.get("caption"):
            console.print(f"  {post['caption'][:200]}")
        comments = post.get("comments", [])
        for c in comments[:3]:
            console.print(f"  @{c.get('username')}: {str(c.get('text', ''))[:100]}")
        if len(comments) > 3:
            console.print(f"  ... +{len(comments)-3} more comments")


async def cmd_download(username: str, amount: int = 5):
    with console.status(f"[bold cyan]Downloading {amount} media of @{username}...", spinner="dots"):
        result = await run_ig_download(username, amount)
    _remember(result)
    if not result.get("success"):
        console.print(f"[red]Error: {result.get('error', 'Tool failed')}[/red]")
        return
    data = result.get("data", {})
    items = data.get("items", [])
    console.print(f"[green]Downloaded {data.get('total_downloaded')} files → {data.get('download_dir')}[/green]")
    for item in items:
        if item.get("download_error"):
            console.print(f"[red]  {item.get('code')}: {item['download_error']}[/red]")
        elif item.get("download_path"):
            console.print(f"  {item.get('code')} → {item['download_path']}")
        elif item.get("download_paths"):
            console.print(f"  {item.get('code')} → {', '.join(item['download_paths'])}")


async def cmd_chat():
    global _invest_findings, _invest_entities, _chat_agent
    console.print("[yellow]Chat mode — type a target to investigate. Type 'exit' to quit.[/yellow]")
    console.print()
    from agent.runtime import create_agent, ToolContext
    from cli_ui_investigation import InvestigationUI

    async def confirm_handler(msg):
        console.print(f"[yellow]Confirm: {msg}[/yellow]")
        ans = await asyncio.to_thread(input, "  (y/N/all): ")
        ans = ans.strip().lower()
        if ans in ("y", "yes"):
            return True
        if ans in ("all", "a"):
            return "ALLOW_ALL"
        return False

    ctx = ToolContext(cwd=os.getcwd(), confirm_func=confirm_handler, headless=False)
    agent = create_agent(ai=get_ai(), ctx=ctx, callbacks={})
    _chat_agent = agent

    ui = InvestigationUI(agent, console)
    await ui.run()

    _chat_agent = None


async def cmd_reconnect():
    global _ai, _chat_agent
    _ai = recreate_provider()
    info = get_provider_info()
    console.print(f"[green]Provider reloaded: {info['type']} / {info['model']}[/green]")


def _remember(result):
    """Stash the latest tool result so it can be exported."""
    global _last_result
    _last_result = result
    return result


def _print_ai_status():
    """Print provider/model with a ✓/✗ based on the last persisted connection test."""
    provider = os.environ.get("AI_PROVIDER", "gemini")
    model = get_model()
    st = agent_config.get_connection_status()
    if st and st.get("provider") == provider and st.get("ok"):
        console.print(f"[green]✓ {provider} / {model}[/green]")
    elif st and st.get("provider") == provider and not st.get("ok"):
        console.print(f"[yellow]✗ {provider} / {model}  (key belum tervalidasi — jalankan 'setup')[/yellow]")
    else:
        console.print(f"[dim]Provider: {provider} / Model: {model}[/dim]")


def _reload_ai():
    """Re-read config into env and rebuild the AI provider."""
    global _ai
    agent_config.load_into_env()
    _ai = recreate_provider()


async def cmd_setup():
    from agent.setup_wizard import run_setup
    await asyncio.to_thread(run_setup, console)
    _reload_ai()
    info = get_provider_info()
    console.print(f"[green]Active: {info['type']} / {get_model()}[/green]")


async def cmd_model():
    """Switch the active model for the current provider (OpenCode-style /models)."""
    from agent.setup_wizard import _pick_model
    provider = os.environ.get("AI_PROVIDER", "gemini")
    api_key = agent_config.get_api_key(provider) or os.environ.get(
        agent_config.PROVIDERS.get(provider, agent_config.PROVIDERS["gemini"])[1], ""
    )
    if not api_key:
        console.print("[red]Provider belum punya API key. Jalankan 'setup' dulu.[/red]")
        return
    model = await asyncio.to_thread(_pick_model, console, provider, api_key)
    agent_config.set_active_model(provider, model)
    # refresh persisted connection status for the banner
    from agent.setup_wizard import test_key
    ok, _ = await asyncio.to_thread(test_key, provider, api_key)
    agent_config.save_connection_status(provider, model, ok)
    _reload_ai()
    mark = "[green]✓[/green]" if ok else "[yellow]✗[/yellow]"
    console.print(f"{mark} Model aktif: {provider} / {model}")


async def cmd_provider():
    """Switch provider (re-runs the relevant setup steps)."""
    await cmd_setup()


async def cmd_auth(args):
    sub = (args[0].lower() if args else "list")
    if sub == "list":
        rows = agent_config.list_providers()
        if not rows:
            console.print("[dim]Belum ada provider tersimpan. Jalankan 'setup'.[/dim]")
            return
        table = Table(box=box.ROUNDED, title="Stored providers")
        table.add_column("Provider", style="cyan")
        table.add_column("Model", style="white")
        table.add_column("API key", style="white")
        table.add_column("Active", style="green")
        for r in rows:
            table.add_row(r["provider"], r["model"], r["key_masked"], "✓" if r["active"] else "")
        console.print(table)
    elif sub == "logout":
        if len(args) < 2:
            console.print("[red]usage: auth logout <provider>[/red]")
            return
        prov = args[1].lower()
        if agent_config.logout(prov):
            console.print(f"[green]Logged out: {prov}[/green]")
        else:
            console.print(f"[yellow]Tidak ada kredensial tersimpan untuk '{prov}'[/yellow]")
    else:
        console.print("[red]usage: auth [list | logout <provider>][/red]")


async def cmd_igstatus():
    from tools.ig._shared import verify_session
    with console.status("[bold cyan]Verifying Instagram session...", spinner="dots"):
        status = await asyncio.to_thread(verify_session)
    if status.get("ok"):
        console.print(f"[green]✓ IG session aktif sebagai @{status.get('username')}[/green]")
    else:
        console.print(f"[yellow]✗ {status.get('message')}[/yellow]")


async def cmd_export(args):
    if not _last_result:
        console.print("[yellow]Belum ada hasil untuk diekspor. Jalankan perintah dulu (ig/followers/...).[/yellow]")
        return
    fmt = (args[0].lower() if args else "json")
    path = args[1] if len(args) > 1 else None
    from tools.export import export_result
    try:
        out = await asyncio.to_thread(export_result, _last_result, fmt, path)
        console.print(f"[green]Tersimpan: {out}[/green]")
    except Exception as e:
        console.print(f"[red]Export gagal: {e}[/red]")


async def main_loop():
    global _ai
    print_banner()

    # First-run: no provider/key configured -> launch the setup wizard.
    if not agent_config.is_configured():
        console.print("[yellow]Belum ada konfigurasi AI. Memulai setup...[/yellow]\n")
        from agent.setup_wizard import run_setup
        await asyncio.to_thread(run_setup, console)
        agent_config.load_into_env()

    _print_ai_status()

    # Verify Instagram session at startup (skippable via IG_VERIFY_ON_START=0).
    has_ig = os.environ.get("IG_SESSIONID") or (os.environ.get("IG_USERNAME") and os.environ.get("IG_PASSWORD"))
    if has_ig and os.environ.get("IG_VERIFY_ON_START", "1") != "0":
        from tools.ig._shared import verify_session
        try:
            with console.status("[bold cyan]Verifying Instagram session...", spinner="dots"):
                status = await asyncio.wait_for(asyncio.to_thread(verify_session), timeout=30)
        except (asyncio.TimeoutError, Exception):
            status = {"ok": False, "message": "verifikasi sesi timeout/gagal"}
        if status.get("ok"):
            console.print(f"[green]✓ IG: @{status.get('username')}[/green]")
        else:
            console.print(f"[yellow]✗ IG: {status.get('message')}[/yellow]")

    console.print("[dim]Ketik 'setup' (config), 'model' (ganti model), 'auth list', 'export <fmt>'.[/dim]")
    console.print()

    bindings = KeyBindings()

    @bindings.add("c-r")
    async def _(event):
        event.app.current_buffer.text = "reconnect"
        event.app.current_buffer.validate_and_handle()

    @bindings.add("c-l")
    async def _(event):
        os.system("clear" if os.name == "posix" else "cls")
        print_banner()
        _print_ai_status()
        console.print()

    completer = WordCompleter(COMMANDS, ignore_case=True)
    session = PromptSession(history=InMemoryHistory(), completer=completer, key_bindings=bindings)

    while True:
        try:
            text = await session.prompt_async("agent-x@osint:~$ ")
        except (EOFError, KeyboardInterrupt):
            console.print("\nBye!")
            break
        if not text.strip():
            continue

        console.print(f"  $ {text}")
        parts = text.strip().split()
        cmd = parts[0].lower()
        args = parts[1:]

        if cmd in ("exit", "quit"):
            console.print("Bye!")
            break
        elif cmd == "clear":
            os.system("clear" if os.name == "posix" else "cls")
            print_banner()
        elif cmd == "help":
            show_help()
        elif cmd == "ig":
            if args:
                await cmd_ig(args[0])
            else:
                console.print("[red]usage: ig <username>[/red]")
        elif cmd == "similar":
            if args:
                await cmd_similar(args[0])
            else:
                console.print("[red]usage: similar <username>[/red]")
        elif cmd == "scan":
            if args:
                await cmd_scan(args[0])
            else:
                console.print("[red]usage: scan <target>[/red]")
        elif cmd == "followers":
            if args:
                await cmd_followers(args[0])
            else:
                console.print("[red]usage: followers <username>[/red]")
        elif cmd == "following":
            if args:
                await cmd_following(args[0])
            else:
                console.print("[red]usage: following <username>[/red]")
        elif cmd == "media":
            if args:
                flags = {a.lower().lstrip("-") for a in args[1:]}
                include_likers = "likers" in flags
                nums = [a for a in args[1:] if a.isdigit()]
                n = int(nums[0]) if nums else 5
                await cmd_media(args[0], n, include_likers)
            else:
                console.print("[red]usage: media <username> [n] [likers][/red]")
        elif cmd == "download":
            if args:
                n = int(args[1]) if len(args) > 1 else 5
                await cmd_download(args[0], n)
            else:
                console.print("[red]usage: download <username> [n][/red]")
        elif cmd == "chat":
            await cmd_chat()
        elif cmd == "setup":
            await cmd_setup()
        elif cmd == "model":
            await cmd_model()
        elif cmd == "provider":
            await cmd_provider()
        elif cmd == "auth":
            await cmd_auth(args)
        elif cmd == "igstatus":
            await cmd_igstatus()
        elif cmd == "export":
            await cmd_export(args)
        elif cmd == "reconnect":
            await cmd_reconnect()
        else:
            console.print(f"[red]unknown command: {cmd}[/red]")


def main():
    asyncio.run(main_loop())


if __name__ == "__main__":
    # fix for Windows event loop
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    main()
