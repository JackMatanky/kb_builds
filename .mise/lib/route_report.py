"""Strict, position-aware comparison of KiCad DRC JSON reports.

Public functions raise ValueError for unreadable or indeterminate reports. UUIDs,
report timestamps, and track-length suffixes do not identify a violation.
"""

import json
import math
import re
from collections import Counter
from pathlib import Path


_TRACK_LENGTH = re.compile(
    r", length [+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?\s*"
    r"(?:mm|mils?|in|inch(?:es)?|µm|um)$"
)
_SECTIONS = ("violations", "unconnected_items", "schematic_parity")


def _text(value, location):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("{} must be a nonempty string".format(location))
    return value


def _list(value, location):
    if not isinstance(value, list):
        raise ValueError("{} must be an array".format(location))
    return value


def _object(value, location):
    if not isinstance(value, dict):
        raise ValueError("{} must be an object".format(location))
    return value


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field: {}".format(key))
        result[key] = value
    return result


def _reject_constant(value):
    raise ValueError("nonfinite JSON number: {}".format(value))


def load_report(path):
    """Read and validate a report, retaining original positions and report units."""
    try:
        with Path(path).open(encoding="utf-8") as stream:
            data = json.load(
                stream, object_pairs_hook=_unique_object,
                parse_constant=_reject_constant,
            )
        _object(data, "report")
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
            # KiCad versions without schematic parity omit this optional section.
            entries = data.get(section, []) if section == "schematic_parity" else data[section]
            for entry in _list(entries, section):
                _object(entry, section + " entry")
                _text(entry["type"], "entry type")
                _text(entry["description"], "entry description")
                severity = _text(entry["severity"], "entry severity")
                if severity not in severities:
                    raise ValueError("entry severity not in included_severities")
                for item in _list(entry["items"], "entry items"):
                    _object(item, "item")
                    _text(item["description"], "item description")
                    position = _object(item["pos"], "item pos")
                    for axis in ("x", "y"):
                        value = position[axis]
                        if (isinstance(value, bool) or not isinstance(value, (int, float))
                                or not math.isfinite(value)):
                            raise ValueError("item pos.{} must be finite numeric".format(axis))
        return data
    except (OSError, UnicodeError, KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError("cannot read DRC report {}: {}".format(path, error)) from error


def _description(item):
    description = item["description"]
    if description.startswith(("Track", "Arc")):
        return _TRACK_LENGTH.sub("", description)
    return description


def _signature(section, entry, units):
    items = tuple(sorted(
        (_description(item), item["pos"]["x"], item["pos"]["y"])
        for item in entry["items"]
    ))
    return section, entry["type"], entry["severity"], units, items


def _occurrences(data):
    return Counter(
        _signature(section, entry, data["coordinate_units"])
        for section in _SECTIONS for entry in data.get(section, [])
    )


def _details(occurrences):
    return [
        {
            "section": section, "type": kind, "severity": severity,
            "coordinate_units": units, "count": count,
            "items": [
                {"description": description, "pos": {"x": x, "y": y}}
                for description, x, y in items
            ],
        }
        for (section, kind, severity, units, items), count in sorted(occurrences.items())
    ]


def _unconnected(data):
    items = data["unconnected_items"]
    # KiCad JSON encodes net names in square brackets in item descriptions.
    nets = sorted({
        net for entry in items for item in entry["items"]
        for net in re.findall(r"\[([^\[\]]+)\]", item["description"])
    })
    return {"count": len(items), "items": items, "nets": nets}


def compare_reports(baseline_path, candidate_path):
    """Compare occurrence multisets; changed coordinates count as new instances.

    A difference in report units or check coverage is indeterminate, not a pass.
    Occurrence details group identical instances using their ``count`` field.
    """
    baseline = load_report(baseline_path)
    candidate = load_report(candidate_path)
    if baseline["coordinate_units"] != candidate["coordinate_units"]:
        raise ValueError("DRC coordinate_units differ")
    if set(baseline["included_severities"]) != set(candidate["included_severities"]):
        raise ValueError("DRC included_severities differ")
    if Counter(check["key"] for check in baseline["ignored_checks"]) != Counter(
        check["key"] for check in candidate["ignored_checks"]
    ):
        raise ValueError("DRC ignored_checks differ")
    before = _occurrences(baseline)
    after = _occurrences(candidate)
    groups = {"added": after - before, "removed": before - after, "unchanged": before & after}
    result = {name: _details(group) for name, group in groups.items()}
    result["counts"] = {name: sum(group.values()) for name, group in groups.items()}
    result["counts"].update(baseline=sum(before.values()), candidate=sum(after.values()))
    result["unconnected"] = {"baseline": _unconnected(baseline), "candidate": _unconnected(candidate)}
    result["ignored_checks"] = {"baseline": baseline["ignored_checks"], "candidate": candidate["ignored_checks"]}
    result["severities"] = {"baseline": baseline["included_severities"], "candidate": candidate["included_severities"]}
    result["coordinate_units"] = baseline["coordinate_units"]
    result["invalid_outline"] = any(
        entry["type"] == "invalid_outline"
        for section in _SECTIONS for entry in candidate.get(section, [])
    )
    return result


def grade(comparison, preservation_verified, rule_coverage_verified):
    """Return complete/incomplete/error; callers map these to exit 0/1/2.

    Pass None when comparison or preservation could not be established. Tooling
    failures are errors and must not be represented by an empty comparison.
    """
    if preservation_verified is not True or comparison is None:
        return "error"
    if (rule_coverage_verified is not True
            or comparison["invalid_outline"]
            or comparison["unconnected"]["candidate"]["count"]
            or comparison["counts"]["added"]):
        return "incomplete"
    return "complete"
