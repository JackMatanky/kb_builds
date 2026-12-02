"""Parametric swan-neck sizing, DRC trace-packing, and mechanics calculator.

Computes minimum DRC-safe leg width, outer-fillet corner chamfer setback,
and coupled St-Venant torsion + bridge bending strain via Castigliano's
theorem for a serpentine PCB bridge in FR-4.
"""

from __future__ import annotations

import argparse
import dataclasses
import math
import sys
from pathlib import Path
from typing import Sequence

FR4_E_MPA = 18000.0
FR4_G_MPA = 4000.0
DEFAULT_KT = 1.35
MAX_SAFE_VM_PCT = 0.45
MAX_SAFE_GAMMA_PCT = 0.50


@dataclasses.dataclass(frozen=True)
class TraceSpec:
    """PCB trace and DRC rules for a swan-neck bus."""

    total_nets: int
    power_nets: int = 1
    layers: int = 2
    sig_width: float = 0.20
    pwr_width: float = 0.35
    gap: float = 0.20
    edge_clearance: float = 0.50
    stagger: bool = True


@dataclasses.dataclass(frozen=True)
class NeckSpec:
    """Physical geometry and load parameters of a serpentine swan-neck."""

    legs: int
    leg_width: float
    leg_length: float
    thickness: float = 1.2
    slot_width: float = 2.0
    fillet: float = 0.95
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
    neck: NeckSpec,
    dz_err: float = 0.0,
    leg_lengths: Sequence[float] | None = None,
) -> MechanicsResult:
    """Solve coupled serpentine torsion + U-turn bending via Castigliano's theorem."""
    if neck.legs < 1:
        raise ValueError("legs must be >= 1")
    lengths = (
        list(leg_lengths)
        if leg_lengths is not None
        else [neck.leg_length] * neck.legs
    )
    if len(lengths) != neck.legs:
        raise ValueError("len(leg_lengths) must equal neck.legs")

    j, c_tau = rect_torsion(neck.leg_width, neck.thickness)
    ib = neck.leg_width * (neck.thickness**3) / 12.0
    pitch = neck.leg_width + neck.slot_width
    w_gap = (
        neck.legs * neck.leg_width
        + (neck.legs + 1) * neck.slot_width
        + 2.0 * neck.root_flare
    )
    xs = [
        neck.root_flare + neck.slot_width + i * pitch + neck.leg_width / 2.0
        for i in range(neck.legs)
    ]
    theta = math.radians(neck.angle_deg)

    c11 = sum(li / (neck.g_mpa * j) for li in lengths) + w_gap / (
        neck.e_mpa * ib
    )
    c12 = sum(
        li * (w_gap - xi) / (neck.g_mpa * j) for li, xi in zip(lengths, xs)
    ) + (w_gap**2) / (2.0 * neck.e_mpa * ib)
    c22 = sum(
        li * ((w_gap - xi) ** 2) / (neck.g_mpa * j)
        for li, xi in zip(lengths, xs)
    ) + (w_gap**3) / (3.0 * neck.e_mpa * ib)

    m_free = theta / c11
    dz_natural = c12 * m_free
    dz = dz_natural + dz_err

    det = c11 * c22 - c12 * c12
    m_end = (c22 * theta - c12 * dz) / det
    shear = (-c12 * theta + c11 * dz) / det

    t_max = max(abs(m_end + shear * (w_gap - xi)) for xi in xs)
    m_max = max(abs(m_end), abs(m_end + shear * w_gap))

    gamma_pk = neck.kt * (t_max * neck.thickness * c_tau / j) / neck.g_mpa
    eps_b_pk = neck.kt * (m_max * (neck.thickness / 2.0) / ib) / neck.e_mpa
    sig_pk = neck.e_mpa * eps_b_pk
    tau_pk = neck.g_mpa * gamma_pk
    sig_vm = math.sqrt(sig_pk**2 + 3.0 * (tau_pk**2))
    eps_vm = sig_vm / neck.e_mpa

    return MechanicsResult(
        w_gap=w_gap,
        dz_natural=dz_natural,
        dz_err=dz_err,
        moment_nmm=m_end,
        shear_n=shear,
        force_at_lever_n=abs(m_end) / neck.lever_mm,
        gamma_pk_pct=100.0 * gamma_pk,
        eps_b_pk_pct=100.0 * eps_b_pk,
        eps_vm_pct=100.0 * eps_vm,
        sigma_vm_mpa=sig_vm,
    )


def resolve_entry_leg_lengths(entry: dict[str, object]) -> list[float] | None:
    """Return effective asymmetric leg lengths for `mid_entry_side` entries."""
    mid_side = str(entry.get("mid_entry_side", "none")).strip("'\"")
    if mid_side not in ("left", "right"):
        return None
    legs = int(entry.get("legs", 2))
    if legs != 2:
        return None
    leg_width = float(entry.get("leg_width", 4.4))
    leg_length = float(entry.get("leg_length", 45.0))
    mid_y = float(entry.get("mid_entry_y", 0.0))
    entry_side = str(entry.get("entry_side", "top")).strip("'\"")
    entry_opening = float(entry.get("entry_opening", leg_width))
    extra_open = max(0.0, entry_opening - leg_width)
    inner_len = (
        leg_length / 2.0 + mid_y - extra_open / 2.0
        if entry_side == "top"
        else leg_length / 2.0 - mid_y - extra_open / 2.0
    )
    outer_len = leg_length - extra_open
    # In solve_mechanics, x=0 is the fixed (center) end and x=w_gap is the tilted (wing) end.
    return [inner_len, outer_len]


def audit_config_yaml(path: Path) -> list[dict[str, object]]:
    """Extract `what: swan_neck` entries from an Ergogen YAML file via simple parsing."""
    text = path.read_text(encoding="utf-8")
    # Resolve numeric unit definitions if present (best-effort for simple numeric values).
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
                try:
                    units[k.strip()] = float(v.strip())
                except ValueError:
                    pass

    def resolve_num(raw_val: str) -> float | None:
        val = raw_val.split("#", 1)[0].strip()
        if val in units:
            return units[val]
        try:
            return float(val)
        except ValueError:
            return None

    entries: list[dict[str, object]] = []
    lines = text.splitlines()
    current_outline = "<unknown>"
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.split("#", 1)[0].strip()
        if (
            line.startswith("  ")
            and not line.startswith("   ")
            and stripped.endswith(":")
        ):
            current_outline = stripped[:-1]
        if stripped in ("- what: swan_neck", "what: swan_neck"):
            indent = len(line) - len(line.lstrip())
            entry: dict[str, object] = {"outline": current_outline}
            i += 1
            while i < len(lines):
                sub = lines[i]
                sub_strip = sub.split("#", 1)[0].strip()
                if not sub_strip:
                    i += 1
                    continue
                sub_indent = len(sub) - len(sub.lstrip())
                if sub_indent <= indent or sub_strip.startswith("- "):
                    break
                if ":" in sub_strip:
                    k, v = sub_strip.split(":", 1)
                    k = k.strip()
                    num = resolve_num(v)
                    entry[k] = num if num is not None else v.strip()
                i += 1
            entries.append(entry)
            continue
        i += 1
    return entries


def format_report(
    neck: NeckSpec,
    trace: TraceSpec | None,
    dz_errors: Sequence[float] = (0.0, 0.5, 1.0),
    leg_lengths: Sequence[float] | None = None,
) -> tuple[str, bool]:
    """Return a human-readable engineering report and overall pass flag."""
    lines: list[str] = []
    ok = True
    flare_str = (
        f", flare={neck.root_flare:.1f} mm" if neck.root_flare > 0 else ""
    )
    len_str = (
        "L=[" + "/".join(f"{x:.1f}" for x in leg_lengths) + "] mm"
        if leg_lengths is not None
        else f"L={neck.leg_length:.1f} mm"
    )
    lines.append(
        f"Swan-neck: legs={neck.legs}, w={neck.leg_width:.2f} mm, "
        f"{len_str} (H={neck.leg_length + neck.leg_width:.1f} mm), "
        f"s={neck.slot_width:.2f} mm, R={neck.fillet:.2f} mm{flare_str}, "
        f"t={neck.thickness:.2f} mm, theta={neck.angle_deg:.1f} deg"
    )

    if trace is not None:
        tp = compute_trace_packing(trace, neck.leg_width, neck.fillet)
        w_ok = neck.leg_width >= tp.stagger_width - 1e-6
        ok = ok and w_ok
        status = "PASS" if w_ok else "FAIL"
        lines.append(
            f"  DRC packing [{status}]: {trace.total_nets} nets ({tp.max_per_layer}/layer: "
            f"{tp.sig_per_layer} sig + {tp.pwr_per_layer} pwr) -> "
            f"W_min={tp.min_width:.2f} mm, +stagger={tp.stagger_width:.2f} mm "
            f"(leg={neck.leg_width:.2f} mm, diag_throat={tp.diagonal_throat:.2f} mm)"
        )
        lines.append(
            f"  Fillet R={neck.fillet:.2f} mm: 90-deg corner clr={tp.corner_90_clearance:.3f} mm "
            f"(need 45-deg chamfer setback >= {tp.chamfer_setback:.3f} mm, "
            f"diag >= {tp.chamfer_diag:.3f} mm)"
        )

    lines.append(
        "  Mechanics (Kt={:.2f}, E={:.0f} MPa, G={:.0f} MPa):".format(
            neck.kt, neck.e_mpa, neck.g_mpa
        )
    )
    for err in dz_errors:
        res = solve_mechanics(neck, dz_err=err, leg_lengths=leg_lengths)
        tag = "SAFE" if res.safe else "HIGH"
        if err == 0.0 and not res.safe:
            ok = False
        lines.append(
            f"    dz_err={err:+4.1f} mm (W_gap={res.w_gap:4.1f}, dz0={res.dz_natural:.2f}): "
            f"M={res.moment_nmm:+6.1f} N*mm, F@{neck.lever_mm:.0f}={res.force_at_lever_n:4.2f} N, "
            f"gamma={res.gamma_pk_pct:4.2f}%, eps_b={res.eps_b_pk_pct:4.2f}%, "
            f"vM={res.eps_vm_pct:4.2f}% ({res.sigma_vm_mpa:5.1f} MPa) [{tag}]"
        )
    return "\n".join(lines), ok


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Size and validate Ergogen swan-neck flex bridges."
    )
    parser.add_argument(
        "--config", type=Path, help="Audit swan_neck outlines in a YAML config"
    )
    parser.add_argument(
        "--legs", type=int, default=2, help="Number of parallel legs"
    )
    parser.add_argument(
        "--width", type=float, default=4.4, help="Leg width (mm)"
    )
    parser.add_argument(
        "--length",
        type=float,
        default=45.0,
        help="Center-to-center leg length (mm)",
    )
    parser.add_argument(
        "--slot", type=float, default=2.0, help="Slot width (mm)"
    )
    parser.add_argument(
        "--fillet", type=float, default=0.95, help="Corner fillet radius (mm)"
    )
    parser.add_argument(
        "--root-flare",
        type=float,
        default=0.0,
        help="Teardrop root flare run into outer slots (mm)",
    )
    parser.add_argument(
        "--thickness", type=float, default=1.2, help="PCB thickness (mm)"
    )
    parser.add_argument(
        "--angle", type=float, default=10.0, help="Tenting angle (deg)"
    )
    parser.add_argument(
        "--nets", type=int, default=14, help="Total nets crossing the neck"
    )
    parser.add_argument(
        "--power-nets", type=int, default=2, help="Power nets crossing the neck"
    )
    args = parser.parse_args(argv)

    if args.config is not None:
        if not args.config.is_file():
            print(f"error: config not found: {args.config}", file=sys.stderr)
            return 2
        entries = audit_config_yaml(args.config)
        if not entries:
            print(f"No `what: swan_neck` outlines found in {args.config}")
            return 1
        all_ok = True
        for entry in entries:
            neck = NeckSpec(
                legs=int(entry.get("legs", 2)),
                leg_width=float(entry.get("leg_width", 4.4)),
                leg_length=float(entry.get("leg_length", 45.0)),
                slot_width=float(entry.get("slot_width", 2.0)),
                fillet=float(
                    entry.get("corner_fillet", entry.get("fillet", 0.95))
                ),
                root_flare=float(entry.get("root_flare", 0.0)),
                thickness=args.thickness,
                angle_deg=args.angle,
            )
            leg_lengths = resolve_entry_leg_lengths(entry)
            print(f"== {entry['outline']} ==")
            report, ok = format_report(
                neck, trace=None, leg_lengths=leg_lengths
            )
            print(report)
            all_ok = all_ok and ok
        return 0 if all_ok else 1

    neck = NeckSpec(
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
    report, ok = format_report(neck, trace)
    print(report)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
