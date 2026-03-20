from __future__ import annotations

import json
import time

from hn_cli import cache


def test_save_and_resolve_cache(tmp_path, monkeypatch) -> None:
    cache_file = tmp_path / "last_results.json"
    monkeypatch.setattr(cache, "RESULT_CACHE_FILE", cache_file)

    cache.save_result_cache(
        [
            {"id": 10, "title": "Hello", "url": "https://example.com", "hn_url": "https://news.ycombinator.com/item?id=10"},
            {"id": 11, "title": "World", "url": None, "hn_url": "https://news.ycombinator.com/item?id=11"},
        ],
        "top",
    )

    item, size = cache.resolve_cached_item(2)

    assert size == 2
    assert item is not None
    assert item["id"] == 11


def test_stale_cache_returns_none(tmp_path, monkeypatch) -> None:
    cache_file = tmp_path / "last_results.json"
    payload = {
        "created_at": time.time() - 4000,
        "items": [{"index": 1, "id": 1}],
    }
    cache_file.write_text(json.dumps(payload), encoding="utf-8")
    monkeypatch.setattr(cache, "RESULT_CACHE_FILE", cache_file)

    item, size = cache.resolve_cached_item(1)

    assert item is None
    assert size == 0
