"""Export OSINT tool results to JSON / CSV / Markdown."""
import io
import csv
import json
from pathlib import Path
from datetime import datetime

# list-of-records keys we know how to flatten into CSV/Markdown tables
_RECORD_KEYS = ("followers", "following", "posts", "items", "followerList", "followingList", "foundPlatforms")


def _records(result) -> list | None:
    d = result.get("data", result) if isinstance(result, dict) else result
    if not isinstance(d, dict):
        return None
    for key in _RECORD_KEYS:
        val = d.get(key)
        if isinstance(val, list):
            return val
    return None


def _to_markdown(result) -> str:
    lines = ["# OSINT Export", "", f"_Generated: {datetime.now().isoformat(timespec='seconds')}_", ""]
    data = result.get("data", {}) if isinstance(result, dict) else {}

    profile = data.get("profile") if isinstance(data, dict) else None
    if isinstance(profile, dict):
        lines.append("## Profile")
        for k, v in profile.items():
            lines.append(f"- **{k}**: {v}")
        lines.append("")

    records = _records(result)
    if records and isinstance(records[0], dict):
        keys = list({k for r in records for k in r.keys()})
        lines.append("## Records")
        lines.append("| " + " | ".join(keys) + " |")
        lines.append("| " + " | ".join("---" for _ in keys) + " |")
        for r in records:
            lines.append("| " + " | ".join(str(r.get(k, "")).replace("|", "\\|") for k in keys) + " |")
        lines.append("")
    elif records:
        lines.append("## Records")
        for r in records:
            lines.append(f"- {r}")
        lines.append("")

    if not profile and not records:
        lines.append("```json")
        lines.append(json.dumps(result, indent=2, ensure_ascii=False))
        lines.append("```")
    return "\n".join(lines) + "\n"


def export_result(result, fmt: str = "json", path: str | None = None) -> str:
    """Write `result` to disk in the given format. Returns the path written."""
    fmt = (fmt or "json").lower()
    if fmt == "markdown":
        fmt = "md"
    if fmt not in ("json", "csv", "md"):
        raise ValueError(f"format tak didukung: {fmt} (pilih json/csv/md)")

    if not path:
        ts = datetime.now().strftime("%Y%m%d-%H%M%S")
        path = f"export-{ts}.{fmt}"
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    if fmt == "json":
        p.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    elif fmt == "csv":
        records = _records(result) or []
        buf = io.StringIO()
        if records and isinstance(records[0], dict):
            keys = sorted({k for r in records for k in r.keys()})
            writer = csv.DictWriter(buf, fieldnames=keys, extrasaction="ignore")
            writer.writeheader()
            for r in records:
                writer.writerow({k: r.get(k, "") for k in keys})
        elif records:
            writer = csv.writer(buf)
            writer.writerow(["value"])
            for r in records:
                writer.writerow([r])
        p.write_text(buf.getvalue(), encoding="utf-8")
    else:  # md
        p.write_text(_to_markdown(result), encoding="utf-8")

    return str(p)
