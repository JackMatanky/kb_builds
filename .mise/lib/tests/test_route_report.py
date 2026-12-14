"""Routing comparison tests do not require KiCad, Podman, or network access."""

import copy
import json

import pytest
import route_report


def violation(x=1.0, kind="clearance", severity="error", description=None):
    return {
        "type": kind,
        "severity": severity,
        "description": "Clearance violation",
        "items": [
            {
                "description": description
                or "Track [GND] on F.Cu, length 1.0000 mm",
                "pos": {"x": x, "y": 2.0},
                "uuid": "not-an-identity",
            },
            {
                "description": "Pad 1 [GND] of U1 on F.Cu",
                "pos": {"x": 3.0, "y": 4.0},
                "uuid": "also-not-an-identity",
            },
        ],
    }


def report(violations=(), unconnected=()):
    # Shape follows actual KiCad 10.0.8 drc.v1.json output in out/.
    return {
        "$schema": "https://schemas.kicad.org/drc.v1.json",
        "coordinate_units": "mm",
        "kicad_version": "10.0.8",
        "ignored_checks": [
            {"key": "missing_courtyard", "description": "No courtyard"}
        ],
        "included_severities": ["error", "warning", "exclusion"],
        "violations": list(violations),
        "unconnected_items": list(unconnected),
        "schematic_parity": [],
    }


def save(tmp_path, name, data):
    path = tmp_path / name
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def compare(tmp_path, baseline, candidate):
    return route_report.compare_reports(
        save(tmp_path, "baseline.json", baseline),
        save(tmp_path, "candidate.json", candidate),
    )


def test_equal_counts_with_changed_position_are_new(tmp_path):
    result = compare(tmp_path, report([violation(1)]), report([violation(9)]))
    assert result["counts"] == {
        "baseline": 1,
        "candidate": 1,
        "added": 1,
        "removed": 1,
        "unchanged": 0,
    }
    assert result["added"][0]["items"][1]["pos"] == {"x": 9, "y": 2}
    assert result["added"][0]["coordinate_units"] == "mm"
    assert route_report.grade(result, True, True) == "incomplete"


def test_extra_occurrence_of_existing_signature_is_new(tmp_path):
    result = compare(tmp_path, report([violation()]), report([violation()] * 3))
    assert result["counts"]["added"] == 2
    assert result["added"][0]["count"] == 2
    assert result["counts"]["unchanged"] == 1
    assert result["removed"] == []


def test_removed_duplicates_keep_occurrence_counts(tmp_path):
    result = compare(tmp_path, report([violation()] * 3), report([violation()]))
    assert result["removed"][0]["count"] == 2
    assert result["unchanged"][0]["count"] == 1


def test_only_track_length_and_uuid_and_item_order_are_ignored(tmp_path):
    original = violation()
    changed = copy.deepcopy(original)
    changed["items"][0]["description"] = (
        "Track [GND] on F.Cu, length 999.0000 mm"
    )
    changed["items"][0]["uuid"] = "regenerated"
    changed["items"].reverse()
    result = compare(tmp_path, report([original]), report([changed]))
    assert result["counts"]["added"] == 0
    assert result["counts"]["unchanged"] == 1
    assert route_report.grade(result, True, True) == "complete"


@pytest.mark.parametrize(
    "description",
    [
        "Track [GND] on B.Cu, length 1.0000 mm",
        "Track [GND] on F.Cu, length 1.0000 mm, width 0.2 mm",
        "Pad 1 [GND] of U1, length 2.0000 mm",
    ],
)
def test_non_length_description_changes_are_not_ignored(tmp_path, description):
    original = violation(description="Pad 1 [GND] of U1, length 1.0000 mm")
    result = compare(
        tmp_path,
        report([original]),
        report([violation(description=description)]),
    )
    assert result["counts"]["added"] == 1


@pytest.mark.parametrize("severity", ["error", "warning", "exclusion"])
def test_every_type_and_severity_is_compared(tmp_path, severity):
    result = compare(
        tmp_path,
        report(),
        report([violation(kind="future_check", severity=severity)]),
    )
    assert result["added"][0]["type"] == "future_check"
    assert result["added"][0]["severity"] == severity
    assert route_report.grade(result, True, True) == "incomplete"


def test_severity_change_is_a_new_instance(tmp_path):
    result = compare(
        tmp_path, report([violation()]), report([violation(severity="warning")])
    )
    assert result["counts"]["added"] == result["counts"]["removed"] == 1


def test_unconnected_details_and_report_configuration_are_preserved(tmp_path):
    data = report(unconnected=[violation(kind="unconnected_items")])
    result = compare(tmp_path, data, data)
    assert result["unconnected"]["candidate"] == {
        "count": 1,
        "items": data["unconnected_items"],
        "nets": ["GND"],
    }
    assert result["ignored_checks"]["baseline"] == data["ignored_checks"]
    assert result["severities"]["candidate"] == data["included_severities"]
    assert route_report.grade(result, True, True) == "incomplete"
    json.dumps(result, allow_nan=False)


def test_preexisting_invalid_outline_prevents_complete(tmp_path):
    data = report([violation(kind="invalid_outline")])
    result = compare(tmp_path, data, data)
    assert result["invalid_outline"] is True
    assert result["counts"]["added"] == 0
    assert route_report.grade(result, True, True) == "incomplete"


def test_schematic_parity_is_not_discarded(tmp_path):
    candidate = report()
    candidate["schematic_parity"] = [violation(kind="missing_footprint")]
    result = compare(tmp_path, report(), candidate)
    assert result["added"][0]["section"] == "schematic_parity"


def test_grade_preservation_and_rule_coverage(tmp_path):
    result = compare(tmp_path, report(), report())
    assert route_report.grade(result, False, True) == "error"
    assert route_report.grade(None, True, True) == "error"
    assert route_report.grade(result, True, False) == "incomplete"
    assert route_report.grade(result, True, True) == "complete"


@pytest.mark.parametrize(
    "field",
    [
        "coordinate_units",
        "ignored_checks",
        "included_severities",
        "violations",
        "unconnected_items",
    ],
)
def test_missing_report_fields_are_errors(tmp_path, field):
    data = report()
    del data[field]
    with pytest.raises(ValueError, match="cannot read DRC report"):
        route_report.load_report(save(tmp_path, "bad.json", data))


@pytest.mark.parametrize("field", ["type", "severity", "description", "items"])
def test_missing_violation_fields_are_errors(tmp_path, field):
    entry = violation()
    del entry[field]
    with pytest.raises(ValueError):
        route_report.load_report(save(tmp_path, "bad.json", report([entry])))


@pytest.mark.parametrize(
    "position",
    [
        None,
        {},
        {"x": 1},
        {"x": True, "y": 2},
        {"x": "1", "y": 2},
        {"x": float("inf"), "y": 2},
    ],
)
def test_missing_or_invalid_positions_are_errors(tmp_path, position):
    entry = violation()
    entry["items"][0]["pos"] = position
    with pytest.raises(ValueError):
        route_report.load_report(save(tmp_path, "bad.json", report([entry])))


def test_missing_position_is_not_a_uuid_fallback(tmp_path):
    entry = violation()
    del entry["items"][0]["pos"]
    with pytest.raises(ValueError):
        route_report.load_report(save(tmp_path, "bad.json", report([entry])))


@pytest.mark.parametrize(
    "text", ["", "{", "[]", "null", '{"violations":[],"violations":[]}']
)
def test_malformed_json_is_an_error(tmp_path, text):
    path = tmp_path / "bad.json"
    path.write_text(text)
    with pytest.raises(ValueError):
        route_report.load_report(path)


def test_missing_file_is_a_value_error(tmp_path):
    with pytest.raises(ValueError):
        route_report.load_report(tmp_path / "absent.json")


@pytest.mark.parametrize(
    "field,value",
    [
        ("coordinate_units", "in"),
        ("included_severities", ["error"]),
        ("ignored_checks", []),
    ],
)
def test_different_report_coverage_or_units_is_indeterminate(
    tmp_path, field, value
):
    candidate = report()
    candidate[field] = value
    with pytest.raises(ValueError, match="differ"):
        compare(tmp_path, report(), candidate)


@pytest.mark.parametrize(
    "field,value",
    [
        ("violations", {}),
        ("unconnected_items", None),
        ("schematic_parity", "not an array"),
        ("ignored_checks", [{}]),
        ("included_severities", []),
        ("included_severities", ["error", "error"]),
    ],
)
def test_invalid_report_field_types_are_errors(tmp_path, field, value):
    data = report()
    data[field] = value
    with pytest.raises(ValueError):
        route_report.load_report(save(tmp_path, "bad.json", data))


def test_unconnected_items_require_positions_too(tmp_path):
    entry = violation(kind="unconnected_items")
    del entry["items"][0]["pos"]
    with pytest.raises(ValueError):
        compare(tmp_path, report(), report(unconnected=[entry]))


def test_empty_items_are_valid_for_board_level_findings(tmp_path):
    entry = violation(kind="invalid_outline")
    entry["items"] = []
    result = compare(tmp_path, report(), report([entry]))
    assert result["invalid_outline"] is True
    assert route_report.grade(result, True, True) == "incomplete"
