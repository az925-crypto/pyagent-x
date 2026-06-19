import os
import io
import sys
import time
import random
import hashlib
import tempfile
from pathlib import Path

import logging
for _lg in ("instagrapi", "instagrapi.mixins", "instagrapi.extractors",
            "instagrapi.mixins.media", "instagrapi.mixins.auth",
            "urllib3", "urllib3.connectionpool"):
    logging.getLogger(_lg).setLevel(logging.CRITICAL)


class _SuppressInstaErrors:
    """Context manager that suppresses instagrapi's stderr noise
    (exception chaining tracebacks, 429 warnings, etc.)"""
    def __enter__(self):
        self._stderr = sys.stderr
        sys.stderr = io.StringIO()
        return self

    def __exit__(self, *args):
        sys.stderr = self._stderr


SESSION_FILE = Path(tempfile.gettempdir()) / ".agent-x-ig-session.json"
IG_USER = os.environ.get("IG_USERNAME", "")
IG_PASS = os.environ.get("IG_PASSWORD", "")
IG_SID = os.environ.get("IG_SESSIONID", "")

_client_cache = None
_client_last_used = 0
_CLIENT_TTL = 300


# Pool of modern Android device/UA profiles. A profile is chosen *deterministically*
# per account (hash of username/sessionid) so the same account always presents the
# same device — rotating the device every run is what triggers IG challenges.
DEVICE_POOL = [
    {
        "device": {"manufacturer": "Samsung", "model": "SM-S918B", "android_version": 14,
                   "android_release": "14.0.0", "dpi": "480dpi", "resolution": "1440x3088",
                   "chipset": "qcom"},
        "ua": "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    },
    {
        "device": {"manufacturer": "Google", "model": "Pixel 8 Pro", "android_version": 14,
                   "android_release": "14.0.0", "dpi": "489dpi", "resolution": "1344x2992",
                   "chipset": "Tensor G3"},
        "ua": "Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/123.0.0.0 Mobile Safari/537.36",
    },
    {
        "device": {"manufacturer": "Xiaomi", "model": "23049PCD8G", "android_version": 13,
                   "android_release": "13.0.0", "dpi": "440dpi", "resolution": "1080x2400",
                   "chipset": "qcom"},
        "ua": "Mozilla/5.0 (Linux; Android 13; 23049PCD8G) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    },
    {
        "device": {"manufacturer": "OnePlus", "model": "CPH2581", "android_version": 14,
                   "android_release": "14.0.0", "dpi": "450dpi", "resolution": "1240x2772",
                   "chipset": "qcom"},
        "ua": "Mozilla/5.0 (Linux; Android 14; CPH2581) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0.0.0 Mobile Safari/537.36",
    },
]


def _pick_profile(seed: str) -> dict:
    h = int(hashlib.sha256((seed or "agent-x-default").encode()).hexdigest(), 16)
    return DEVICE_POOL[h % len(DEVICE_POOL)]


def _make_client():
    from instagrapi import Client
    cl = Client()
    cl.delay_range = [5, 12]
    cl.request_timeout = 45
    profile = _pick_profile(IG_USER or IG_SID or "")
    cl.set_user_agent(profile["ua"])
    cl.set_device(dict(profile["device"]))
    if SESSION_FILE.exists():
        try:
            cl.load_settings(str(SESSION_FILE))
        except Exception:
            pass
    if IG_SID:
        try:
            cl.login_by_sessionid(IG_SID)
            return cl
        except Exception:
            pass
    if IG_USER and IG_PASS:
        cl.login(IG_USER, IG_PASS)
        cl.dump_settings(str(SESSION_FILE))
        return cl
    raise ValueError("IG_USERNAME/PASSWORD or IG_SESSIONID required")


def _patch_extractors():
    """Monkey-patch extract_media_v1 to handle missing video/image fields.
    Suppresses stderr during the operation to hide internal tracebacks."""
    try:
        import instagrapi.extractors
        import instagrapi.mixins.media
        _orig = instagrapi.extractors.extract_media_v1

        def _safe_extract(media):
            if not media.get("video_versions"):
                media["video_versions"] = [{"url": "", "height": 1, "width": 1}]
            if not media.get("image_versions2") or not media["image_versions2"].get("candidates"):
                media["image_versions2"] = {"candidates": [{"url": "", "height": 1, "width": 1}]}
            try:
                return _orig(media)
            except (IndexError, KeyError, TypeError):
                return None

        instagrapi.extractors.extract_media_v1 = _safe_extract
        instagrapi.mixins.media.extract_media_v1 = _safe_extract
    except Exception:
        pass


with _SuppressInstaErrors():
    _patch_extractors()


def get_client():
    global _client_cache, _client_last_used
    now = time.time()
    if _client_cache is not None and (now - _client_last_used) < _CLIENT_TTL:
        _client_last_used = now
        return _client_cache
    _client_cache = _make_client()
    _client_last_used = now
    return _client_cache


def friendly_ig_error(e) -> str:
    """Map raw instagrapi exceptions to actionable, human-readable messages."""
    name = type(e).__name__.lower()
    s = str(e).lower()
    if "challenge" in name or "challenge" in s:
        return ("Instagram meminta verifikasi (challenge). Login manual di app/browser "
                "dengan akun ini dulu, lalu ambil ulang IG_SESSIONID.")
    if ("login" in name and "required" in name) or "login_required" in s:
        return ("Sesi tidak valid / kadaluarsa. Jalankan 'setup' untuk login ulang "
                "atau perbarui IG_SESSIONID.")
    if "ratelimit" in name or "429" in s or "please wait a few minutes" in s:
        return "Kena rate limit Instagram. Tunggu beberapa menit sebelum mencoba lagi."
    if "feedback_required" in s:
        return "Instagram memblokir sementara (feedback_required). Kurangi intensitas & tunggu."
    if "two_factor" in s or "2fa" in s:
        return "Akun butuh 2FA. Gunakan IG_SESSIONID dari sesi yang sudah lolos 2FA."
    if "no module named" in s or isinstance(e, ImportError):
        return "instagrapi belum terpasang. pip install instagrapi (atau jalankan 'setup')."
    if "ig_username" in s or "ig_sessionid required" in s:
        return "Kredensial Instagram belum diset. Jalankan 'setup' untuk mengisinya."
    return f"Gagal mengakses Instagram: {e}"


def verify_session(cl=None) -> dict:
    """Verify the IG session via account_info(). Returns {ok, username, message}."""
    if not (IG_SID or (IG_USER and IG_PASS)):
        return {"ok": False, "message": "Kredensial Instagram belum diset. Jalankan 'setup'."}
    try:
        with _SuppressInstaErrors():
            if cl is None:
                cl = get_client()
            info = cl.account_info()
        return {"ok": True, "username": getattr(info, "username", IG_USER), "message": "Sesi aktif"}
    except Exception as e:
        return {"ok": False, "message": friendly_ig_error(e), "error": str(e)}


def adaptive_paged(cl, kind: str, user_id, amount: int):
    """Fetch followers/following in chunks with adaptive backoff for large amounts.

    kind: 'followers' | 'following'. Falls back to the plain call if the chunked
    API is unavailable. Returns a dict[pk] -> UserShort like instagrapi does.
    """
    plain = getattr(cl, f"user_{kind}")
    chunk_fn = getattr(cl, f"user_{kind}_v1_chunk", None)
    if chunk_fn is None or amount <= 200:
        return plain(user_id, amount=amount)

    collected: dict = {}
    max_id = ""
    delay = 4.0
    fails = 0
    while len(collected) < amount:
        want = min(100, amount - len(collected))
        try:
            with _SuppressInstaErrors():
                users, max_id = chunk_fn(user_id, max_amount=want, max_id=max_id)
            for u in users:
                collected[u.pk] = u
            fails = 0
            if not max_id:
                break
            delay = max(4.0, delay * 0.9)  # ease off when things go smoothly
        except Exception:
            fails += 1
            if fails >= 3:
                break
            delay = min(60.0, delay * 2)  # back off harder on errors
        time.sleep(delay + random.uniform(0, 2))
    return collected
