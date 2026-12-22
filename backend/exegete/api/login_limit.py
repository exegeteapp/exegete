import hashlib
import logging

from .redis import redis

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 10
WINDOW = 15 * 60  # seconds


def _key(email: str) -> str:
    return "login-attempts:" + hashlib.sha256(email.lower().encode("utf8")).hexdigest()


async def login_allowed(email: str) -> bool:
    """
    count an attempt to log in to an account, returning False once there have been too many.

    The window runs from the first attempt, and isn't extended by later ones. Accounts that
    don't exist are counted too, so this doesn't reveal which ones do.
    """
    key = _key(email)
    try:
        async with redis.pipeline(transaction=True) as pipe:
            _, count = await pipe.set(key, 0, nx=True, ex=WINDOW).incr(key).execute()
    except Exception:
        # without redis we can't count, and locking everyone out would be worse
        logger.exception("Unable to check login attempts")
        return True
    return count <= MAX_ATTEMPTS


async def clear_login_attempts(email: str) -> None:
    try:
        await redis.delete(_key(email))
    except Exception:
        logger.exception("Unable to clear login attempts")
