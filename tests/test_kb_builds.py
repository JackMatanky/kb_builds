import filecmp
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
COMPARE = REPO / ".mise/tasks/compare"
DEFAULT_REV = "36a24f5d90f867e6a501a1e52b777bc3bb6942d1"


def run(cmd, cwd=None, env=None):
    return subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)


def git(cwd, *args):
    return subprocess.run(
        ["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@t", *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


# --- compare ---------------------------------------------------------------


def report(tmp_path, name, violations=(), unconnected=0):
    path = tmp_path / name
    path.write_text(
        json.dumps(
            {
                "violations": [
                    {"type": t, "items": [{"description": d} for d in items]}
                    for t, items in violations
                ],
                "unconnected_items": [{}] * unconnected,
            }
        )
    )
    return path


def compare(base, new):
    return run([str(COMPARE), str(base), str(new)])


CLEAR = ("clearance", ["Track on F.Cu, length 1.0mm", "Pad 1"])


def test_compare_equal_passes(tmp_path):
    a = report(tmp_path, "a.json", [CLEAR], 3)
    b = report(tmp_path, "b.json", [CLEAR], 3)
    assert compare(a, b).returncode == 0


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
    a = report(tmp_path, "a.json", [("clearance", ["Track, length 1.0mm", "Pad 1"])])
    b = report(tmp_path, "b.json", [("clearance", ["Track, length 9.9mm", "Pad 1"])])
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


# --- assemble and fetch: isolated copy of the project ------------------------


@pytest.fixture
def proj(tmp_path):
    root = tmp_path / "kb_builds"
    root.mkdir()
    (root / "mise.toml").write_text(
        (REPO / "mise.toml").read_text().replace('[tools]\nuv = "latest"\n', "")
    )
    shutil.copytree(REPO / ".mise", root / ".mise")
    run(["mise", "trust", str(root)])
    kb = tmp_path / "kb"
    kb_src = tmp_path / "kb_footprints/ergogen"
    kb_src.mkdir(parents=True)
    for n in ("a", "b"):
        (kb_src / f"{n}.js").write_text(f"// {n}\n")
    pin = root / ".cache/ceoloide-fake"
    (pin / ".git").mkdir(parents=True)
    (pin / "cfp.js").write_text("// ceoloide\n")
    board = kb / "board/ergogen"
    (board / "footprints/kb_footprints").mkdir(parents=True)
    (board / "footprints/ceoloide").mkdir()
    (board / "footprints/kb_footprints/stale.js").write_text("")
    (board / "footprints/ceoloide/stale.js").write_text("")
    (board / "own.js").write_text("// board file\n")
    env = {
        **os.environ,
        "KB_ROOT": str(kb),
        "KB_FOOTPRINTS": str(tmp_path / "kb_footprints"),
        "CEOLOIDE_REV": "fake",
        "KB_SKIP_ERGOGEN": "1",
    }

    class P:
        pass

    p = P()
    p.root, p.kb, p.kb_src, p.board, p.env, p.tmp = root, kb, kb_src, board, env, tmp_path

    def assemble(config_text, *extra):
        (board / "config.yaml").write_text(config_text)
        dest = tmp_path / "dest"
        r = run(
            ["mise", "run", "-q", "assemble", "board/ergogen", "config.yaml", str(dest),
             "--kb-src", str(kb_src), *extra],
            cwd=root,
            env=env,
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


def test_assemble_ref_uses_committed_config(proj):
    board = proj.board
    (board / "config.yaml").write_text("- what: kb_footprints/ergogen/a\n")
    git(proj.kb / "board", "init", "-q")
    git(proj.kb / "board", "add", "-A")
    git(proj.kb / "board", "commit", "-q", "-m", "c")
    # Working tree now says flat; the commit says nested.
    r, dest = proj.assemble("- what: b\n", "--ref", "HEAD")
    assert r.returncode == 0, r.stderr
    assert "kb_footprints/ergogen/a" in (dest / "config.yaml").read_text()
    assert (dest / "footprints/kb_footprints/ergogen/a.js").is_file()


def test_assemble_missing_pin_fails(proj):
    shutil.rmtree(proj.root / ".cache/ceoloide-fake")
    r, _ = proj.assemble("- what: a\n")
    assert r.returncode == 2
    assert "mise run fetch" in r.stderr


# --- fetch -----------------------------------------------------------------


def test_fetch_is_idempotent_and_failure_leaves_no_cache(proj):
    src = proj.tmp / "ceoloide_src"
    src.mkdir()
    (src / "f.js").write_text("// f\n")
    git(src, "init", "-q")
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "c")
    rev = git(src, "rev-parse", "HEAD")
    env = {**proj.env, "CEOLOIDE_URL": str(src), "CEOLOIDE_REV": rev}

    first = run(["mise", "run", "-q", "fetch"], cwd=proj.root, env=env)
    assert first.returncode == 0, first.stderr
    pin = proj.root / f".cache/ceoloide-{rev}"
    assert (pin / "f.js").is_file()
    mtime = pin.stat().st_mtime_ns
    second = run(["mise", "run", "-q", "fetch"], cwd=proj.root, env=env)
    assert second.returncode == 0
    assert pin.stat().st_mtime_ns == mtime

    bogus = "0" * 40
    bad = run(
        ["mise", "run", "-q", "fetch"],
        cwd=proj.root,
        env={**env, "CEOLOIDE_REV": bogus},
    )
    assert bad.returncode != 0
    assert not (proj.root / f".cache/ceoloide-{bogus}").exists()
    assert not list((proj.root / ".cache").glob(".fetch.*"))


# --- pin drift and smoke ---------------------------------------------------


def differs(cmp):
    return (
        cmp.left_only
        or cmp.right_only
        or cmp.diff_files
        or cmp.funny_files
        or any(differs(s) for s in cmp.subdirs.values())
    )


def test_pin_matches_rufous_vendored_copy():
    pin = REPO / f".cache/ceoloide-{DEFAULT_REV}"
    vendored = REPO.parent / "kb_jacked_rufous/ergogen/footprints/ceoloide"
    if not pin.is_dir() or not vendored.is_dir():
        pytest.skip("pin cache or rufous copy missing")
    assert not differs(filecmp.dircmp(pin, vendored, ignore=[".git"]))


@pytest.mark.skipif(
    not (shutil.which("npx") and shutil.which("kicad-cli")),
    reason="needs npx and kicad-cli",
)
def test_smoke_gate_berryline_tp():
    r = run(["mise", "run", "-q", "gate:berryline_tp"], cwd=REPO)
    assert r.returncode in (0, 1), r.stderr
    assert "GATE " in r.stdout
