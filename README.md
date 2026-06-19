# OSINT Agent-X

> Tools OSINT bertenaga AI — investigasi Instagram, DNS/GeoIP, dan pencarian username lintas-platform.
> Tersedia sebagai **CLI**, **Web UI**, dan **REST API**, dengan mode **AI investigator otomatis**.

```
 █████╗  ██████╗ ███████╗███╗   ██╗████████╗    ██╗  ██╗
██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝    ╚██╗██╔╝
███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║        ╚███╔╝
██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║        ██╔██╗
██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║       ██╔╝ ██╗
╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝       ╚═╝  ╚═╝
```

---

## Daftar Isi

1. [Fitur](#fitur)
2. [Persyaratan](#persyaratan)
3. [Instalasi](#instalasi) — [Linux/macOS](#a-linux--macos) · [Termux](#b-termux-proot-ubuntu)
4. [Konfigurasi (Setup Wizard)](#konfigurasi-setup-wizard)
5. [Menjalankan](#menjalankan)
6. [Penggunaan CLI](#penggunaan-cli)
7. [Web UI & REST API](#web-ui--rest-api)
8. [Konfigurasi Lanjutan](#konfigurasi-lanjutan)
9. [Struktur Proyek](#struktur-proyek)
10. [Testing](#testing)
11. [Keamanan](#catatan-keamanan)
12. [Lisensi](#lisensi)

---

## Fitur

| Fitur | Deskripsi |
|-------|-----------|
| **Instagram OSINT** | Profil, followers, following, posts, komentar, likers, download media (via instagrapi) |
| **DNS/GeoIP Scan** | Resolve IP, MX records, lokasi GeoIP, ASN, organisasi |
| **Cross-Platform Search** | Cek username di 7 platform: GitHub, GitLab, Reddit, TikTok, Medium, Vimeo, VK |
| **Agentic Chat Mode** | AI autonomous investigator — function-calling loop, memori jangka panjang |
| **Setup Wizard** | Wizard interaktif: pilih provider, validasi API key, pilih model dari daftar live |
| **Multi AI Provider** | Google Gemini · OpenRouter · OpenCode Zen |
| **Cache & Robustness** | Cache disk (TTL), verifikasi sesi IG, pesan error yang jelas, anti rate-limit |
| **Export** | Ekspor hasil ke JSON / CSV / Markdown |
| **Web UI + REST API** | Antarmuka terminal-style + endpoint `/api/*` |

---

## Persyaratan

- **Python 3.10+** dan `pip`
- **API key AI** dari salah satu: [Gemini](https://aistudio.google.com/apikey), [OpenRouter](https://openrouter.ai/keys), atau [OpenCode Zen](https://opencode.ai/auth)
- **Kredensial Instagram** (username/password atau sessionid) — hanya jika memakai fitur IG

---

## Instalasi

### A. Linux / macOS

```bash
# 1. Clone repositori
git clone https://github.com/az925-crypto/pyagent-x.git
cd pyagent-x

# 2. (Disarankan) buat virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 3. Install dependencies
pip install -r requirements.txt
```

### B. Termux (Proot Ubuntu)

Termux butuh proot-distro Ubuntu untuk kompatibilitas penuh:

```bash
# 1. Install proot-distro di Termux
pkg update && pkg upgrade -y
pkg install proot-distro git -y

# 2. Install & login ke Ubuntu
proot-distro install ubuntu
proot-distro login ubuntu

# 3. Di dalam Ubuntu: install Python
apt update && apt upgrade -y
apt install python3 python3-pip python3-venv git -y

# 4. Clone & install
git clone https://github.com/az925-crypto/pyagent-x.git
cd pyagent-x
pip install --break-system-packages -r requirements.txt
```

> **Catatan:** `--break-system-packages` diperlukan di Ubuntu 24.04+ (PEP 668). Alternatif lebih aman: pakai `python3 -m venv .venv` lalu `source .venv/bin/activate`.

---

## Konfigurasi (Setup Wizard)

Saat **pertama kali** dijalankan dan belum ada konfigurasi AI, CLI otomatis masuk
**setup wizard** (gaya OpenCode). Kamu juga bisa menjalankannya kapan saja:

```bash
python3 main.py setup
```

**Langkah wizard:**

1. **Cek dependency** yang hilang → tawarkan `pip install` otomatis
2. **Pilih AI provider** (Gemini / OpenRouter / Zen)
3. **Masukkan API key** (input tersembunyi) → langsung **divalidasi** ke provider
4. **Pilih model** dari **daftar live** + info **harga & context window** (dari models.dev)
5. (opsional) **Kredensial Instagram** (username+password atau sessionid)
6. Tersimpan & **langsung aktif** — tanpa restart

Konfigurasi disimpan terpisah dari folder repo:

| File | Isi |
|------|-----|
| `~/.config/agent-x/config.json` | Provider aktif + model per provider (non-rahasia) |
| `~/.local/share/agent-x/auth.json` | API key, kredensial IG, token GitHub (permission `0600`) |

> **Precedence:** variabel environment / `.env` **selalu menang** atas konfigurasi tersimpan.

### Alternatif: konfigurasi manual via `.env`

```bash
cp .env.example .env
# Edit .env — isi API key & kredensial IG
```

```ini
AI_PROVIDER="gemini"                # gemini | openrouter | zen
GEMINI_API_KEY="your_gemini_api_key"
GEMINI_MODEL="gemini-2.5-flash"

# Instagram (salah satu):
IG_USERNAME="your_ig_username"
IG_PASSWORD="your_ig_password"
# ATAU:
IG_SESSIONID="your_sessionid_from_browser"
```

---

## Menjalankan

```bash
python3 main.py            # CLI interaktif (default)
python3 main.py --cli      # CLI (eksplisit)
python3 main.py --server   # Web server (http://localhost:3000)
python3 main.py setup      # Jalankan/ulang setup wizard
```

---

## Penggunaan CLI

Setelah CLI jalan, ketik perintah di prompt `agent-x@osint:~$`.

### Investigasi Instagram

```bash
ig zuck                       # Profil + AI analysis
followers zuck                # Daftar followers
following zuck                # Daftar following
media zuck 5                  # 5 post terbaru + komentar
media zuck 5 likers           # ...sekaligus ambil likers (opt-in)
download zuck 3               # Download 3 media terakhir
igstatus                      # Cek kesehatan sesi Instagram
```

### Pencarian & Scan

```bash
similar johndoe               # Cek username di 7 platform
scan example.com              # DNS/GeoIP scan + AI threat report
```

### AI & Konfigurasi

```bash
chat                          # Mode AI investigator otomatis
model                         # Ganti model aktif (daftar live)
provider                      # Ganti AI provider
setup                         # Jalankan ulang setup wizard
auth list                     # Lihat provider + key tersimpan (ter-mask)
auth logout openrouter        # Hapus key satu provider
reconnect                     # Reload provider dari konfigurasi
```

### Export & Utilitas

```bash
export json                   # Export hasil terakhir → export-<timestamp>.json
export csv hasil.csv          # Export ke CSV dengan nama custom
export md laporan.md          # Export ke Markdown report
clear                         # Bersihkan layar
help                          # Tampilkan semua perintah
exit                          # Keluar
```

> **Tip:** `export` bekerja pada hasil perintah **terakhir** (`ig`, `followers`, `media`, `scan`, dst).

**Shortcut keyboard:** `Ctrl+R` = reconnect · `Ctrl+L` = clear

---

## Web UI & REST API

### Web UI

```bash
python3 main.py --server
# Buka http://localhost:3000

# Custom host/port:
PORT=8080 HOST=0.0.0.0 python3 main.py --server
```

### REST API

```bash
# Status provider AI + koneksi
curl http://localhost:3000/api/status

# OSINT scan
curl -X POST http://localhost:3000/api/osint/scan \
  -H "Content-Type: application/json" \
  -d '{"target": {"type": "domain", "value": "example.com"}}'

# Reload provider dari konfigurasi
curl -X POST http://localhost:3000/api/admin/reload-provider
```

| Endpoint | Method | Deskripsi |
|----------|--------|-----------|
| `/` | GET | Web UI |
| `/api/status` | GET | Status AI provider + koneksi |
| `/api/osint/scan` | POST | OSINT scan + AI analysis |
| `/api/admin/reload-provider` | POST | Reload AI provider |

**Rate limiting:** 30 request/menit per IP · **CORS:** hanya `localhost:3000`, `localhost:5173`.

---

## Konfigurasi Lanjutan

### Variabel environment opsional

| Variabel | Default | Fungsi |
|----------|---------|--------|
| `AI_PROVIDER` | `gemini` | Provider AI: `gemini` / `openrouter` / `zen` |
| `IG_CACHE_TTL` | `3600` | TTL cache disk hasil IG (detik). `0` = matikan cache |
| `IG_VERIFY_ON_START` | `1` | Verifikasi sesi IG saat startup CLI. `0` = lewati |
| `GITHUB_TOKEN` | — | Naikkan rate limit GitHub jadi 5000 req/jam |
| `PORT` / `HOST` | `3000` / `127.0.0.1` | Untuk mode `--server` |

### Cache Instagram

Hasil `profile`, `followers`, dan `following` di-cache ke `~/.cache/agent-x/ig/`
selama `IG_CACHE_TTL` detik untuk menghemat call API dan menghindari rate-limit.

---

## Struktur Proyek

```
pyagent-x/
├── main.py                     # Entry point (CLI / Server / setup)
├── cli.py                      # CLI interaktif (Rich + prompt-toolkit)
├── cli_ui_investigation.py     # UI chat/investigation
├── server.py                   # Flask web server + rate limiting
├── utils.py                    # Utility: GeoIP, validasi, resolvers
├── requirements.txt            # Dependency runtime
├── requirements-dev.txt        # Dependency dev/test
├── .env.example                # Template konfigurasi manual
├── agent/
│   ├── provider.py             # AI provider (Gemini/OpenRouter/Zen)
│   ├── config.py               # Penyimpanan config + kredensial
│   ├── setup_wizard.py         # Setup wizard interaktif
│   ├── shared.py               # System prompt + stream helpers
│   ├── runtime.py              # Agent runtime (function-calling loop)
│   └── memory.py               # Memori persisten (memory.json)
├── tools/
│   ├── orchestrator.py         # Bridge antar tools
│   ├── scan.py                 # DNS/GeoIP scanner
│   ├── sherlock.py             # Cross-platform username check
│   ├── terminal.py             # Sandboxed terminal tools
│   ├── export.py               # Export JSON/CSV/Markdown
│   └── ig/
│       ├── _shared.py          # IG client, session, device rotation
│       ├── _cache.py           # Cache disk dengan TTL
│       ├── profile.py          # Profile scraper
│       ├── followers.py        # Followers list
│       ├── following.py        # Following list
│       ├── media.py            # Posts + komentar + likers
│       └── download.py         # Download media
├── web/templates/index.html    # Web UI
├── tests/                      # 151 tests (pytest)
└── .claude/                    # SessionStart hook (Claude Code on the web)
```

---

## Testing

```bash
# Install dependency dev
pip install -r requirements-dev.txt

# Jalankan semua test
python3 -m pytest

# Test spesifik
python3 -m pytest tests/test_config.py -v
```

---

## Catatan Keamanan

- `.env` dan `auth.json` **tidak pernah di-commit** (`.gitignore` + permission `0600`)
- API key ditampilkan **ter-mask** (`sk-1…7890`) di `auth list`
- Terminal tools punya **sandbox** + path guard; file `.env*` tidak bisa dibaca/ditulis/dihapus
- Perintah destruktif memerlukan **konfirmasi pengguna**
- **Rate limiting** pada API endpoints
- Gunakan tool ini hanya untuk **investigasi yang sah & beretika**

---

## Lisensi

MIT — Author: **zaaam**
