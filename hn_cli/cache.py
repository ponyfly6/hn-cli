"""Short-index cache for the last displayed Hacker News result set."""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from .constants import RESULT_CACHE_FILE

logger = logging.getLogger(__name__)

_TTL = 3600


def save_result_cache(items: list[dict[str, Any]], source: str) -> None:
    """Persist a result set for short-index navigation."""
    if not items:
        return

    try:
        RESULT_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "source": source,
            "created_at": time.time(),
            "items": [
                {
                    "index": index + 1,
                    "id": item.get("id"),
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "hn_url": item.get("hn_url"),
                }
                for index, item in enumerate(items)
                if item.get("id") is not None
            ],
        }
        RESULT_CACHE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except OSError as exc:
        logger.debug("Failed to save cache: %s", exc)


def resolve_cached_item(index: int) -> tuple[dict[str, Any] | None, int]:
    """Resolve a 1-based cached index to an item payload."""
    if index <= 0:
        return None, 0

    entries = _load_cache()
    if entries is None:
        return None, 0

    for entry in entries:
        if entry.get("index") == index:
            return entry, len(entries)
    return None, len(entries)


def _load_cache() -> list[dict[str, Any]] | None:
    try:
        if not RESULT_CACHE_FILE.exists():
            return None
        payload = json.loads(RESULT_CACHE_FILE.read_text(encoding="utf-8"))
        if time.time() - payload.get("created_at", 0) > _TTL:
            return None
        entries = payload.get("items", [])
        if not isinstance(entries, list):
            return None
        return [entry for entry in entries if isinstance(entry, dict)]
    except (OSError, json.JSONDecodeError):
        return None
