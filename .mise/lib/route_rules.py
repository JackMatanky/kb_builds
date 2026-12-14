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
"""Prove one deliberately narrow KiCad 10.0.8 routing-rule exchange.

This is not full DSN/KiCad rule fidelity. The supported board has only round
through-hole pads, two copper layers, no zones or local rule overrides, an
implicit Default netclass, and an explicitly empty custom-rule document.
Other built-in manufacturing constraints remain authoritative in the original
project's baseline/candidate DRC; callers must still require preservation and
no new DRC instances. Unknown settings fail closed rather than becoming
defaults.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from common import parse_json_unique, sha256
from sexpr import BridgeError, parse_sexpr

SOURCE = (
    "https://github.com/KiCad/kicad-source-mirror/blob/"
    "e432beac2668303194ba2040274f9e5efe773fc0/"
)
DIAGNOSTIC = re.compile(
    r"unsupported|not supported|approximat|"
    r"ignor.*(?:rule|constraint)|unknown.*(?:rule|constraint)",
    re.IGNORECASE,
)
# Allowlist intentionally excludes zones, keepouts, padstacks and local rules.
BOARD_HEADS = {
    "arc",
    "at",
    "attr",
    "descr",
    "drill",
    "effects",
    "embedded_fonts",
    "end",
    "fill",
    "font",
    "footprint",
    "fp_text",
    "general",
    "generator",
    "generator_version",
    "gr_arc",
    "gr_circle",
    "gr_line",
    "gr_poly",
    "gr_rect",
    "hide",
    "justify",
    "kicad_pcb",
    "layer",
    "layers",
    "locked",
    "mid",
    "net",
    "pad",
    "pad_to_mask_clearance",
    "paper",
    "property",
    "pts",
    "segment",
    "setup",
    "size",
    "solder_mask_margin",
    "start",
    "stroke",
    "tags",
    "thickness",
    "tstamp",
    "type",
    "uuid",
    "version",
    "via",
    "width",
    "xy",
}
ROOT_HEADS = {
    "arc",
    "embedded_fonts",
    "footprint",
    "general",
    "generator",
    "generator_version",
    "gr_arc",
    "gr_circle",
    "gr_line",
    "gr_poly",
    "gr_rect",
    "layers",
    "net",
    "paper",
    "segment",
    "setup",
    "version",
    "via",
}
DSN_HEADS = {
    "PN",
    "attach",
    "boundary",
    "circle",
    "circuit",
    "class",
    "clearance",
    "component",
    "host_cad",
    "host_version",
    "image",
    "index",
    "layer",
    "library",
    "net",
    "network",
    "padstack",
    "parser",
    "path",
    "pcb",
    "pin",
    "pins",
    "place",
    "placement",
    "property",
    "resolution",
    "rule",
    "shape",
    "space_in_quoted_tokens",
    "string_quote",
    "structure",
    "type",
    "unit",
    "use_via",
    "via",
    "width",
    "wire",
    "wiring",
}


@dataclass(frozen=True)
class SupportedProfile:
    """Narrow KiCad/DSN constraint profile verified by this module."""

    version: str = "10.0.8"
    via: str = "Via[0-1]_600:300_um"
    track_width_um: str = "200"
    clearance_um: str = "200"
    smd_clearance_um: str = "50"
    via_diameter_um: str = "600"
    default_rules_mm: dict[str, float] = field(
        default_factory=lambda: {
            "track_width": 0.2,
            "clearance": 0.2,
            "via_diameter": 0.6,
            "via_drill": 0.3,
        }
    )


PROFILE = SupportedProfile()


@dataclass
class CoverageResult:
    """Structured rule-coverage verification result."""

    verified: bool = False
    reasons: list[str] = field(default_factory=list)
    evidence: dict[str, Any] = field(
        default_factory=lambda: {
            "scope": (
                "Router-relevant default width, clearance and through-via "
                "dimensions only; not manufacturing approval or full DSN "
                "fidelity."
            ),
            "required_authority": (
                "Original-project KiCad baseline/candidate DRC and independent "
                "board preservation must both pass."
            ),
            "supported_exporter": PROFILE.version,
            "sources": [
                SOURCE + "common/netclass.cpp",
                SOURCE + "common/project/net_settings.cpp",
                SOURCE + "pcbnew/specctra_import_export/specctra_export.cpp",
            ],
        }
    )

    def to_dict(self) -> dict[str, Any]:
        """Serialize coverage result to a JSON-compatible dictionary."""
        return {
            "verified": self.verified,
            "reasons": self.reasons,
            "evidence": self.evidence,
        }


def children(node: list[Any], head: str) -> list[list[Any]]:
    """Return all direct child lists whose head symbol matches head."""
    return [
        child
        for child in node[1:]
        if isinstance(child, list) and child and child[0] == head
    ]


def one(node: list[Any], head: str) -> list[Any]:
    """Return the unique direct child list with head, or raise ValueError."""
    values = children(node, head)
    if len(values) != 1:
        raise ValueError(f"expected exactly one {head} section")
    return values[0]


def atom(value: Any) -> str:
    """Decode an S-expression scalar atom, unquoting JSON strings."""
    require(isinstance(value, str), "expected a scalar atom")
    return json.loads(value) if value.startswith('"') else value


def require(condition: bool, message: str) -> None:
    """Raise ValueError with message when condition is false."""
    if not condition:
        raise ValueError(message)


def allowed(mapping: Any, names: set[str], label: str) -> None:
    """Verify mapping is a dict containing only keys in names."""
    require(isinstance(mapping, dict), f"{label} must be an object")
    extra = sorted(set(mapping) - set(names))
    require(
        not extra,
        f"{label} contains unsupported settings: {', '.join(extra)}",
    )


def walk(node: list[Any]) -> Iterator[list[Any]]:
    """Yield node and every nested S-expression list in preorder."""
    yield node
    for child in node[1:]:
        if isinstance(child, list):
            yield from walk(child)


def number(value: str) -> Decimal:
    """Parse a finite Decimal value from an S-expression scalar."""
    result = Decimal(value)
    require(result.is_finite(), "non-finite rule value")
    return result


def check_project(project: dict[str, Any]) -> None:
    """Verify .kicad_pro contains only empty/default design and net settings."""
    allowed(project, {"board", "net_settings", "meta"}, "project")
    board = project.get("board")
    if not isinstance(board, dict):
        raise TypeError("project.board must be an object")
    allowed(board, {"design_settings"}, "project.board")
    settings = board.get("design_settings")
    if not isinstance(settings, dict):
        raise TypeError("project.board.design_settings must be an object")
    allowed(settings, {"rules"}, "project.board.design_settings")
    require(
        settings.get("rules") == {},
        "project design rules must be explicitly empty",
    )
    nets = project.get("net_settings")
    if not isinstance(nets, dict):
        raise TypeError("net_settings must be an object")
    allowed(
        nets,
        {
            "classes",
            "netclass_assignments",
            "netclass_patterns",
            "net_colors",
            "meta",
        },
        "net_settings",
    )
    require(
        nets.get("classes") == [],
        "only the implicit Default netclass is supported",
    )
    for name in ("netclass_assignments", "netclass_patterns", "net_colors"):
        require(nets.get(name) in (None, {}, []), f"{name} must be empty")
    if "meta" in nets:
        require(
            nets["meta"] == {"version": 5}, "unsupported net_settings schema"
        )
    if "meta" in project:
        allowed(project["meta"], {"filename", "version"}, "project.meta")
        require(
            project["meta"].get("version") == 1, "unsupported project schema"
        )


def check_board(board: list[Any]) -> set[str]:
    """Verify .kicad_pcb uses only supported two-layer THT geometry."""
    require(board[0] == "kicad_pcb", "not a KiCad PCB")
    require(
        all(
            isinstance(item, list) and item[0] in ROOT_HEADS
            for item in board[1:]
        ),
        "unsupported board-level settings or objects",
    )
    setup = one(board, "setup")
    require(
        setup == ["setup", ["pad_to_mask_clearance", "0"]],
        "unsupported board setup settings",
    )
    layers = one(board, "layers")
    copper = [
        atom(layer[1]) for layer in layers[1:] if atom(layer[1]).endswith(".Cu")
    ]
    require(copper == ["F.Cu", "B.Cu"], "only two-layer copper is supported")
    for node in walk(board):
        if node is layers or node in layers[1:]:
            continue
        require(node[0] in BOARD_HEADS, f"unsupported board field: {node[0]}")
        if node[0] == "pad":
            require(
                node[2:4] == ["thru_hole", "circle"],
                "only round through-hole pads are supported",
            )
            require(
                len(one(node, "drill")) == 2,
                "only circular pad drills are supported",
            )
            require(
                one(node, "layers")[1:] == ['"*.Cu"', '"*.Mask"'],
                "unsupported pad layers",
            )
        if node[0] == "via":
            require(
                all(
                    isinstance(item, list) or item == "locked"
                    for item in node[1:]
                ),
                "blind/micro vias are unsupported",
            )
            require(
                one(node, "layers")[1:] == ['"F.Cu"', '"B.Cu"'],
                "unsupported via span",
            )
        if node[0] == "solder_mask_margin":
            require(
                len(node) == 2 and number(node[1]) == 0,
                "nondefault solder mask margin",
            )
    names = [atom(net[2]) for net in children(board, "net") if atom(net[2])]
    require(
        bool(names) and len(names) == len(set(names)),
        "missing or duplicate board net names",
    )
    return set(names)


def check_rule(rule: list[Any], smd: bool = False) -> None:
    """Verify a DSN rule block matches expected width and clearance."""
    expected: list[list[Any]] = [
        ["width", PROFILE.track_width_um],
        ["clearance", PROFILE.clearance_um],
    ]
    if smd:
        expected.append(
            [
                "clearance",
                PROFILE.smd_clearance_um,
                ["type", "smd_smd"],
            ]
        )
    require(len(rule[1:]) == len(expected), "unsupported DSN rule constraints")
    unmatched = list(expected)
    for item in rule[1:]:
        require(isinstance(item, list) and len(item) >= 2, "invalid DSN rule")
        match = next(
            (
                value
                for value in unmatched
                if item[0] == value[0]
                and item[2:] == value[2:]
                and number(item[1]) == number(value[1])
            ),
            None,
        )
        if match is None:
            raise ValueError(
                "DSN default width/clearance mismatch or unknown constraint"
            )
        unmatched.remove(match)


def _check_dsn_parser(dsn: list[Any]) -> None:
    """Verify DSN parser metadata and micrometer resolution."""
    parser = one(dsn, "parser")
    require(
        atom(one(parser, "host_cad")[1]) == "KiCad's Pcbnew",
        "unknown DSN exporter",
    )
    require(
        atom(one(parser, "host_version")[1]) == PROFILE.version,
        "unverified KiCad exporter version",
    )
    require(
        one(dsn, "unit") == ["unit", "um"]
        and one(dsn, "resolution") == ["resolution", "um", "10"],
        "unsupported DSN units/resolution",
    )


def _check_dsn_structure(dsn: list[Any]) -> list[Any]:
    """Verify DSN structure layers, via, and default rule."""
    structure = one(dsn, "structure")
    allowed_struct = {"layer", "boundary", "via", "rule"}
    require(
        all(
            isinstance(item, list) and item[0] in allowed_struct
            for item in structure[1:]
        ),
        "unsupported DSN structural constraints",
    )
    require(
        [atom(item[1]) for item in children(structure, "layer")]
        == ["F.Cu", "B.Cu"],
        "DSN layer mismatch",
    )
    require(
        one(structure, "via") == ["via", f'"{PROFILE.via}"'],
        "unsupported DSN routing vias",
    )
    structure_rule = one(structure, "rule")
    check_rule(structure_rule, smd=True)
    return structure_rule


def _check_dsn_network(dsn: list[Any], board_nets: set[str]) -> list[Any]:
    """Verify DSN nets and default netclass membership."""
    network = one(dsn, "network")
    require(
        all(
            isinstance(item, list) and item[0] in {"net", "class"}
            for item in network[1:]
        ),
        "unsupported DSN network constraints",
    )
    nets = children(network, "net")
    names = [atom(net[1]) for net in nets]
    require(
        set(names) == board_nets and len(names) == len(board_nets),
        "DSN board/net membership mismatch",
    )
    for net in nets:
        require(
            len(net) == 3 and net[2][0] == "pins",
            "unsupported per-net DSN rules",
        )
    default = one(network, "class")
    require(default[1] == "kicad_default", "unsupported DSN netclass")
    members = [atom(item) for item in default[2:] if isinstance(item, str)]
    require(
        set(members) == board_nets and len(members) == len(board_nets),
        "DSN default netclass membership mismatch",
    )
    require(
        len([item for item in default[2:] if isinstance(item, list)]) == 2,
        "unsupported DSN netclass settings",
    )
    check_rule(one(default, "rule"))
    require(
        one(default, "circuit") == ["circuit", ["use_via", f'"{PROFILE.via}"']],
        "unsupported DSN netclass circuit",
    )
    return default


def _check_dsn_library(dsn: list[Any]) -> None:
    """Verify the default via padstack geometry in the DSN library."""
    library = one(dsn, "library")
    vias = [
        item
        for item in children(library, "padstack")
        if atom(item[1]) == PROFILE.via
    ]
    require(len(vias) == 1, "missing or duplicate DSN default via padstack")
    require(
        vias[0][2:]
        == [
            ["shape", ["circle", "F.Cu", PROFILE.via_diameter_um]],
            ["shape", ["circle", "B.Cu", PROFILE.via_diameter_um]],
            ["attach", "off"],
        ],
        "DSN default via geometry mismatch",
    )


def check_dsn(dsn: list[Any], board_nets: set[str]) -> None:
    """Verify exported DSN matches the supported narrow rule profile."""
    require(dsn[0] == "pcb", "not a DSN PCB")
    top_sections = {
        "parser",
        "resolution",
        "unit",
        "structure",
        "placement",
        "library",
        "network",
        "wiring",
    }
    require(
        all(
            isinstance(item, list) and item[0] in top_sections
            for item in dsn[2:]
        ),
        "unsupported DSN top-level settings",
    )
    _check_dsn_parser(dsn)
    structure_rule = _check_dsn_structure(dsn)
    default = _check_dsn_network(dsn, board_nets)
    _check_dsn_library(dsn)
    # DSN encodes drill in the padstack identifier, not a hole field.
    rule_nodes = [
        structure_rule,
        default,
        one(default, "rule"),
        one(default, "circuit"),
        one(default, "circuit")[1],
    ]
    rule_nodes.extend(structure_rule[1:])
    rule_nodes.extend(one(default, "rule")[1:])
    rule_heads = {"rule", "class", "circuit", "use_via", "width", "clearance"}
    for node in walk(dsn):
        require(node[0] in DSN_HEADS, f"unknown DSN field: {node[0]}")
        if node[0] in rule_heads:
            require(
                any(node is known for known in rule_nodes),
                "additional DSN rule scope is unsupported",
            )


def assess_coverage(
    board_path: str | Path,
    dsn_path: str | Path,
    diagnostics: str | list[str] | tuple[str, ...],
) -> dict[str, Any]:
    """Return JSON-safe evidence; incomplete inputs never verify."""
    result = CoverageResult()
    evidence = result.evidence
    try:
        board_file, dsn_file = Path(board_path), Path(dsn_path)
        artifacts = {
            "board": board_file,
            "dsn": dsn_file,
            "project": board_file.with_suffix(".kicad_pro"),
            "custom_rules": board_file.with_suffix(".kicad_dru"),
        }
        texts: dict[str, str] = {}
        evidence["sha256"] = {}
        for name, path in artifacts.items():
            data = path.read_bytes()
            require(bool(data.strip()), f"empty {name} artifact")
            evidence["sha256"][name] = sha256(path)
            texts[name] = data.decode("utf-8")
        require(
            re.fullmatch(r"\s*\(\s*version\s+1\s*\)\s*", texts["custom_rules"])
            is not None,
            "custom KiCad rules are unsupported unless explicitly neutral (version 1)",
        )
        check_project(parse_json_unique(texts["project"]))
        board_nets = check_board(parse_sexpr(texts["board"]))
        # DSN's parser uses a literal unpaired quote as its quote character.
        dsn_text = texts["dsn"].replace(
            '(string_quote ")', "(string_quote double_quote)"
        )
        check_dsn(parse_sexpr(dsn_text), board_nets)
        require(
            isinstance(diagnostics, (str, list, tuple)),
            "diagnostics must be text or a list of text",
        )
        lines = (
            diagnostics.splitlines()
            if isinstance(diagnostics, str)
            else diagnostics
        )
        require(
            all(isinstance(line, str) for line in lines),
            "non-text constraint diagnostics",
        )
        warnings = [line for line in lines if DIAGNOSTIC.search(line)]
        evidence["constraint_diagnostics"] = warnings
        require(
            not warnings,
            "export/router/import diagnostics report unsupported or "
            "approximated constraints",
        )
        evidence.update(
            {
                "observed_exporter": PROFILE.version,
                "net_count": len(board_nets),
                "default_rules_mm": dict(PROFILE.default_rules_mm),
                "custom_rules": "explicitly neutral version 1",
                "smd_clearance_exception": (
                    "DSN 0.05 mm smd_smd rule is vacuous: no SMD pads exist."
                ),
                "project_rules": (
                    "No explicit global overrides, netclasses, assignments "
                    "or custom constraints."
                ),
            }
        )
        result.verified = True
    except (
        OSError,
        UnicodeError,
        ValueError,
        TypeError,
        IndexError,
        KeyError,
        InvalidOperation,
        BridgeError,
    ) as error:
        result.reasons.append(str(error))
    return result.to_dict()
