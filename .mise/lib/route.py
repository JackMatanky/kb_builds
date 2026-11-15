"""Isolated build, local container routing, and conservative KiCad grading."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid

from route_report import compare_reports, grade, load_report
from route_rules import assess_coverage

LIB = Path(__file__).resolve().parent
PROJECT = LIB.parent.parent
DRC_FLAGS = ["--format", "json", "--severity-all", "--all-track-errors"]
ROUTER_ARGS = ["java", "-jar", "/app/freerouting-executable.jar", "-de",
               "/input/board.dsn", "-do", "/output/board.ses",
               "--gui.enabled=false", "-da", "-mp", "100",
               "--user_data_path=/output/state"]
TIMEOUT = 600
PINNED_IMAGE = "ghcr.io/freerouting/freerouting@sha256:6c195891c9b1d62620c140784ab91285b9350d12d905693defe0162eb128cf8e"
FREEROUTING_VERSION = "2.5.0"


def dump(path, data):
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


class CommandError(ValueError):
    """External failure with the observed status retained for metadata."""

    def __init__(self, message, returncode=None, timed_out=False):
        super().__init__(message)
        self.returncode = returncode
        self.timed_out = timed_out


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def command(args, log=None, timeout=60, env=None):
    """Retain combined output, including failed and timed-out subprocesses."""
    if log is not None:
        with log.open("w") as stream:
            stream.write("$ " + repr([str(a) for a in args]) + "\n")
            stream.flush()
            try:
                result = subprocess.run(args, stdout=stream, stderr=subprocess.STDOUT,
                                        timeout=timeout, env=env, text=True)
            except subprocess.TimeoutExpired as exc:
                raise CommandError("command timed out; see " + str(log), timed_out=True) from exc
        if result.returncode:
            raise CommandError("command exited %s; see %s" % (result.returncode, log), result.returncode)
        return log.read_text()
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, env=env)
    if result.returncode:
        raise ValueError("%s: %s" % (args[0], result.stderr.strip() or result.stdout.strip()))
    return result.stdout.strip()


def git_state(path, ref=""):
    try:
        return {"path": str(path), "commit": command(["git", "-C", str(path),
                "rev-parse", (ref or "HEAD") + "^{commit}"]),
                "dirty": bool(command(["git", "-C", str(path), "status", "--porcelain"]))}
    except (ValueError, OSError):
        return {"path": str(path), "commit": None, "dirty": None}


def validate(args):
    """Validate all caller-owned paths before creating any run artifacts."""
    args.config = Path(args.config).resolve()
    args.root = Path(args.root).resolve() if args.root else args.config.parent
    args.footprints = Path(args.footprints).resolve()
    args.ceoloide = Path(args.ceoloide).resolve()
    args.rules_dir = Path(args.rules_dir).resolve() if args.rules_dir else args.config.parent
    for path in (args.root, args.footprints / "ergogen", args.ceoloide, args.rules_dir):
        if not path.is_dir():
            raise ValueError("no input directory: " + str(path))
    if args.ref:
        relative = args.config.relative_to(args.root)
        prefix = command(["git", "-C", str(args.root), "rev-parse", "--show-prefix"])
        top = command(["git", "-C", str(args.root), "rev-parse", "--show-toplevel"])
        args.config_bytes = subprocess.check_output(
            ["git", "-C", top, "show", args.ref + ":" + prefix + relative.as_posix()])
    else:
        args.config_bytes = args.config.read_bytes()
    if not args.config_bytes:
        raise ValueError("empty config: " + str(args.config))
    # A standalone DRU has no trustworthy KiCad project association.
    for rules in args.rules_dir.glob("*.kicad_dru"):
        if not rules.with_suffix(".kicad_pro").is_file():
            raise ValueError("custom rules without matching .kicad_pro: " + str(rules))


def discover_kicad():
    cli = os.environ.get("KICAD_CLI") or shutil.which("kicad-cli")
    python = os.environ.get("KICAD_PYTHON")
    if cli and not python and sys.platform == "darwin":
        resolved = Path(cli).resolve()
        app = next((p for p in resolved.parents if p.suffix == ".app"), None)
        if app:
            candidates = sorted((app / "Contents/Frameworks/Python.framework/Versions").glob("*/bin/python3"))
        else:
            candidates = sorted(Path("/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions").glob("*/bin/python3"))
        python = str(candidates[-1]) if candidates else None
    details = {"cli": cli, "python": python}
    try:
        if not cli or not python:
            raise ValueError("installation discovery failed")
        details["cli_version"] = command([cli, "--version"])
        details["bindings"] = json.loads(command([python, str(LIB / "specctra.py"), "probe"]))
        binding_version = details["bindings"]["version"]
        cli_version = re.search(r"\d+\.\d+\.\d+", details["cli_version"])
        binding_match = re.search(r"\d+\.\d+\.\d+", binding_version)
        if not cli_version or not binding_match or cli_version.group() != binding_match.group():
            raise ValueError("KiCad CLI/bindings versions do not match")
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        raise ValueError("%s; KiCad paths/versions: %s. Set both KICAD_CLI and KICAD_PYTHON to one matching installation." % (exc, details)) from exc
    return details


def check_podman(image):
    if image != PINNED_IMAGE:
        raise ValueError("KB_ROUTE_IMAGE does not match the supported pinned Freerouting release: " + PINNED_IMAGE)
    version = command(["podman", "--version"])
    try:
        command(["podman", "info", "--format", "json"])
    except (ValueError, subprocess.SubprocessError) as exc:
        raise ValueError("Podman unavailable: %s. Start the existing VM with podman machine start." % exc) from exc
    try:
        inspected = json.loads(command(["podman", "image", "inspect", image]))
    except (ValueError, subprocess.SubprocessError) as exc:
        raise ValueError("Pinned image unavailable. Run: podman pull " + image) from exc
    if (not isinstance(inspected, list) or len(inspected) != 1
            or not isinstance(inspected[0], dict)
            or inspected[0].get("Digest") != image.split("@", 1)[1]):
        raise ValueError("Podman image identity does not match the pinned manifest digest")
    return {"version": version, "image": image, "inspect": inspected}


def shell_function(name, args, log, cli=None):
    script = 'source "$1"; shift; '
    env = os.environ.copy()
    if cli:
        # Reuse the gate's exact DRC flags without changing its PATH or contract.
        script += 'function kicad-cli() { "$KICAD_CLI" "$@"; }; '
        env["KICAD_CLI"] = cli
    script += name + ' "$@"'
    return command(["/bin/bash", "-c", script, "route", str(LIB / "kb_builds.sh")] +
                   [str(a) for a in args], log, timeout=TIMEOUT, env=env)


def bridge(tools, *args, log):
    return command([tools["python"], str(LIB / "specctra.py")] + [str(a) for a in args], log)


def require_artifact(path):
    if not path.is_file() or not path.stat().st_size:
        raise ValueError("missing or empty artifact: " + str(path))
    with path.open("rb") as stream:
        stream.read(1)


def copy_rules(source, target, stem):
    hashes, missing = {}, []
    for suffix in (".kicad_pro", ".kicad_dru"):
        path = source / (stem + suffix)
        if path.is_file():
            shutil.copy2(path, target / path.name)
            hashes[path.name] = sha(path)
        else:
            missing.append(path.name)
    return hashes, missing


def route_container(image, dsn_dir, output, log_dir, summary):
    output.mkdir()
    # Only this new isolated directory is writable by the image's UID 10001.
    output.chmod(0o777)
    mounts = ["-v", str(dsn_dir) + ":/input:ro", "-v", str(output) + ":/output:rw"]
    common = ["podman", "run", "--rm", "--network", "none", "--pull", "never"]
    command(common + mounts + ["--entrypoint", "/bin/sh", image, "-c",
            "id && java -version && test -r /input/board.dsn && test -w /output"],
            log_dir / "mount-check.log")
    name = "kb-route-" + uuid.uuid4().hex
    summary["router"] = {"image": image, "arguments": ROUTER_ARGS, "timeout_seconds": TIMEOUT,
                         "container": name}
    start = time.monotonic()
    try:
        command(common + ["--name", name] + mounts + [image] + ROUTER_ARGS,
                log_dir / "freerouting.log", timeout=TIMEOUT)
        summary["router"]["exit_status"] = 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        summary["router"]["exit_status"] = getattr(exc, "returncode", None)
        summary["router"]["timed_out"] = getattr(exc, "timed_out", False)
        # Killing the client does not guarantee its VM-side container stopped.
        command(["podman", "rm", "-f", "--ignore", name], log_dir / "container-cleanup.log")
        raise
    finally:
        summary["router"]["runtime_seconds"] = time.monotonic() - start
    require_artifact(output / "board.ses")


def process_board(board, run, args, tools, image, preflight_error):
    stem = board.stem
    dirs = {name: run / name / stem for name in ("input", "work", "candidates", "reports", "logs")}
    reports, logs = dirs["reports"], dirs["logs"]
    summary = {"board": stem, "outcome": "error", "source_sha256": None,
               "manual_review": ["power", "USB", "connectors", "reversible footprints"],
               "manufacturing_approval": False,
               "warnings": ["Ergogen defaults are not a confirmed manufacturer specification."]}
    started = time.monotonic()
    source = dirs["input"] / board.name
    try:
        for directory in dirs.values():
            directory.mkdir(parents=True)
        summary["source_sha256"] = sha(board)
        shutil.copy2(board, source)
        summary["rules_sha256"], summary["missing_rules"] = copy_rules(args.rules_dir, dirs["input"], stem)
        for name in ("work", "candidates"):
            copy_rules(dirs["input"], dirs[name], stem)
        if preflight_error:
            raise ValueError(preflight_error)
        summary["rule_coverage_verified"] = False
        summary["unverified_rules"] = ["DSN/SES exchange does not prove complete KiCad project/custom-rule fidelity."]
        if summary["missing_rules"]:
            summary["unverified_rules"].append("Missing matched project/rule files: " + ", ".join(summary["missing_rules"]))
        working = dirs["work"] / board.name
        prepared = False
        try:
            bridge(tools, "prepare", source, working, reports / "snapshot.json", log=logs / "prepare.log")
            prepared = True
        finally:
            # Retain diagnostic DRC even when a readable round trip fails preservation.
            if working.is_file():
                shell_function("kb::run_drc", [working, reports / "baseline.json"], logs / "baseline-drc.log", tools["cli"])
                baseline = load_report(reports / "baseline.json")
                summary["baseline"] = {
                    "authoritative": prepared,
                    "ignored_checks": baseline["ignored_checks"],
                    "severities": baseline["included_severities"],
                    "unconnected_count": len(baseline["unconnected_items"]),
                    "invalid_outline": any(item["type"] == "invalid_outline"
                                           for item in baseline["violations"]),
                }
        summary["feasibility_verified"] = True
        if getattr(args, "check_only", False):
            summary["check_only"] = True
            summary["outcome"] = "incomplete"
            return summary
        dsn_dir = dirs["work"] / "dsn"
        dsn_dir.mkdir()
        bridge(tools, "export", working, dsn_dir / "board.dsn", log=logs / "export.log")
        require_artifact(dsn_dir / "board.dsn")
        route_container(image, dsn_dir, dirs["work"] / "router", logs, summary)
        candidate = dirs["candidates"] / board.name
        # Import can never mutate the retained generated input or the baseline.
        bridge(tools, "import", working, dirs["work"] / "router/board.ses", candidate, log=logs / "import.log")
        require_artifact(candidate)
        bridge(tools, "verify", source, candidate, reports / "snapshot.json", reports / "metrics.json", log=logs / "preservation.log")
        summary["preservation_verified"] = True
        summary["metrics"] = json.loads((reports / "metrics.json").read_text())
        shell_function("kb::run_drc", [candidate, reports / "candidate.json"], logs / "candidate-drc.log", tools["cli"])
        comparison = compare_reports(reports / "baseline.json", reports / "candidate.json")
        summary["comparison"] = comparison
        diagnostic_logs = "\n".join((logs / name).read_text() for name in ("export.log", "freerouting.log", "import.log"))
        summary["constraint_diagnostics"] = [line for line in diagnostic_logs.splitlines()
                                             if re.search(r"unsupported|not supported|approximat|ignor.*rule|unknown.*rule", line, re.I)]
        coverage = assess_coverage(source, dsn_dir / "board.dsn", summary["constraint_diagnostics"])
        summary["rule_coverage"] = coverage
        summary["rule_coverage_verified"] = coverage["verified"]
        summary["unverified_rules"] = coverage["reasons"]
        summary["outcome"] = grade(comparison, True, summary["rule_coverage_verified"])
        summary["candidate"] = str(candidate)
        summary["candidate_sha256"] = sha(candidate)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        summary["error"] = str(exc)
    finally:
        summary["runtime_seconds"] = time.monotonic() - started
        try:
            summary["source_unchanged"] = (
                summary["source_sha256"] is not None
                and sha(board) == summary["source_sha256"] == sha(source))
            if not summary["source_unchanged"]:
                raise ValueError("source PCB changed or could not be copied")
            summary["rules_unchanged"] = all(
                sha(args.rules_dir / name) == digest and sha(dirs["input"] / name) == digest
                for name, digest in summary.get("rules_sha256", {}).items())
            if not summary["rules_unchanged"]:
                raise ValueError("source rules changed during processing")
        except (ValueError, OSError) as exc:
            summary["outcome"] = "error"
            summary.setdefault("error", str(exc))
            summary["integrity_error"] = str(exc)
        summary_path = reports / "summary.json"
        try:
            dump(summary_path, summary)
        except OSError as exc:
            summary["outcome"] = "error"
            summary["summary_write_error"] = str(exc)
            summary_path = run / (stem + ".summary.json")
            try:
                dump(summary_path, summary)
            except OSError as fallback_error:
                summary["summary_write_error"] += "; fallback: " + str(fallback_error)
                print(summary["summary_write_error"], file=sys.stderr)
        print("%s: %s — %s" % (stem, summary["outcome"], summary_path), flush=True)
    return summary


def execute(args):
    validate(args)
    try:
        config_name = args.config.relative_to(PROJECT).as_posix()
    except ValueError:
        config_name = str(args.config)
    parent = PROJECT / "out/routes" / config_name.replace("/", "_")
    parent.mkdir(parents=True, exist_ok=True)
    run = Path(tempfile.mkdtemp(prefix=time.strftime("%Y%m%dT%H%M%S-"), dir=parent))
    metadata = {"config": str(args.config), "root": str(args.root), "ref": args.ref,
                "config_sha256": hashlib.sha256(args.config_bytes).hexdigest(),
                "rules_dir": str(args.rules_dir), "run": str(run),
                "sources": {"board": git_state(args.root, args.ref),
                            "footprints": git_state(args.footprints),
                            "ceoloide": git_state(args.ceoloide)},
                "ceoloide_override_unpinned": args.ceoloide_override,
                "drc": {"flags": DRC_FLAGS, "refill": "matching pcbnew ZONE_FILLER on baseline and candidate"},
                "routing_arguments": ROUTER_ARGS, "boards": []}
    tool_configuration = PROJECT / "mise.toml"
    metadata["check_only"] = bool(getattr(args, "check_only", False))
    if tool_configuration.is_file():
        metadata["tool_configuration"] = tool_configuration.read_text()
        metadata["tool_configuration_sha256"] = sha(tool_configuration)
    metadata["reproducible_sources"] = not args.ceoloide_override and all(
        state["commit"] and state["dirty"] is False for state in metadata["sources"].values())
    dump(run / "metadata.json", metadata)
    print("Routing run: " + str(run), flush=True)
    tools, preflight_error = None, None
    image = os.environ.get("KB_ROUTE_IMAGE", "")
    metadata["host_python_version"] = sys.version
    metadata["provenance_errors"] = {}
    for key, invocation in (
            ("ergogen_version", ["ergogen", "--version"]),
            ("mise_version", ["mise", "--version"]),
            ("node_version", ["node", "--version"])):
        try:
            metadata[key] = command(invocation)
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            metadata["provenance_errors"][key] = str(exc)
    for key, probe in (("kicad", discover_kicad), ("podman", lambda: check_podman(image))):
        try:
            metadata[key] = probe()
            if key == "kicad":
                tools = metadata[key]
            else:
                metadata["freerouting_version"] = FREEROUTING_VERSION
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            metadata["provenance_errors"][key] = str(exc)
    required_errors = {key: value for key, value in metadata["provenance_errors"].items()
                       if not (getattr(args, "check_only", False) and key == "podman")}
    if required_errors:
        preflight_error = "; ".join(required_errors.values())
        metadata["preflight_error"] = preflight_error
    dump(run / "metadata.json", metadata)
    try:
        shell_function("kb::build", [args.config, args.root, args.ref,
                       args.footprints / "ergogen", args.ceoloide, run / "generated"], run / "build.log")
        boards = sorted((run / "generated").rglob("*.kicad_pcb"))
        if not boards:
            raise ValueError("Ergogen generated no PCB")
        if len({board.stem for board in boards}) != len(boards):
            raise ValueError("generated PCB stem collision; refusing to overwrite artifacts")
        for board in boards:
            metadata["boards"].append(process_board(board, run, args, tools, image, preflight_error))
        outcomes = [board["outcome"] for board in metadata["boards"]]
        if getattr(args, "check_only", False):
            return 2 if "error" in outcomes else 0
        return 2 if "error" in outcomes else 1 if "incomplete" in outcomes else 0
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        metadata["error"] = str(exc)
        print(str(exc), file=sys.stderr)
        return 2
    finally:
        dump(run / "metadata.json", metadata)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    parser.add_argument("--root", default="")
    parser.add_argument("--ref", default="")
    parser.add_argument("--footprints", default="../kb_footprints")
    parser.add_argument("--ceoloide", required=True)
    parser.add_argument("--ceoloide-override", action="store_true")
    parser.add_argument("--rules-dir", default="")
    parser.add_argument("--check-only", action="store_true",
                        help="Check build and exact KiCad round-trip feasibility without routing")
    args = parser.parse_args()
    try:
        return execute(args)
    except (ValueError, OSError, subprocess.SubprocessError) as exc:
        print(str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
