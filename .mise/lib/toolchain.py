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
"""Toolchain discovery, input validation, and subprocess helpers."""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from common import sha256

LIB = Path(__file__).resolve().parent
TIMEOUT = 600


class CommandError(ValueError):
    """External failure with the observed status retained for metadata."""

    def __init__(
        self,
        message: str,
        returncode: int | None = None,
        timed_out: bool = False,
    ) -> None:
        """Store message, exit code, and timeout flag."""
        super().__init__(message)
        self.returncode = returncode
        self.timed_out = timed_out


def command(
    args: list[str],
    log: Path | None = None,
    timeout: int = 60,
    env: dict[str, str] | None = None,
) -> str:
    """Retain combined output, including failed and timed-out subprocesses."""
    if log is not None:
        with log.open("w", encoding="utf-8") as stream:
            stream.write(f"$ {shlex.join(str(arg) for arg in args)}\n")
            stream.flush()
            try:
                result = subprocess.run(
                    args,
                    check=False,
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    timeout=timeout,
                    env=env,
                    text=True,
                )
            except subprocess.TimeoutExpired as exc:
                raise CommandError(
                    f"command timed out; see {log}", timed_out=True
                ) from exc
        if result.returncode:
            raise CommandError(
                f"command exited {result.returncode}; see {log}",
                result.returncode,
            )
        return log.read_text(encoding="utf-8")
    result = subprocess.run(
        args,
        check=False,
        capture_output=True,
        text=True,
        timeout=timeout,
        env=env,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise ValueError(f"{args[0]}: {detail}")
    return result.stdout.strip()


def git_state(path: str | Path, ref: str = "") -> dict[str, Any]:
    """Return commit SHA and dirty flag for a git repository."""
    try:
        commit = command(
            [
                "git",
                "-C",
                str(path),
                "rev-parse",
                f"{ref or 'HEAD'}^{{commit}}",
            ]
        )
        dirty = bool(command(["git", "-C", str(path), "status", "--porcelain"]))
        return {"path": str(path), "commit": commit, "dirty": dirty}
    except (ValueError, OSError):
        return {"path": str(path), "commit": None, "dirty": None}


def validate(args: argparse.Namespace) -> None:
    """Validate all caller-owned paths before creating any run artifacts."""
    args.config = Path(args.config).resolve()
    args.root = Path(args.root).resolve() if args.root else args.config.parent
    args.footprints = Path(args.footprints).resolve()
    args.ceoloide = Path(args.ceoloide).resolve()
    args.rules_dir = (
        Path(args.rules_dir).resolve() if args.rules_dir else args.config.parent
    )
    required_dirs = (
        args.root,
        args.footprints / "ergogen",
        args.ceoloide,
        args.rules_dir,
    )
    for path in required_dirs:
        if not path.is_dir():
            raise ValueError(f"no input directory: {path}")
    if args.ref:
        relative = args.config.relative_to(args.root)
        prefix = command(
            [
                "git",
                "-C",
                str(args.root),
                "rev-parse",
                "--show-prefix",
            ]
        )
        top = command(
            [
                "git",
                "-C",
                str(args.root),
                "rev-parse",
                "--show-toplevel",
            ]
        )
        args.config_bytes = subprocess.check_output(
            [
                "git",
                "-C",
                top,
                "show",
                f"{args.ref}:{prefix}{relative.as_posix()}",
            ]
        )
    else:
        args.config_bytes = args.config.read_bytes()
    if not args.config_bytes:
        raise ValueError(f"empty config: {args.config}")
    # A standalone DRU has no trustworthy KiCad project association.
    for rules in args.rules_dir.glob("*.kicad_dru"):
        if not rules.with_suffix(".kicad_pro").is_file():
            raise ValueError(
                f"custom rules without matching .kicad_pro: {rules}"
            )


def _darwin_kicad_python(cli: str) -> str | None:
    """Locate bundled KiCad Python on macOS relative to the CLI or /Applications."""
    resolved = Path(cli).resolve()
    app = next((p for p in resolved.parents if p.suffix == ".app"), None)
    base = app or Path("/Applications/KiCad/KiCad.app")
    versions = base / "Contents/Frameworks/Python.framework/Versions"
    candidates = sorted(versions.glob("*/bin/python3"))
    return str(candidates[-1]) if candidates else None


def discover_kicad() -> dict[str, Any]:
    """Locate matching KiCad CLI and Python bindings."""
    cli = os.environ.get("KICAD_CLI") or shutil.which("kicad-cli")
    python = os.environ.get("KICAD_PYTHON")
    if cli and not python and sys.platform == "darwin":
        python = _darwin_kicad_python(cli)
    details: dict[str, Any] = {"cli": cli, "python": python}
    try:
        if not cli or not python:
            raise ValueError("installation discovery failed")
        details["cli_version"] = command([cli, "--version"])
        probe_out = command([python, str(LIB / "specctra.py"), "probe"])
        details["bindings"] = json.loads(probe_out)
        binding_version = details["bindings"]["version"]
        cli_version = re.search(r"\d+\.\d+\.\d+", details["cli_version"])
        binding_match = re.search(r"\d+\.\d+\.\d+", binding_version)
        if (
            not cli_version
            or not binding_match
            or cli_version.group() != binding_match.group()
        ):
            raise ValueError("KiCad CLI/bindings versions do not match")
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            f"{exc}; KiCad paths/versions: {details}. "
            "Set both KICAD_CLI and KICAD_PYTHON to one matching installation."
        ) from exc
    return details


def shell_function(
    name: str,
    args: list[Any],
    log: Path,
    cli: str | None = None,
    lib_dir: Path = LIB,
) -> str:
    """Run a bash helper from kb_builds.sh with optional kicad-cli override."""
    script = 'source "$1"; shift; '
    env = os.environ.copy()
    if cli:
        # Reuse the gate's exact DRC flags without changing its PATH or contract.
        script += 'function kicad-cli() { "$KICAD_CLI" "$@"; }; '
        env["KICAD_CLI"] = cli
    script += f'{name} "$@"'
    cmd = ["/bin/bash", "-c", script, "route", str(lib_dir / "kb_builds.sh")]
    cmd.extend(str(a) for a in args)
    return command(cmd, log, timeout=TIMEOUT, env=env)


def copy_rules(
    source: Path, target: Path, stem: str
) -> tuple[dict[str, str], list[str]]:
    """Copy matching .kicad_pro/.kicad_dru files and return hashes/missing."""
    hashes: dict[str, str] = {}
    missing: list[str] = []
    for suffix in (".kicad_pro", ".kicad_dru"):
        path = source / f"{stem}{suffix}"
        if path.is_file():
            shutil.copy2(path, target / path.name)
            hashes[path.name] = sha256(path)
        else:
            missing.append(path.name)
    return hashes, missing
