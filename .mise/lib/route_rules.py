"""Prove one deliberately narrow KiCad 10.0.8 routing-rule exchange.

This is not full DSN/KiCad rule fidelity. The supported board has only round
through-hole pads, two copper layers, no zones or local rule overrides, an
implicit Default netclass, and an explicitly empty custom-rule document.
Other built-in manufacturing constraints remain authoritative in the original
project's baseline/candidate DRC; callers must still require preservation and
no new DRC instances. Unknown settings fail closed rather than becoming defaults.
"""

from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

from specctra import BridgeError, parse_sexpr


SOURCE = "https://github.com/KiCad/kicad-source-mirror/blob/e432beac2668303194ba2040274f9e5efe773fc0/"
VERSION = "10.0.8"
VIA = "Via[0-1]_600:300_um"
DIAGNOSTIC = re.compile(r"unsupported|not supported|approximat|ignor.*(?:rule|constraint)|unknown.*(?:rule|constraint)", re.I)
# The allowlist intentionally excludes zones, keepouts, padstacks and local rules.
BOARD_HEADS = set("""kicad_pcb version generator generator_version general thickness
paper layers setup pad_to_mask_clearance net footprint layer at fp_text effects
font size thickness justify hide pad drill segment arc via start mid end width
locked uuid tstamp gr_rect gr_line gr_arc gr_circle gr_poly stroke type fill
pts xy property descr tags attr embedded_fonts solder_mask_margin""".split())
ROOT_HEADS = set("version generator generator_version general paper layers setup net footprint segment arc via gr_rect gr_line gr_arc gr_circle gr_poly embedded_fonts".split())
DSN_HEADS = set("""pcb parser string_quote space_in_quoted_tokens host_cad host_version
resolution unit structure layer type property index boundary path via rule width
clearance placement component place PN library image pin padstack shape circle
attach network net pins class circuit use_via wiring wire""".split())


def children(node, head):
    return [child for child in node[1:] if isinstance(child, list) and child and child[0] == head]


def one(node, head):
    values = children(node, head)
    if len(values) != 1:
        raise ValueError("expected exactly one {} section".format(head))
    return values[0]


def atom(value):
    require(isinstance(value, str), "expected a scalar atom")
    return json.loads(value) if value.startswith('"') else value


def require(condition, message):
    if not condition:
        raise ValueError(message)


def allowed(mapping, names, label):
    require(isinstance(mapping, dict), label + " must be an object")
    require(not (set(mapping) - set(names)), label + " contains unsupported settings: " +
            ", ".join(sorted(set(mapping) - set(names))))


def walk(node):
    yield node
    for child in node[1:]:
        if isinstance(child, list):
            yield from walk(child)


def number(value):
    result = Decimal(value)
    require(result.is_finite(), "non-finite rule value")
    return result


def check_project(project):
    allowed(project, {"board", "net_settings", "meta"}, "project")
    board = project.get("board")
    allowed(board, {"design_settings"}, "project.board")
    settings = board.get("design_settings")
    allowed(settings, {"rules"}, "project.board.design_settings")
    require(settings.get("rules") == {}, "project design rules must be explicitly empty")
    nets = project.get("net_settings")
    allowed(nets, {"classes", "netclass_assignments", "netclass_patterns", "net_colors", "meta"}, "net_settings")
    require(nets.get("classes") == [], "only the implicit Default netclass is supported")
    for name in ("netclass_assignments", "netclass_patterns", "net_colors"):
        require(nets.get(name) in (None, {}, []), name + " must be empty")
    if "meta" in nets:
        require(nets["meta"] == {"version": 5}, "unsupported net_settings schema")
    if "meta" in project:
        allowed(project["meta"], {"filename", "version"}, "project.meta")
        require(project["meta"].get("version") == 1, "unsupported project schema")


def check_board(board):
    require(board[0] == "kicad_pcb", "not a KiCad PCB")
    require(all(isinstance(item, list) and item[0] in ROOT_HEADS for item in board[1:]),
            "unsupported board-level settings or objects")
    setup = one(board, "setup")
    require(setup == ["setup", ["pad_to_mask_clearance", "0"]], "unsupported board setup settings")
    layers = one(board, "layers")
    copper = [atom(layer[1]) for layer in layers[1:] if atom(layer[1]).endswith(".Cu")]
    require(copper == ["F.Cu", "B.Cu"], "only two-layer copper is supported")
    for node in walk(board):
        if node is layers or node in layers[1:]:
            continue
        require(node[0] in BOARD_HEADS, "unsupported board field: " + str(node[0]))
        if node[0] == "pad":
            require(node[2:4] == ["thru_hole", "circle"], "only round through-hole pads are supported")
            require(len(one(node, "drill")) == 2, "only circular pad drills are supported")
            require(one(node, "layers")[1:] == ['"*.Cu"', '"*.Mask"'], "unsupported pad layers")
        if node[0] == "via":
            require(all(isinstance(item, list) or item == "locked" for item in node[1:]),
                    "blind/micro vias are unsupported")
            require(one(node, "layers")[1:] == ['"F.Cu"', '"B.Cu"'], "unsupported via span")
        if node[0] == "solder_mask_margin":
            require(len(node) == 2 and number(node[1]) == 0, "nondefault solder mask margin")
    names = [atom(net[2]) for net in children(board, "net") if atom(net[2])]
    require(names and len(names) == len(set(names)), "missing or duplicate board net names")
    return set(names)


def check_rule(rule, smd=False):
    expected = [["width", "200"], ["clearance", "200"]]
    if smd:
        expected.append(["clearance", "50", ["type", "smd_smd"]])
    require(len(rule[1:]) == len(expected), "unsupported DSN rule constraints")
    unmatched = list(expected)
    for item in rule[1:]:
        require(isinstance(item, list) and len(item) >= 2, "invalid DSN rule")
        match = next((value for value in unmatched if item[0] == value[0] and
                      item[2:] == value[2:] and number(item[1]) == number(value[1])), None)
        require(match is not None, "DSN default width/clearance mismatch or unknown constraint")
        unmatched.remove(match)


def check_dsn(dsn, board_nets):
    require(dsn[0] == "pcb", "not a DSN PCB")
    require(all(isinstance(item, list) and item[0] in
                {"parser", "resolution", "unit", "structure", "placement", "library", "network", "wiring"}
                for item in dsn[2:]), "unsupported DSN top-level settings")
    parser = one(dsn, "parser")
    require(atom(one(parser, "host_cad")[1]) == "KiCad's Pcbnew", "unknown DSN exporter")
    require(atom(one(parser, "host_version")[1]) == VERSION, "unverified KiCad exporter version")
    require(one(dsn, "unit") == ["unit", "um"] and
            one(dsn, "resolution") == ["resolution", "um", "10"], "unsupported DSN units/resolution")
    structure = one(dsn, "structure")
    require(all(isinstance(item, list) and item[0] in {"layer", "boundary", "via", "rule"}
                for item in structure[1:]), "unsupported DSN structural constraints")
    require([atom(item[1]) for item in children(structure, "layer")] == ["F.Cu", "B.Cu"],
            "DSN layer mismatch")
    require(one(structure, "via") == ["via", '"' + VIA + '"'], "unsupported DSN routing vias")
    check_rule(one(structure, "rule"), smd=True)
    network = one(dsn, "network")
    require(all(isinstance(item, list) and item[0] in {"net", "class"} for item in network[1:]),
            "unsupported DSN network constraints")
    nets = children(network, "net")
    names = [atom(net[1]) for net in nets]
    require(set(names) == board_nets and len(names) == len(board_nets), "DSN board/net membership mismatch")
    for net in nets:
        require(len(net) == 3 and net[2][0] == "pins", "unsupported per-net DSN rules")
    default = one(network, "class")
    require(default[1] == "kicad_default", "unsupported DSN netclass")
    members = [atom(item) for item in default[2:] if isinstance(item, str)]
    require(set(members) == board_nets and len(members) == len(board_nets), "DSN default netclass membership mismatch")
    require(len([item for item in default[2:] if isinstance(item, list)]) == 2,
            "unsupported DSN netclass settings")
    check_rule(one(default, "rule"))
    require(one(default, "circuit") == ["circuit", ["use_via", '"' + VIA + '"']],
            "unsupported DSN netclass circuit")
    library = one(dsn, "library")
    vias = [item for item in children(library, "padstack") if atom(item[1]) == VIA]
    require(len(vias) == 1, "missing or duplicate DSN default via padstack")
    require(vias[0][2:] == [["shape", ["circle", "F.Cu", "600"]],
                           ["shape", ["circle", "B.Cu", "600"]], ["attach", "off"]],
            "DSN default via geometry mismatch")
    # DSN encodes the drill in the KiCad-generated padstack identifier, not a hole field.
    rule_nodes = [one(structure, "rule"), default, one(default, "rule"),
                  one(default, "circuit"), one(default, "circuit")[1]]
    rule_nodes.extend(one(structure, "rule")[1:])
    rule_nodes.extend(one(default, "rule")[1:])
    for node in walk(dsn):
        require(node[0] in DSN_HEADS, "unknown DSN field: " + str(node[0]))
        if node[0] in {"rule", "class", "circuit", "use_via", "width", "clearance"}:
            require(any(node is known for known in rule_nodes),
                    "additional DSN rule scope is unsupported")


def assess_coverage(board_path, dsn_path, diagnostics):
    """Return JSON-safe evidence; unrecognized or incomplete inputs never verify."""
    result = {"verified": False, "reasons": [], "evidence": {
        "scope": "Router-relevant default width, clearance and through-via dimensions only; not manufacturing approval or full DSN fidelity.",
        "required_authority": "Original-project KiCad baseline/candidate DRC and independent board preservation must both pass.",
        "supported_exporter": VERSION,
        "sources": [SOURCE + "common/netclass.cpp", SOURCE + "common/project/net_settings.cpp",
                    SOURCE + "pcbnew/specctra_import_export/specctra_export.cpp"],
    }}
    evidence = result["evidence"]
    try:
        board_path, dsn_path = Path(board_path), Path(dsn_path)
        artifacts = {"board": board_path, "dsn": dsn_path,
                     "project": board_path.with_suffix(".kicad_pro"),
                     "custom_rules": board_path.with_suffix(".kicad_dru")}
        texts = {}
        evidence["sha256"] = {}
        for name, path in artifacts.items():
            data = path.read_bytes()
            require(bool(data.strip()), "empty " + name + " artifact")
            evidence["sha256"][name] = hashlib.sha256(data).hexdigest()
            texts[name] = data.decode("utf-8")
        require(re.fullmatch(r"\s*\(\s*version\s+1\s*\)\s*", texts["custom_rules"]) is not None,
                "custom KiCad rules are unsupported unless explicitly neutral (version 1)")
        check_project(json.loads(texts["project"], object_pairs_hook=_unique_object))
        board_nets = check_board(parse_sexpr(texts["board"]))
        # DSN's parser declaration uses a literal unpaired quote as its quote character.
        dsn_text = texts["dsn"].replace('(string_quote ")', '(string_quote double_quote)')
        check_dsn(parse_sexpr(dsn_text), board_nets)
        require(isinstance(diagnostics, (str, list, tuple)), "diagnostics must be text or a list of text")
        lines = diagnostics.splitlines() if isinstance(diagnostics, str) else diagnostics
        require(all(isinstance(line, str) for line in lines), "non-text constraint diagnostics")
        warnings = [line for line in lines if DIAGNOSTIC.search(line)]
        evidence["constraint_diagnostics"] = warnings
        require(not warnings, "export/router/import diagnostics report unsupported or approximated constraints")
        evidence.update({"observed_exporter": VERSION, "net_count": len(board_nets),
                         "default_rules_mm": {"track_width": 0.2, "clearance": 0.2,
                                              "via_diameter": 0.6, "via_drill": 0.3},
                         "custom_rules": "explicitly neutral version 1",
                         "smd_clearance_exception": "DSN 0.05 mm smd_smd rule is vacuous: no SMD pads exist.",
                         "project_rules": "No explicit global overrides, netclasses, assignments or custom constraints."})
        result["verified"] = True
    except (OSError, UnicodeError, ValueError, TypeError, IndexError, KeyError, InvalidOperation, BridgeError) as error:
        result["reasons"].append(str(error))
    return result


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate project JSON key: " + key)
        result[key] = value
    return result
