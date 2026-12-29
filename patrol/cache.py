import time


_CACHE = {}
TTL_SECONDS = 60.0


def get(key):
    item = _CACHE.get(key)
    if item is None:
        return None
    stored_at, value = item
    if time.monotonic() - stored_at > TTL_SECONDS:
        _CACHE.pop(key, None)
        return None
    return value


def set(key, value):
    _CACHE[key] = (time.monotonic(), value)


def clear():
    _CACHE.clear()
