"""Exercise routing orchestration without KiCad, a VM, or network access."""

import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import BOARD, IMAGE, REPO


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


@pytest.mark.parametrize(
    "boards,message",
    [
        ((), "generated no PCB"),
        (("one/alpha.kicad_pcb", "two/alpha.kicad_pcb"), "stem collision"),
    ],
)
def test_bad_generated_board_set_is_error(workflow, boards, message):
    workflow.boards(*boards)
    assert workflow.execute() == 2
    assert message in workflow.metadata()["error"]
    assert workflow.metadata()["boards"] == []
    assert not any(call[:2] == ["podman", "run"] for call in workflow.calls())


def test_runs_are_unique_and_preserve_previous_artifacts(workflow):
    assert workflow.execute() == 1
    first = workflow.runs()[0]
    before = {
        path.relative_to(first): path.read_bytes()
        for path in first.rglob("*")
        if path.is_file()
    }
    assert workflow.execute() == 1
    runs = workflow.runs()
    assert len(runs) == 2
    assert runs[0] != runs[1]
    assert all(
        (first / name).read_bytes() == contents
        for name, contents in before.items()
    )
    assert (
        workflow.metadata(first)["run"]
        != workflow.metadata(next(run for run in runs if run != first))["run"]
    )


def test_source_config_boards_and_rules_never_change(workflow):
    originals = {
        path: path.read_bytes()
        for path in [
            workflow.config,
            *workflow.inputs.rglob("*.kicad_pcb"),
            *workflow.config.parent.glob("*.kicad_*"),
        ]
    }
    assert workflow.execute() == 1
    assert all(
        path.read_bytes() == content for path, content in originals.items()
    )
    run = workflow.runs()[0]
    for location in ("input", "work", "candidates"):
        directory = run / location / "alpha"
        for suffix in (".kicad_pro", ".kicad_dru"):
            assert (directory / ("alpha" + suffix)).read_bytes() == (
                workflow.config.parent / ("alpha" + suffix)
            ).read_bytes()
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


@pytest.mark.parametrize(
    "fault,message",
    [
        ("versions", "versions do not match"),
        ("vm", "podman machine start"),
        ("image", "podman pull " + IMAGE),
    ],
)
def test_preflight_errors_retain_explicit_error_for_every_board(
    workflow, fault, message
):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    workflow.faults(**{fault: "failure"})
    assert workflow.execute() == 2
    assert message in workflow.metadata()["preflight_error"]
    for stem in ("alpha", "beta"):
        summary = workflow.summary(stem)
        assert summary["outcome"] == "error"
        assert message in summary["error"]
        assert summary["source_unchanged"] is True
    assert not any(
        call[0] == "podman" and call[1] == "run" for call in workflow.calls()
    )


@pytest.mark.parametrize(
    "stage,mode,message",
    [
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
    ],
)
def test_invalid_artifacts_and_external_failures_are_errors(
    workflow, stage, mode, message
):
    workflow.faults(**{stage: mode})
    assert workflow.execute() == 2
    summary = workflow.summary()
    assert summary["outcome"] == "error"
    assert message in summary["error"]
    assert summary["source_unchanged"] is True
    if stage == "baseline":
        assert not any(
            call[0] == "podman" and call[1] == "run"
            for call in workflow.calls()
        )
    if stage == "router":
        assert summary["router"]["exit_status"] != 0
        assert any(call[:2] == ["podman", "rm"] for call in workflow.calls())
        assert (workflow.runs()[0] / "logs/alpha/freerouting.log").is_file()


def test_router_timeout_removes_container_and_rejects_partial_session(
    workflow, monkeypatch
):
    command = workflow.route.command

    def timeout_router(args, log=None, timeout=60, env=None):
        if args[:2] == ["podman", "run"] and "--name" in args:
            mounts = [
                args[index + 1]
                for index, value in enumerate(args)
                if value == "-v"
            ]
            output = Path(
                next(
                    value.rsplit(":", 2)[0]
                    for value in mounts
                    if ":/output:" in value
                )
            )
            (output / "board.ses").write_text("(session partial)\n")
            assert log is not None
            log.write_text("fixture timeout\n")
            raise workflow.route.CommandError(
                "command timed out; see " + str(log), timed_out=True
            )
        return command(args, log=log, timeout=timeout, env=env)

    monkeypatch.setattr(workflow.route, "command", timeout_router)
    assert workflow.execute() == 2
    summary = workflow.summary()
    assert summary["outcome"] == "error"
    assert summary["router"]["timeout_seconds"] == 600
    assert summary["router"]["exit_status"] != 0
    assert summary["router"]["timed_out"] is True
    assert any(call[:2] == ["podman", "rm"] for call in workflow.calls())
    assert not any(
        call[0] == "fake-kicad-python" and call[2] == "import"
        for call in workflow.calls()
    )
    assert not (
        workflow.runs()[0] / "candidates/alpha/alpha.kicad_pcb"
    ).exists()


def test_unsupported_custom_rules_are_recorded_and_never_complete(workflow):
    workflow.faults(constraints="unsupported")
    assert workflow.execute() == 1
    summary = workflow.summary()
    assert summary["outcome"] == "incomplete"
    assert summary["rule_coverage_verified"] is False
    assert summary["unverified_rules"]
    assert (
        "unsupported custom rule: fixture_constraint"
        in summary["constraint_diagnostics"]
    )
    assert summary["missing_rules"] == []
    assert Path(summary["candidate"]).is_file()


def test_missing_matching_rules_remains_a_draft(workflow):
    for suffix in (".kicad_pro", ".kicad_dru"):
        (workflow.config.parent / ("alpha" + suffix)).unlink()
    assert workflow.execute() == 1
    summary = workflow.summary()
    assert set(summary["missing_rules"]) == {
        "alpha.kicad_pro",
        "alpha.kicad_dru",
    }
    assert summary["rule_coverage_verified"] is False


@pytest.mark.parametrize("mode", ["open", "outline", "regression"])
def test_readable_preserved_candidate_with_findings_is_incomplete(
    workflow, mode
):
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
    assert [board["outcome"] for board in workflow.metadata()["boards"]] == [
        "error",
        "incomplete",
        "incomplete",
    ]
    for stem in ("beta", "gamma"):
        assert workflow.summary(stem)["preservation_verified"] is True
        assert Path(workflow.summary(stem)["candidate"]).is_file()


def test_failed_prepare_retains_non_authoritative_baseline_and_continues(
    workflow,
):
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
    assert (
        "round-trip preservation failed"
        in (run / "logs/alpha/prepare.log").read_text()
    )
    assert workflow.summary("beta")["outcome"] == "incomplete"
    assert workflow.summary("beta")["baseline"]["authoritative"] is True
    assert Path(workflow.summary("beta")["candidate"]).is_file()


def test_container_uses_only_isolated_mounts_and_no_network_or_pull(workflow):
    assert workflow.execute() == 1
    runs = [
        call[1:] for call in workflow.calls() if call[:2] == ["podman", "run"]
    ]
    assert len(runs) == 2
    for args in runs:
        assert args[args.index("--network") + 1] == "none"
        assert args[args.index("--pull") + 1] == "never"
        assert "--rm" in args
        mounts = [
            args[index + 1] for index, value in enumerate(args) if value == "-v"
        ]
        assert len(mounts) == 2
        assert any(value.endswith(":/input:ro") for value in mounts)
        assert any(value.endswith(":/output:rw") for value in mounts)
        assert all(
            Path(value.rsplit(":", 2)[0]).is_relative_to(workflow.runs()[0])
            for value in mounts
        )
    router = next(args for args in runs if "--name" in args)
    assert router[router.index(IMAGE) + 1 :] == workflow.route.ROUTER_ARGS


@pytest.mark.parametrize("missing_rules,expected", [(False, 1), (True, 2)])
def test_bash_task_runs_workflow_and_propagates_exit_status(
    workflow, missing_rules, expected
):
    task = workflow.root / ".mise/tasks/route"
    task.parent.mkdir(parents=True)
    shutil.copyfile(REPO / ".mise/tasks/route", task)
    env = os.environ.copy()
    env.update(
        MISE_PROJECT_ROOT=str(workflow.root),
        usage_config=str(workflow.config),
        usage_root="",
        usage_ref="",
        usage_footprints=str(workflow.args().footprints),
        usage_ceoloide=str(workflow.ceoloide),
        usage_rules_dir=str(workflow.root / "missing") if missing_rules else "",
    )
    result = subprocess.run(
        ["/bin/bash", str(task)],
        check=False,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == expected, result.stdout + result.stderr
    if missing_rules:
        assert "no input directory" in result.stderr
        assert workflow.runs() == []
    else:
        assert workflow.summary()["outcome"] == "incomplete"
        assert workflow.metadata()["ceoloide_override_unpinned"] is True
        assert workflow.metadata()["reproducible_sources"] is False
