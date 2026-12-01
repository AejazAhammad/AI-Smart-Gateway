import time

from app.config import settings

cache = {}


def get_cached_response(message):
    key = message.strip().lower()

    if key in cache:
        reply, expiry = cache[key]

        if time.time() < expiry:
            return reply

        del cache[key]

    return None


def cache_response(message, reply):
    key = message.strip().lower()

    cache[key] = (
        reply,
        time.time() + settings.CACHE_TTL
    )