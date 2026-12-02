"""Parametric flex-bridge sizing, DRC trace-packing, and mechanics calculator.

Computes minimum DRC-safe leg width, outer-fillet corner chamfer setback,
and coupled St-Venant torsion + bridge bending strain via Castigliano's
theorem for a serpentine PCB flex bridge in FR-4, and audits Ergogen YAML
configs composed from `flex_leg` and `flex_bend` outlines.
"""

from __future__ import annotations

import argparse
import ast
import dataclasses
import math
import operator
import re
import sys
from pathlib import Path
from typing import Sequence

FR4_E_MPA = 18000.0
FR4_G_MPA = 4000.0
DEFAULT_KT = 1.35
MAX_SAFE_VM_PCT = 0.45
MAX_SAFE_GAMMA_PCT = 0.50

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


@dataclasses.dataclass(frozen=True)
class TraceSpec:
    """PCB trace and DRC rules for a flex-bridge bus."""

    total_nets: int
    power_nets: int = 1
    layers: int = 2
    sig_width: float = 0.20
    pwr_width: float = 0.35
    gap: float = 0.20
    edge_clearance: float = 0.50
    stagger: bool = True


@dataclasses.dataclass(frozen=True)
class BridgeSpec:
    """Physical geometry and load parameters of a serpentine flex bridge."""

    legs: int
    leg_width: float
    leg_length: float
    thickness: float = 1.2
    slot_width: float = 2.5
    fillet: float = 1.2
    root_flare: float = 0.0
    angle_deg: float = 10.0
    kt: float = DEFAULT_KT
    e_mpa: float = FR4_E_MPA
    g_mpa: float = FR4_G_MPA
    lever_mm: float = 35.0


@dataclasses.dataclass(frozen=True)
class TracePackingResult:
    """DRC trace-packing widths and corner clearance analysis."""

    max_per_layer: int
    pwr_per_layer: int
    sig_per_layer: int
    min_width: float
    stagger_width: float
    corner_90_clearance: float
    chamfer_setback: float
    chamfer_diag: float
    diagonal_throat: float


@dataclasses.dataclass(frozen=True)
class MechanicsResult:
    """Coupled torsion + bending response at a given vertical misalignment."""

    w_gap: float
    dz_natural: float
    dz_err: float
    moment_nmm: float
    shear_n: float
    force_at_lever_n: float
    gamma_pk_pct: float
    eps_b_pk_pct: float
    eps_vm_pct: float
    sigma_vm_mpa: float

    @property
    def safe(self) -> bool:
        return (
            self.eps_vm_pct <= MAX_SAFE_VM_PCT
            and self.gamma_pk_pct <= MAX_SAFE_GAMMA_PCT
        )


def rect_torsion(width: float, thickness: float) -> tuple[float, float]:
    """Return St-Venant torsional constant J (mm^4) and shear factor c_tau."""
    w, t = (width, thickness) if width >= thickness else (thickness, width)
    ratio = t / w
    beta = (1.0 / 3.0) - 0.21 * ratio * (1.0 - (ratio**4) / 12.0)
    j = w * (t**3) * beta
    c_tau = 1.0 - (8.0 / (math.pi**2)) / math.cosh(math.pi * w / (2.0 * t))
    return j, c_tau


def compute_trace_packing(
    trace: TraceSpec, leg_width: float, fillet: float
) -> TracePackingResult:
    """Compute exact DRC minimum width and outer-fillet corner clearances."""
    if trace.layers < 1:
        raise ValueError("layers must be >= 1")
    if trace.total_nets < 1:
        raise ValueError("total_nets must be >= 1")
    if trace.power_nets < 0 or trace.power_nets > trace.total_nets:
        raise ValueError("power_nets must be in [0, total_nets]")

    max_per_layer = math.ceil(trace.total_nets / trace.layers)
    pwr_per_layer = min(
        max_per_layer, math.ceil(trace.power_nets / trace.layers)
    )
    sig_per_layer = max_per_layer - pwr_per_layer

    min_width = (
        sig_per_layer * trace.sig_width
        + pwr_per_layer * trace.pwr_width
        + (max_per_layer - 1) * trace.gap
        + 2.0 * trace.edge_clearance
    )
    stagger_extra = (
        0.5 * (trace.sig_width + trace.gap) if trace.stagger else 0.0
    )
    stagger_width = min_width + stagger_extra

    wall_center = trace.edge_clearance + trace.sig_width / 2.0
    corner_90_clearance = (
        fillet
        - math.sqrt(2.0) * max(0.0, fillet - wall_center)
        - trace.sig_width / 2.0
        if fillet > wall_center
        else trace.edge_clearance
    )
    chamfer_setback = (
        (2.0 - math.sqrt(2.0)) * (fillet - wall_center)
        if fillet > wall_center
        else 0.0
    )
    chamfer_diag = math.sqrt(2.0) * chamfer_setback
    diagonal_throat = math.sqrt(2.0) * leg_width

    return TracePackingResult(
        max_per_layer=max_per_layer,
        pwr_per_layer=pwr_per_layer,
        sig_per_layer=sig_per_layer,
        min_width=min_width,
        stagger_width=stagger_width,
        corner_90_clearance=corner_90_clearance,
        chamfer_setback=chamfer_setback,
        chamfer_diag=chamfer_diag,
        diagonal_throat=diagonal_throat,
    )


def solve_mechanics(
    bridge: BridgeSpec,
    dz_err: float = 0.0,
    leg_lengths: Sequence[float] | None = None,
) -> MechanicsResult:
    """Solve coupled serpentine torsion + U-turn bending via Castigliano's theorem."""
    if bridge.legs < 1:
        raise ValueError("legs must be >= 1")
    lengths = (
        list(leg_lengths)
        if leg_lengths is not None
        else [bridge.leg_length] * bridge.legs
    )
    if len(lengths) != bridge.legs:
        raise ValueError("len(leg_lengths) must equal bridge.legs")

    j, c_tau = rect_torsion(bridge.leg_width, bridge.thickness)
    ib = bridge.leg_width * (bridge.thickness**3) / 12.0
    pitch = bridge.leg_width + bridge.slot_width
    w_gap = (
        bridge.legs * bridge.leg_width
        + (bridge.legs + 1) * bridge.slot_width
        + 2.0 * bridge.root_flare
    )
    xs = [
        bridge.root_flare
        + bridge.slot_width
        + i * pitch
        + bridge.leg_width / 2.0
        for i in range(bridge.legs)
    ]
    theta = math.radians(bridge.angle_deg)

    c11 = sum(li / (bridge.g_mpa * j) for li in lengths) + w_gap / (
        bridge.e_mpa * ib
    )
    c12 = sum(
        li * (w_gap - xi) / (bridge.g_mpa * j) for li, xi in zip(lengths, xs)
    ) + (w_gap**2) / (2.0 * bridge.e_mpa * ib)
    c22 = sum(
        li * ((w_gap - xi) ** 2) / (bridge.g_mpa * j)
        for li, xi in zip(lengths, xs)
    ) + (w_gap**3) / (3.0 * bridge.e_mpa * ib)

    m_free = theta / c11
    dz_natural = c12 * m_free
    dz = dz_natural + dz_err

    det = c11 * c22 - c12 * c12
    m_end = (c22 * theta - c12 * dz) / det
    shear = (-c12 * theta + c11 * dz) / det

    t_max = max(abs(m_end + shear * (w_gap - xi)) for xi in xs)
    m_max = max(abs(m_end), abs(m_end + shear * w_gap))

    gamma_pk = bridge.kt * (t_max * bridge.thickness * c_tau / j) / bridge.g_mpa
    eps_b_pk = (
        bridge.kt * (m_max * (bridge.thickness / 2.0) / ib) / bridge.e_mpa
    )
    sig_pk = bridge.e_mpa * eps_b_pk
    tau_pk = bridge.g_mpa * gamma_pk
    sig_vm = math.sqrt(sig_pk**2 + 3.0 * (tau_pk**2))
    eps_vm = sig_vm / bridge.e_mpa

    return MechanicsResult(
        w_gap=w_gap,
        dz_natural=dz_natural,
        dz_err=dz_err,
        moment_nmm=m_end,
        shear_n=shear,
        force_at_lever_n=abs(m_end) / bridge.lever_mm,
        gamma_pk_pct=100.0 * gamma_pk,
        eps_b_pk_pct=100.0 * eps_b_pk,
        eps_vm_pct=100.0 * eps_vm,
        sigma_vm_mpa=sig_vm,
    )


def _eval_unit_expr(expr: str, units: dict[str, float]) -> float | None:
    """Safely evaluate an Ergogen arithmetic unit expression."""
    cleaned = re.sub(r"(\d+(?:\.\d+)?)\s*\(", r"\1*(", expr.strip())
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return None

    def _visit(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return _visit(node.body)
        if isinstance(node, ast.Constant) and isinstance(
            node.value, (int, float)
        ):
            return float(node.value)
        if isinstance(node, ast.Name):
            if node.id not in units:
                raise KeyError(node.id)
            return units[node.id]
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_visit(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            return _BIN_OPS[type(node.op)](
                _visit(node.left), _visit(node.right)
            )
        raise ValueError(f"Unsupported expression node: {type(node).__name__}")

    try:
        return _visit(tree)
    except (KeyError, ValueError, ZeroDivisionError):
        return None


def audit_config_yaml(path: Path) -> list[dict[str, object]]:
    """Extract composed `flex_leg` / `flex_bend` bridge outlines from an Ergogen YAML."""
    text = path.read_text(encoding="utf-8")
    units: dict[str, float] = {}
    in_units = False
    for raw in text.splitlines():
        if raw.startswith("units:"):
            in_units = True
            continue
        if (
            in_units
            and raw
            and not raw[0].isspace()
            and not raw.startswith("#")
        ):
            in_units = False
        if in_units:
            stripped = raw.split("#", 1)[0].strip()
            if ":" in stripped and not stripped.startswith("$"):
                k, v = stripped.split(":", 1)
                val = _eval_unit_expr(v, units)
                if val is not None:
                    units[k.strip()] = val

    def resolve_num(raw_val: str) -> float | None:
        return _eval_unit_expr(raw_val.split("#", 1)[0], units)

    # Parse `outlines:` items grouped by outline name.
    in_outlines = False
    current_outline: str | None = None
    outline_items: dict[str, list[dict[str, object]]] = {}
    lines = text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.split("#", 1)[0].strip()
        if line.startswith("outlines:"):
            in_outlines = True
            i += 1
            continue
        if (
            in_outlines
            and line
            and not line[0].isspace()
            and not line.startswith("#")
        ):
            in_outlines = False
        if not in_outlines:
            i += 1
            continue

        if (
            line.startswith("  ")
            and not line.startswith("   ")
            and stripped.endswith(":")
        ):
            current_outline = stripped[:-1]
            outline_items.setdefault(current_outline, [])
            i += 1
            continue

        if current_outline is not None and stripped.startswith("- "):
            indent = len(line) - len(line.lstrip())
            item: dict[str, object] = {}
            first = stripped[2:].strip()
            if ":" in first:
                k, v = first.split(":", 1)
                num = resolve_num(v)
                item[k.strip()] = num if num is not None else v.strip()
            i += 1
            while i < len(lines):
                sub = lines[i]
                sub_strip = sub.split("#", 1)[0].strip()
                if not sub_strip:
                    i += 1
                    continue
                sub_indent = len(sub) - len(sub.lstrip())
                if sub_indent <= indent or (
                    sub_indent == indent + 2 and sub_strip.startswith("- ")
                ):
                    break
                if sub_indent == indent + 2 and ":" in sub_strip:
                    k, v = sub_strip.split(":", 1)
                    num = resolve_num(v)
                    item[k.strip()] = num if num is not None else v.strip()
                i += 1
            outline_items[current_outline].append(item)
            continue
        i += 1

    # Detect wrapper outlines that apply a post-union fillet to a raw flex bridge.
    wrapper_fillet: dict[str, float] = {}
    for items in outline_items.values():
        for it in items:
            ref_name = it.get("name")
            fil = it.get("fillet")
            if isinstance(ref_name, str) and isinstance(fil, (int, float)):
                wrapper_fillet[ref_name] = float(fil)

    entries: list[dict[str, object]] = []
    for outline_name, items in outline_items.items():
        legs = [it for it in items if it.get("what") == "flex_leg"]
        bends = [it for it in items if it.get("what") == "flex_bend"]
        if not legs and not bends:
            continue

        width = float(
            legs[0].get("width", 4.4) if legs else bends[0].get("width", 4.4)
        )
        u_bends = [b for b in bends if float(b.get("angle", 180)) == 180.0]
        slot_width = (
            float(u_bends[0].get("slot_width", 2.0)) if u_bends else 2.0
        )
        auto_fillet = round(0.48 * min(slot_width, width), 4)
        fillet = wrapper_fillet.get(outline_name, auto_fillet)

        # Center-to-center torsional leg length = straight flex_leg length + width.
        c2c_lengths = sorted(
            float(leg.get("length", 40.0)) + float(leg.get("width", width))
            for leg in legs
        )
        max_len = max(c2c_lengths) if c2c_lengths else 45.0
        entries.append({
            "outline": outline_name,
            "legs": len(legs) if legs else 2,
            "leg_width": width,
            "leg_length": max_len,
            "leg_lengths": c2c_lengths if len(c2c_lengths) > 1 else None,
            "slot_width": slot_width,
            "fillet": fillet,
        })
    return entries


def format_report(
    bridge: BridgeSpec,
    trace: TraceSpec | None,
    dz_errors: Sequence[float] = (0.0, 0.5, 1.0),
    leg_lengths: Sequence[float] | None = None,
) -> tuple[str, bool]:
    """Return a human-readable engineering report and overall pass flag."""
    lines: list[str] = []
    ok = True
    flare_str = (
        f", flare={bridge.root_flare:.1f} mm" if bridge.root_flare > 0 else ""
    )
    len_str = (
        "L=[" + "/".join(f"{x:.1f}" for x in leg_lengths) + "] mm"
        if leg_lengths is not None
        else f"L={bridge.leg_length:.1f} mm"
    )
    lines.append(
        f"Flex bridge: legs={bridge.legs}, w={bridge.leg_width:.2f} mm, "
        f"{len_str} (H={bridge.leg_length + bridge.leg_width:.1f} mm), "
        f"s={bridge.slot_width:.2f} mm, R={bridge.fillet:.2f} mm{flare_str}, "
        f"t={bridge.thickness:.2f} mm, theta={bridge.angle_deg:.1f} deg"
    )

    if trace is not None:
        tp = compute_trace_packing(trace, bridge.leg_width, bridge.fillet)
        w_ok = bridge.leg_width >= tp.stagger_width - 1e-6
        ok = ok and w_ok
        status = "PASS" if w_ok else "FAIL"
        lines.append(
            f"  DRC packing [{status}]: {trace.total_nets} nets ({tp.max_per_layer}/layer: "
            f"{tp.sig_per_layer} sig + {tp.pwr_per_layer} pwr) -> "
            f"W_min={tp.min_width:.2f} mm, +stagger={tp.stagger_width:.2f} mm "
            f"(leg={bridge.leg_width:.2f} mm, diag_throat={tp.diagonal_throat:.2f} mm)"
        )
        lines.append(
            f"  Fillet R={bridge.fillet:.2f} mm: 90-deg corner clr={tp.corner_90_clearance:.3f} mm "
            f"(need 45-deg chamfer setback >= {tp.chamfer_setback:.3f} mm, "
            f"diag >= {tp.chamfer_diag:.3f} mm)"
        )

    lines.append(
        "  Mechanics (Kt={:.2f}, E={:.0f} MPa, G={:.0f} MPa):".format(
            bridge.kt, bridge.e_mpa, bridge.g_mpa
        )
    )
    for err in dz_errors:
        res = solve_mechanics(bridge, dz_err=err, leg_lengths=leg_lengths)
        tag = "SAFE" if res.safe else "HIGH"
        if err == 0.0 and not res.safe:
            ok = False
        lines.append(
            f"    dz_err={err:+4.1f} mm (W_gap={res.w_gap:4.1f}, dz0={res.dz_natural:.2f}): "
            f"M={res.moment_nmm:+6.1f} N*mm, F@{bridge.lever_mm:.0f}={res.force_at_lever_n:4.2f} N, "
            f"gamma={res.gamma_pk_pct:4.2f}%, eps_b={res.eps_b_pk_pct:4.2f}%, "
            f"vM={res.eps_vm_pct:4.2f}% ({res.sigma_vm_mpa:5.1f} MPa) [{tag}]"
        )
    return "\n".join(lines), ok


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Size and validate Ergogen flex bridges."
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Audit composed flex_leg / flex_bend outlines in a YAML config",
    )
    parser.add_argument(
        "--legs", type=int, default=2, help="Number of parallel legs"
    )
    parser.add_argument(
        "--width", type=float, default=6.0, help="Leg width (mm)"
    )
    parser.add_argument(
        "--length",
        type=float,
        default=56.0,
        help="Center-to-center leg length (mm)",
    )
    parser.add_argument(
        "--slot", type=float, default=2.5, help="Slot width (mm)"
    )
    parser.add_argument(
        "--fillet", type=float, default=1.2, help="Corner fillet radius (mm)"
    )
    parser.add_argument(
        "--root-flare",
        type=float,
        default=0.0,
        help="Optional root flare run into outer slots (mm)",
    )
    parser.add_argument(
        "--thickness", type=float, default=1.2, help="PCB thickness (mm)"
    )
    parser.add_argument(
        "--angle", type=float, default=10.0, help="Tenting angle (deg)"
    )
    parser.add_argument(
        "--nets", type=int, default=14, help="Total nets crossing the bridge"
    )
    parser.add_argument(
        "--power-nets",
        type=int,
        default=2,
        help="Power nets crossing the bridge",
    )
    args = parser.parse_args(argv)

    if args.config is not None:
        if not args.config.is_file():
            print(f"error: config not found: {args.config}", file=sys.stderr)
            return 2
        entries = audit_config_yaml(args.config)
        if not entries:
            print(
                f"No `flex_leg` / `flex_bend` outlines found in {args.config}"
            )
            return 1
        all_ok = True
        for entry in entries:
            bridge = BridgeSpec(
                legs=int(entry.get("legs", 2)),
                leg_width=float(entry.get("leg_width", 6.0)),
                leg_length=float(entry.get("leg_length", 56.0)),
                slot_width=float(entry.get("slot_width", 2.5)),
                fillet=float(entry.get("fillet", 1.2)),
                thickness=args.thickness,
                angle_deg=args.angle,
            )
            raw_lens = entry.get("leg_lengths")
            leg_lengths = (
                [float(x) for x in raw_lens]
                if isinstance(raw_lens, list)
                else None
            )
            print(f"== {entry['outline']} ==")
            report, ok = format_report(
                bridge, trace=None, leg_lengths=leg_lengths
            )
            print(report)
            all_ok = all_ok and ok
        return 0 if all_ok else 1

    bridge = BridgeSpec(
        legs=args.legs,
        leg_width=args.width,
        leg_length=args.length,
        slot_width=args.slot,
        fillet=args.fillet,
        root_flare=args.root_flare,
        thickness=args.thickness,
        angle_deg=args.angle,
    )
    trace = TraceSpec(total_nets=args.nets, power_nets=args.power_nets)
    report, ok = format_report(bridge, trace)
    print(report)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
