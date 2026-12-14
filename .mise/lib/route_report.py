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
"""Strict, position-aware comparison of KiCad DRC JSON reports.

Public functions raise ValueError for unreadable or indeterminate reports.
UUIDs, report timestamps, and track-length suffixes do not identify a violation.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from common import load_json_unique

_NET_NAME = re.compile(r"\[([^\[\]]+)\]")

_TRACK_LENGTH = re.compile(
    r", length [+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*"
    r"(?:mm|mils?|in|inch(?:es)?|µm|um)$"
)
_SECTIONS = ("violations", "unconnected_items", "schematic_parity")


class BoardOutcome(str, Enum):
    """Final per-board routing and verification outcome."""

    COMPLETE = "complete"
    INCOMPLETE = "incomplete"
    ERROR = "error"

    @property
    def exit_code(self) -> int:
        """Return process exit status associated with this outcome."""
        if self is BoardOutcome.ERROR:
            return 2
        if self is BoardOutcome.INCOMPLETE:
            return 1
        return 0


@dataclass(frozen=True)
class DrcPosition:
    """2D coordinate of a DRC violation item."""

    x: int | float
    y: int | float

    def to_dict(self) -> dict[str, int | float]:
        """Serialize position to a JSON-compatible dictionary."""
        return {"x": self.x, "y": self.y}


@dataclass(frozen=True)
class DrcItem:
    """Normalized DRC item description and position."""

    description: str
    pos: DrcPosition

    def to_dict(self) -> dict[str, Any]:
        """Serialize item to a JSON-compatible dictionary."""
        return {"description": self.description, "pos": self.pos.to_dict()}


@dataclass(frozen=True)
class ViolationSignature:
    """Canonical identity of a DRC violation occurrence."""

    section: str
    kind: str
    severity: str
    coordinate_units: str
    items: tuple[tuple[str, int | float, int | float], ...]

    def to_detail(self, count: int) -> dict[str, Any]:
        """Format this signature and its occurrence count for JSON reports."""
        return {
            "section": self.section,
            "type": self.kind,
            "severity": self.severity,
            "coordinate_units": self.coordinate_units,
            "count": count,
            "items": [
                DrcItem(description=desc, pos=DrcPosition(x=x, y=y)).to_dict()
                for desc, x, y in self.items
            ],
        }


def _text(value: Any, location: str) -> str:
    """Validate that value is a non-empty string."""
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{location} must be a nonempty string")
    return value


def _list(value: Any, location: str) -> list[Any]:
    """Validate that value is a JSON array."""
    if not isinstance(value, list):
        raise TypeError(f"{location} must be an array")
    return value


def _object(value: Any, location: str) -> dict[str, Any]:
    """Validate that value is a JSON object."""
    if not isinstance(value, dict):
        raise TypeError(f"{location} must be an object")
    return value


def load_report(path: str | Path) -> dict[str, Any]:
    """Read and validate a report, keeping positions and report units."""
    try:
        data = _object(load_json_unique(path), "report")
        _text(data["coordinate_units"], "coordinate_units")
        severities = _list(data["included_severities"], "included_severities")
        if not severities:
            raise ValueError("included_severities must not be empty")
        for severity in severities:
            _text(severity, "included_severities entry")
        if len(set(severities)) != len(severities):
            raise ValueError("included_severities has duplicate entries")
        for check in _list(data["ignored_checks"], "ignored_checks"):
            _object(check, "ignored check")
            _text(check["key"], "ignored check key")
            _text(check["description"], "ignored check description")
        for section in _SECTIONS:
            # KiCad versions without schematic parity omit this section.
            entries = (
                data.get(section, [])
                if section == "schematic_parity"
                else data[section]
            )
            for entry in _list(entries, section):
                _object(entry, f"{section} entry")
                _text(entry["type"], "entry type")
                _text(entry["description"], "entry description")
                severity = _text(entry["severity"], "entry severity")
                if severity not in severities:
                    raise ValueError(
                        "entry severity not in included_severities"
                    )
                for item in _list(entry["items"], "entry items"):
                    _object(item, "item")
                    _text(item["description"], "item description")
                    position = _object(item["pos"], "item pos")
                    for axis in ("x", "y"):
                        value = position[axis]
                        if (
                            isinstance(value, bool)
                            or not isinstance(value, (int, float))
                            or not math.isfinite(value)
                        ):
                            raise ValueError(
                                f"item pos.{axis} must be finite numeric"
                            )
        return data
    except (
        OSError,
        UnicodeError,
        KeyError,
        TypeError,
        ValueError,
        OverflowError,
    ) as error:
        raise ValueError(f"cannot read DRC report {path}: {error}") from error


def _unconnected_net(data: dict[str, Any], entry: dict[str, Any]) -> str:
    """Return the net of an unconnected entry; KiCad endpoints share one net."""
    nets = {
        net
        for item in entry["items"]
        for net in _NET_NAME.findall(item["description"])
    }
    if len(nets) != 1:
        raise ValueError(
            "unconnected entry must name exactly one net: "
            + ", ".join(sorted(nets))
        )
    return nets.pop()


def _net_counts(data: dict[str, Any]) -> Counter[str]:
    """Count unconnected entries per net; endpoints vary per DRC run."""
    return Counter(
        _unconnected_net(data, entry) for entry in data["unconnected_items"]
    )


def _description(item: dict[str, Any]) -> str:
    """Strip volatile track/arc length suffixes from item descriptions."""
    description: str = item["description"]
    if description.startswith(("Track", "Arc")):
        return _TRACK_LENGTH.sub("", description)
    return description


def _signature(
    section: str, entry: dict[str, Any], units: str
) -> ViolationSignature:
    """Build a canonical ViolationSignature for one DRC entry."""
    items = tuple(
        sorted(
            (_description(item), item["pos"]["x"], item["pos"]["y"])
            for item in entry["items"]
        )
    )
    return ViolationSignature(
        section=section,
        kind=entry["type"],
        severity=entry["severity"],
        coordinate_units=units,
        items=items,
    )


def _occurrences(data: dict[str, Any]) -> Counter[ViolationSignature]:
    """Count violation occurrences; unconnected entries use per-net counts."""
    units: str = data["coordinate_units"]
    return Counter(
        _signature(section, entry, units)
        for section in _SECTIONS
        if section != "unconnected_items"
        for entry in data.get(section, [])
    )


def _details(
    occurrences: Counter[ViolationSignature],
) -> list[dict[str, Any]]:
    """Convert an occurrence Counter into sorted JSON-serializable details."""
    return [
        sig.to_detail(count)
        for sig, count in sorted(
            occurrences.items(),
            key=lambda pair: (
                pair[0].section,
                pair[0].kind,
                pair[0].severity,
                pair[0].coordinate_units,
                pair[0].items,
            ),
        )
    ]


def _unconnected(data: dict[str, Any]) -> dict[str, Any]:
    """Summarize unconnected items and their bracketed net names."""
    items = data["unconnected_items"]
    # KiCad JSON encodes net names in square brackets in item descriptions.
    nets = sorted(
        {
            net
            for entry in items
            for item in entry["items"]
            for net in re.findall(r"\[([^\[\]]+)\]", item["description"])
        }
    )
    return {"count": len(items), "items": items, "nets": nets}


def compare_reports(
    baseline_path: str | Path, candidate_path: str | Path
) -> dict[str, Any]:
    """Compare occurrence multisets; changed coords count as new instances.

    A difference in report units or check coverage is indeterminate, not a pass.
    Occurrence details group identical instances using their ``count`` field.
    """
    baseline = load_report(baseline_path)
    candidate = load_report(candidate_path)
    if baseline["coordinate_units"] != candidate["coordinate_units"]:
        raise ValueError("DRC coordinate_units differ")
    if set(baseline["included_severities"]) != set(
        candidate["included_severities"]
    ):
        raise ValueError("DRC included_severities differ")
    if Counter(check["key"] for check in baseline["ignored_checks"]) != Counter(
        check["key"] for check in candidate["ignored_checks"]
    ):
        raise ValueError("DRC ignored_checks differ")
    before = _occurrences(baseline)
    after = _occurrences(candidate)
    groups = {
        "added": after - before,
        "removed": before - after,
        "unchanged": before & after,
    }
    result: dict[str, Any] = {
        name: _details(group) for name, group in groups.items()
    }
    result["counts"] = {
        name: sum(group.values()) for name, group in groups.items()
    }
    result["counts"].update(
        baseline=sum(before.values()), candidate=sum(after.values())
    )
    result["unconnected_net_counts"] = {
        "baseline": dict(_net_counts(baseline)),
        "candidate": dict(_net_counts(candidate)),
    }
    result["unconnected"] = {
        "baseline": _unconnected(baseline),
        "candidate": _unconnected(candidate),
    }
    result["ignored_checks"] = {
        "baseline": baseline["ignored_checks"],
        "candidate": candidate["ignored_checks"],
    }
    result["severities"] = {
        "baseline": baseline["included_severities"],
        "candidate": candidate["included_severities"],
    }
    result["coordinate_units"] = baseline["coordinate_units"]
    result["invalid_outline"] = any(
        entry["type"] == "invalid_outline"
        for section in _SECTIONS
        for entry in candidate.get(section, [])
    )
    return result


def grade(
    comparison: dict[str, Any] | None,
    preservation_verified: bool | None,
    rule_coverage_verified: bool | None,
) -> str:
    """Return complete/incomplete/error; callers map these to exit 0/1/2.

    Pass None when comparison or preservation could not be established. Tooling
    failures are errors and must not be represented by an empty comparison.
    """
    if preservation_verified is not True or comparison is None:
        return BoardOutcome.ERROR.value
    if (
        rule_coverage_verified is not True
        or comparison["invalid_outline"]
        or comparison["unconnected"]["candidate"]["count"]
        or comparison["counts"]["added"]
    ):
        return BoardOutcome.INCOMPLETE.value
    return BoardOutcome.COMPLETE.value
