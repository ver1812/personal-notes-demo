import hashlib

from django.core.cache import cache
from django.utils import timezone

from .responses import error


def client_ip(request):
    return getattr(request, "client_ip", "0.0.0.0")


def throttle(request, action, limit, seconds):
    """Coarse, best-effort shared database-cache throttle, not an admission lock."""
    now = int(timezone.now().timestamp())
    bucket = now // seconds
    identity = hashlib.sha256(client_ip(request).encode()).hexdigest()
    key = f"auth:{action}:{identity}:{bucket}"
    if cache.add(key, 1, timeout=seconds):
        count = 1
    else:
        try:
            count = cache.incr(key)
        except ValueError:
            # Expiration raced with the read. Recreate rather than skipping the limit.
            cache.add(key, 1, timeout=seconds)
            count = 1
    if count > limit:
        response = error("Too many attempts. Try again later.", "rate_limited", 429)
        response["Retry-After"] = str(seconds - now % seconds)
        return response
    return None
