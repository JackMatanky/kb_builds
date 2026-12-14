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
"""Pure-Python S-expression parser and normalizer for KiCad/DSN files."""

from __future__ import annotations

import json
import re
from typing import Any

TOKEN = re.compile(r'\s*("(?:[^"\\]|\\.)*"|[()]|[^\s()"]+)')


class BridgeError(Exception):
    """Error raised when KiCad/DSN serialization or preservation fails."""


def parse_sexpr(text: str) -> list[Any]:
    """Read API-produced S-expressions, keeping quoted vs. unquoted atoms."""
    stack: list[list[Any]] = []
    roots: list[list[Any]] = []
    offset = 0
    while offset < len(text):
        match = TOKEN.match(text, offset)
        if not match:
            if not text[offset:].strip():
                break
            raise BridgeError(
                f"unrepresentable KiCad serialization at offset {offset}"
            )
        token = match.group(1)
        offset = match.end()
        if token == "(":
            node: list[Any] = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif token == ")":
            if not stack or not stack[-1]:
                raise BridgeError("invalid KiCad serialization")
            stack.pop()
        elif stack:
            stack[-1].append(token)
        else:
            raise BridgeError("unexpected atom outside KiCad serialization")
    if stack or len(roots) != 1:
        raise BridgeError("incomplete KiCad serialization")
    return roots[0]


def sexpr_key(value: Any) -> str:
    """Return a deterministic compact JSON key for an S-expression value."""
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def normalize(node: Any, copper: bool = False) -> Any:
    """Normalize an S-expression AST by stripping volatile nodes."""
    if not isinstance(node, list):
        return node
    if not node or not isinstance(node[0], str):
        raise BridgeError("unrepresentable KiCad item")
    if node[0] in {"group", "members", "generated"}:
        raise BridgeError(
            "UUID-linked groups/generators cannot be verified safely"
        )
    result: list[Any] = [node[0]]
    for child in node[1:]:
        if isinstance(child, list):
            if child and child[0] in {"uuid", "tstamp"}:
                continue
            if (
                node[0] == "zone"
                and child
                and child[0] in {"filled_polygon", "fill_segments"}
            ):
                continue
            if copper and child and child[0] == "locked":
                continue
            result.append(normalize(child))
        elif not (copper and child == "locked"):
            result.append(child)
    # Item ordering is not identity; point/vertex sequences remain ordered.
    if node[0] == "footprint":
        atoms = [child for child in result[1:] if not isinstance(child, list)]
        children = sorted(
            (child for child in result[1:] if isinstance(child, list)),
            key=sexpr_key,
        )
        result = [result[0]] + atoms + children
    return result
