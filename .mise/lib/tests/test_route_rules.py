"""Rule coverage uses real KiCad 10.0.8 DSN output, not trusted booleans."""

import json
from pathlib import Path

import pytest
import route_rules as rules

FIXTURES = Path(__file__).parent / "fixtures/specctra"


@pytest.fixture
def supported(tmp_path):
    board = tmp_path / "board.kicad_pcb"
    board.write_bytes((FIXTURES / "roundtrip.kicad_pcb").read_bytes())
    dsn = tmp_path / "board.dsn"
    # Byte-identical to the retained 10.0.8 export in router-smoke-2zw7kgr0.
    dsn.write_bytes((FIXTURES / "default.dsn").read_bytes())
    project = {
        "meta": {"version": 1},
        "board": {"design_settings": {"rules": {}}},
        "net_settings": {"classes": []},
    }
    board.with_suffix(".kicad_pro").write_text(json.dumps(project))
    board.with_suffix(".kicad_dru").write_text("(version 1)\n")
    return board, dsn, project


def assess(supported, diagnostics=""):
    return rules.assess_coverage(supported[0], supported[1], diagnostics)


def test_real_default_export_is_verified_with_scoped_evidence(supported):
    result = assess(supported)
    assert result["verified"], result["reasons"]
    assert result["reasons"] == []
    evidence = result["evidence"]
    assert evidence["observed_exporter"] == "10.0.8"
    assert evidence["default_rules_mm"] == {
        "track_width": 0.2,
        "clearance": 0.2,
        "via_diameter": 0.6,
        "via_drill": 0.3,
    }
    assert len(evidence["sha256"]) == 4
    assert "no SMD pads" in evidence["smd_clearance_exception"]
    assert "baseline/candidate DRC" in evidence["required_authority"]
    assert "not manufacturing approval" in evidence["scope"]
    assert all(
        "e432beac2668303194ba2040274f9e5efe773fc0" in source
        for source in evidence["sources"]
    )
    json.dumps(result)


@pytest.mark.parametrize(
    "extension", [".kicad_pro", ".kicad_dru", ".kicad_pcb", ".dsn"]
)
def test_missing_artifacts_never_verify(supported, extension):
    supported[0].with_suffix(extension).unlink()
    result = assess(supported)
    assert not result["verified"]
    assert result["reasons"]


@pytest.mark.parametrize(
    "extension,text",
    [
        (".kicad_pro", "{}"),
        (".kicad_pro", "{"),
        (".kicad_pro", '{"board":{},"board":{}}'),
        (".kicad_dru", ""),
        (".kicad_dru", "(version 2)"),
        (
            ".kicad_dru",
            '(version 1) (rule "spacing" (constraint clearance (min 0.4)))',
        ),
        (".dsn", ""),
        (".dsn", "(pcb"),
        (".kicad_pcb", "()"),
    ],
)
def test_empty_unknown_and_malformed_rules_fail_closed(
    supported, extension, text
):
    supported[0].with_suffix(extension).write_text(text)
    result = assess(supported)
    assert not result["verified"]
    assert result["reasons"]


@pytest.mark.parametrize(
    "section,key,value",
    [
        ("net_settings", "classes", [{"name": "Default", "clearance": 0.2}]),
        ("net_settings", "netclass_assignments", {"N": "Power"}),
        (
            "net_settings",
            "netclass_patterns",
            [{"pattern": "N*", "netclass": "Power"}],
        ),
        ("net_settings", "unknown_constraint", 1),
        ("net_settings", "meta", {"version": 99}),
        ("design_settings", "rules", {"min_track_width": 0.3}),
        ("design_settings", "rules", {"min_clearance": 0}),
        ("design_settings", "rule_severities", {"clearance": "ignore"}),
        ("design_settings", "drc_exclusions", ["clearance"]),
        ("design_settings", "unknown", {}),
        ("project", "unknown_rules", {}),
        ("board", "unknown", {}),
    ],
)
def test_nondefault_and_unknown_project_constraints_reject(
    supported, section, key, value
):
    project = supported[2]
    target = {
        "net_settings": project["net_settings"],
        "design_settings": project["board"]["design_settings"],
        "project": project,
        "board": project["board"],
    }[section]
    target[key] = value
    supported[0].with_suffix(".kicad_pro").write_text(json.dumps(project))
    assert not assess(supported)["verified"]


@pytest.mark.parametrize(
    "before,after",
    [
        ("(width 200)", "(width 250)"),
        ("(clearance 200)", "(clearance 100)"),
        ('(host_version "10.0.8")', '(host_version "10.0.9")'),
        ('(host_version "10.0.8")', '(host_version "8.0.9")'),
        ("(unit um)", "(unit mm)"),
        ("(resolution um 10)", "(resolution um 1)"),
        ("(class kicad_default N", "(class kicad_default OTHER"),
        ("(net N\n", "(net OTHER\n"),
        ('(via "Via[0-1]_600:300_um")', '(via "Via[0-1]_600:400_um")'),
        ("(circle B.Cu 600)", "(circle B.Cu 700)"),
        ("(clearance 50 (type smd_smd))", "(clearance 40 (type smd_smd))"),
        ("(width 200)", "(width 200) (length 1 2)"),
        ("(pins J1-1 J1-2)", "(pins J1-1 J1-2) (rule (width 200))"),
        ("(property\n", "(layer_rule (width 200)) (property\n"),
    ],
)
def test_changed_or_unknown_dsn_constraints_reject(supported, before, after):
    dsn = supported[1]
    original = dsn.read_text()
    assert before in original
    dsn.write_text(original.replace(before, after))
    result = assess(supported)
    assert not result["verified"], result
    assert result["reasons"]


@pytest.mark.parametrize(
    "before,after",
    [
        ("thru_hole circle", "smd circle"),
        ("thru_hole circle", "thru_hole custom"),
        (
            "(pad_to_mask_clearance 0)",
            "(pad_to_mask_clearance 0) (clearance 0.1)",
        ),
        ("(pad_to_mask_clearance 0)", "(pad_to_mask_clearance 0.1)"),
        ("(setup", '(net_class "Power" "" (clearance 0.4)) (setup'),
        ("(setup", "(zone (keepout (tracks not_allowed))) (setup"),
        (
            '(layers "*.Cu" "*.Mask")',
            '(clearance 0.1) (layers "*.Cu" "*.Mask")',
        ),
        ('(layers "F.Cu" "B.Cu")', '(layers "F.Cu" "In1.Cu")'),
        (
            '(layers (0 "F.Cu" signal)',
            '(layers (1 "In1.Cu" signal) (0 "F.Cu" signal)',
        ),
        ("(via (at", "(via blind (at"),
    ],
)
def test_local_board_constraints_and_unsupported_geometry_reject(
    supported, before, after
):
    board = supported[0]
    original = board.read_text()
    assert before in original
    board.write_text(original.replace(before, after))
    assert not assess(supported)["verified"]


@pytest.mark.parametrize(
    "diagnostics",
    [
        "Unsupported rule",
        "constraint approximated",
        ["Ignoring custom rule"],
        ["Unknown constraint clearance"],
        None,
        [False],
    ],
)
def test_constraint_diagnostics_prevent_verification(supported, diagnostics):
    assert not assess(supported, diagnostics)["verified"]


def test_normal_logs_and_current_empty_assignment_schema_are_supported(
    supported,
):
    supported[2]["net_settings"].update(
        {
            "meta": {"version": 5},
            "netclass_patterns": [],
            "netclass_assignments": None,
            "net_colors": {},
        }
    )
    supported[0].with_suffix(".kicad_pro").write_text(json.dumps(supported[2]))
    result = assess(supported, ["Exported board", "Routing completed"])
    assert result["verified"], result["reasons"]


def test_nested_value_in_scalar_dsn_field_fails_closed(supported):
    dsn = supported[1]
    dsn.write_text(
        dsn.read_text().replace(
            '(host_version "10.0.8")', "(host_version (invalid scalar))"
        )
    )
    result = assess(supported)
    assert not result["verified"]
    assert result["reasons"]
