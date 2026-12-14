"""Shared pytest fixtures for routing workflow tests."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

LIB = Path(__file__).resolve().parent.parent
REPO = LIB.parent.parent
if str(LIB) not in sys.path:
    sys.path.insert(0, str(LIB))

import route as route_module

FAKE_TOOL_PATH = Path(__file__).resolve().parent / "fixtures/fake_tool.py"
IMAGE = (
    "ghcr.io/freerouting/freerouting"
    "@sha256:6c195891c9b1d62620c140784ab91285b9350d12d905693defe0162eb128cf8e"
)
BOARD = (
    b'(kicad_pcb (version 20240108) (generator "route-test") '
    b"(general (thickness 1.6)))\n"
)


@pytest.fixture
def workflow(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Stage an isolated routing project with fake KiCad/Podman binaries."""
    root = tmp_path / "project"
    library = root / ".mise/lib"
    library.mkdir(parents=True)
    for src in LIB.glob("*.py"):
        shutil.copyfile(src, library / src.name)
    (library / "kb_builds.sh").write_text(
        'kb::build() { route-fake-build "$@"; }\n'
        'kb::run_drc() { "$KICAD_CLI" pcb drc --output "$2" "$1"; }\n'
        "kb::resolve_ceoloide() { "
        '[[ -d "$1" ]] || return 2; printf "%s\\n" "$1"; }\n',
        encoding="utf-8",
    )
    binaries = tmp_path / "bin"
    binaries.mkdir()
    fake_tool_src = FAKE_TOOL_PATH.read_text(encoding="utf-8")
    tool_names = (
        "route-fake-build",
        "fake-kicad",
        "fake-kicad-python",
        "podman",
        "ergogen",
        "mise",
    )
    for name in tool_names:
        executable = binaries / name
        executable.write_text(
            f"#!{sys.executable}\n{fake_tool_src}", encoding="utf-8"
        )
        executable.chmod(0o755)
    config = root / "keyboard/ergogen/config.yaml"
    config.parent.mkdir(parents=True)
    config.write_text("points: {}\n", encoding="utf-8")
    footprints = tmp_path / "footprints"
    (footprints / "ergogen").mkdir(parents=True)
    ceoloide = tmp_path / "ceoloide"
    ceoloide.mkdir()
    inputs = tmp_path / "generated-inputs"
    inputs.mkdir()
    calls = tmp_path / "calls.jsonl"
    monkeypatch.setattr(route_module, "PROJECT", root)
    monkeypatch.setattr(route_module, "LIB", library)
    monkeypatch.setattr(
        route_module,
        "git_state",
        lambda path, ref="": {
            "path": str(path),
            "commit": "f" * 40,
            "dirty": False,
        },
    )
    monkeypatch.setenv("PATH", str(binaries) + os.pathsep + os.environ["PATH"])
    monkeypatch.setenv("KICAD_CLI", str(binaries / "fake-kicad"))
    monkeypatch.setenv("KICAD_PYTHON", str(binaries / "fake-kicad-python"))
    monkeypatch.setenv("KB_ROUTE_IMAGE", IMAGE)
    monkeypatch.setenv("ROUTE_TEST_CALLS", str(calls))
    monkeypatch.setenv("ROUTE_TEST_INPUTS", str(inputs))
    monkeypatch.setenv("ROUTE_TEST_FAULTS", "{}")

    class Workflow:
        """Test harness exposing staged project paths and run helpers."""

        route = route_module
        root: Path
        config: Path
        inputs: Path
        library: Path
        ceoloide: Path

        def args(self, **overrides: Any) -> argparse.Namespace:
            """Build CLI argument namespace with optional overrides."""
            values: dict[str, Any] = {
                "config": str(config),
                "root": "",
                "ref": "",
                "footprints": str(footprints),
                "ceoloide": str(ceoloide),
                "ceoloide_override": False,
                "rules_dir": "",
            }
            values.update(overrides)
            return argparse.Namespace(**values)

        def boards(self, *names: str) -> None:
            """Stage generated .kicad_pcb fixtures and matching rule files."""
            monkeypatch.setenv("ROUTE_TEST_BOARDS", json.dumps(names))
            for name in names:
                board = inputs / name
                board.parent.mkdir(parents=True, exist_ok=True)
                board.write_bytes(BOARD)
                stem = board.stem
                (config.parent / f"{stem}.kicad_pro").write_text(
                    '{"board": {}}\n', encoding="utf-8"
                )
                (config.parent / f"{stem}.kicad_dru").write_text(
                    "(version 1)\n", encoding="utf-8"
                )

        def faults(self, **faults: str) -> None:
            """Inject per-stage or per-board fault modes."""
            monkeypatch.setenv("ROUTE_TEST_FAULTS", json.dumps(faults))

        def execute(self, **overrides: Any) -> int:
            """Execute the routing workflow with staged arguments."""
            return route_module.execute(self.args(**overrides))

        def runs(self) -> list[Path]:
            """Return sorted routing run directories."""
            return sorted((root / "out/routes").glob("*/*"))

        def metadata(self, run: Path | None = None) -> dict[str, Any]:
            """Load metadata.json for the given or latest run."""
            target = (run or self.runs()[-1]) / "metadata.json"
            return json.loads(target.read_text(encoding="utf-8"))

        def summary(
            self, stem: str = "alpha", run: Path | None = None
        ) -> dict[str, Any]:
            """Load summary.json for a board in the given or latest run."""
            target = (
                (run or self.runs()[-1]) / "reports" / stem / "summary.json"
            )
            return json.loads(target.read_text(encoding="utf-8"))

        def calls(self) -> list[list[str]]:
            """Return recorded external binary invocations."""
            if not calls.exists():
                return []
            return [
                json.loads(line)
                for line in calls.read_text(encoding="utf-8").splitlines()
            ]

    wf = Workflow()
    wf.root, wf.config, wf.inputs = root, config, inputs
    wf.library, wf.ceoloide = library, ceoloide
    wf.boards("alpha.kicad_pcb")
    return wf
