"""Consumer-visible failure isolation and provenance regressions."""

from pathlib import Path

import pytest


def test_copy_failure_does_not_skip_other_boards(workflow, monkeypatch):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    copy = workflow.route.shutil.copy2

    def fail_alpha(source, target, *args, **kwargs):
        if Path(source).name == "alpha.kicad_pcb":
            raise PermissionError("input copy denied")
        return copy(source, target, *args, **kwargs)

    monkeypatch.setattr(workflow.route.shutil, "copy2", fail_alpha)
    assert workflow.execute() == 2
    assert "input copy denied" in workflow.summary("alpha")["error"]
    assert Path(workflow.summary("beta")["candidate"]).is_file()


def test_final_hash_failure_does_not_skip_other_boards(workflow, monkeypatch):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    sha = workflow.route.sha

    def fail_input(path):
        path = Path(path)
        if (
            path.name == "alpha.kicad_pcb"
            and path.parent.parent.name == "input"
        ):
            raise OSError("cannot read retained input")
        return sha(path)

    monkeypatch.setattr(workflow.route, "sha", fail_input)
    assert workflow.execute() == 2
    assert (
        "cannot read retained input"
        in workflow.summary("alpha")["integrity_error"]
    )
    assert Path(workflow.summary("beta")["candidate"]).is_file()


def test_unwritable_report_directory_uses_fallback_and_continues(
    workflow, monkeypatch
):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    mkdir = Path.mkdir

    def deny_reports(path, *args, **kwargs):
        if path.name == "alpha" and path.parent.name == "reports":
            raise PermissionError("report directory denied")
        return mkdir(path, *args, **kwargs)

    monkeypatch.setattr(Path, "mkdir", deny_reports)
    assert workflow.execute() == 2
    assert workflow.metadata()["boards"][0]["outcome"] == "error"
    assert (workflow.runs()[0] / "alpha.summary.json").is_file()
    assert Path(workflow.summary("beta")["candidate"]).is_file()


def test_build_failure_retains_tool_provenance(workflow, monkeypatch):
    def fail_build(*args, **kwargs):
        raise ValueError("config radius is invalid")

    monkeypatch.setattr(workflow.route, "shell_function", fail_build)
    assert workflow.execute() == 2
    metadata = workflow.metadata()
    assert metadata["kicad"]["bindings"]["version"] == "10.0.8"
    assert metadata["podman"]["image"].endswith(
        workflow.route.PINNED_IMAGE.split("@", 1)[1]
    )
    assert metadata["freerouting_version"] == "2.5.0"
    assert "config radius is invalid" in metadata["error"]


def test_different_image_digest_is_rejected_without_version_claim(
    workflow, monkeypatch
):
    monkeypatch.setenv(
        "KB_ROUTE_IMAGE", "ghcr.io/freerouting/freerouting@sha256:" + "b" * 64
    )
    assert workflow.execute() == 2
    metadata = workflow.metadata()
    assert "supported pinned" in metadata["preflight_error"]
    assert "freerouting_version" not in metadata
    assert not any(call[:2] == ["podman", "run"] for call in workflow.calls())


def test_check_only_exercises_roundtrip_without_router(workflow):
    assert workflow.execute(check_only=True) == 0
    summary = workflow.summary()
    assert summary["feasibility_verified"] is True
    assert summary["check_only"] is True
    assert "candidate" not in summary
    assert not any(call[:2] == ["podman", "run"] for call in workflow.calls())


def test_check_only_still_rejects_roundtrip_damage(workflow):
    workflow.faults(prepare="failure")
    assert workflow.execute(check_only=True) == 2
    assert workflow.summary()["outcome"] == "error"


def test_summary_write_failure_uses_fallback_and_continues(
    workflow, monkeypatch
):
    workflow.boards("alpha.kicad_pcb", "beta.kicad_pcb")
    dump = workflow.route.dump

    def deny_summary(path, data):
        if path.name == "summary.json" and path.parent.name == "alpha":
            raise PermissionError("summary denied")
        return dump(path, data)

    monkeypatch.setattr(workflow.route, "dump", deny_summary)
    assert workflow.execute() == 2
    assert (workflow.runs()[0] / "alpha.summary.json").is_file()
    assert (
        "summary denied"
        in workflow.metadata()["boards"][0]["summary_write_error"]
    )
    assert Path(workflow.summary("beta")["candidate"]).is_file()


def test_check_only_does_not_require_running_vm(workflow):
    workflow.faults(vm="unavailable")
    assert workflow.execute(check_only=True) == 0
    assert workflow.summary()["feasibility_verified"] is True
    assert "podman" in workflow.metadata()["provenance_errors"]


def test_inspected_digest_mismatch_prevents_routing(workflow, monkeypatch):
    command = workflow.route.command

    def spoof_inspect(args, *positional, **kwargs):
        if args[:3] == ["podman", "image", "inspect"]:
            return '[{"Digest":"sha256:wrong"}]'
        return command(args, *positional, **kwargs)

    monkeypatch.setattr(workflow.route, "command", spoof_inspect)
    assert workflow.execute() == 2
    assert "identity" in workflow.metadata()["preflight_error"]
    assert "freerouting_version" not in workflow.metadata()
    assert not any(call[:2] == ["podman", "run"] for call in workflow.calls())


@pytest.mark.parametrize("custom_rule,expected", [(False, 0), (True, 1)])
def test_default_exchange_can_complete_but_custom_rules_stay_drafts(
    workflow, monkeypatch, custom_rule, expected
):
    fixtures = Path(__file__).parent / "fixtures/specctra"
    (workflow.inputs / "alpha.kicad_pcb").write_bytes(
        (fixtures / "roundtrip.kicad_pcb").read_bytes()
    )
    project = workflow.config.parent / "alpha.kicad_pro"
    project.write_text(
        '{"meta":{"version":1},"board":{"design_settings":{"rules":{}}},"net_settings":{"classes":[]}}'
    )
    rules = project.with_suffix(".kicad_dru")
    rules.write_text(
        "(version 1)\n"
        if not custom_rule
        else '(version 1)\n(rule "extra" (constraint clearance (min 0.9mm)))\n'
    )
    monkeypatch.setenv("ROUTE_TEST_DSN", (fixtures / "default.dsn").read_text())
    assert workflow.execute() == expected
    summary = workflow.summary()
    assert summary["outcome"] == ("incomplete" if custom_rule else "complete")
    assert summary["rule_coverage_verified"] is (not custom_rule)
    assert Path(summary["candidate"]).is_file()
