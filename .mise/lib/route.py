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
"""Isolated build, container routing, and conservative KiCad grading."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from common import (  # ty: ignore[import-not-found]
    require_file as require_artifact,
)
from common import (  # ty: ignore[import-not-found]
    sha256 as sha,
)
from common import (  # ty: ignore[import-not-found]
    write_json as dump,
)
from container import (  # ty: ignore[import-not-found]
    FREEROUTING_VERSION,
    PINNED_IMAGE,
    ROUTER_ARGS,
    check_podman,
    route_container,
)
from route_report import (  # ty: ignore[import-not-found]
    BoardOutcome,
    compare_reports,
    grade,
    load_report,
)
from route_rules import (  # ty: ignore[import-not-found]
    assess_coverage,
)
from toolchain import (  # ty: ignore[import-not-found]
    CommandError,
    command,
    copy_rules,
    discover_kicad,
    git_state,
    shell_function,
    validate,
)

__all__ = [
    "DRC_FLAGS",
    "LIB",
    "PINNED_IMAGE",
    "PROJECT",
    "ROUTER_ARGS",
    "BoardDirs",
    "CommandError",
    "bridge",
    "command",
    "execute",
    "main",
    "process_board",
    "verify_source_integrity",
]

LIB = Path(__file__).resolve().parent
PROJECT = LIB.parent.parent
DRC_FLAGS = ["--format", "json", "--severity-all", "--all-track-errors"]


@dataclass(frozen=True)
class BoardDirs:
    """Retained per-board directories inside a routing run."""

    input: Path
    work: Path
    candidates: Path
    reports: Path
    logs: Path

    @classmethod
    def for_board(cls, run: Path, stem: str) -> BoardDirs:
        """Construct the standard per-board directory layout under run."""
        return cls(
            input=run / "input" / stem,
            work=run / "work" / stem,
            candidates=run / "candidates" / stem,
            reports=run / "reports" / stem,
            logs=run / "logs" / stem,
        )

    def create_all(self) -> None:
        """Create all per-board subdirectories."""
        dirs = (
            self.input,
            self.work,
            self.candidates,
            self.reports,
            self.logs,
        )
        for directory in dirs:
            directory.mkdir(parents=True)


def bridge(tools: dict[str, Any], *args: Any, log: Path) -> str:
    """Invoke the KiCad specctra.py bridge with the discovered interpreter."""
    cmd = [tools["python"], str(LIB / "specctra.py"), *(str(a) for a in args)]
    return command(cmd, log)


def verify_source_integrity(
    board: Path,
    source: Path,
    dirs: BoardDirs,
    rules_dir: Path,
    summary: dict[str, Any],
) -> None:
    """Confirm source board and rule files did not mutate during processing."""
    try:
        summary["source_unchanged"] = summary[
            "source_sha256"
        ] is not None and sha(board) == summary["source_sha256"] == sha(source)
        if not summary["source_unchanged"]:
            raise ValueError("source PCB changed or could not be copied")
        summary["rules_unchanged"] = all(
            sha(rules_dir / name) == digest and sha(dirs.input / name) == digest
            for name, digest in summary.get("rules_sha256", {}).items()
        )
        if not summary["rules_unchanged"]:
            raise ValueError("source rules changed during processing")
    except (ValueError, OSError) as exc:
        summary["outcome"] = BoardOutcome.ERROR.value
        summary.setdefault("error", str(exc))
        summary["integrity_error"] = str(exc)


def process_board(
    board: Path,
    run: Path,
    args: argparse.Namespace,
    tools: dict[str, Any] | None,
    image: str,
    preflight_error: str | None,
) -> dict[str, Any]:
    """Run preparation, routing, verification, and DRC for one board."""
    stem = board.stem
    dirs = BoardDirs.for_board(run, stem)
    summary: dict[str, Any] = {
        "board": stem,
        "outcome": BoardOutcome.ERROR.value,
        "source_sha256": None,
        "manual_review": [
            "power",
            "USB",
            "connectors",
            "reversible footprints",
        ],
        "manufacturing_approval": False,
        "warnings": [
            "Ergogen defaults are not a confirmed manufacturer specification."
        ],
    }
    started = time.monotonic()
    source = dirs.input / board.name
    try:
        dirs.create_all()
        summary["source_sha256"] = sha(board)
        shutil.copy2(board, source)
        summary["rules_sha256"], summary["missing_rules"] = copy_rules(
            args.rules_dir, dirs.input, stem
        )
        for target in (dirs.work, dirs.candidates):
            copy_rules(dirs.input, target, stem)
        if preflight_error:
            raise ValueError(preflight_error)
        assert tools is not None
        summary["rule_coverage_verified"] = False
        summary["unverified_rules"] = [
            (
                "DSN/SES exchange does not prove complete KiCad "
                "project/custom-rule fidelity."
            )
        ]
        if summary["missing_rules"]:
            missing = ", ".join(summary["missing_rules"])
            summary["unverified_rules"].append(
                f"Missing matched project/rule files: {missing}"
            )
        working = dirs.work / board.name
        prepared = False
        try:
            bridge(
                tools,
                "prepare",
                source,
                working,
                dirs.reports / "snapshot.json",
                log=dirs.logs / "prepare.log",
            )
            prepared = True
        finally:
            # Retain diagnostic DRC even if round-trip fails preservation.
            if working.is_file():
                shell_function(
                    "kb::run_drc",
                    [working, dirs.reports / "baseline.json"],
                    dirs.logs / "baseline-drc.log",
                    tools["cli"],
                    lib_dir=LIB,
                )
                baseline = load_report(dirs.reports / "baseline.json")
                summary["baseline"] = {
                    "authoritative": prepared,
                    "ignored_checks": baseline["ignored_checks"],
                    "severities": baseline["included_severities"],
                    "unconnected_count": len(baseline["unconnected_items"]),
                    "invalid_outline": any(
                        item["type"] == "invalid_outline"
                        for item in baseline["violations"]
                    ),
                }
        summary["feasibility_verified"] = True
        if getattr(args, "check_only", False):
            summary["check_only"] = True
            summary["outcome"] = BoardOutcome.INCOMPLETE.value
            return summary
        dsn_dir = dirs.work / "dsn"
        dsn_dir.mkdir()
        bridge(
            tools,
            "export",
            working,
            dsn_dir / "board.dsn",
            log=dirs.logs / "export.log",
        )
        require_artifact(dsn_dir / "board.dsn")
        route_container(
            image,
            dsn_dir,
            dirs.work / "router",
            dirs.logs,
            summary,
            run_command=command,
        )
        candidate = dirs.candidates / board.name
        # Import can never mutate the retained generated input or baseline.
        bridge(
            tools,
            "import",
            working,
            dirs.work / "router/board.ses",
            candidate,
            log=dirs.logs / "import.log",
        )
        require_artifact(candidate)
        bridge(
            tools,
            "verify",
            source,
            candidate,
            dirs.reports / "snapshot.json",
            dirs.reports / "metrics.json",
            log=dirs.logs / "preservation.log",
        )
        summary["preservation_verified"] = True
        metrics_text = (dirs.reports / "metrics.json").read_text(
            encoding="utf-8"
        )
        summary["metrics"] = json.loads(metrics_text)
        shell_function(
            "kb::run_drc",
            [candidate, dirs.reports / "candidate.json"],
            dirs.logs / "candidate-drc.log",
            tools["cli"],
            lib_dir=LIB,
        )
        comparison = compare_reports(
            dirs.reports / "baseline.json", dirs.reports / "candidate.json"
        )
        summary["comparison"] = comparison
        diagnostic_logs = "\n".join(
            (dirs.logs / name).read_text(encoding="utf-8")
            for name in ("export.log", "freerouting.log", "import.log")
        )
        diag_re = re.compile(
            r"unsupported|not supported|approximat|"
            r"ignor.*rule|unknown.*rule",
            re.IGNORECASE,
        )
        summary["constraint_diagnostics"] = [
            line
            for line in diagnostic_logs.splitlines()
            if diag_re.search(line)
        ]
        coverage = assess_coverage(
            source, dsn_dir / "board.dsn", summary["constraint_diagnostics"]
        )
        summary["rule_coverage"] = coverage
        summary["rule_coverage_verified"] = coverage["verified"]
        summary["unverified_rules"] = coverage["reasons"]
        summary["outcome"] = grade(
            comparison, True, summary["rule_coverage_verified"]
        )
        summary["candidate"] = str(candidate)
        summary["candidate_sha256"] = sha(candidate)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        summary["error"] = str(exc)
    finally:
        summary["runtime_seconds"] = time.monotonic() - started
        verify_source_integrity(board, source, dirs, args.rules_dir, summary)
        summary_path = dirs.reports / "summary.json"
        try:
            dump(summary_path, summary)
        except OSError as exc:
            summary["outcome"] = BoardOutcome.ERROR.value
            summary["summary_write_error"] = str(exc)
            summary_path = run / f"{stem}.summary.json"
            try:
                dump(summary_path, summary)
            except OSError as fallback_error:
                summary["summary_write_error"] += (
                    f"; fallback: {fallback_error}"
                )
                print(summary["summary_write_error"], file=sys.stderr)
        print(f"{stem}: {summary['outcome']} — {summary_path}", flush=True)
    return summary


def execute(args: argparse.Namespace) -> int:
    """Run preflight, Ergogen build, and per-board routing/verification."""
    validate(args)
    try:
        config_name = args.config.relative_to(PROJECT).as_posix()
    except ValueError:
        config_name = str(args.config)
    parent = PROJECT / "out/routes" / config_name.replace("/", "_")
    parent.mkdir(parents=True, exist_ok=True)
    run = Path(
        tempfile.mkdtemp(prefix=time.strftime("%Y%m%dT%H%M%S-"), dir=parent)
    )
    metadata: dict[str, Any] = {
        "config": str(args.config),
        "root": str(args.root),
        "ref": args.ref,
        "config_sha256": hashlib.sha256(args.config_bytes).hexdigest(),
        "rules_dir": str(args.rules_dir),
        "run": str(run),
        "sources": {
            "board": git_state(args.root, args.ref),
            "footprints": git_state(args.footprints),
            "ceoloide": git_state(args.ceoloide),
        },
        "ceoloide_override_unpinned": args.ceoloide_override,
        "drc": {
            "flags": DRC_FLAGS,
            "refill": "matching pcbnew ZONE_FILLER on baseline and candidate",
        },
        "routing_arguments": ROUTER_ARGS,
        "boards": [],
    }
    tool_configuration = PROJECT / "mise.toml"
    metadata["check_only"] = bool(getattr(args, "check_only", False))
    if tool_configuration.is_file():
        metadata["tool_configuration"] = tool_configuration.read_text(
            encoding="utf-8"
        )
        metadata["tool_configuration_sha256"] = sha(tool_configuration)
    metadata["reproducible_sources"] = not args.ceoloide_override and all(
        state["commit"] and state["dirty"] is False
        for state in metadata["sources"].values()
    )
    dump(run / "metadata.json", metadata)
    print(f"Routing run: {run}", flush=True)

    tools: dict[str, Any] | None = None
    preflight_error: str | None = None
    image = os.environ.get("KB_ROUTE_IMAGE", "")
    metadata["host_python_version"] = sys.version
    metadata["provenance_errors"] = {}
    for key, invocation in (
        ("ergogen_version", ["ergogen", "--version"]),
        ("mise_version", ["mise", "--version"]),
        ("node_version", ["node", "--version"]),
    ):
        try:
            metadata[key] = command(invocation)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            metadata["provenance_errors"][key] = str(exc)
    for key, probe in (
        ("kicad", discover_kicad),
        ("podman", lambda: check_podman(image, run_command=command)),
    ):
        try:
            metadata[key] = probe()
            if key == "kicad":
                tools = metadata[key]
            else:
                metadata["freerouting_version"] = FREEROUTING_VERSION
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            metadata["provenance_errors"][key] = str(exc)
    required_errors = {
        key: value
        for key, value in metadata["provenance_errors"].items()
        if not (getattr(args, "check_only", False) and key == "podman")
    }
    if required_errors:
        preflight_error = "; ".join(required_errors.values())
        metadata["preflight_error"] = preflight_error
    dump(run / "metadata.json", metadata)

    try:
        shell_function(
            "kb::build",
            [
                args.config,
                args.root,
                args.ref,
                args.footprints / "ergogen",
                args.ceoloide,
                run / "generated",
            ],
            run / "build.log",
            lib_dir=LIB,
        )
        boards = sorted((run / "generated").rglob("*.kicad_pcb"))
        if not boards:
            raise ValueError("Ergogen generated no PCB")
        if len({board.stem for board in boards}) != len(boards):
            raise ValueError(
                "generated PCB stem collision; refusing to overwrite artifacts"
            )
        for board in boards:
            metadata["boards"].append(
                process_board(board, run, args, tools, image, preflight_error)
            )
        outcomes = {
            BoardOutcome(board["outcome"]) for board in metadata["boards"]
        }
        if getattr(args, "check_only", False):
            return (
                BoardOutcome.ERROR.exit_code
                if BoardOutcome.ERROR in outcomes
                else 0
            )
        if BoardOutcome.ERROR in outcomes:
            return BoardOutcome.ERROR.exit_code
        if BoardOutcome.INCOMPLETE in outcomes:
            return BoardOutcome.INCOMPLETE.exit_code
        return BoardOutcome.COMPLETE.exit_code
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        metadata["error"] = str(exc)
        print(str(exc), file=sys.stderr)
        return BoardOutcome.ERROR.exit_code
    finally:
        dump(run / "metadata.json", metadata)


def main() -> int:
    """CLI entrypoint for the isolated routing workflow."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    parser.add_argument("--root", default="")
    parser.add_argument("--ref", default="")
    parser.add_argument("--footprints", default="../kb_footprints")
    parser.add_argument("--ceoloide", required=True)
    parser.add_argument("--ceoloide-override", action="store_true")
    parser.add_argument("--rules-dir", default="")
    parser.add_argument(
        "--check-only",
        action="store_true",
        help="Check build and KiCad round-trip feasibility without routing",
    )
    args = parser.parse_args()
    try:
        return execute(args)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return BoardOutcome.ERROR.exit_code


if __name__ == "__main__":
    sys.exit(main())
