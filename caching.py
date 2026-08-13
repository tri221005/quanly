"""
Caching module for dashboard APIs using fastapi-cache2
Supports both memory and Redis backends
"""

import json
import time
from functools import wraps
from typing import Any, Callable, Optional

# Try to import fastapi-cache2, fallback to simple in-memory cache
try:
    from fastapi_cache import FastAPICache
    from fastapi_cache.backends.inmemory import InMemoryBackend
    from fastapi_cache.backends.redis import RedisBackend
    from fastapi_cache.decorator import cache as _cache

    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False


# Simple in-memory cache fallback
class SimpleCache:
    """Simple in-memory cache when fastapi-cache2 is not available"""

    def __init__(self):
        self._cache = {}
        self._ttl = {}

    def get(self, key: str) -> Optional[Any]:
        if key in self._cache:
            if key in self._ttl and time.time() < self._ttl[key]:
                return self._cache[key]
            else:
                # Expired
                del self._cache[key]
                if key in self._ttl:
                    del self._ttl[key]
        return None

    def set(self, key: str, value: Any, ttl: int = 60):
        self._cache[key] = value
        self._ttl[key] = time.time() + ttl

    def clear(self):
        self._cache.clear()
        self._ttl.clear()


simple_cache = SimpleCache()


def init_cache(redis_url: Optional[str] = None):
    """Initialize cache backend"""
    if not CACHE_AVAILABLE:
        print("⚠️ fastapi-cache2 not installed, using simple in-memory cache")
        return simple_cache

    try:
        if redis_url:
            import redis

            redis_client = redis.from_url(redis_url)
            FastAPICache.init(RedisBackend(redis_client), prefix="fastapi-cache")
            print("✅ Redis cache initialized")
        else:
            FastAPICache.init(InMemoryBackend(), prefix="fastapi-cache")
            print("✅ In-memory cache initialized")

        return FastAPICache

    except Exception as e:
        print(f"⚠️ Cache initialization failed: {e}, falling back to simple cache")
        return simple_cache


def cache(ttl: int = 60, namespace: str = "", key_builder: Optional[Callable] = None):
    """
    Cache decorator for FastAPI endpoints

    Args:
        ttl: Time to live in seconds
        namespace: Cache namespace
        key_builder: Custom key builder function
    """

    def decorator(func):
        if CACHE_AVAILABLE:

            @_cache(expire=ttl, namespace=namespace)
            @wraps(func)
            async def wrapper(*args, **kwargs):
                return await func(*args, **kwargs)

            return wrapper
        else:
            # Fallback to simple cache
            @wraps(func)
            async def wrapper(*args, **kwargs):
                # Build cache key
                if key_builder:
                    key = f"{namespace}:{key_builder(func.__name__, args, kwargs)}"
                else:
                    key = f"{namespace}:{func.__name__}:{json.dumps(kwargs, sort_keys=True, default=str)}"

                cached = simple_cache.get(key)
                if cached is not None:
                    return cached

                result = await func(*args, **kwargs)
                simple_cache.set(key, result, ttl)
                return result

            return wrapper

    return decorator


def invalidate_cache(namespace: str = "", pattern: str = "*"):
    """Invalidate cache entries matching pattern"""
    if CACHE_AVAILABLE and hasattr(FastAPICache, "clear"):
        FastAPICache.clear(namespace=namespace)
    else:
        simple_cache.clear()


# ============================================================================
# PREDEFINED CACHE CONFIGURATIONS FOR DASHBOARD APIs
# ============================================================================


def cache_dashboard_data(ttl: int = 300):
    """Cache for dashboard data (5 minutes default)"""
    return cache(ttl=ttl, namespace="dashboard")


def cache_revenue_reports(ttl: int = 600):
    """Cache for revenue reports (10 minutes default)"""
    return cache(ttl=ttl, namespace="revenue")


def cache_inventory_data(ttl: int = 120):
    """Cache for inventory data (2 minutes default)"""
    return cache(ttl=ttl, namespace="inventory")


def cache_parking_status(ttl: int = 30):
    """Cache for parking status (30 seconds default - more real-time)"""
    return cache(ttl=ttl, namespace="parking")


def cache_statistics(ttl: int = 300):
    """Cache for statistics (5 minutes default)"""
    return cache(ttl=ttl, namespace="statistics")


# ============================================================================
# CACHE EVENT HANDLERS
# ============================================================================


def on_data_change(entity_type: str):
    """
    Decorator to invalidate cache when data changes

    Usage:
        @on_data_change('nuocmia')
        async def create_nuocmia_order(...):
            ...
    """

    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            result = await func(*args, **kwargs)

            # Invalidate related caches
            namespace_map = {
                "nuocmia": ["dashboard", "statistics"],
                "giuxe": ["dashboard", "parking", "statistics"],
                "tonkho": ["dashboard", "inventory", "statistics"],
                "nhaphang": ["dashboard", "inventory", "statistics"],
                "doanhthu": ["dashboard", "revenue", "statistics"],
            }

            namespaces_to_clear = namespace_map.get(entity_type, ["dashboard"])
            for namespace in namespaces_to_clear:
                invalidate_cache(namespace=namespace)

            return result

        return wrapper

    return decorator
