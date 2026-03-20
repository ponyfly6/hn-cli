"""Structured output helpers for hn-cli."""

from __future__ import annotations

import json
import os
import sys
from typing import Any, Callable

import click
import yaml

from .constants import SCHEMA_VERSION

_OUTPUT_ENV = "OUTPUT"


def default_structured_format(*, as_json: bool, as_yaml: bool) -> str | None:
    """Resolve the active structured output mode."""
    if as_json and as_yaml:
        raise click.UsageError("Use only one of --json or --yaml.")
    if as_yaml:
        return "yaml"
    if as_json:
        return "json"

    output_mode = os.getenv(_OUTPUT_ENV, "auto").strip().lower()
    if output_mode == "yaml":
        return "yaml"
    if output_mode == "json":
        return "json"
    if output_mode == "rich":
        return None
    if not sys.stdout.isatty():
        return "yaml"
    return None


def structured_output_options(command: Callable) -> Callable:
    """Add shared structured output flags to a Click command."""
    command = click.option("--yaml", "as_yaml", is_flag=True, help="Output as YAML.")(command)
    command = click.option("--json", "as_json", is_flag=True, help="Output as JSON.")(command)
    return command


def success_payload(data: Any) -> dict[str, Any]:
    """Wrap success data in the shared envelope."""
    return {
        "ok": True,
        "schema_version": SCHEMA_VERSION,
        "data": data,
    }


def error_payload(code: str, message: str, *, details: Any | None = None) -> dict[str, Any]:
    """Wrap error data in the shared envelope."""
    error: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        error["details"] = details
    return {
        "ok": False,
        "schema_version": SCHEMA_VERSION,
        "error": error,
    }


def emit_structured(data: Any, *, as_json: bool, as_yaml: bool) -> bool:
    """Emit a structured success payload when enabled."""
    fmt = default_structured_format(as_json=as_json, as_yaml=as_yaml)
    if fmt is None:
        return False
    payload = data if _is_wrapped_payload(data) else success_payload(data)
    if fmt == "json":
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        click.echo(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False, default_flow_style=False))
    return True


def emit_error(code: str, message: str, *, as_json: bool | None = None, as_yaml: bool | None = None) -> bool:
    """Emit a structured error payload when enabled."""
    if as_json is None or as_yaml is None:
        ctx = click.get_current_context(silent=True)
        params = ctx.params if ctx is not None else {}
        as_json = bool(params.get("as_json", False)) if as_json is None else as_json
        as_yaml = bool(params.get("as_yaml", False)) if as_yaml is None else as_yaml

    fmt = default_structured_format(as_json=bool(as_json), as_yaml=bool(as_yaml))
    if fmt is None:
        return False

    payload = error_payload(code, message)
    if fmt == "json":
        click.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        click.echo(yaml.safe_dump(payload, allow_unicode=True, sort_keys=False, default_flow_style=False))
    return True


def _is_wrapped_payload(data: Any) -> bool:
    return isinstance(data, dict) and data.get("schema_version") == SCHEMA_VERSION and "ok" in data
