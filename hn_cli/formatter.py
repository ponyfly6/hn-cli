"""Rich renderers and shared text formatting helpers for hn-cli."""

from __future__ import annotations

from datetime import datetime, timezone
from html import unescape
from typing import Any
from urllib.parse import urlparse

from bs4 import BeautifulSoup
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.tree import Tree

console = Console(stderr=True)


def html_to_text(value: str | None) -> str | None:
    """Convert HN HTML fragments into plain text."""
    if not value:
        return None
    soup = BeautifulSoup(value, "html.parser")
    text = soup.get_text("\n", strip=True)
    text = unescape(text)
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def format_age(value: int | str | None) -> str:
    """Format a unix timestamp or ISO datetime as a relative age string."""
    if value is None:
        return "-"

    if isinstance(value, str):
        try:
            if value.endswith("Z"):
                dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            else:
                dt = datetime.fromisoformat(value)
        except ValueError:
            return value
    else:
        dt = datetime.fromtimestamp(value, tz=timezone.utc)

    now = datetime.now(timezone.utc)
    delta = max(int((now - dt).total_seconds()), 0)

    if delta < 60:
        return f"{delta}s"
    if delta < 3600:
        return f"{delta // 60}m"
    if delta < 86400:
        return f"{delta // 3600}h"
    if delta < 604800:
        return f"{delta // 86400}d"
    return f"{delta // 604800}w"


def host_for_url(url: str | None) -> str:
    """Extract a hostname for display."""
    if not url:
        return "news.ycombinator.com"
    parsed = urlparse(url)
    return parsed.netloc or "news.ycombinator.com"


def print_story_table(items: list[dict[str, Any]], *, title: str) -> None:
    """Render a list of stories in a compact table."""
    table = Table(title=title)
    table.add_column("#", justify="right", style="cyan", no_wrap=True)
    table.add_column("Pts", justify="right", style="green", no_wrap=True)
    table.add_column("Com", justify="right", style="magenta", no_wrap=True)
    table.add_column("Age", justify="right", style="yellow", no_wrap=True)
    table.add_column("By", style="blue", no_wrap=True)
    table.add_column("Title", overflow="fold")

    for index, item in enumerate(items, start=1):
        title_text = item.get("title") or "(no title)"
        host = host_for_url(item.get("url"))
        title_cell = f"{title_text}\n[{host}]"
        table.add_row(
            str(index),
            _fmt_number(item.get("points")),
            _fmt_number(item.get("comments_count")),
            format_age(item.get("created_at")),
            str(item.get("author") or "-"),
            title_cell,
        )

    console.print(table)


def print_item(item: dict[str, Any]) -> None:
    """Render a single item detail."""
    heading = item.get("title") or f"Item {item.get('id')}"
    body = Text()
    body.append(f"id: {item.get('id')}\n", style="cyan")
    body.append(f"type: {item.get('type') or '-'}\n")
    body.append(f"author: {item.get('author') or '-'}\n")
    body.append(f"points: {_fmt_number(item.get('points'))}\n")
    body.append(f"comments: {_fmt_number(item.get('comments_count'))}\n")
    body.append(f"age: {format_age(item.get('created_at'))}\n")
    body.append(f"url: {item.get('url') or item.get('hn_url')}\n")
    body.append(f"discussion: {item.get('hn_url')}\n")

    console.print(Panel(body, title=heading, expand=False))

    text = item.get("text")
    if text:
        console.print(Panel(text, title="Text", expand=False))


def print_user(user: dict[str, Any]) -> None:
    """Render a Hacker News user profile."""
    body = Text()
    body.append(f"id: {user.get('id')}\n", style="cyan")
    body.append(f"karma: {_fmt_number(user.get('karma'))}\n")
    body.append(f"created: {format_age(user.get('created_at'))}\n")
    body.append(f"submitted: {_fmt_number(user.get('submitted_count'))}\n")

    console.print(Panel(body, title=f"User {user.get('id')}", expand=False))

    about = user.get("about")
    if about:
        console.print(Panel(about, title="About", expand=False))


def print_comment_tree(item: dict[str, Any], *, max_depth: int | None = None) -> None:
    """Render a story header and its comment tree."""
    print_item(item)
    children = item.get("children", [])
    if not children:
        console.print("[yellow]No comments.[/yellow]")
        return

    title = item.get("title") or f"Item {item.get('id')}"
    tree = Tree(f"[bold]{title}[/bold]")
    for child in children:
        _add_comment_node(tree, child, depth=1, max_depth=max_depth)
    console.print(tree)


def _add_comment_node(parent: Tree, node: dict[str, Any], *, depth: int, max_depth: int | None) -> None:
    if max_depth is not None and depth > max_depth:
        return

    author = node.get("author") or "[deleted]"
    age = format_age(node.get("created_at"))
    points = _fmt_number(node.get("points"))
    label = f"[cyan]{author}[/cyan] [dim]{age} · {points} pts[/dim]"
    text = node.get("text") or "[dim](empty)[/dim]"
    branch = parent.add(f"{label}\n{text}")

    for child in node.get("children", []):
        _add_comment_node(branch, child, depth=depth + 1, max_depth=max_depth)


def _fmt_number(value: Any) -> str:
    return "-" if value is None else str(value)
