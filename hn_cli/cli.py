"""CLI entry point for hn-cli."""

from __future__ import annotations

import logging
import sys
import webbrowser
from typing import Any, Callable

import click
from rich.console import Console

from . import __version__
from .cache import resolve_cached_item, save_result_cache
from .client import HNClient
from .exceptions import HNError, InvalidInputError
from .formatter import print_comment_tree, print_item, print_story_table, print_user
from .output import emit_error, emit_structured, structured_output_options

console = Console(stderr=True)


def _get_client() -> HNClient:
    return HNClient()


def _setup_logging(verbose: bool) -> None:
    level = logging.DEBUG if verbose else logging.WARNING
    logging.basicConfig(level=level, format="%(levelname)s %(name)s: %(message)s", stream=sys.stderr)


@click.group()
@click.version_option(version=__version__, prog_name="hn")
@click.option("-v", "--verbose", is_flag=True, help="Enable verbose logging.")
def cli(verbose: bool) -> None:
    """hn-cli: browse Hacker News from the terminal."""
    _setup_logging(verbose)


def _handle_errors(action: Callable[[], Any]) -> Any:
    try:
        return action()
    except HNError as exc:
        if emit_error(exc.error_code, str(exc)):
            raise SystemExit(1) from None
        console.print(f"[red]❌ {exc}[/red]")
        raise SystemExit(1) from None


def _resolve_item_id(target: str) -> int:
    if target.isdigit():
        cached, _ = resolve_cached_item(int(target))
        if cached and cached.get("id") is not None:
            return int(cached["id"])
    with _get_client() as client:
        return client.parse_target(target)


def _list_command(source: str, label: str) -> Callable[..., None]:
    @cli.command(name=source)
    @click.option("--max", "max_count", default=20, show_default=True, help="Max items to fetch.")
    @structured_output_options
    def command(max_count: int, as_json: bool, as_yaml: bool) -> None:
        """Fetch a built-in Hacker News list."""

        def run() -> None:
            with _get_client() as client:
                data = client.fetch_list(source, limit=max_count)
            save_result_cache(data["items"], source)
            if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
                return
            print_story_table(data["items"], title=label)

        _handle_errors(run)

    return command


for _source, _label in (
    ("top", "Top Stories"),
    ("new", "New Stories"),
    ("best", "Best Stories"),
    ("ask", "Ask HN"),
    ("show", "Show HN"),
    ("jobs", "Jobs"),
):
    _list_command(_source, _label)


@cli.command()
@click.argument("query")
@click.option("--page", default=0, show_default=True, help="Zero-based result page.")
@click.option("--max", "max_count", default=20, show_default=True, help="Results per page.")
@structured_output_options
def search(query: str, page: int, max_count: int, as_json: bool, as_yaml: bool) -> None:
    """Search Hacker News stories by relevance."""

    def run() -> None:
        with _get_client() as client:
            data = client.search_stories(query, page=page, hits_per_page=max_count)
        save_result_cache(data["items"], f"search:{query}")
        if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
            return
        print_story_table(data["items"], title=f'Search: "{query}"')
        console.print(
            f"[dim]page {data['page'] + 1}/{max(data['total_pages'], 1)} · {data['total_hits']} hits[/dim]"
        )

    _handle_errors(run)


@cli.command()
@click.argument("query")
@click.option("--page", default=0, show_default=True, help="Zero-based result page.")
@click.option("--max", "max_count", default=20, show_default=True, help="Results per page.")
@structured_output_options
def latest(query: str, page: int, max_count: int, as_json: bool, as_yaml: bool) -> None:
    """Search Hacker News stories ordered by date."""

    def run() -> None:
        with _get_client() as client:
            data = client.search_stories(
                query,
                page=page,
                hits_per_page=max_count,
                newest_first=True,
            )
        save_result_cache(data["items"], f"latest:{query}")
        if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
            return
        print_story_table(data["items"], title=f'Latest: "{query}"')
        console.print(
            f"[dim]page {data['page'] + 1}/{max(data['total_pages'], 1)} · {data['total_hits']} hits[/dim]"
        )

    _handle_errors(run)


@cli.command()
@click.argument("target")
@structured_output_options
def item(target: str, as_json: bool, as_yaml: bool) -> None:
    """Show a single item by ID, HN URL, or cached short index."""

    def run() -> None:
        item_id = _resolve_item_id(target)
        with _get_client() as client:
            data = client.fetch_item(item_id)
        if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
            return
        print_item(data)

    _handle_errors(run)


@cli.command()
@click.argument("target")
@click.option("--max-depth", type=int, default=None, help="Limit rendered comment depth.")
@click.option("--max-comments", default=200, show_default=True, help="Limit comment fetch count.")
@structured_output_options
def comments(
    target: str,
    max_depth: int | None,
    max_comments: int,
    as_json: bool,
    as_yaml: bool,
) -> None:
    """Show a comment tree by ID, HN URL, or cached short index."""

    def run() -> None:
        item_id = _resolve_item_id(target)
        with _get_client() as client:
            data = client.fetch_comment_tree(item_id, max_depth=max_depth, max_comments=max_comments)
        if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
            return
        print_comment_tree(data, max_depth=max_depth)

    _handle_errors(run)


@cli.command()
@click.argument("user_id")
@structured_output_options
def user(user_id: str, as_json: bool, as_yaml: bool) -> None:
    """Show a Hacker News user profile."""

    def run() -> None:
        with _get_client() as client:
            data = client.fetch_user(user_id)
        if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
            return
        print_user(data)

    _handle_errors(run)


@cli.command()
@click.argument("target")
@click.option("--comments", "open_comments", is_flag=True, help="Open the discussion page.")
@structured_output_options
def open(target: str, open_comments: bool, as_json: bool, as_yaml: bool) -> None:
    """Open a story URL or comments page in the default browser."""

    def run() -> None:
        item_id, payload = _resolve_open_target(target)
        url = payload.get("hn_url") if open_comments else payload.get("url") or payload.get("hn_url")
        if not url:
            raise InvalidInputError(f"Item {item_id} has no URL to open")
        opened = webbrowser.open(url)
        data = {"id": item_id, "opened": opened, "url": url, "comments": open_comments}
        if emit_structured(data, as_json=as_json, as_yaml=as_yaml):
            return
        console.print(f"[green]Opened[/green] {url}")

    _handle_errors(run)


def _resolve_open_target(target: str) -> tuple[int, dict[str, Any]]:
    if target.isdigit():
        cached, _ = resolve_cached_item(int(target))
        if cached and cached.get("id") is not None:
            return int(cached["id"]), cached

    item_id = _resolve_item_id(target)
    with _get_client() as client:
        item = client.fetch_item(item_id)
    return item_id, item


if __name__ == "__main__":
    cli()
