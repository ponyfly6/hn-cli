"""HTTP client for Hacker News official and Algolia APIs."""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any

import httpx

from .constants import (
    ALGOLIA_BASE_URL,
    DEFAULT_FETCH_COUNT,
    DEFAULT_TIMEOUT,
    FIREBASE_BASE_URL,
    HN_BASE_URL,
    LIST_ENDPOINTS,
    MAX_COMMENT_FETCH,
    MAX_FETCH_COUNT,
)
from .exceptions import InvalidInputError, NetworkError, NotFoundError
from .formatter import html_to_text

logger = logging.getLogger(__name__)

_HN_ITEM_RE = re.compile(r"(?:item\?id=)(\d+)")


class HNClient:
    """Thin client for Hacker News read-only workflows."""

    def __init__(self, *, timeout: float = DEFAULT_TIMEOUT) -> None:
        self.timeout = timeout
        self._client = httpx.Client(
            timeout=timeout,
            headers={"User-Agent": "hn-cli/0.1.0 (+https://github.com/ponyfly6/hn-cli)"},
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "HNClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def fetch_list(self, source: str, limit: int = DEFAULT_FETCH_COUNT) -> dict[str, Any]:
        """Fetch a ranked Hacker News story list."""
        if source not in LIST_ENDPOINTS:
            raise InvalidInputError(f"Unsupported list: {source}")
        limit = _resolve_limit(limit)
        ids = self._get_json(f"{FIREBASE_BASE_URL}/{LIST_ENDPOINTS[source]}.json")
        selected_ids = [item_id for item_id in ids[:limit] if isinstance(item_id, int)]
        items = [self._summarize_item(item) for item in self.fetch_items(selected_ids)]
        return {"source": source, "count": len(items), "items": items}

    def fetch_items(self, item_ids: list[int]) -> list[dict[str, Any]]:
        """Fetch multiple HN items while preserving input order."""
        if not item_ids:
            return []

        results: dict[int, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=min(8, len(item_ids))) as executor:
            future_map = {
                executor.submit(self._fetch_item_raw, item_id): item_id for item_id in item_ids
            }
            for future in as_completed(future_map):
                item_id = future_map[future]
                try:
                    raw = future.result()
                except NotFoundError:
                    logger.debug("Item %s disappeared during list fetch", item_id)
                    continue
                results[item_id] = self._normalize_official_item(raw)

        return [results[item_id] for item_id in item_ids if item_id in results]

    def fetch_item(self, item_id: int) -> dict[str, Any]:
        """Fetch a single HN item from the official API."""
        return self._normalize_official_item(self._fetch_item_raw(item_id))

    def fetch_user(self, user_id: str) -> dict[str, Any]:
        """Fetch an HN user profile from the official API."""
        data = self._get_json(f"{FIREBASE_BASE_URL}/user/{user_id}.json")
        if not data:
            raise NotFoundError(f"User {user_id} not found")
        submitted = data.get("submitted") or []
        return {
            "id": data.get("id"),
            "created_at": data.get("created"),
            "karma": data.get("karma"),
            "about": html_to_text(data.get("about")),
            "about_html": data.get("about"),
            "submitted_count": len(submitted),
        }

    def search_stories(
        self,
        query: str,
        *,
        page: int = 0,
        hits_per_page: int = DEFAULT_FETCH_COUNT,
        newest_first: bool = False,
    ) -> dict[str, Any]:
        """Search HN stories via Algolia."""
        if not query.strip():
            raise InvalidInputError("Query is required")
        if page < 0:
            raise InvalidInputError("--page must be 0 or greater")
        hits_per_page = _resolve_limit(hits_per_page)

        endpoint = "search_by_date" if newest_first else "search"
        payload = self._get_json(
            f"{ALGOLIA_BASE_URL}/{endpoint}",
            params={
                "query": query,
                "tags": "story",
                "page": page,
                "hitsPerPage": hits_per_page,
            },
        )
        hits = [self._normalize_search_hit(hit) for hit in payload.get("hits", [])]
        return {
            "query": query,
            "page": payload.get("page", page),
            "hits_per_page": payload.get("hitsPerPage", hits_per_page),
            "total_pages": payload.get("nbPages", 0),
            "total_hits": payload.get("nbHits", len(hits)),
            "sort": "date" if newest_first else "relevance",
            "items": hits,
        }

    def fetch_comment_tree(
        self,
        item_id: int,
        *,
        max_depth: int | None = None,
        max_comments: int = MAX_COMMENT_FETCH,
    ) -> dict[str, Any]:
        """Fetch an item with recursively expanded comments."""
        if max_depth is not None and max_depth < 0:
            raise InvalidInputError("--max-depth must be 0 or greater")
        if max_comments <= 0:
            raise InvalidInputError("--max-comments must be greater than 0")

        try:
            payload = self._get_json(f"{ALGOLIA_BASE_URL}/items/{item_id}")
            if payload:
                return self._normalize_algolia_item_tree(payload, max_depth=max_depth)
        except NetworkError:
            logger.debug("Algolia comment fetch failed for %s, falling back to official API", item_id)

        return self._fetch_comment_tree_official(item_id, max_depth=max_depth, max_comments=max_comments)

    def parse_target(self, value: str) -> int:
        """Parse an item ID or HN item URL into an integer ID."""
        raw = value.strip()
        if not raw:
            raise InvalidInputError("Item target is required")
        if raw.isdigit():
            return int(raw)
        match = _HN_ITEM_RE.search(raw)
        if match:
            return int(match.group(1))
        raise InvalidInputError(f"Invalid Hacker News item target: {value}")

    def _fetch_comment_tree_official(
        self,
        item_id: int,
        *,
        max_depth: int | None,
        max_comments: int,
    ) -> dict[str, Any]:
        remaining = {"count": max_comments}
        item = self.fetch_item(item_id)
        if max_depth == 0:
            item["children"] = []
            return item

        def build(comment_id: int, depth: int) -> dict[str, Any] | None:
            if remaining["count"] <= 0:
                return None
            remaining["count"] -= 1
            raw = self._fetch_item_raw(comment_id)
            node = self._normalize_official_comment(raw)
            if max_depth is None or depth < max_depth:
                children: list[dict[str, Any]] = []
                for child_id in raw.get("kids", []):
                    child = build(child_id, depth + 1)
                    if child is not None:
                        children.append(child)
                node["children"] = children
            else:
                node["children"] = []
            return node

        children = []
        for child_id in item.get("kids", []):
            node = build(int(child_id), 1)
            if node is not None:
                children.append(node)

        item["children"] = children
        return item

    def _fetch_item_raw(self, item_id: int) -> dict[str, Any]:
        data = self._get_json(f"{FIREBASE_BASE_URL}/item/{item_id}.json")
        if not data:
            raise NotFoundError(f"Item {item_id} not found")
        return data

    def _get_json(self, url: str, *, params: dict[str, Any] | None = None) -> Any:
        try:
            response = self._client.get(url, params=params)
            response.raise_for_status()
            return response.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code == 404:
                raise NotFoundError(f"Resource not found: {url}") from None
            raise NetworkError(f"HTTP {exc.response.status_code} for {url}") from None
        except httpx.HTTPError as exc:
            raise NetworkError(str(exc)) from None
        except ValueError as exc:
            raise NetworkError(f"Invalid JSON from {url}: {exc}") from None

    def _normalize_official_item(self, data: dict[str, Any]) -> dict[str, Any]:
        item_id = data.get("id")
        return {
            "id": item_id,
            "type": data.get("type"),
            "title": data.get("title"),
            "author": data.get("by"),
            "points": data.get("score"),
            "created_at": data.get("time"),
            "url": data.get("url"),
            "hn_url": f"{HN_BASE_URL}/item?id={item_id}" if item_id is not None else None,
            "text": html_to_text(data.get("text")),
            "text_html": data.get("text"),
            "comments_count": data.get("descendants"),
            "parent": data.get("parent"),
            "kids": data.get("kids", []),
            "dead": bool(data.get("dead")),
            "deleted": bool(data.get("deleted")),
        }

    def _normalize_official_comment(self, data: dict[str, Any]) -> dict[str, Any]:
        item_id = data.get("id")
        return {
            "id": item_id,
            "type": data.get("type", "comment"),
            "author": data.get("by"),
            "points": data.get("score"),
            "created_at": data.get("time"),
            "text": html_to_text(data.get("text")),
            "text_html": data.get("text"),
            "hn_url": f"{HN_BASE_URL}/item?id={item_id}" if item_id is not None else None,
            "dead": bool(data.get("dead")),
            "deleted": bool(data.get("deleted")),
        }

    def _normalize_search_hit(self, hit: dict[str, Any]) -> dict[str, Any]:
        item_id = int(hit["objectID"])
        return {
            "id": item_id,
            "type": "story",
            "title": hit.get("title") or hit.get("story_title") or f"Item {item_id}",
            "author": hit.get("author"),
            "points": hit.get("points"),
            "created_at": hit.get("created_at"),
            "url": hit.get("url"),
            "hn_url": f"{HN_BASE_URL}/item?id={item_id}",
            "text": html_to_text(hit.get("story_text") or hit.get("comment_text")),
            "comments_count": hit.get("num_comments"),
            "tags": hit.get("_tags", []),
        }

    def _normalize_algolia_item_tree(
        self, payload: dict[str, Any], *, max_depth: int | None
    ) -> dict[str, Any]:
        item_id = payload.get("id")
        item = {
            "id": item_id,
            "type": payload.get("type"),
            "title": payload.get("title"),
            "author": payload.get("author"),
            "points": payload.get("points"),
            "created_at": payload.get("created_at"),
            "url": payload.get("url"),
            "hn_url": f"{HN_BASE_URL}/item?id={item_id}" if item_id is not None else None,
            "text": html_to_text(payload.get("text")),
            "text_html": payload.get("text"),
            "comments_count": payload.get("num_comments") or len(payload.get("children", [])),
            "children": [],
        }

        def normalize_comment(node: dict[str, Any], depth: int) -> dict[str, Any] | None:
            if max_depth is not None and depth > max_depth:
                return None
            children: list[dict[str, Any]] = []
            for child in node.get("children", []):
                normalized = normalize_comment(child, depth + 1)
                if normalized is not None:
                    children.append(normalized)

            return {
                "id": node.get("id"),
                "type": node.get("type", "comment"),
                "author": node.get("author"),
                "points": node.get("points"),
                "created_at": node.get("created_at"),
                "text": html_to_text(node.get("text")),
                "text_html": node.get("text"),
                "hn_url": f"{HN_BASE_URL}/item?id={node.get('id')}" if node.get("id") else None,
                "children": children,
            }

        for child in payload.get("children", []):
            normalized = normalize_comment(child, 1)
            if normalized is not None:
                item["children"].append(normalized)

        return item

    def _summarize_item(self, item: dict[str, Any]) -> dict[str, Any]:
        return {
            "id": item.get("id"),
            "type": item.get("type"),
            "title": item.get("title"),
            "author": item.get("author"),
            "points": item.get("points"),
            "created_at": item.get("created_at"),
            "url": item.get("url"),
            "hn_url": item.get("hn_url"),
            "text": item.get("text"),
            "comments_count": item.get("comments_count"),
            "dead": item.get("dead"),
            "deleted": item.get("deleted"),
        }


def _resolve_limit(value: int) -> int:
    if value <= 0:
        raise InvalidInputError("--max must be greater than 0")
    return min(value, MAX_FETCH_COUNT)
