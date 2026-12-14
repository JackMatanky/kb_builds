"""Fake external binaries for exercising routing without KiCad or Podman."""

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

name = Path(sys.argv[0]).name
args = sys.argv[1:]
faults = json.loads(os.environ.get("ROUTE_TEST_FAULTS", "{}"))
with open(os.environ["ROUTE_TEST_CALLS"], "a", encoding="utf-8") as stream:
    stream.write(json.dumps([name] + args) + "\n")


def fault(stage: str, stem: str = "") -> str:
    """Return configured fault mode for a stage or board:stage key."""
    return faults.get(f"{stem}:{stage}", faults.get(stage, ""))


def fail(message: str) -> None:
    """Print failure message to stderr and exit nonzero."""
    print(message, file=sys.stderr)
    sys.exit(7)


def artifact(path: Path, content: str, mode: str) -> None:
    """Write fixture artifact unless mode simulates missing/empty/invalid."""
    if mode == "missing":
        return
    if mode == "empty":
        text = ""
    elif mode == "invalid":
        text = "invalid"
    else:
        text = content
    path.write_text(text, encoding="utf-8")


if name in ("ergogen", "mise"):
    print(f"{name} 1.2.3")
elif name == "route-fake-build":
    output = Path(args[-1])
    for relative in json.loads(os.environ["ROUTE_TEST_BOARDS"]):
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(
            Path(os.environ["ROUTE_TEST_INPUTS"]) / relative, target
        )
elif name == "fake-kicad":
    if args == ["--version"]:
        print("10.0.8")
    else:
        output = Path(args[args.index("--output") + 1])
        stem = Path(args[-1]).stem
        stage = "baseline" if output.name == "baseline.json" else "candidate"
        mode = fault(stage, stem)
        report: dict[str, Any] = {
            "coordinate_units": "mm",
            "included_severities": ["error", "warning", "exclusion"],
            "ignored_checks": [],
            "violations": [],
            "unconnected_items": [],
        }
        if mode in ("open", "outline", "regression"):
            kind = (
                "unconnected_items"
                if mode == "open"
                else "invalid_outline"
                if mode == "outline"
                else "clearance"
            )
            entry = {
                "type": kind,
                "severity": "error",
                "description": "fixture finding",
                "items": [
                    {"description": "Pad 1 [GND]", "pos": {"x": 1, "y": 2}}
                ],
            }
            section = "unconnected_items" if mode == "open" else "violations"
            report[section].append(entry)
        if mode == "missing_fields":
            del report["included_severities"]
        artifact(output, json.dumps(report), mode)
elif name == "fake-kicad-python":
    args = args[1:]  # First argument is the selected specctra.py bridge.
    stage = args[0]
    if stage == "probe":
        ver = "8.0.9" if fault("versions") else "10.0.8"
        print(json.dumps({"version": ver, "module": "/fixture/pcbnew.py"}))
    elif stage == "prepare":
        source, output, snapshot = map(Path, args[1:])
        shutil.copyfile(source, output)
        snapshot.write_text("{}", encoding="utf-8")
        if fault(stage, source.stem):
            fail("round-trip preservation failed after saving working board")
    elif stage == "export":
        source, output = map(Path, args[1:])
        dsn = os.environ.get("ROUTE_TEST_DSN", "(pcb fixture)\n")
        artifact(output, dsn, fault(stage, source.stem))
        if fault("constraints", source.stem):
            print("unsupported custom rule: fixture_constraint")
    elif stage == "import":
        source, session, output = map(Path, args[1:])
        if not session.is_file() or not session.read_text().startswith(
            "(session "
        ):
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
        metrics.write_text(
            json.dumps({"added_vias": 0, "track_length_mm": 0}),
            encoding="utf-8",
        )
    else:
        fail(f"unexpected bridge command: {stage}")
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
        digest = args[2].split("@", 1)[1]
        print(json.dumps([{"Architecture": "arm64", "Digest": digest}]))
    elif args[0] == "rm":
        print("removed fixture container")
    elif args[0] == "run":
        mounts = [
            args[index + 1] for index, value in enumerate(args) if value == "-v"
        ]
        source = Path(
            next(v.rsplit(":", 2)[0] for v in mounts if ":/input:" in v)
        )
        output = Path(
            next(v.rsplit(":", 2)[0] for v in mounts if ":/output:" in v)
        )
        if "--entrypoint" in args:
            if fault("mount", source.parent.name):
                fail("VM mount is not writable")
        else:
            stem = source.parent.name
            if fault("router", stem):
                fail("router exited nonzero")
            if not (source / "board.dsn").read_text().startswith("(pcb "):
                fail("invalid DSN fixture")
            artifact(
                output / "board.ses", "(session fixture)\n", fault("ses", stem)
            )
    else:
        fail("unexpected Podman operation")
else:
    fail(f"unexpected executable: {name}")
