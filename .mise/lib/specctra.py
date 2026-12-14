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
"""KiCad's installed Python bridge. Project/rules must share board stem."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
from collections import Counter, defaultdict, deque
from pathlib import Path
from typing import Any

_LIB_DIR = str(Path(__file__).resolve().parent)
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)

from common import (
    require_file as _require_common_file,
)
from common import (
    sha256 as _sha256_bytes,
)
from common import (
    write_json,
)
from sexpr import BridgeError, normalize, parse_sexpr
from sexpr import sexpr_key as key

COPPER = {"segment", "arc", "via"}
_APP: Any = None


def bindings() -> Any:
    """Import pcbnew and initialize a headless wx.App if needed."""
    global _APP
    import pcbnew  # ty: ignore[import-not-found]
    import wx  # ty: ignore[import-not-found]

    # KiCad's I/O and settings code requires wx app traits, even headlessly.
    if wx.GetApp() is None:
        _APP = wx.App(False)
    return pcbnew


def require_file(path: str | Path) -> Path:
    """Verify path exists, is non-empty, and is readable, raising BridgeError."""
    try:
        return _require_common_file(path)
    except ValueError as error:
        raise BridgeError(str(error)) from error


def sha256(path: str | Path) -> str:
    """Return hex SHA-256 digest after verifying file readability."""
    require_file(path)
    return _sha256_bytes(path)


def rules_state(board_path: str | Path) -> dict[str, str | None]:
    """Return SHA-256 digests of matching .kicad_pro and .kicad_dru files."""
    board_file = Path(board_path)
    result: dict[str, str | None] = {}
    for extension in (".kicad_pro", ".kicad_dru"):
        path = board_file.with_suffix(extension)
        result[extension] = sha256(path) if path.exists() else None
    if result[".kicad_dru"] and not result[".kicad_pro"]:
        raise BridgeError(
            f"custom rules require a matching .kicad_pro: {board_file}"
        )
    return result


def load_board(path: str | Path, pcbnew: Any) -> Any:
    """Load a KiCad board while verifying same-stem project association."""
    resolved = require_file(path).resolve()
    rules = rules_state(resolved)
    project = None
    if rules[".kicad_pro"]:
        project_path = str(resolved.with_suffix(".kicad_pro"))
        manager = pcbnew.GetSettingsManager()
        if manager.LoadProject(project_path) is not True:
            raise BridgeError(f"KiCad could not load project: {project_path}")
        project = manager.GetProject(project_path)
        if not project:
            raise BridgeError(
                f"KiCad project association is unavailable: {project_path}"
            )
    board = pcbnew.LoadBoard(str(resolved))
    if not board:
        raise BridgeError(f"KiCad could not load board: {resolved}")
    # LoadBoard reads settings from the preloaded same-stem project.
    if project is not None and board.GetProject() != project:
        raise BridgeError(f"KiCad loaded a different project for {resolved}")
    if rules_state(resolved) != rules:
        raise BridgeError(
            f"KiCad changed project/rules while loading {resolved}"
        )
    return board


def save_board(board: Any, path: str | Path, pcbnew: Any) -> None:
    """Save a KiCad board without mutating its user project files."""
    target = Path(path)
    original_name = board.GetFileName()
    try:
        # aSkipSettings=True prevents rewriting user project files.
        if pcbnew.SaveBoard(str(target), board, True) is not True:
            raise BridgeError(f"KiCad failed to save board: {target}")
        require_file(target)
    finally:
        board.SetFileName(original_name)


def serialized_board(board: Any, pcbnew: Any) -> list[Any]:
    """Serialize a board via SaveBoard and parse its S-expression AST."""
    # Format(BOARD) is unsafe in installed bindings; SaveBoard is supported.
    with tempfile.TemporaryDirectory(prefix="kb-snapshot-") as directory:
        path = Path(directory) / "snapshot.kicad_pcb"
        save_board(board, path, pcbnew)
        root = parse_sexpr(path.read_text(encoding="utf-8"))
    if root[0] != "kicad_pcb":
        raise BridgeError("KiCad did not serialize a complete board")
    return root


def copper_items(board: Any, pcbnew: Any) -> list[tuple[Any, str]]:
    """Return all copper tracks/vias paired with their normalized signatures."""
    result: list[tuple[Any, str]] = []
    for item in board.GetTracks():
        formatter = pcbnew.PCB_IO_KICAD_SEXPR()
        formatter.Format(item)
        node = parse_sexpr(formatter.GetStringOutput(True))
        if node[0] not in COPPER:
            raise BridgeError(f"unsupported copper item: {node[0]}")
        result.append((item, key(normalize(node, copper=True))))
    return result


def snapshot(board: Any, board_path: str | Path, pcbnew: Any) -> dict[str, Any]:
    """Capture a canonical snapshot of board state, nets, pads, and copper."""
    root = serialized_board(board, pcbnew)
    state: list[Any] = []
    serialized_copper: list[str] = []
    for node in root[1:]:
        if not isinstance(node, list) or not node:
            raise BridgeError("unrepresentable board-level item")
        if node[0] in COPPER:
            serialized_copper.append(key(normalize(node, copper=True)))
        else:
            state.append(normalize(node))
    copper = [
        {"key": signature, "locked": bool(item.IsLocked())}
        for item, signature in copper_items(board, pcbnew)
    ]
    if Counter(serialized_copper) != Counter(item["key"] for item in copper):
        raise BridgeError(
            "KiCad API did not expose every serialized copper item"
        )
    nets = sorted(
        str(net.GetNetname()) for net in board.GetNetsByNetcode().values()
    )
    pad_geometry = sorted(
        (
            [
                str(footprint.GetReference()),
                str(pad.GetNumber()),
                str(pad.GetNetname()),
                [pad.GetPosition().x, pad.GetPosition().y],
                [
                    pad.GetFPRelativePosition().x,
                    pad.GetFPRelativePosition().y,
                ],
            ]
            for footprint in board.GetFootprints()
            for pad in footprint.Pads()
        ),
        key=key,
    )
    return {
        "schema": 1,
        "version": str(pcbnew.Version()),
        "board_state": sorted(state, key=key),
        "nets": nets,
        "pad_geometry": pad_geometry,
        "rules": rules_state(board_path),
        "copper": sorted(copper, key=key),
    }


def check_preservation(
    original: dict[str, Any],
    candidate: dict[str, Any],
    check_locks: bool = True,
) -> None:
    """Assert candidate retains all original state and copper items."""
    fields = (
        "schema",
        "version",
        "board_state",
        "nets",
        "rules",
        "pad_geometry",
    )
    for field in fields:
        if original[field] != candidate[field]:
            detail = ""
            if field == "board_state":
                missing = Counter(
                    key(item) for item in original[field]
                ) - Counter(key(item) for item in candidate[field])
                labels: list[str] = []
                for encoded in missing:
                    item = json.loads(encoded)
                    reference = next(
                        (
                            child[2]
                            for child in item
                            if isinstance(child, list)
                            and len(child) > 2
                            and child[:2] == ["property", '"Reference"']
                        ),
                        None,
                    )
                    suffix = f" {reference}" if reference else ""
                    labels.append(f"{item[0]}{suffix}")
                detail = f" ({', '.join(labels[:8])})" if labels else ""
            raise BridgeError(f"preservation failed: {field} changed{detail}")

    def signatures(state: dict[str, Any]) -> Counter[Any]:
        return Counter(
            (item["key"], item["locked"]) if check_locks else item["key"]
            for item in state["copper"]
        )

    missing = signatures(original) - signatures(candidate)
    if missing:
        count = sum(missing.values())
        raise BridgeError(
            f"preservation failed: {count} original copper item(s) "
            "moved, changed or removed"
        )


def refill(board: Any, pcbnew: Any) -> None:
    """Rebuild connectivity and refill all copper zones."""
    board.BuildConnectivity()
    if pcbnew.ZONE_FILLER(board).Fill(board.Zones()) is not True:
        raise BridgeError("KiCad zone refill failed")


def distinct_paths(*paths: str | Path) -> None:
    """Verify all given paths resolve to distinct non-hardlinked files."""
    resolved = [Path(path).resolve() for path in paths]
    if len(set(resolved)) != len(resolved):
        raise BridgeError("source and output artifacts must be different paths")
    for left, path in enumerate(resolved):
        for other in resolved[left + 1 :]:
            if path.exists() and other.exists() and path.samefile(other):
                raise BridgeError(
                    "source and output artifacts must not be hard links"
                )


def export_board(board_path: str | Path, dsn: str | Path, pcbnew: Any) -> None:
    """Export a KiCad board to a Specctra DSN file."""
    distinct_paths(board_path, dsn)
    if Path(dsn).exists():
        raise BridgeError(f"refusing to overwrite existing DSN: {dsn}")
    board = load_board(board_path, pcbnew)
    if pcbnew.ExportSpecctraDSN(board, str(dsn)) is not True:
        raise BridgeError(f"KiCad DSN export failed: {dsn}")
    require_file(dsn)
    if not re.match(r"\s*\(pcb\s", Path(dsn).read_text(encoding="utf-8")):
        raise BridgeError(f"KiCad produced an invalid DSN: {dsn}")


def import_session(
    board_path: str | Path, ses: str | Path, output: str | Path, pcbnew: Any
) -> None:
    """Import a Specctra SES session into a board and save to output."""
    distinct_paths(board_path, ses, output)
    require_file(ses)
    if not re.match(r"\s*\(session\s", Path(ses).read_text(encoding="utf-8")):
        raise BridgeError(f"invalid SES session: {ses}")
    if Path(output).exists():
        raise BridgeError(f"refusing to overwrite existing candidate: {output}")
    board = load_board(board_path, pcbnew)
    if rules_state(board_path) != rules_state(output):
        raise BridgeError(
            "candidate requires identical same-stem project/rules copies"
        )
    if pcbnew.ImportSpecctraSES(board, str(ses)) is not True:
        raise BridgeError(f"KiCad SES import failed: {ses}")
    save_board(board, output, pcbnew)
    load_board(output, pcbnew)


def prepare(
    source: str | Path,
    working: str | Path,
    snapshot_path: str | Path,
    pcbnew: Any,
) -> None:
    """Lock original tracks, verify round-trip preservation, write snapshot."""
    distinct_paths(source, working, snapshot_path)
    if Path(working).exists() or Path(snapshot_path).exists():
        raise BridgeError(
            "prepare requires new working board and snapshot paths"
        )
    source_hash = sha256(source)
    board = load_board(source, pcbnew)
    before = snapshot(board, source, pcbnew)
    if before["rules"] != rules_state(working):
        raise BridgeError(
            "working board requires identical same-stem project/rules copies"
        )
    refill(board, pcbnew)
    check_preservation(before, snapshot(board, source, pcbnew))
    for item in board.GetTracks():
        item.SetLocked(True)
    save_board(board, working, pcbnew)
    written = snapshot(load_board(working, pcbnew), working, pcbnew)
    try:
        check_preservation(before, written, check_locks=False)
    except BridgeError as error:
        raise BridgeError(
            f"KiCad save/reload changed protected input: {error}"
        ) from error
    if sha256(source) != source_hash:
        raise BridgeError("source board changed during prepare")
    before["source_sha256"] = source_hash
    before["refill_verified"] = True
    before["project_association_verified"] = True
    write_json(snapshot_path, before)


def board_metrics(
    board: Any, pcbnew: Any, original: dict[str, Any]
) -> dict[str, Any]:
    """Compute copper, via, and connectivity metrics for a verified board."""
    vias = sum(isinstance(item, pcbnew.PCB_VIA) for item in board.GetTracks())
    original_vias = sum(
        json.loads(item["key"])[0] == "via" for item in original["copper"]
    )
    length = sum(
        item.GetLength()
        for item in board.GetTracks()
        if not isinstance(item, pcbnew.PCB_VIA)
    )
    references = [
        str(footprint.GetReference()) for footprint in board.GetFootprints()
    ]
    return {
        "preservation_verified": True,
        "refill_verified": True,
        "project_association_verified": True,
        "original_copper_count": len(original["copper"]),
        "candidate_copper_count": len(list(board.GetTracks())),
        "added_via_count": vias - original_vias,
        "via_count": vias,
        "total_track_length_mm": float(pcbnew.ToMM(length)),
        "unconnected_count": int(
            board.GetConnectivity().GetUnconnectedCount(False)
        ),
        "manual_review": [
            "power",
            "USB",
            "connectors",
            "reversible footprints",
        ],
        "footprint_references": references,
    }


def verify(
    original_path: str | Path,
    candidate_path: str | Path,
    snapshot_path: str | Path,
    metrics_path: str | Path,
    pcbnew: Any,
) -> None:
    """Verify candidate board against snapshot, restore locks, save metrics."""
    distinct_paths(original_path, candidate_path, snapshot_path, metrics_path)
    original_hash = sha256(original_path)
    original = json.loads(
        require_file(snapshot_path).read_text(encoding="utf-8")
    )
    if (
        original.get("schema") != 1
        or original.get("source_sha256") != original_hash
    ):
        raise BridgeError("snapshot does not belong to the original board")
    if not original.get("refill_verified") or not original.get(
        "project_association_verified"
    ):
        raise BridgeError(
            "snapshot lacks verified baseline refill/project association"
        )
    source = snapshot(load_board(original_path, pcbnew), original_path, pcbnew)
    check_preservation(original, source)
    if Counter(key(item) for item in original["copper"]) != Counter(
        key(item) for item in source["copper"]
    ):
        raise BridgeError(
            "snapshot original copper multiset does not match source"
        )
    candidate = load_board(candidate_path, pcbnew)
    check_preservation(
        original, snapshot(candidate, candidate_path, pcbnew), check_locks=False
    )
    locks: dict[str, deque[bool]] = defaultdict(deque)
    for item in original["copper"]:
        locks[item["key"]].append(item["locked"])
    for item, signature in copper_items(candidate, pcbnew):
        if locks[signature]:
            item.SetLocked(locks[signature].popleft())
    check_preservation(original, snapshot(candidate, candidate_path, pcbnew))
    refill(candidate, pcbnew)
    check_preservation(original, snapshot(candidate, candidate_path, pcbnew))
    save_board(candidate, candidate_path, pcbnew)
    saved = load_board(candidate_path, pcbnew)
    check_preservation(original, snapshot(saved, candidate_path, pcbnew))
    if sha256(original_path) != original_hash:
        raise BridgeError("original board changed during verification")
    write_json(metrics_path, board_metrics(saved, pcbnew, original))


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for KiCad probe, prepare, export, import, and verify."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("probe")
    for name, arguments in (
        ("export", ("board", "dsn")),
        ("import", ("board", "ses", "output")),
        ("prepare", ("source", "working", "snapshot")),
        ("verify", ("original", "candidate", "snapshot", "metrics")),
    ):
        subparser = commands.add_parser(name)
        for argument in arguments:
            subparser.add_argument(argument)
    args = parser.parse_args(argv)
    try:
        pcbnew = bindings()
        if args.command == "probe":
            version = str(pcbnew.Version())
            match = re.search(r"\d+\.\d+\.\d+", version)
            if not match:
                raise BridgeError(f"unrecognized KiCad version: {version}")
            print(
                json.dumps(
                    {
                        "version": version,
                        "version_triplet": match.group(0),
                        "python": sys.executable,
                        "pcbnew": pcbnew.__file__,
                    }
                )
            )
        elif args.command == "export":
            export_board(args.board, args.dsn, pcbnew)
        elif args.command == "import":
            import_session(args.board, args.ses, args.output, pcbnew)
        elif args.command == "prepare":
            prepare(args.source, args.working, args.snapshot, pcbnew)
        else:
            verify(
                args.original,
                args.candidate,
                args.snapshot,
                args.metrics,
                pcbnew,
            )
    except (
        BridgeError,
        OSError,
        ValueError,
        RuntimeError,
        ImportError,
        AttributeError,
        TypeError,
        KeyError,
    ) as error:
        print(f"specctra: {error}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
