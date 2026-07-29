"""
Simple IP-based rate limiter using Django's cache framework.
No external packages needed - works with the default local memory cache.
"""
from functools import wraps
from django.core.cache import cache
from django.http import JsonResponse


def rate_limit(max_calls=10, period=60):
    """
    Limits a view to `max_calls` requests per `period` seconds, per client IP.
    Usage:
        @rate_limit(max_calls=5, period=60)
        def my_view(request):
            ...
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            ip = request.META.get("HTTP_X_FORWARDED_FOR", "")
            if ip:
                ip = ip.split(",")[0].strip()
            else:
                ip = request.META.get("REMOTE_ADDR", "unknown")

            key = f"ratelimit:{view_func.__name__}:{ip}"
            calls = cache.get(key, 0)

            if calls >= max_calls:
                return JsonResponse(
                    {"error": "Too many requests. Please wait a moment and try again."},
                    status=429
                )

            cache.set(key, calls + 1, timeout=period)
            return view_func(request, *args, **kwargs)
        return wrapped
    return decorator