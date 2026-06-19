from .scan import scan_target
from .sherlock import sherlock_search
from .ig.profile import ig_profile
from .ig.followers import ig_followers
from .ig.following import ig_following
from .ig.media import ig_media
from .ig.download import ig_download


async def run_ig(username: str, followers_amount: int = 100, following_amount: int = 100, on_progress=None):
    result = await ig_profile(username, followers_amount, following_amount)
    return result


async def run_scan(target: str):
    return await scan_target(target)


async def run_sherlock(username: str, on_progress=None):
    return await sherlock_search(username, on_progress)


async def run_ig_followers(username: str, amount: int = 100, on_progress=None):
    return await ig_followers(username, amount)


async def run_ig_following(username: str, amount: int = 100, on_progress=None):
    return await ig_following(username, amount)


async def run_ig_media(username: str, amount: int = 5, include_likers: bool = True, on_progress=None):
    return await ig_media(username, amount, include_likers)


async def run_ig_download(username: str, amount: int = 5, on_progress=None):
    return await ig_download(username, amount)
