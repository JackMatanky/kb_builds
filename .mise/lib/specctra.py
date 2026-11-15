#!/usr/bin/env python3
"""KiCad's installed Python bridge. Project/rules copies must share the board stem."""

import argparse
from collections import Counter, defaultdict, deque
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile


class BridgeError(Exception):
    pass


COPPER = {"segment", "arc", "via"}
TOKEN = re.compile(r'\s*("(?:[^"\\]|\\.)*"|[()]|[^\s()"]+)')
_APP = None


def bindings():
    global _APP
    import pcbnew
    import wx

    # KiCad's I/O and settings code requires wx application traits, even headlessly.
    if wx.GetApp() is None:
        _APP = wx.App(False)
    return pcbnew


def require_file(path):
    path = Path(path)
    if not path.is_file() or not path.stat().st_size:
        raise BridgeError("missing or empty artifact: {}".format(path))
    with path.open("rb") as stream:
        if not stream.read(1):
            raise BridgeError("unreadable artifact: {}".format(path))
    return path


def sha256(path):
    return hashlib.sha256(require_file(path).read_bytes()).hexdigest()


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def parse_sexpr(text):
    """Read API-produced S-expressions, retaining quoted versus unquoted atoms."""
    stack, roots = [], []
    offset = 0
    while offset < len(text):
        match = TOKEN.match(text, offset)
        if not match:
            if not text[offset:].strip():
                break
            raise BridgeError("unrepresentable KiCad serialization at offset {}".format(offset))
        token = match.group(1)
        offset = match.end()
        if token == "(":
            node = []
            (stack[-1] if stack else roots).append(node)
            stack.append(node)
        elif token == ")":
            if not stack or not stack[-1]:
                raise BridgeError("invalid KiCad serialization")
            stack.pop()
        elif stack:
            stack[-1].append(token)
        else:
            raise BridgeError("unexpected atom outside KiCad serialization")
    if stack or len(roots) != 1:
        raise BridgeError("incomplete KiCad serialization")
    return roots[0]


def key(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=True)


def normalize(node, copper=False):
    if not isinstance(node, list):
        return node
    if not node or not isinstance(node[0], str):
        raise BridgeError("unrepresentable KiCad item")
    if node[0] in {"group", "members", "generated"}:
        raise BridgeError("UUID-linked groups/generators cannot be verified safely")
    result = [node[0]]
    for child in node[1:]:
        if isinstance(child, list):
            if child and child[0] in {"uuid", "tstamp"}:
                continue
            if node[0] == "zone" and child and child[0] in {"filled_polygon", "fill_segments"}:
                continue
            if copper and child and child[0] == "locked":
                continue
            result.append(normalize(child))
        elif not (copper and child == "locked"):
            result.append(child)
    # Item ordering is not identity; point/vertex sequences remain ordered.
    if node[0] == "footprint":
        atoms = [child for child in result[1:] if not isinstance(child, list)]
        children = sorted((child for child in result[1:] if isinstance(child, list)), key=key)
        result = [result[0]] + atoms + children
    return result


def rules_state(board_path):
    board_path = Path(board_path)
    result = {}
    for extension in (".kicad_pro", ".kicad_dru"):
        path = board_path.with_suffix(extension)
        result[extension] = sha256(path) if path.exists() else None
    if result[".kicad_dru"] and not result[".kicad_pro"]:
        raise BridgeError("custom rules require a matching .kicad_pro: {}".format(board_path))
    return result


def load_board(path, pcbnew):
    path = require_file(path).resolve()
    rules = rules_state(path)
    project = None
    if rules[".kicad_pro"]:
        project_path = str(path.with_suffix(".kicad_pro"))
        manager = pcbnew.GetSettingsManager()
        if manager.LoadProject(project_path) is not True:
            raise BridgeError("KiCad could not load project: {}".format(project_path))
        project = manager.GetProject(project_path)
        if not project:
            raise BridgeError("KiCad project association is unavailable: {}".format(project_path))
    board = pcbnew.LoadBoard(str(path))
    if not board:
        raise BridgeError("KiCad could not load board: {}".format(path))
    if project is not None:
        # LoadBoard reads design settings from the preloaded same-stem project.
        if board.GetProject() != project:
            raise BridgeError("KiCad loaded a different project for {}".format(path))
    if rules_state(path) != rules:
        raise BridgeError("KiCad changed project/rules while loading {}".format(path))
    return board


def save_board(board, path, pcbnew):
    path = Path(path)
    original_name = board.GetFileName()
    try:
        # SaveBoard returns bool; aSkipSettings prevents rewriting user project files.
        if pcbnew.SaveBoard(str(path), board, True) is not True:
            raise BridgeError("KiCad failed to save board: {}".format(path))
        require_file(path)
    finally:
        board.SetFileName(original_name)


def serialized_board(board, pcbnew):
    # Format(BOARD) is unsafe in the installed bindings; SaveBoard is the supported API.
    with tempfile.TemporaryDirectory(prefix="kb-snapshot-") as directory:
        path = Path(directory) / "snapshot.kicad_pcb"
        save_board(board, path, pcbnew)
        root = parse_sexpr(path.read_text())
    if root[0] != "kicad_pcb":
        raise BridgeError("KiCad did not serialize a complete board")
    return root


def copper_items(board, pcbnew):
    result = []
    for item in board.GetTracks():
        formatter = pcbnew.PCB_IO_KICAD_SEXPR()
        formatter.Format(item)
        node = parse_sexpr(formatter.GetStringOutput(True))
        if node[0] not in COPPER:
            raise BridgeError("unsupported copper item: {}".format(node[0]))
        result.append((item, key(normalize(node, copper=True))))
    return result


def snapshot(board, board_path, pcbnew):
    root = serialized_board(board, pcbnew)
    state = []
    serialized_copper = []
    for node in root[1:]:
        if not isinstance(node, list) or not node:
            raise BridgeError("unrepresentable board-level item")
        if node[0] in COPPER:
            serialized_copper.append(key(normalize(node, copper=True)))
        else:
            state.append(normalize(node))
    copper = [{"key": signature, "locked": bool(item.IsLocked())}
              for item, signature in copper_items(board, pcbnew)]
    if Counter(serialized_copper) != Counter(item["key"] for item in copper):
        raise BridgeError("KiCad API did not expose every serialized copper item")
    nets = sorted(str(net.GetNetname()) for net in board.GetNetsByNetcode().values())
    pad_geometry = sorted(
        ([str(footprint.GetReference()), str(pad.GetNumber()), str(pad.GetNetname()),
          [pad.GetPosition().x, pad.GetPosition().y],
          [pad.GetFPRelativePosition().x, pad.GetFPRelativePosition().y]]
         for footprint in board.GetFootprints() for pad in footprint.Pads()), key=key)
    return {"schema": 1, "version": str(pcbnew.Version()),
            "board_state": sorted(state, key=key), "nets": nets, "pad_geometry": pad_geometry,
            "rules": rules_state(board_path),
            "copper": sorted(copper, key=key)}


def check_preservation(original, candidate, check_locks=True):
    for field in ("schema", "version", "board_state", "nets", "rules", "pad_geometry"):
        if original[field] != candidate[field]:
            detail = ""
            if field == "board_state":
                missing = Counter(key(item) for item in original[field]) - Counter(
                    key(item) for item in candidate[field])
                labels = []
                for encoded in missing:
                    item = json.loads(encoded)
                    reference = next((child[2] for child in item
                                      if isinstance(child, list) and len(child) > 2
                                      and child[:2] == ["property", '"Reference"']), None)
                    labels.append("{}{}".format(item[0], " " + reference if reference else ""))
                detail = " ({})".format(", ".join(labels[:8])) if labels else ""
            raise BridgeError("preservation failed: {} changed{}".format(field, detail))
    def signatures(state):
        return Counter((item["key"], item["locked"]) if check_locks else item["key"]
                       for item in state["copper"])
    missing = signatures(original) - signatures(candidate)
    if missing:
        raise BridgeError("preservation failed: {} original copper item(s) moved, changed or removed".format(
            sum(missing.values())))


def refill(board, pcbnew):
    board.BuildConnectivity()
    if pcbnew.ZONE_FILLER(board).Fill(board.Zones()) is not True:
        raise BridgeError("KiCad zone refill failed")


def distinct_paths(*paths):
    resolved = [Path(path).resolve() for path in paths]
    if len(set(resolved)) != len(resolved):
        raise BridgeError("source and output artifacts must be different paths")
    for left, path in enumerate(resolved):
        for other in resolved[left + 1:]:
            if path.exists() and other.exists() and path.samefile(other):
                raise BridgeError("source and output artifacts must not be hard links")


def export_board(board_path, dsn, pcbnew):
    distinct_paths(board_path, dsn)
    if Path(dsn).exists():
        raise BridgeError("refusing to overwrite existing DSN: {}".format(dsn))
    board = load_board(board_path, pcbnew)
    if pcbnew.ExportSpecctraDSN(board, str(dsn)) is not True:
        raise BridgeError("KiCad DSN export failed: {}".format(dsn))
    require_file(dsn)
    if not re.match(r"\s*\(pcb\s", Path(dsn).read_text()):
        raise BridgeError("KiCad produced an invalid DSN: {}".format(dsn))


def import_session(board_path, ses, output, pcbnew):
    distinct_paths(board_path, ses, output)
    require_file(ses)
    if not re.match(r"\s*\(session\s", Path(ses).read_text()):
        raise BridgeError("invalid SES session: {}".format(ses))
    if Path(output).exists():
        raise BridgeError("refusing to overwrite existing candidate: {}".format(output))
    board = load_board(board_path, pcbnew)
    if rules_state(board_path) != rules_state(output):
        raise BridgeError("candidate requires identical same-stem project/rules copies")
    if pcbnew.ImportSpecctraSES(board, str(ses)) is not True:
        raise BridgeError("KiCad SES import failed: {}".format(ses))
    save_board(board, output, pcbnew)
    load_board(output, pcbnew)


def prepare(source, working, snapshot_path, pcbnew):
    distinct_paths(source, working, snapshot_path)
    if Path(working).exists() or Path(snapshot_path).exists():
        raise BridgeError("prepare requires new working board and snapshot paths")
    source_hash = sha256(source)
    board = load_board(source, pcbnew)
    before = snapshot(board, source, pcbnew)
    if before["rules"] != rules_state(working):
        raise BridgeError("working board requires identical same-stem project/rules copies")
    refill(board, pcbnew)
    check_preservation(before, snapshot(board, source, pcbnew))
    for item in board.GetTracks():
        item.SetLocked(True)
    save_board(board, working, pcbnew)
    written = snapshot(load_board(working, pcbnew), working, pcbnew)
    try:
        check_preservation(before, written, check_locks=False)
    except BridgeError as error:
        raise BridgeError("KiCad save/reload changed protected input: {}".format(error)) from error
    if sha256(source) != source_hash:
        raise BridgeError("source board changed during prepare")
    before["source_sha256"] = source_hash
    before["refill_verified"] = True
    before["project_association_verified"] = True
    write_json(snapshot_path, before)


def board_metrics(board, pcbnew, original):
    vias = sum(isinstance(item, pcbnew.PCB_VIA) for item in board.GetTracks())
    original_vias = sum(json.loads(item["key"])[0] == "via" for item in original["copper"])
    length = sum(item.GetLength() for item in board.GetTracks()
                 if not isinstance(item, pcbnew.PCB_VIA))
    references = [str(footprint.GetReference()) for footprint in board.GetFootprints()]
    return {"preservation_verified": True, "refill_verified": True,
            "project_association_verified": True,
            "original_copper_count": len(original["copper"]),
            "candidate_copper_count": len(list(board.GetTracks())),
            "added_via_count": vias - original_vias, "via_count": vias,
            "total_track_length_mm": float(pcbnew.ToMM(length)),
            "unconnected_count": int(board.GetConnectivity().GetUnconnectedCount(False)),
            "manual_review": ["power", "USB", "connectors", "reversible footprints"],
            "footprint_references": references}


def verify(original_path, candidate_path, snapshot_path, metrics_path, pcbnew):
    distinct_paths(original_path, candidate_path, snapshot_path, metrics_path)
    original_hash = sha256(original_path)
    original = json.loads(require_file(snapshot_path).read_text())
    if original.get("schema") != 1 or original.get("source_sha256") != original_hash:
        raise BridgeError("snapshot does not belong to the original board")
    if not original.get("refill_verified") or not original.get("project_association_verified"):
        raise BridgeError("snapshot lacks verified baseline refill/project association")
    source = snapshot(load_board(original_path, pcbnew), original_path, pcbnew)
    check_preservation(original, source)
    if Counter(key(item) for item in original["copper"]) != Counter(key(item) for item in source["copper"]):
        raise BridgeError("snapshot original copper multiset does not match source")
    candidate = load_board(candidate_path, pcbnew)
    check_preservation(original, snapshot(candidate, candidate_path, pcbnew), check_locks=False)
    locks = defaultdict(deque)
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


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("probe")
    for name, arguments in (("export", ("board", "dsn")),
                            ("import", ("board", "ses", "output")),
                            ("prepare", ("source", "working", "snapshot")),
                            ("verify", ("original", "candidate", "snapshot", "metrics"))):
        command = commands.add_parser(name)
        for argument in arguments:
            command.add_argument(argument)
    args = parser.parse_args(argv)
    try:
        pcbnew = bindings()
        if args.command == "probe":
            version = str(pcbnew.Version())
            match = re.search(r"\d+\.\d+\.\d+", version)
            if not match:
                raise BridgeError("unrecognized KiCad version: {}".format(version))
            print(json.dumps({"version": version, "version_triplet": match.group(0),
                              "python": sys.executable, "pcbnew": pcbnew.__file__}))
        elif args.command == "export":
            export_board(args.board, args.dsn, pcbnew)
        elif args.command == "import":
            import_session(args.board, args.ses, args.output, pcbnew)
        elif args.command == "prepare":
            prepare(args.source, args.working, args.snapshot, pcbnew)
        else:
            verify(args.original, args.candidate, args.snapshot, args.metrics, pcbnew)
    except (BridgeError, OSError, ValueError, RuntimeError, ImportError, AttributeError, TypeError, KeyError) as error:
        print("specctra: {}".format(error), file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
