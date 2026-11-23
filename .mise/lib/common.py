#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# [tool.ruff]
# line-length = 80
# [tool.ruff.lint]
# select = ["E", "F", "W", "I", "D"]
# ignore = ["D203", "D213", "D400", "D415"]
# [tool.ruff.lint.isort]
# combine-as-imports = true
# [tool.ruff.format]
# quote-style = "double"
# indent-style = "space"
# ///
"""Shared pure-stdlib file, hashing, and strict JSON helpers."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def require_file(path: str | Path) -> Path:
    """Return path after verifying it exists, is non-empty, and is readable."""
    target = Path(path)
    if not target.is_file() or not target.stat().st_size:
        raise ValueError(f"missing or empty artifact: {target}")
    with target.open("rb") as stream:
        if not stream.read(1):
            raise ValueError(f"unreadable artifact: {target}")
    return target


def sha256(path: str | Path) -> str:
    """Return the hex SHA-256 digest of a file."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path: str | Path, value: Any) -> None:
    """Write deterministic formatted JSON with a trailing newline."""
    text = json.dumps(value, indent=2, sort_keys=True) + "\n"
    Path(path).write_text(text, encoding="utf-8")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate keys when decoding a JSON object."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON field: {key}")
        result[key] = value
    return result


def _reject_constant(value: str) -> Any:
    """Reject non-finite JSON numeric constants."""
    raise ValueError(f"nonfinite JSON number: {value}")


def parse_json_unique(text: str) -> Any:
    """Parse JSON text while rejecting duplicate keys and non-finite numbers."""
    return json.loads(
        text,
        object_pairs_hook=_unique_object,
        parse_constant=_reject_constant,
    )


def load_json_unique(path: str | Path) -> Any:
    """Read and strictly parse a UTF-8 JSON file."""
    return parse_json_unique(Path(path).read_text(encoding="utf-8"))
