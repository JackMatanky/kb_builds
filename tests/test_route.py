"""Exercise routing orchestration without KiCad, a VM, or network access."""

import argparse
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


REPO = Path(__file__).resolve().parent.parent
LIB = REPO / ".mise/lib"
IMAGE = "ghcr.io/freerouting/freerouting@sha256:6c195891c9b1d62620c140784ab91285b9350d12d905693defe0162eb128cf8e"
BOARD = b'(kicad_pcb (version 20240108) (generator "route-test") (general (thickness 1.6)))\n'

# These processes enforce the artifact hand-off contracts, not KiCad semantics.
FAKE_TOOL = r'''import json
import os
from pathlib import Path
import shutil
import sys

name = Path(sys.argv[0]).name
args = sys.argv[1:]
faults = json.loads(os.environ.get("ROUTE_TEST_FAULTS", "{}"))
with open(os.environ["ROUTE_TEST_CALLS"], "a") as stream:
    stream.write(json.dumps([name] + args) + "\n")

def fault(stage, stem=""):
    return faults.get(stem + ":" + stage, faults.get(stage, ""))

def fail(message):
    print(message, file=sys.stderr)
    sys.exit(7)

def artifact(path, content, mode):
    if mode == "missing":
        return
    path.write_text("" if mode == "empty" else "invalid" if mode == "invalid" else content)

if name in ("ergogen", "mise"):
    print(name + " 1.2.3")
elif name == "route-fake-build":
    output = Path(args[-1])
    for relative in json.loads(os.environ["ROUTE_TEST_BOARDS"]):
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(Path(os.environ["ROUTE_TEST_INPUTS"]) / relative, target)
elif name == "fake-kicad":
    if args == ["--version"]:
        print("10.0.8")
    else:
        output = Path(args[args.index("--output") + 1])
        stem = Path(args[-1]).stem
        stage = "baseline" if output.name == "baseline.json" else "candidate"
        mode = fault(stage, stem)
        report = {"coordinate_units": "mm", "included_severities": ["error", "warning", "exclusion"],
                  "ignored_checks": [], "violations": [], "unconnected_items": []}
        if mode in ("open", "outline", "regression"):
            entry = {"type": "unconnected_items" if mode == "open" else "invalid_outline" if mode == "outline" else "clearance",
                     "severity": "error", "description": "fixture finding", "items": [
                         {"description": "Pad 1 [GND]", "pos": {"x": 1, "y": 2}}]}
            report["unconnected_items" if mode == "open" else "violations"].append(entry)
        if mode == "missing_fields":
            del report["included_severities"]
        artifact(output, json.dumps(report), mode)
elif name == "fake-kicad-python":
    args = args[1:]  # The first argument is the selected specctra.py bridge.
    stage = args[0]
    if stage == "probe":
        print(json.dumps({"version": "8.0.9" if fault("versions") else "10.0.8", "module": "/fixture/pcbnew.py"}))
    elif stage == "prepare":
        source, output, snapshot = map(Path, args[1:])
        shutil.copyfile(source, output)
        snapshot.write_text("{}")
        if fault(stage, source.stem):
            fail("round-trip preservation failed after saving working board")
    elif stage == "export":
        source, output = map(Path, args[1:])
        artifact(output, os.environ.get("ROUTE_TEST_DSN", "(pcb fixture)\n"), fault(stage, source.stem))
        if fault("constraints", source.stem):
            print("unsupported custom rule: fixture_constraint")
    elif stage == "import":
        source, session, output = map(Path, args[1:])
        if not session.is_file() or not session.read_text().startswith("(session "):
            fail("invalid SES fixture")
        mode = fault(stage, source.stem)
        if mode == "failure":
            fail("SES import failed")
        if mode != "missing":
            shutil.copyfile(source, output)
    elif stage == "verify":
        source, candidate, snapshot, metrics = map(Path, args[1:])
        if fault(stage, source.stem):
            fail("preservation mismatch: original via removed")
        metrics.write_text(json.dumps({"added_vias": 0, "track_length_mm": 0}))
    else:
        fail("unexpected bridge command: " + stage)
elif name == "podman":
    if args == ["--version"]:
        print("podman version 5.6.0")
    elif args[0] == "info":
        if fault("vm"):
            fail("cannot connect to Podman socket")
        print("{}")
    elif args[:2] == ["image", "inspect"]:
        if fault("image"):
            fail("image not known")
        print(json.dumps([{"Architecture":"arm64","Digest":args[2].split("@",1)[1]}]))
    elif args[0] == "rm":
        print("removed fixture container")
    elif args[0] == "run":
        mounts = [args[index + 1] for index, value in enumerate(args) if value == "-v"]
        source = Path(next(value.rsplit(":", 2)[0] for value in mounts if ":/input:" in value))
        output = Path(next(value.rsplit(":", 2)[0] for value in mounts if ":/output:" in value))
        if "--entrypoint" in args:
            if fault("mount", source.parent.name):
                fail("VM mount is not writable")
        else:
            stem = source.parent.name
            if fault("router", stem):
                fail("router exited nonzero")
            if not (source / "board.dsn").read_text().startswith("(pcb "):
                fail("invalid DSN fixture")
            artifact(output / "board.ses", "(session fixture)\n", fault("ses", stem))
    else:
        fail("unexpected Podman operation")
else:
    fail("unexpected executable: " + name)
'''


@pytest.fixture
def workflow(tmp_path, monkeypatch):
    root = tmp_path / "project"
    library = root / ".mise/lib"
    library.mkdir(parents=True)
    for name in ("route.py", "route_report.py", "route_rules.py", "specctra.py"):
        shutil.copyfile(LIB / name, library / name)
    (library / "kb_builds.sh").write_text(
        'kb::build() { route-fake-build "$@"; }\n'
        'kb::run_drc() { "$KICAD_CLI" pcb drc --output "$2" "$1"; }\n'
        'kb::resolve_ceoloide() { [[ -d "$1" ]] || return 2; printf "%s\\n" "$1"; }\n'
    )
    binaries = tmp_path / "bin"
    binaries.mkdir()
    for name in ("route-fake-build", "fake-kicad", "fake-kicad-python", "podman", "ergogen", "mise"):
        executable = binaries / name
        executable.write_text("#!" + sys.executable + "\n" + FAKE_TOOL)
        executable.chmod(0o755)
    config = root / "keyboard/ergogen/config.yaml"
    config.parent.mkdir(parents=True)
    config.write_text("points: {}\n")
    footprints = tmp_path / "footprints"
    (footprints / "ergogen").mkdir(parents=True)
    ceoloide = tmp_path / "ceoloide"
    ceoloide.mkdir()
    inputs = tmp_path / "generated-inputs"
    inputs.mkdir()
    calls = tmp_path / "calls.jsonl"
    monkeypatch.syspath_prepend(str(LIB))
    spec = importlib.util.spec_from_file_location("route_workflow_under_test", LIB / "route.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module, "PROJECT", root)
    monkeypatch.setattr(module, "LIB", library)
    monkeypatch.setattr(module, "git_state", lambda path, ref="": {
        "path": str(path), "commit": "f" * 40, "dirty": False,
    })
    monkeypatch.setenv("PATH", str(binaries) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("KICAD_CLI", str(binaries / "fake-kicad"))
    monkeypatch.setenv("KICAD_PYTHON", str(binaries / "fake-kicad-python"))
    monkeypatch.setenv("KB_ROUTE_IMAGE", IMAGE)
    monkeypatch.setenv("ROUTE_TEST_CALLS", str(calls))
    monkeypatch.setenv("ROUTE_TEST_INPUTS", str(inputs))
    monkeypatch.setenv("ROUTE_TEST_FAULTS", "{}")

    class Workflow:
        route = module

        def args(self, **overrides):
            values = dict(config=str(config), root="", ref="", footprints=str(footprints),
                          ceoloide=str(ceoloide), ceoloide_override=False, rules_dir="")
            values.update(overrides)
            return argparse.Namespace(**values)

        def boards(self, *names):
            monkeypatch.setenv("ROUTE_TEST_BOARDS", json.dumps(names))
            for name in names:
                board = inputs / name
                board.parent.mkdir(parents=True, exist_ok=True)
                board.write_bytes(BOARD)
                stem = board.stem
                (config.parent / (stem + ".kicad_pro")).write_text('{"board": {}}\n')
                (config.parent / (stem + ".kicad_dru")).write_text('(version 1)\n')

        def faults(self, **faults):
            monkeypatch.setenv("ROUTE_TEST_FAULTS", json.dumps(faults))

        def execute(self, **overrides):
            return module.execute(self.args(**overrides))

        def runs(self):
            return sorted((root / "out/routes").glob("*/*"))

        def metadata(self, run=None):
            return json.loads(((run or self.runs()[-1]) / "metadata.json").read_text())

        def summary(self, stem="alpha", run=None):
            return json.loads(((run or self.runs()[-1]) / "reports" / stem / "summary.json").read_text())

        def calls(self):
            return [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []

    workflow = Workflow()
    workflow.root, workflow.config, workflow.inputs = root, config, inputs
    workflow.library, workflow.ceoloide = library, ceoloide
    workflow.boards("alpha.kicad_pcb")
    return workflow


def test_two_generated_boards_are_retained_and_checked(workflow):
    workflow.boards("pcbs/alpha.kicad_pcb", "pcbs/beta.kicad_pcb")
    assert workflow.execute() == 1
    metadata = workflow.metadata()
    assert [board["board"] for board in metadata["boards"]] == ["alpha", "beta"]
    for stem in ("alpha", "beta"):
        summary = workflow.summary(stem)
        assert summary["outcome"] == "incomplete"
        assert summary["preservation_verified"] is True
        assert summary["source_unchanged"] is True
        assert Path(summary["candidate"]).read_bytes() == BOARD
        assert summary["comparison"]["unconnected"]["candidate"]["count"] == 0
        assert summary["manufacturing_approval"] is False
    assert metadata["podman"]["image"] == IMAGE
    assert metadata["kicad"]["bindings"]["version"] == "10.0.8"


@pytest.mark.parametrize("boards,message", [
    ((), "generated no PCB"),
    (("one/alpha.kicad_pcb", "two/alpha.kicad_pcb"), "stem collision"),
])
def test_bad_generated_board_set_is_error(workflow, boards, message):
    workflow.boards(*boards)
    assert workflow.execute() == 2
    assert message in workflow.metadata()["error"]
    assert workflow.metadata()["boards"] == []
    assert not any(call[:2] == ["podman", "run"] for call in workflow.calls())


def test_runs_are_unique_and_preserve_previous_artifacts(workflow):
    assert workflow.execute() == 1
    first = workflow.runs()[0]
    before = {path.relative_to(first): path.read_bytes() for path in first.rglob("*") if path.is_file()}
    assert workflow.execute() == 1
    runs = workflow.runs()
    assert len(runs) == 2
    assert runs[0] != runs[1]
    assert all((first / name).read_bytes() == contents for name, contents in before.items())
    assert workflow.metadata(first)["run"] != workflow.metadata(next(run for run in runs if run != first))["run"]


def test_source_config_boards_and_rules_never_change(workflow):
    originals = {path: path.read_bytes() for path in [workflow.config, *workflow.inputs.rglob("*.kicad_pcb"),
                                                    *workflow.config.parent.glob("*.kicad_*")]}
    assert workflow.execute() == 1
    assert all(path.read_bytes() == content for path, content in originals.items())
    run = workflow.runs()[0]
    for location in ("input", "work", "candidates"):
        directory = run / location / "alpha"
        for suffix in (".kicad_pro", ".kicad_dru"):
            assert (directory / ("alpha" + suffix)).read_bytes() == (workflow.config.parent / ("alpha" + suffix)).read_bytes()
    assert (run / "generated/alpha.kicad_pcb").read_bytes() == BOARD


def test_missing_explicit_rules_directory_fails_before_artifacts(workflow):
    with pytest.raises(ValueError, match="no input directory"):
        workflow.execute(rules_dir=str(workflow.root / "absent"))
    assert workflow.runs() == []
    assert workflow.calls() == []


def test_standalone_custom_rules_fail_before_artifacts(workflow):
    (workflow.config.parent / "alpha.kicad_pro").unlink()
    with pytest.raises(ValueError, match="custom rules without matching"):
        workflow.execute()
    assert workflow.runs() == []


@pytest.mark.parametrize("fault,message", [
    ("versions", "versions do not match"),
    ("vm", "podman machine start"),
    ("image", "podman pull " + IMAGE),
])
def test_preflight_errors_retain_explicit_error_for_every_board(workflow, fault, message):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    workflow.faults(**{fault: "failure"})
    assert workflow.execute() == 2
    assert message in workflow.metadata()["preflight_error"]
    for stem in ("alpha", "beta"):
        summary = workflow.summary(stem)
        assert summary["outcome"] == "error"
        assert message in summary["error"]
        assert summary["source_unchanged"] is True
    assert not any(call[0] == "podman" and call[1] == "run" for call in workflow.calls())


@pytest.mark.parametrize("stage,mode,message", [
    ("export", "missing", "missing or empty artifact"),
    ("export", "empty", "missing or empty artifact"),
    ("export", "invalid", "command exited"),
    ("ses", "missing", "missing or empty artifact"),
    ("ses", "empty", "missing or empty artifact"),
    ("ses", "invalid", "command exited"),
    ("baseline", "missing", "cannot read DRC report"),
    ("baseline", "empty", "cannot read DRC report"),
    ("baseline", "invalid", "cannot read DRC report"),
    ("candidate", "missing", "cannot read DRC report"),
    ("candidate", "invalid", "cannot read DRC report"),
    ("candidate", "missing_fields", "cannot read DRC report"),
    ("import", "missing", "missing or empty artifact"),
    ("verify", "failure", "command exited"),
    ("router", "nonzero", "command exited"),
    ("mount", "failure", "command exited"),
])
def test_invalid_artifacts_and_external_failures_are_errors(workflow, stage, mode, message):
    workflow.faults(**{stage: mode})
    assert workflow.execute() == 2
    summary = workflow.summary()
    assert summary["outcome"] == "error"
    assert message in summary["error"]
    assert summary["source_unchanged"] is True
    if stage == "baseline":
        assert not any(call[0] == "podman" and call[1] == "run" for call in workflow.calls())
    if stage == "router":
        assert summary["router"]["exit_status"] != 0
        assert any(call[:2] == ["podman", "rm"] for call in workflow.calls())
        assert (workflow.runs()[0] / "logs/alpha/freerouting.log").is_file()


def test_router_timeout_removes_container_and_rejects_partial_session(workflow, monkeypatch):
    command = workflow.route.command

    def timeout_router(args, log=None, timeout=60, env=None):
        if args[:2] == ["podman", "run"] and "--name" in args:
            mounts = [args[index + 1] for index, value in enumerate(args) if value == "-v"]
            output = Path(next(value.rsplit(":", 2)[0] for value in mounts if ":/output:" in value))
            (output / "board.ses").write_text("(session partial)\n")
            log.write_text("fixture timeout\n")
            raise workflow.route.CommandError("command timed out; see " + str(log), timed_out=True)
        return command(args, log=log, timeout=timeout, env=env)

    monkeypatch.setattr(workflow.route, "command", timeout_router)
    assert workflow.execute() == 2
    summary = workflow.summary()
    assert summary["outcome"] == "error"
    assert summary["router"]["timeout_seconds"] == 600
    assert summary["router"]["exit_status"] != 0
    assert summary["router"]["timed_out"] is True
    assert any(call[:2] == ["podman", "rm"] for call in workflow.calls())
    assert not any(call[0] == "fake-kicad-python" and call[2] == "import" for call in workflow.calls())
    assert not (workflow.runs()[0] / "candidates/alpha/alpha.kicad_pcb").exists()


def test_unsupported_custom_rules_are_recorded_and_never_complete(workflow):
    workflow.faults(constraints="unsupported")
    assert workflow.execute() == 1
    summary = workflow.summary()
    assert summary["outcome"] == "incomplete"
    assert summary["rule_coverage_verified"] is False
    assert summary["unverified_rules"]
    assert "unsupported custom rule: fixture_constraint" in summary["constraint_diagnostics"]
    assert summary["missing_rules"] == []
    assert Path(summary["candidate"]).is_file()


def test_missing_matching_rules_remains_a_draft(workflow):
    for suffix in (".kicad_pro", ".kicad_dru"):
        (workflow.config.parent / ("alpha" + suffix)).unlink()
    assert workflow.execute() == 1
    summary = workflow.summary()
    assert set(summary["missing_rules"]) == {"alpha.kicad_pro", "alpha.kicad_dru"}
    assert summary["rule_coverage_verified"] is False


@pytest.mark.parametrize("mode", ["open", "outline", "regression"])
def test_readable_preserved_candidate_with_findings_is_incomplete(workflow, mode):
    workflow.faults(candidate=mode)
    assert workflow.execute() == 1
    summary = workflow.summary()
    assert summary["outcome"] == "incomplete"
    assert summary["preservation_verified"] is True
    assert Path(summary["candidate"]).is_file()
    comparison = summary["comparison"]
    if mode == "open":
        assert comparison["unconnected"]["candidate"]["count"] == 1
    elif mode == "outline":
        assert comparison["invalid_outline"] is True
    else:
        assert comparison["counts"]["added"] == 1


def test_error_wins_over_incomplete_and_other_boards_still_run(workflow):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb", "gamma.kicad_pcb")
    workflow.faults(**{"alpha:router": "nonzero", "beta:candidate": "open"})
    assert workflow.execute() == 2
    assert [board["outcome"] for board in workflow.metadata()["boards"]] == ["error", "incomplete", "incomplete"]
    for stem in ("beta", "gamma"):
        assert workflow.summary(stem)["preservation_verified"] is True
        assert Path(workflow.summary(stem)["candidate"]).is_file()


def test_failed_prepare_retains_non_authoritative_baseline_and_continues(workflow):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    workflow.faults(**{"alpha:prepare": "failure"})
    assert workflow.execute() == 2
    summary = workflow.summary("alpha")
    assert summary["outcome"] == "error"
    assert "command exited" in summary["error"]
    assert summary["baseline"]["authoritative"] is False
    assert summary["source_unchanged"] is True
    run = workflow.runs()[0]
    baseline = json.loads((run / "reports/alpha/baseline.json").read_text())
    assert baseline["violations"] == []
    assert (run / "work/alpha/alpha.kicad_pcb").read_bytes() == BOARD
    assert not (run / "candidates/alpha/alpha.kicad_pcb").exists()
    assert "round-trip preservation failed" in (run / "logs/alpha/prepare.log").read_text()
    assert workflow.summary("beta")["outcome"] == "incomplete"
    assert workflow.summary("beta")["baseline"]["authoritative"] is True
    assert Path(workflow.summary("beta")["candidate"]).is_file()


def test_container_uses_only_isolated_mounts_and_no_network_or_pull(workflow):
    assert workflow.execute() == 1
    runs = [call[1:] for call in workflow.calls() if call[:2] == ["podman", "run"]]
    assert len(runs) == 2
    for args in runs:
        assert args[args.index("--network") + 1] == "none"
        assert args[args.index("--pull") + 1] == "never"
        assert "--rm" in args
        mounts = [args[index + 1] for index, value in enumerate(args) if value == "-v"]
        assert len(mounts) == 2
        assert any(value.endswith(":/input:ro") for value in mounts)
        assert any(value.endswith(":/output:rw") for value in mounts)
        assert all(Path(value.rsplit(":", 2)[0]).is_relative_to(workflow.runs()[0]) for value in mounts)
    router = next(args for args in runs if "--name" in args)
    assert router[router.index(IMAGE) + 1:] == workflow.route.ROUTER_ARGS


@pytest.mark.parametrize("missing_rules,expected", [(False, 1), (True, 2)])
def test_bash_task_runs_workflow_and_propagates_exit_status(workflow, missing_rules, expected):
    task = workflow.root / ".mise/tasks/route"
    task.parent.mkdir(parents=True)
    shutil.copyfile(REPO / ".mise/tasks/route", task)
    env = os.environ.copy()
    env.update(MISE_PROJECT_ROOT=str(workflow.root), usage_config=str(workflow.config),
               usage_root="", usage_ref="", usage_footprints=str(workflow.args().footprints),
               usage_ceoloide=str(workflow.ceoloide),
               usage_rules_dir=str(workflow.root / "missing") if missing_rules else "")
    result = subprocess.run(["/bin/bash", str(task)], env=env, capture_output=True, text=True)
    assert result.returncode == expected, result.stdout + result.stderr
    if missing_rules:
        assert "no input directory" in result.stderr
        assert workflow.runs() == []
    else:
        assert workflow.summary()["outcome"] == "incomplete"
        assert workflow.metadata()["ceoloide_override_unpinned"] is True
        assert workflow.metadata()["reproducible_sources"] is False
