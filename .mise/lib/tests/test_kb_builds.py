import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO = Path(__file__).resolve().parents[3]
COMPARE = REPO / ".mise/tasks/compare"


def run(cmd, cwd=None, env=None):
    return subprocess.run(
        cmd, check=False, cwd=cwd, env=env, capture_output=True, text=True
    )


def git(cwd, *args):
    return subprocess.run(
        [
            "git",
            "-C",
            str(cwd),
            "-c",
            "user.name=t",
            "-c",
            "user.email=t@t",
            *args,
        ],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


# --- compare ---------------------------------------------------------------


def report(tmp_path, name, violations=(), unconnected=()):
    path = tmp_path / name
    path.write_text(
        json.dumps(
            {
                "coordinate_units": "mm",
                "included_severities": ["error", "warning", "exclusion"],
                "ignored_checks": [],
                "violations": [
                    {
                        "type": t,
                        "severity": "error",
                        "description": t,
                        "items": [
                            {"description": d, "pos": {"x": 0, "y": 0}}
                            for d in items
                        ],
                    }
                    for t, items in violations
                ],
                "unconnected_items": [
                    {
                        "type": "unconnected_items",
                        "severity": "error",
                        "description": "unconnected",
                        "items": [
                            {"description": d, "pos": {"x": i, "y": 0}}
                            for i, d in enumerate(endpoints)
                        ],
                    }
                    for endpoints in unconnected
                ],
            }
        )
    )
    return path


def compare(base, new):
    return run([str(COMPARE), str(base), str(new)])


CLEAR = ("clearance", ["Track on F.Cu, length 1.0mm", "Pad 1"])


def test_compare_equal_passes(tmp_path):
    a = report(tmp_path, "a.json", [CLEAR])
    b = report(tmp_path, "b.json", [CLEAR])
    assert compare(a, b).returncode == 0


def missing_connection(net):
    return (f"Pad 1 [{net}] of U1 on F.Cu", f"Pad 2 [{net}] of U2 on F.Cu")


def test_compare_ignores_ratsnest_endpoint_changes(tmp_path):
    a = report(tmp_path, "a.json", unconnected=[missing_connection("GND")])
    b = report(
        tmp_path,
        "b.json",
        unconnected=[("Track [GND] on B.Cu, length 1.0 mm", "Via [GND]")],
    )
    assert compare(a, b).returncode == 0


def test_compare_detects_net_regression_at_same_total(tmp_path):
    a = report(
        tmp_path,
        "a.json",
        unconnected=[missing_connection("GND"), missing_connection("VCC")],
    )
    b = report(tmp_path, "b.json", unconnected=[missing_connection("GND")] * 2)
    r = compare(a, b)
    assert r.returncode == 1
    assert "GND" in r.stdout
    assert "base   1 new   2  <-- WORSE" in r.stdout


def test_compare_rejects_unidentified_net(tmp_path):
    a = report(tmp_path, "a.json", unconnected=[("Pad 1", "Pad 2")])
    assert compare(a, a).returncode == 2


def test_compare_extra_violation_fails(tmp_path):
    a = report(tmp_path, "a.json", [CLEAR])
    b = report(tmp_path, "b.json", [CLEAR, CLEAR])
    r = compare(a, b)
    assert r.returncode == 1
    assert "<-- WORSE" in r.stdout


def test_compare_new_signature_with_same_counts_fails(tmp_path):
    a = report(tmp_path, "a.json", [CLEAR])
    b = report(tmp_path, "b.json", [("clearance", ["Pad 2", "Pad 3"])])
    r = compare(a, b)
    assert r.returncode == 1
    assert "new signatures: 1" in r.stdout


def test_compare_ignores_track_length_in_signature(tmp_path):
    a = report(
        tmp_path, "a.json", [("clearance", ["Track, length 1.0mm", "Pad 1"])]
    )
    b = report(
        tmp_path, "b.json", [("clearance", ["Track, length 9.9mm", "Pad 1"])]
    )
    assert compare(a, b).returncode == 0


def test_compare_missing_key_is_an_input_error(tmp_path):
    a = report(tmp_path, "a.json")
    b = tmp_path / "b.json"
    b.write_text(json.dumps({"unconnected_items": []}))
    r = compare(a, b)
    assert r.returncode == 2
    assert "cannot read DRC report" in r.stderr


def test_compare_empty_file_is_an_input_error(tmp_path):
    a = report(tmp_path, "a.json")
    b = tmp_path / "b.json"
    b.write_text("")
    assert compare(a, b).returncode == 2


# --- assemble: isolated copy of the project ----------------------------------


@pytest.fixture
def proj(tmp_path):
    root = tmp_path / "kb_builds"
    root.mkdir()
    # No [tools]: assemble needs none, and the tests must not install any.
    toml = re.sub(
        r"\[tools\].*?(?=\n\[)",
        "",
        (REPO / "mise.toml").read_text(),
        flags=re.DOTALL,
    )
    (root / "mise.toml").write_text(toml)
    shutil.copytree(REPO / ".mise", root / ".mise")
    run(["mise", "trust", str(root)])
    footprints = tmp_path / "kb_footprints"
    for n in ("a", "b"):
        (footprints / "ergogen").mkdir(parents=True, exist_ok=True)
        (footprints / "ergogen" / f"{n}.js").write_text(f"// {n}\n")
    ceoloide = tmp_path / "ceoloide"
    (ceoloide / ".git").mkdir(parents=True)
    (ceoloide / "cfp.js").write_text("// ceoloide\n")
    board = tmp_path / "board/ergogen"
    (board / "footprints/kb_footprints").mkdir(parents=True)
    (board / "footprints/ceoloide").mkdir()
    (board / "footprints/kb_footprints/stale.js").write_text("")
    (board / "footprints/ceoloide/stale.js").write_text("")
    (board / "own.js").write_text("// board file\n")

    p = SimpleNamespace(tmp=tmp_path, board=board, root=root)

    def assemble(config_text, *extra):
        config = board / "config.yaml"
        config.write_text(config_text)
        dest = tmp_path / "dest"
        r = run(
            [
                "mise",
                "run",
                "-q",
                "assemble",
                str(config),
                str(dest),
                "--footprints",
                str(footprints),
                "--ceoloide",
                str(ceoloide),
                *extra,
            ],
            cwd=root,
        )
        return r, dest

    p.assemble = assemble
    return p


def test_assemble_nested(proj):
    r, dest = proj.assemble("x:\n  - what: kb_footprints/ergogen/a\n")
    assert r.returncode == 0, r.stderr
    assert (dest / "footprints/kb_footprints/ergogen/a.js").is_file()
    assert (dest / "footprints/kb_footprints/ergogen/b.js").is_file()
    assert (dest / "footprints/ceoloide/cfp.js").is_file()
    assert (dest / "own.js").is_file()
    assert not (dest / "footprints/kb_footprints/stale.js").exists()
    assert not (dest / "footprints/ceoloide/stale.js").exists()
    assert not (dest / "footprints/ceoloide/.git").exists()
    assert (dest / "config.yaml").read_text().startswith("x:")


def test_assemble_flat(proj):
    r, dest = proj.assemble("x:\n  - what: a  # comment\n  - what: rectangle\n")
    assert r.returncode == 0, r.stderr
    assert (dest / "footprints/a.js").is_file()
    assert not (dest / "footprints/kb_footprints").exists()


def test_assemble_mixed_layout_fails(proj):
    r, _ = proj.assemble("- what: kb_footprints/ergogen/a\n- what: b\n")
    assert r.returncode == 2
    assert "mixed" in r.stderr


def test_assemble_no_kb_footprint_fails(proj):
    r, _ = proj.assemble("- what: rectangle\n")
    assert r.returncode == 2
    assert "no kb_footprints footprint" in r.stderr


def test_assemble_flat_name_without_js_fails(proj):
    r, _ = proj.assemble("- what: zzz\n")
    assert r.returncode == 2


def test_assemble_ref_takes_whole_board_dir_from_ref(proj):
    repo = proj.tmp / "board"
    (proj.board / "config.yaml").write_text("- what: kb_footprints/ergogen/a\n")
    git(repo, "init", "-q")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "c")
    # The working tree now differs from the commit in config and board file.
    (proj.board / "own.js").write_text("// edited\n")
    r, dest = proj.assemble("- what: b\n", "--ref", "HEAD")
    assert r.returncode == 0, r.stderr
    assert "kb_footprints/ergogen/a" in (dest / "config.yaml").read_text()
    assert (dest / "footprints/kb_footprints/ergogen/a.js").is_file()
    assert (dest / "own.js").read_text() == "// board file\n"


def test_assemble_root_flag_copies_another_dir(proj):
    other = proj.tmp / "other"
    other.mkdir()
    (other / "marker.txt").write_text("m")
    r, dest = proj.assemble("- what: a\n", "--root", str(other))
    assert r.returncode == 0, r.stderr
    assert (dest / "marker.txt").is_file()
    assert not (dest / "own.js").exists()


def test_assemble_missing_ceoloide_dir_fails(proj):
    r, _ = proj.assemble("- what: a\n", "--ceoloide", str(proj.tmp / "nope"))
    assert r.returncode == 2
    assert "no ceoloide footprints dir" in r.stderr


def test_assemble_copies_shared_outlines(proj):
    outlines = proj.root / "outlines"
    outlines.mkdir()
    (outlines / "mcu_xiao.js").write_text("// xiao\n")
    (outlines / "tp_t460s.svg").write_text("<svg></svg>\n")
    r, dest = proj.assemble("- what: a\n")
    assert r.returncode == 0, r.stderr
    assert (dest / "outlines/mcu_xiao.js").read_text() == "// xiao\n"
    assert (dest / "outlines/tp_t460s.svg").read_text() == "<svg></svg>\n"


def test_assemble_copies_shared_templates(proj):
    templates = proj.root / "templates"
    templates.mkdir()
    (templates / "kb_board.js").write_text("// template\n")
    (templates / "notes.txt").write_text("not a template\n")
    r, dest = proj.assemble("- what: a\n")
    assert r.returncode == 0, r.stderr
    assert (dest / "templates/kb_board.js").read_text() == "// template\n"
    assert not (dest / "templates/notes.txt").exists()


def test_assemble_without_shared_templates_makes_no_templates_dir(proj):
    r, dest = proj.assemble("- what: a\n")
    assert r.returncode == 0, r.stderr
    assert not (dest / "templates").exists()


# --- gate (real ergogen, kicad-cli and boards) -----------------------------

needs_tools = pytest.mark.skipif(
    not (shutil.which("mise") and shutil.which("kicad-cli")),
    reason="needs mise and kicad-cli",
)


def gate(*args):
    return run(["mise", "run", "-q", "gate", *args], cwd=REPO, env=os.environ)


@needs_tools
def test_gate_berryline_tp_runs():
    cfg = REPO / "kb_jacked_berryline/ergogen/config_tp.yaml"
    if not cfg.is_file():
        pytest.skip("kb_jacked_berryline not present")
    r = gate(str(cfg))
    assert r.returncode in (0, 1), r.stderr
    assert "GATE " in r.stdout


@needs_tools
def test_gate_worse_footprint_exits_1(tmp_path):
    cfg = REPO / "kb_jacked_rufous/ergogen/config.yaml"
    src = REPO.parent / "kb_footprints"
    if not (cfg.is_file() and src.is_dir()):
        pytest.skip("kb_jacked_rufous or kb_footprints not present")
    copy = tmp_path / "kb_footprints"
    shutil.copytree(
        src,
        copy,
        ignore=shutil.ignore_patterns(
            "node_modules", "output", ".venv", ".agents"
        ),
    )
    mcu = copy / "ergogen/mcu_xiao_plus.js"
    text = mcu.read_text()
    assert "(width ${width})" in text
    mcu.write_text(text.replace("(width ${width})", "(width 2)"))
    r = gate(str(cfg), "--footprints", str(copy))
    assert r.returncode == 1, r.stdout + r.stderr
    assert "GATE FAIL" in r.stdout


@needs_tools
def test_gate_broken_config_exits_2(tmp_path):
    cfg = REPO / "kb_jacked_berryline/ergogen/config_tp.yaml"
    if not cfg.is_file():
        pytest.skip("kb_jacked_berryline not present")
    board = tmp_path / "board"
    board.mkdir()
    git(board, "init", "-q")
    text = cfg.read_text()
    assert "\nunits:\n" in text
    (board / "config.yaml").write_text(
        text.replace("\nunits:\n", "\nunits:\n  bad: undefined_zzz\n", 1)
    )
    r = gate(str(board / "config.yaml"))
    assert r.returncode == 2
    assert "ergogen failed" in r.stderr
