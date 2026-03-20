from __future__ import annotations

import yaml
from click.testing import CliRunner

from hn_cli.cli import cli
from hn_cli.exceptions import InvalidInputError


class FakeClient:
    def __init__(self) -> None:
        self.closed = False

    def __enter__(self) -> "FakeClient":
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.closed = True

    def close(self) -> None:
        self.closed = True

    def parse_target(self, value: str) -> int:
        return int(value)

    def fetch_list(self, source: str, limit: int = 20):
        return {
            "source": source,
            "count": 1,
            "items": [
                {
                    "id": 101,
                    "title": f"{source} story",
                    "author": "alice",
                    "points": 42,
                    "comments_count": 10,
                    "created_at": 1700000000,
                    "url": "https://example.com",
                    "hn_url": "https://news.ycombinator.com/item?id=101",
                }
            ],
        }

    def search_stories(self, query: str, *, page: int = 0, hits_per_page: int = 20, newest_first: bool = False):
        return {
            "query": query,
            "page": page,
            "hits_per_page": hits_per_page,
            "total_pages": 2,
            "total_hits": 25,
            "sort": "date" if newest_first else "relevance",
            "items": [
                {
                    "id": 201,
                    "title": f"hit for {query}",
                    "author": "bob",
                    "points": 7,
                    "comments_count": 3,
                    "created_at": "2026-03-20T00:00:00Z",
                    "url": "https://example.com/story",
                    "hn_url": "https://news.ycombinator.com/item?id=201",
                }
            ],
        }

    def fetch_item(self, item_id: int):
        return {
            "id": item_id,
            "type": "story",
            "title": "Example Item",
            "author": "carol",
            "points": 9,
            "comments_count": 2,
            "created_at": 1700000000,
            "url": "https://example.com/item",
            "hn_url": f"https://news.ycombinator.com/item?id={item_id}",
            "text": "hello",
            "kids": [1, 2],
        }

    def fetch_comment_tree(self, item_id: int, *, max_depth=None, max_comments: int = 200):
        return {
            "id": item_id,
            "type": "story",
            "title": "Thread",
            "author": "dave",
            "points": 10,
            "comments_count": 1,
            "created_at": "2026-03-20T00:00:00Z",
            "url": "https://example.com/thread",
            "hn_url": f"https://news.ycombinator.com/item?id={item_id}",
            "children": [
                {
                    "id": 301,
                    "author": "erin",
                    "points": 1,
                    "created_at": "2026-03-20T00:01:00Z",
                    "text": "first",
                    "children": [],
                }
            ],
        }

    def fetch_user(self, user_id: str):
        return {
            "id": user_id,
            "karma": 100,
            "created_at": 1700000000,
            "about": "about me",
            "submitted_count": 12,
        }


def test_help_lists_commands() -> None:
    runner = CliRunner()
    result = runner.invoke(cli, ["--help"])

    assert result.exit_code == 0
    for command in ["top", "new", "best", "ask", "show", "jobs", "search", "latest", "item", "comments", "user", "open"]:
        assert command in result.output


def test_top_yaml_output(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    runner = CliRunner()

    result = runner.invoke(cli, ["top", "--yaml"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["ok"] is True
    assert payload["data"]["source"] == "top"
    assert payload["data"]["items"][0]["id"] == 101
    assert "kids" not in payload["data"]["items"][0]


def test_search_json_output(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    runner = CliRunner()

    result = runner.invoke(cli, ["search", "python", "--json"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["data"]["query"] == "python"
    assert payload["data"]["items"][0]["id"] == 201


def test_latest_yaml_output(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    runner = CliRunner()

    result = runner.invoke(cli, ["latest", "agents", "--yaml"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["data"]["sort"] == "date"


def test_item_resolves_cached_index(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    monkeypatch.setattr(
        "hn_cli.cli.resolve_cached_item",
        lambda index: ({"index": 3, "id": 999, "hn_url": "https://news.ycombinator.com/item?id=999"}, 5),
    )
    runner = CliRunner()

    result = runner.invoke(cli, ["item", "3", "--yaml"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["data"]["id"] == 999


def test_comments_output(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    runner = CliRunner()

    result = runner.invoke(cli, ["comments", "42", "--yaml"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["data"]["id"] == 42
    assert payload["data"]["children"][0]["author"] == "erin"


def test_user_output(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    runner = CliRunner()

    result = runner.invoke(cli, ["user", "pg", "--yaml"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["data"]["id"] == "pg"
    assert payload["data"]["karma"] == 100


def test_open_uses_cached_index(monkeypatch) -> None:
    monkeypatch.setattr("hn_cli.cli._get_client", lambda: FakeClient())
    monkeypatch.setattr(
        "hn_cli.cli.resolve_cached_item",
        lambda index: (
            {
                "index": 1,
                "id": 201,
                "url": "https://example.com/story",
                "hn_url": "https://news.ycombinator.com/item?id=201",
            },
            1,
        ),
    )
    opened: list[str] = []
    monkeypatch.setattr("hn_cli.cli.webbrowser.open", lambda url: opened.append(url) or True)
    runner = CliRunner()

    result = runner.invoke(cli, ["open", "1", "--comments", "--yaml"])

    assert result.exit_code == 0
    payload = yaml.safe_load(result.output)
    assert payload["data"]["opened"] is True
    assert opened == ["https://news.ycombinator.com/item?id=201"]


def test_invalid_target_returns_structured_error(monkeypatch) -> None:
    monkeypatch.setattr(
        "hn_cli.cli.resolve_cached_item",
        lambda index: (None, 0),
    )

    class BrokenClient(FakeClient):
        def parse_target(self, value: str) -> int:
            raise InvalidInputError("bad")

    monkeypatch.setattr("hn_cli.cli._get_client", lambda: BrokenClient())
    runner = CliRunner()

    result = runner.invoke(cli, ["item", "not-a-target", "--yaml"])

    assert result.exit_code == 1
    payload = yaml.safe_load(result.output)
    assert payload["ok"] is False
