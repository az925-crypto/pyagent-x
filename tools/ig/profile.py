import time
import asyncio
from ._shared import get_client, _SuppressInstaErrors, friendly_ig_error
from ._cache import cache_get, cache_set


def _ents(users):
    return [
        {
            "username": u.username,
            "fullName": u.full_name,
            "isPrivate": u.is_private,
            "isVerified": u.is_verified,
        }
        for u in (users or {}).values()
    ]


def _run(username: str, followers_amount: int, following_amount: int) -> dict:
    t0 = time.monotonic()
    try:
        with _SuppressInstaErrors():
            cl = get_client()
            user = cl.user_info_by_username(username)
        p = {
            "username": user.username,
            "fullName": user.full_name,
            "biography": user.biography or "",
            "isPrivate": user.is_private,
            "isVerified": user.is_verified,
            "followerCount": user.follower_count,
            "followingCount": user.following_count,
            "mediaCount": user.media_count,
            "profilePicUrl": str(user.profile_pic_url or ""),
            "externalUrl": user.external_url,
            "publicEmail": getattr(user, "public_email", None),
            "contactPhoneNumber": getattr(user, "contact_phone_number", None),
            "isBusiness": user.is_business,
        }
        fl, fg = [], []
        if following_amount > 0:
            try:
                with _SuppressInstaErrors():
                    fg = _ents(cl.user_following(user.pk, amount=following_amount))
            except Exception:
                pass
        if followers_amount > 0:
            try:
                with _SuppressInstaErrors():
                    fl = _ents(cl.user_followers(user.pk, amount=followers_amount))
            except Exception:
                pass
        return {
            "success": True,
            "data": {"profile": p, "followingList": fg, "followerList": fl},
            "meta": {"source": "instagrapi", "duration_ms": int((time.monotonic() - t0) * 1000)},
        }
    except ImportError:
        return {"success": False, "error": "instagrapi not installed. pip install instagrapi"}
    except Exception as e:
        return {"success": False, "error": friendly_ig_error(e)}


async def ig_profile(username: str, followers_amount: int = 100, following_amount: int = 100,
                     use_cache: bool = True) -> dict:
    # instagrapi calls are blocking; run them off the event loop.
    key = f"profile:{username}:{followers_amount}:{following_amount}"
    if use_cache:
        cached = cache_get(key)
        if cached:
            return cached
    res = await asyncio.to_thread(_run, username, followers_amount, following_amount)
    if use_cache and res.get("success"):
        cache_set(key, res)
    return res
