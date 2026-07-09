"""Backward-compatible re-exports — prefer utils.cache."""

from utils.cache import get_cached, invalidate_all, lookup_cache, set_cached, store_cache

__all__ = ["get_cached", "set_cached", "invalidate_all", "lookup_cache", "store_cache"]
