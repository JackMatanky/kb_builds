import copy
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import specctra as bridge

LIB = Path(__file__).resolve().parent.parent
REPO = LIB.parent.parent
BRIDGE = LIB / "specctra.py"
FIXTURES = Path(__file__).parent / "fixtures/specctra"


def state(copper=()):
    return {
        "schema": 1,
        "version": "10.0.8",
        "board_state": [["setup", ["clearance", "0.2"]]],
        "nets": ["", "N"],
        "pad_geometry": [],
        "rules": {".kicad_pro": None, ".kicad_dru": None},
        "copper": [{"key": item, "locked": locked} for item, locked in copper],
    }


def test_parser_preserves_polygon_order_and_quoted_atoms():
    node = bridge.parse_sexpr(
        '(zone (net "quoted (net)") (polygon (pts (xy 1 2) (xy 3 4))))'
    )
    assert node[1] == ["net", '"quoted (net)"']
    assert bridge.normalize(node)[2][1][1:] == [
        ["xy", "1", "2"],
        ["xy", "3", "4"],
    ]


@pytest.mark.parametrize(
    "text",
    ["", "()", "(board", "(board))", "(board) (board)", "junk", '(board "bad)'],
)
def test_parser_rejects_unrepresentable_serialization(text):
    with pytest.raises(bridge.BridgeError):
        bridge.parse_sexpr(text)


def test_normalization_drops_only_uuid_lock_and_fill_cache():
    node = bridge.parse_sexpr(
        '(zone (uuid "a") (net "N") (polygon (pts (xy 1 2)))'
        " (fill yes (thermal_gap 0.3)) (filled_polygon (pts (xy 3 4))))"
    )
    normalized = bridge.normalize(node)
    assert normalized == [
        "zone",
        ["net", '"N"'],
        ["polygon", ["pts", ["xy", "1", "2"]]],
        ["fill", "yes", ["thermal_gap", "0.3"]],
    ]
    copper = bridge.parse_sexpr(
        '(segment (uuid "b") (locked yes) (width 0.25))'
    )
    assert bridge.normalize(copper, copper=True) == [
        "segment",
        ["width", "0.25"],
    ]
    assert ["locked", "yes"] in bridge.normalize(copper)


@pytest.mark.parametrize("kind", ["group", "members", "generated"])
def test_uuid_linked_items_fail_closed(kind):
    with pytest.raises(bridge.BridgeError, match="cannot be verified"):
        bridge.normalize([kind, '"unknown"'])


def test_original_copper_is_a_multiset():
    original = state([("segment", True), ("via", True), ("via", True)])
    candidate = state(
        [
            ("segment", True),
            ("via", True),
            ("new segment", False),
        ]
    )
    with pytest.raises(bridge.BridgeError, match="1 original copper"):
        bridge.check_preservation(original, candidate)
    candidate["copper"].append({"key": "via", "locked": True})
    bridge.check_preservation(original, candidate)


@pytest.mark.parametrize(
    "change", ["moved via", "changed net", "changed layer", "changed drill"]
)
def test_changed_copper_fails(change):
    with pytest.raises(bridge.BridgeError, match="moved, changed or removed"):
        bridge.check_preservation(
            state([("via", True)]), state([(change, True)])
        )


def test_lock_state_is_checked_after_restoration():
    original, candidate = state([("via", False)]), state([("via", True)])
    bridge.check_preservation(original, candidate, check_locks=False)
    with pytest.raises(bridge.BridgeError):
        bridge.check_preservation(original, candidate)


@pytest.mark.parametrize(
    "field",
    ["schema", "version", "board_state", "nets", "rules", "pad_geometry"],
)
def test_non_copper_fields_must_be_identical(field):
    original = state()
    candidate = copy.deepcopy(original)
    candidate[field] = "changed"
    with pytest.raises(bridge.BridgeError, match=field):
        bridge.check_preservation(original, candidate)


def test_project_rules_are_hashed_and_orphan_rules_rejected(tmp_path):
    board = tmp_path / "board.kicad_pcb"
    rules = board.with_suffix(".kicad_dru")
    rules.write_text("(version 1)")
    with pytest.raises(bridge.BridgeError, match="matching .kicad_pro"):
        bridge.rules_state(board)
    project = board.with_suffix(".kicad_pro")
    project.write_text("{}")
    assert bridge.rules_state(board) == {
        ".kicad_pro": bridge.sha256(project),
        ".kicad_dru": bridge.sha256(rules),
    }


def test_source_cannot_alias_output(tmp_path):
    source = tmp_path / "source"
    source.write_text("input")
    alias = tmp_path / "alias"
    alias.symlink_to(source)
    with pytest.raises(bridge.BridgeError):
        bridge.distinct_paths(source, alias)
    alias.unlink()
    os.link(source, alias)
    with pytest.raises(bridge.BridgeError, match="hard links"):
        bridge.distinct_paths(source, alias)


@pytest.mark.parametrize("result", [False, None])
def test_export_requires_true_api_result(tmp_path, monkeypatch, result):
    monkeypatch.setattr(bridge, "load_board", lambda *args: object())
    api = SimpleNamespace(ExportSpecctraDSN=lambda *args: result)
    with pytest.raises(bridge.BridgeError, match="DSN export failed"):
        bridge.export_board(
            tmp_path / "input.kicad_pcb", tmp_path / "output.dsn", api
        )


def test_export_rejects_missing_artifact_after_success(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "load_board", lambda *args: object())
    api = SimpleNamespace(ExportSpecctraDSN=lambda *args: True)
    with pytest.raises(bridge.BridgeError, match="missing or empty"):
        bridge.export_board(
            tmp_path / "input.kicad_pcb", tmp_path / "output.dsn", api
        )


def test_export_dsn_parser_quote_is_not_misparsed(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "load_board", lambda *args: object())
    output = tmp_path / "output.dsn"

    def export(*args):
        output.write_text('(pcb fixture (parser (string_quote "))))')
        return True

    bridge.export_board(
        tmp_path / "input.kicad_pcb",
        output,
        SimpleNamespace(ExportSpecctraDSN=export),
    )


def test_import_requires_true_api_result(tmp_path, monkeypatch):
    monkeypatch.setattr(bridge, "load_board", lambda *args: object())
    ses = tmp_path / "input.ses"
    ses.write_text("(session fixture (routes (library_out)))")
    api = SimpleNamespace(ImportSpecctraSES=lambda *args: False)
    with pytest.raises(bridge.BridgeError, match="SES import failed"):
        bridge.import_session(
            tmp_path / "input.kicad_pcb",
            ses,
            tmp_path / "candidate.kicad_pcb",
            api,
        )


@pytest.mark.parametrize("contents", ["", "not a session", "(pcb fixture)"])
def test_import_rejects_bad_session_before_calling_api(tmp_path, contents):
    ses = tmp_path / "input.ses"
    ses.write_text(contents)
    with pytest.raises(bridge.BridgeError):
        bridge.import_session(
            tmp_path / "input.kicad_pcb",
            ses,
            tmp_path / "candidate.kicad_pcb",
            None,
        )


def test_save_requires_true_api_result_and_restores_filename(tmp_path):
    names = []
    board = SimpleNamespace(
        GetFileName=lambda: "source.kicad_pcb", SetFileName=names.append
    )
    with pytest.raises(bridge.BridgeError, match="failed to save"):
        bridge.save_board(
            board,
            tmp_path / "candidate.kicad_pcb",
            SimpleNamespace(SaveBoard=lambda *args: False),
        )
    assert names == ["source.kicad_pcb"]


def test_refill_requires_true_api_result():
    board = SimpleNamespace(BuildConnectivity=lambda: None, Zones=list)
    api = SimpleNamespace(
        ZONE_FILLER=lambda board: SimpleNamespace(Fill=lambda zones: False)
    )
    with pytest.raises(bridge.BridgeError, match="refill failed"):
        bridge.refill(board, api)


def test_cli_tooling_failure_returns_two(monkeypatch, capsys):
    def unavailable():
        raise ImportError("matching pcbnew prerequisite missing")

    monkeypatch.setattr(bridge, "bindings", unavailable)
    assert bridge.main(["probe"]) == 2
    assert "prerequisite missing" in capsys.readouterr().err


@pytest.fixture(scope="module")
def matching_kicad():
    cli = os.environ.get("KICAD_CLI") or shutil.which("kicad-cli")
    if not cli:
        pytest.skip(
            "real SES regression requires matching KiCad CLI and pcbnew; set KICAD_CLI/KICAD_PYTHON"
        )
    assert cli is not None
    result = subprocess.run(
        [cli, "--version"], check=False, capture_output=True, text=True
    )
    match = re.search(r"\d+\.\d+\.\d+", result.stdout)
    if result.returncode or not match:
        pytest.skip("real SES regression cannot probe KICAD_CLI version")
    assert match is not None
    desired = match.group(0)
    explicit = os.environ.get("KICAD_PYTHON")
    candidates = (
        [Path(explicit)]
        if explicit
        else [Path(sys.executable)]
        + list(
            Path("/Applications").glob(
                "KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/*/bin/python3"
            )
        )
        + list(
            (Path.home() / "Applications").glob(
                "KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/*/bin/python3"
            )
        )
        + list(
            Path("/opt/homebrew/Caskroom/kicad").glob(
                "*/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/*/bin/python3"
            )
        )
    )
    for python in candidates:
        if not python.is_file():
            continue
        probe = subprocess.run(
            [str(python), str(BRIDGE), "probe"],
            check=False,
            capture_output=True,
            text=True,
        )
        if probe.returncode:
            continue
        try:
            version = json.loads(probe.stdout)["version_triplet"]
        except (ValueError, KeyError):
            continue
        if version == desired:
            return str(python)
    pytest.skip(
        f"real SES regression requires pcbnew {desired} matching CLI; "
        "set KICAD_CLI/KICAD_PYTHON"
    )


def real_command(python, *args):
    result = subprocess.run(
        [python, str(BRIDGE)] + [str(arg) for arg in args],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


def real_script(python, source, *args):
    result = subprocess.run(
        [python, "-", str(BRIDGE)] + [str(arg) for arg in args],
        check=False,
        input=source,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return result


@pytest.fixture
def ses_roundtrip(tmp_path, matching_kicad):
    python = matching_kicad
    original, working, candidate = [
        tmp_path / directory / "roundtrip.kicad_pcb"
        for directory in ("input", "work", "candidate")
    ]
    for path in (original, working, candidate):
        path.parent.mkdir()
    shutil.copyfile(FIXTURES / "roundtrip.kicad_pcb", original)
    # The source contains a locked segment/via and an unlocked segment.
    real_script(
        python,
        """import importlib.util,sys
spec=importlib.util.spec_from_file_location("bridge",sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=m.bindings();b=m.load_board(sys.argv[2],p)
for item in b.GetTracks():
    item.SetLocked(isinstance(item,p.PCB_VIA) or item.GetLayer()==p.F_Cu)
m.save_board(b,sys.argv[2],p)
""",
        original,
    )
    source_hash = bridge.sha256(original)
    snapshot, metrics = tmp_path / "snapshot.json", tmp_path / "metrics.json"
    real_command(python, "prepare", original, working, snapshot)
    real_command(python, "export", working, tmp_path / "roundtrip.dsn")
    real_command(
        python, "import", working, FIXTURES / "roundtrip.ses", candidate
    )
    real_command(python, "verify", original, candidate, snapshot, metrics)
    assert bridge.sha256(original) == source_hash
    return python, original, candidate, snapshot, metrics


def test_real_ses_roundtrip_preserves_locked_segment_via_and_restores_unlocked(
    ses_roundtrip,
):
    python, original, candidate, snapshot, metrics = ses_roundtrip
    source = json.loads(snapshot.read_text())
    assert sorted(item["locked"] for item in source["copper"]) == [
        False,
        True,
        True,
    ]
    result = json.loads(metrics.read_text())
    assert result["preservation_verified"] is True
    assert result["refill_verified"] is True
    assert result["original_copper_count"] == 3
    assert result["candidate_copper_count"] == 4
    assert result["via_count"] == 1
    assert result["added_via_count"] == 0
    # A second verification proves saved lock flags, not just in-memory restoration.
    real_command(python, "verify", original, candidate, snapshot, metrics)


@pytest.mark.parametrize("mutation", ["move", "remove"])
def test_real_ses_roundtrip_rejects_moved_or_removed_via(
    ses_roundtrip, mutation
):
    python, original, candidate, snapshot, metrics = ses_roundtrip
    real_script(
        python,
        """import importlib.util,sys
spec=importlib.util.spec_from_file_location("bridge",sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=m.bindings();b=m.load_board(sys.argv[2],p)
v=next(item for item in b.GetTracks() if isinstance(item,p.PCB_VIA))
if sys.argv[3]=="move":
    point=v.GetPosition();v.SetPosition(p.VECTOR2I(point.x+1000000,point.y))
else:
    b.Remove(v)
m.save_board(b,sys.argv[2],p)
""",
        candidate,
        mutation,
    )
    result = subprocess.run(
        [
            python,
            str(BRIDGE),
            "verify",
            str(original),
            str(candidate),
            str(snapshot),
            str(metrics),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert "original copper" in result.stderr


@pytest.fixture
def project_roundtrip(tmp_path, matching_kicad):
    paths = [
        tmp_path / directory / "project.kicad_pcb"
        for directory in ("input", "work", "candidate")
    ]
    original, working, candidate = paths
    for path in paths:
        path.parent.mkdir()
        for extension in (".kicad_pro", ".kicad_dru"):
            shutil.copyfile(
                FIXTURES / ("project" + extension), path.with_suffix(extension)
            )
    shutil.copyfile(FIXTURES / "project.kicad_pcb", original)
    protected = [
        original,
        original.with_suffix(".kicad_pro"),
        original.with_suffix(".kicad_dru"),
    ]
    hashes = {path: bridge.sha256(path) for path in protected}
    snapshot, metrics = tmp_path / "snapshot.json", tmp_path / "metrics.json"
    real_command(matching_kicad, "prepare", original, working, snapshot)
    real_command(matching_kicad, "export", working, tmp_path / "project.dsn")
    real_command(
        matching_kicad, "import", working, FIXTURES / "project.ses", candidate
    )
    real_command(
        matching_kicad, "verify", original, candidate, snapshot, metrics
    )
    for path in paths:
        for extension in (".kicad_pro", ".kicad_dru"):
            assert (
                bridge.sha256(path.with_suffix(extension))
                == hashes[original.with_suffix(extension)]
            )
    yield matching_kicad, original, candidate, snapshot, metrics
    assert {path: bridge.sha256(path) for path in protected} == hashes


def test_real_project_roundtrip_preserves_zones_rules_and_refills(
    project_roundtrip,
):
    python, original, candidate, snapshot, metrics = project_roundtrip
    source = json.loads(snapshot.read_text())
    zones = [item for item in source["board_state"] if item[0] == "zone"]
    assert len(zones) == 2
    assert (
        sum(
            any(
                child[0] == "keepout"
                for child in zone[1:]
                if isinstance(child, list)
            )
            for zone in zones
        )
        == 1
    )
    assert sorted(item["locked"] for item in source["copper"]) == [
        False,
        False,
        False,
        True,
        True,
    ]
    result = json.loads(metrics.read_text())
    assert result["preservation_verified"] is True
    assert result["refill_verified"] is True
    assert result["project_association_verified"] is True
    assert result["original_copper_count"] == 5
    assert result["candidate_copper_count"] == 6
    assert result["via_count"] == 1
    assert result["added_via_count"] == 0
    inspected = real_script(
        python,
        """import importlib.util,json,sys
from pathlib import Path
spec=importlib.util.spec_from_file_location("bridge",sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=m.bindings();path=Path(sys.argv[2]);b=m.load_board(path,p)
project=p.GetSettingsManager().GetProject(str(path.with_suffix(".kicad_pro").resolve()))
again=m.load_board(path,p)
zone=next(z for z in again.Zones() if not z.GetIsRuleArea())
keepout=next(z for z in again.Zones() if z.GetIsRuleArea())
print(json.dumps({"associated":b.GetProject()==project and again.GetProject()==project,
 "min_clearance":again.GetDesignSettings().m_MinClearance,
 "zone_vertices":zone.Outline().VertexCount(),
 "filled_area":zone.CalculateFilledArea(),
 "filled_polygons":zone.GetFilledPolysList(p.B_Cu).OutlineCount(),
 "keepout_vertices":keepout.Outline().VertexCount(),
 "keepout_tracks":keepout.GetDoNotAllowTracks(),
 "keepout_vias":keepout.GetDoNotAllowVias(),
 "locks":sorted(item.IsLocked() for item in again.GetTracks())}))
""",
        candidate,
    )
    actual = json.loads(inspected.stdout)
    assert actual["associated"] is True
    assert actual["min_clearance"] == 800000
    assert actual["zone_vertices"] == actual["keepout_vertices"] == 4
    assert actual["filled_area"] > 0
    assert actual["filled_polygons"] > 0
    assert actual["keepout_tracks"] is True
    assert actual["keepout_vias"] is True
    assert actual["locks"] == [False, False, False, False, True, True]
    # Reverification reloads the same project twice and checks saved fill/lock state.
    real_command(python, "verify", original, candidate, snapshot, metrics)


def test_real_project_drc_uses_original_clearance_and_custom_rules(
    project_roundtrip, tmp_path
):
    _, _, candidate, _, _ = project_roundtrip
    cli = os.environ.get("KICAD_CLI") or shutil.which("kicad-cli")
    assert cli is not None

    def clearance_violations(board, label):
        report = tmp_path / (label + ".json")
        result = subprocess.run(
            [
                cli,
                "pcb",
                "drc",
                "--format",
                "json",
                "--severity-all",
                "--all-track-errors",
                "--output",
                str(report),
                str(board),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        return [
            item
            for item in json.loads(report.read_text())["violations"]
            if item["type"] == "clearance"
            and any("[PROBE]" in part["description"] for part in item["items"])
            and any("[N]" in part["description"] for part in item["items"])
        ]

    original_rules = {
        extension: bridge.sha256(candidate.with_suffix(extension))
        for extension in (".kicad_pro", ".kicad_dru")
    }
    custom = clearance_violations(candidate, "custom")
    assert custom
    assert any(
        "fixture track clearance" in item["description"]
        and "0.9000" in item["description"]
        for item in custom
    )
    project_only = tmp_path / "project_only" / candidate.name
    defaults = tmp_path / "defaults" / candidate.name
    for board in (project_only, defaults):
        board.parent.mkdir()
        shutil.copyfile(candidate, board)
    shutil.copyfile(
        candidate.with_suffix(".kicad_pro"),
        project_only.with_suffix(".kicad_pro"),
    )
    project = clearance_violations(project_only, "project_only")
    assert project
    assert any("0.8000" in item["description"] for item in project)
    assert not clearance_violations(defaults, "defaults")
    assert {
        extension: bridge.sha256(candidate.with_suffix(extension))
        for extension in original_rules
    } == original_rules


@pytest.mark.parametrize(
    "mutation", ["zone", "keepout", "project", "custom rules"]
)
def test_real_project_roundtrip_rejects_zone_keepout_and_rule_changes(
    project_roundtrip, mutation
):
    python, original, candidate, snapshot, metrics = project_roundtrip
    if mutation == "project":
        project_path = candidate.with_suffix(".kicad_pro")
        project = json.loads(project_path.read_text())
        project["board"]["design_settings"]["rules"]["min_clearance"] = 1.1
        project_path.write_text(json.dumps(project))
    elif mutation == "custom rules":
        rules = candidate.with_suffix(".kicad_dru")
        rules.write_text(rules.read_text().replace("0.9mm", "1.1mm"))
    else:
        real_script(
            python,
            """import importlib.util,sys
spec=importlib.util.spec_from_file_location("bridge",sys.argv[1]);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
p=m.bindings();b=m.load_board(sys.argv[2],p)
zone=next(z for z in b.Zones() if z.GetIsRuleArea()==(sys.argv[3]=="keepout"))
if sys.argv[3]=="zone":
    outline=zone.Outline()
    point=outline.CVertex(0)
    outline.SetVertex(0,p.VECTOR2I(point.x+1000000,point.y))
else:
    zone.SetDoNotAllowTracks(False)
m.save_board(b,sys.argv[2],p)
""",
            candidate,
            mutation,
        )
    result = subprocess.run(
        [
            python,
            str(BRIDGE),
            "verify",
            str(original),
            str(candidate),
            str(snapshot),
            str(metrics),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert (
        "preservation failed: {} changed".format(
            "rules"
            if mutation in {"project", "custom rules"}
            else "board_state"
        )
        in result.stderr
    )
