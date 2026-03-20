"""Shared constants for hn-cli."""

from __future__ import annotations

from pathlib import Path

FIREBASE_BASE_URL = "https://hacker-news.firebaseio.com/v0"
ALGOLIA_BASE_URL = "https://hn.algolia.com/api/v1"
HN_BASE_URL = "https://news.ycombinator.com"

CONFIG_DIR = Path.home() / ".hn-cli"
RESULT_CACHE_FILE = CONFIG_DIR / "last_results.json"

DEFAULT_TIMEOUT = 20.0
DEFAULT_FETCH_COUNT = 20
MAX_FETCH_COUNT = 100
MAX_COMMENT_FETCH = 200

SCHEMA_VERSION = "1"

LIST_ENDPOINTS = {
    "top": "topstories",
    "new": "newstories",
    "best": "beststories",
    "ask": "askstories",
    "show": "showstories",
    "jobs": "jobstories",
}
