"""Unit tests for swan_neck.py and outlines/swan_neck.js."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest
import swan_neck

REPO_ROOT = Path(__file__).resolve().parents[3]
OUTLINE_JS = REPO_ROOT / "outlines" / "swan_neck.js"


def test_trace_packing_14_nets() -> None:
    tp = swan_neck.compute_trace_packing(
        swan_neck.TraceSpec(total_nets=14, power_nets=2),
        leg_width=4.4,
        fillet=0.95,
    )
    assert tp.max_per_layer == 7
    assert tp.pwr_per_layer == 1
    assert tp.sig_per_layer == 6
    assert math.isclose(tp.min_width, 3.75, abs_tol=1e-6)
    assert math.isclose(tp.stagger_width, 3.95, abs_tol=1e-6)
    assert tp.corner_90_clearance < 0.50
    assert math.isclose(tp.chamfer_setback, 0.205, abs_tol=0.002)
    assert math.isclose(tp.diagonal_throat, math.sqrt(2.0) * 4.4, abs_tol=1e-6)


def test_trace_packing_thumb_7_nets() -> None:
    tp = swan_neck.compute_trace_packing(
        swan_neck.TraceSpec(total_nets=7, power_nets=1),
        leg_width=3.2,
        fillet=0.95,
    )
    assert tp.max_per_layer == 4
    assert math.isclose(tp.min_width, 2.55, abs_tol=1e-6)
    assert math.isclose(tp.stagger_width, 2.75, abs_tol=1e-6)


def test_mechanics_n1_fails_on_misalignment_n2_passes() -> None:
    n1 = swan_neck.NeckSpec(
        legs=1, leg_width=4.4, leg_length=45.0, thickness=1.2
    )
    n2 = swan_neck.NeckSpec(
        legs=2, leg_width=4.4, leg_length=45.0, thickness=1.2
    )

    r1_err = swan_neck.solve_mechanics(n1, dz_err=0.5)
    assert not r1_err.safe
    assert r1_err.eps_vm_pct > 3.0

    r2_ideal = swan_neck.solve_mechanics(n2, dz_err=0.0)
    assert math.isclose(r2_ideal.w_gap, 14.8, abs_tol=1e-6)
    assert r2_ideal.safe
    assert r2_ideal.eps_vm_pct < 0.20

    r2_half = swan_neck.solve_mechanics(n2, dz_err=0.5)
    assert r2_half.eps_vm_pct < 0.40


def test_mechanics_thicker_flared_neck() -> None:
    flared = swan_neck.NeckSpec(
        legs=2,
        leg_width=6.0,
        leg_length=45.0,
        thickness=1.2,
        slot_width=2.0,
        root_flare=3.0,
    )
    res = swan_neck.solve_mechanics(flared, dz_err=0.0)
    assert math.isclose(res.w_gap, 24.0, abs_tol=1e-6)
    assert res.safe
    assert res.eps_vm_pct < 0.20


def test_mechanics_asymmetric_mid_entry_carved_slots() -> None:
    neck = swan_neck.NeckSpec(
        legs=2,
        leg_width=6.0,
        leg_length=56.0,
        thickness=1.2,
        slot_width=2.0,
        root_flare=0.0,
    )
    lens = swan_neck.resolve_entry_leg_lengths({
        "legs": 2,
        "leg_width": 6.0,
        "leg_length": 56.0,
        "entry_side": "top",
        "mid_entry_side": "right",
        "mid_entry_y": 6.5,
    })
    assert lens == [34.5, 56.0]
    r0 = swan_neck.solve_mechanics(neck, dz_err=0.0, leg_lengths=lens)
    r5 = swan_neck.solve_mechanics(neck, dz_err=0.5, leg_lengths=lens)
    assert math.isclose(r0.w_gap, 18.0, abs_tol=1e-6)
    assert r0.safe and r0.eps_vm_pct < 0.20
    assert r5.safe and r5.eps_vm_pct < 0.35


def test_mechanics_asymmetric_enlarged_entry_opening() -> None:
    neck = swan_neck.NeckSpec(
        legs=2,
        leg_width=6.0,
        leg_length=56.0,
        thickness=1.2,
        slot_width=2.5,
        root_flare=0.0,
    )
    lens = swan_neck.resolve_entry_leg_lengths({
        "legs": 2,
        "leg_width": 6.0,
        "leg_length": 56.0,
        "entry_opening": 11.0,
        "entry_side": "top",
        "mid_entry_side": "right",
        "mid_entry_y": 9.0,
    })
    assert lens == [34.5, 51.0]
    r0 = swan_neck.solve_mechanics(neck, dz_err=0.0, leg_lengths=lens)
    r5 = swan_neck.solve_mechanics(neck, dz_err=0.5, leg_lengths=lens)
    assert math.isclose(r0.w_gap, 19.5, abs_tol=1e-6)
    assert r0.safe and r0.eps_vm_pct < 0.20
    assert r5.safe and r5.eps_vm_pct < 0.35


def test_mechanics_warped30_baseline() -> None:
    w30 = swan_neck.NeckSpec(
        legs=4, leg_width=7.0, leg_length=53.0, thickness=1.0, slot_width=2.0
    )
    res = swan_neck.solve_mechanics(
        w30, dz_err=0.0, leg_lengths=[53.0, 53.0, 25.5, 25.5]
    )
    assert math.isclose(res.w_gap, 38.0, abs_tol=1e-6)
    assert res.safe
    assert res.eps_vm_pct < 0.15


def test_audit_config_yaml(tmp_path: Path) -> None:
    cfg = tmp_path / "sample.yaml"
    cfg.write_text(
        """units:
  neck_w: 6.0
  neck_l: 56
  neck_mid_y: 4.0
outlines:
  _neck_main_left_slots:
    - what: swan_neck
      where: neck_main_left
      mode: slots
      legs: 2
      leg_width: neck_w
      leg_length: neck_l
      slot_width: 2.0
      corner_fillet: 0.95
      entry_side: top
      slot_overhang: 15
      mid_entry_side: right
      mid_entry_y: neck_mid_y
""",
        encoding="utf-8",
    )
    entries = swan_neck.audit_config_yaml(cfg)
    assert len(entries) == 1
    assert entries[0]["outline"] == "_neck_main_left_slots"
    assert entries[0]["legs"] == 2.0
    assert entries[0]["leg_width"] == 6.0
    assert entries[0]["leg_length"] == 56.0
    assert entries[0]["mid_entry_side"] == "right"
    assert entries[0]["mid_entry_y"] == 4.0
    assert swan_neck.resolve_entry_leg_lengths(entries[0]) == [32.0, 56.0]


def _find_ergogen_node_modules() -> Path | None:
    ergogen_bin = shutil.which("ergogen")
    if ergogen_bin:
        real = Path(ergogen_bin).resolve()
        candidate = real.parents[1] / "node_modules"
        if (candidate / "makerjs").is_dir():
            return candidate
    return None


@pytest.mark.parametrize(
    "legs,entry_side,root_flare,root_flare_outer",
    [
        (2, "top", 0.0, 0.0),
        (2, "bottom", 0.0, 0.0),
        (3, "top", 0.0, 0.0),
        (2, "top", 3.0, 2.0),
        (2, "bottom", 2.2, 2.0),
        (3, "top", 2.5, 1.5),
    ],
)
def test_outline_js_closed_chain_and_extents(
    legs: int,
    entry_side: str,
    root_flare: float,
    root_flare_outer: float,
) -> None:
    node_modules = _find_ergogen_node_modules()
    if node_modules is None:
        pytest.skip("ergogen node_modules with makerjs not on PATH")

    leg_width = 6.0 if root_flare > 0 else 4.4
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(OUTLINE_JS))});
const [fn] = gen({{
  legs: {legs},
  leg_width: {leg_width},
  leg_length: 45,
  slot_width: 2.0,
  corner_fillet: 0.95,
  entry_side: {json.dumps(entry_side)},
  tab_overlap: 1.5,
  root_flare: {root_flare},
  root_flare_outer: {root_flare_outer},
  mode: 'solid',
}}, 'test_neck', {{}}, {{}}, {{}});
const [model, bbox] = fn();
const chains = m.model.findChains(model);
const arcs = Object.values(model.paths || {{}}).filter((p) => p.type === 'arc');
const maxSweep = Math.max(0, ...arcs.map((a) => {{
  const s = ((a.endAngle - a.startAngle) % 360 + 360) % 360;
  return s;
}}));
const nonNegStart = arcs.every((a) => a.startAngle >= 0 && a.startAngle < 360 && a.endAngle > a.startAngle);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  maxSweep,
  nonNegStart,
  low: bbox.low,
  high: bbox.high,
}}));
"""
    proc = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
        env={
            "NODE_PATH": str(node_modules),
            "PATH": "/usr/bin:/bin:/usr/local/bin:"
            + str(Path(shutil.which("node") or "node").parent),
        },
    )
    data = json.loads(proc.stdout)
    expected_w_gap = legs * leg_width + (legs + 1) * 2.0 + 2.0 * root_flare
    expected_half_x = expected_w_gap / 2.0 + 1.5
    expected_half_y = (45.0 + leg_width) / 2.0
    outer_reach = 1.6 * root_flare_outer
    extra_top = outer_reach if (root_flare > 0 and entry_side == "top") else 0.0
    extra_bot = (
        outer_reach
        if (root_flare > 0 and (entry_side == "bottom" or legs % 2 == 1))
        else 0.0
    )
    if entry_side == "bottom" and legs % 2 == 1:
        extra_top = outer_reach
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert data["nonNegStart"] is True
    assert data["maxSweep"] < 180.0
    assert math.isclose(data["low"][0], -expected_half_x, abs_tol=1e-4)
    assert math.isclose(data["high"][0], expected_half_x, abs_tol=1e-4)
    assert math.isclose(
        data["low"][1], -(expected_half_y + extra_bot), abs_tol=1e-4
    )
    assert math.isclose(
        data["high"][1], expected_half_y + extra_top, abs_tol=1e-4
    )


@pytest.mark.parametrize("mid_entry_side", ["right", "left"])
@pytest.mark.parametrize("entry_side", ["top", "bottom"])
def test_outline_js_asymmetric_mid_entry_slots(
    mid_entry_side: str, entry_side: str
) -> None:
    node_modules = _find_ergogen_node_modules()
    if node_modules is None:
        pytest.skip("ergogen node_modules with makerjs not on PATH")

    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(OUTLINE_JS))});
const [fn] = gen({{
  mode: 'slots',
  legs: 2,
  leg_width: 6.0,
  leg_length: 56,
  slot_width: 2.0,
  corner_fillet: 0.95,
  entry_side: {json.dumps(entry_side)},
  slot_overhang: 15,
  mid_entry_side: {json.dumps(mid_entry_side)},
  mid_entry_y: 4.0,
}}, 'test_slots', {{}}, {{}}, {{}});
const [model, bbox] = fn();
const chains = m.model.findChains(model);
console.log(JSON.stringify({{
  slotCount: Object.keys(model.models || {{}}).length,
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  low: bbox.low,
  high: bbox.high,
}}));
"""
    proc = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
        env={
            "NODE_PATH": str(node_modules),
            "PATH": "/usr/bin:/bin:/usr/local/bin:"
            + str(Path(shutil.which("node") or "node").parent),
        },
    )
    data = json.loads(proc.stdout)
    assert data["slotCount"] == 3
    assert data["chainCount"] == 3
    assert data["endless"] is True
    assert math.isclose(data["low"][0], -9.0, abs_tol=1e-4)
    assert math.isclose(data["high"][0], 9.0, abs_tol=1e-4)
    assert math.isclose(data["low"][1], -46.0, abs_tol=1e-4)
    assert math.isclose(data["high"][1], 46.0, abs_tol=1e-4)


@pytest.mark.parametrize("mid_entry_side", ["right", "left"])
@pytest.mark.parametrize("root_flare", [0.0, 1.5])
def test_outline_js_asymmetric_mid_entry_solid(
    mid_entry_side: str, root_flare: float
) -> None:
    node_modules = _find_ergogen_node_modules()
    if node_modules is None:
        pytest.skip("ergogen node_modules with makerjs not on PATH")

    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(OUTLINE_JS))});
const [fn] = gen({{
  mode: 'solid',
  legs: 2,
  leg_width: 6.0,
  leg_length: 56,
  slot_width: 2.0,
  corner_fillet: 0.95,
  root_flare: {root_flare},
  root_flare_outer: 0,
  entry_side: 'top',
  mid_entry_side: {json.dumps(mid_entry_side)},
  mid_entry_y: 6.5,
  tab_overlap: 2.0,
}}, 'test_asym_solid', {{}}, {{}}, {{}});
const [model, bbox] = fn();
const chains = m.model.findChains(model);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  low: bbox.low,
  high: bbox.high,
}}));
"""
    proc = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
        env={
            "NODE_PATH": str(node_modules),
            "PATH": "/usr/bin:/bin:/usr/local/bin:"
            + str(Path(shutil.which("node") or "node").parent),
        },
    )
    data = json.loads(proc.stdout)
    expected_half_x = (18.0 + 2.0 * root_flare) / 2.0 + 2.0
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert math.isclose(data["low"][0], -expected_half_x, abs_tol=1e-4)
    assert math.isclose(data["high"][0], expected_half_x, abs_tol=1e-4)
    assert math.isclose(data["low"][1], -31.0, abs_tol=1e-4)
    assert math.isclose(data["high"][1], 31.0, abs_tol=1e-4)


@pytest.mark.parametrize("mid_entry_side", ["right", "left"])
def test_outline_js_circular_bends_and_uniform_slots(
    mid_entry_side: str,
) -> None:
    node_modules = _find_ergogen_node_modules()
    if node_modules is None:
        pytest.skip("ergogen node_modules with makerjs not on PATH")

    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(OUTLINE_JS))});
const [fn] = gen({{
  mode: 'solid',
  legs: 2,
  leg_width: 6.0,
  leg_length: 56,
  slot_width: 2.5,
  corner_fillet: 1.2,
  outer_fillet: 2.5,
  inner_bend_fillet: 5.8,
  wall_fillet: 2.6,
  entry_opening: 11.0,
  root_flare: 0,
  entry_side: 'top',
  mid_entry_side: {json.dumps(mid_entry_side)},
  mid_entry_y: 9.0,
  tab_overlap: 2.0,
}}, 'test_asym_circular', {{}}, {{}}, {{}});
const [model, bbox] = fn();
const chains = m.model.findChains(model);
const arcs = Object.values(model.paths || {{}}).filter((p) => p.type === 'arc');
const radii = arcs.map((a) => Number(a.radius.toFixed(2))).sort((a, b) => a - b);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  radii,
  low: bbox.low,
  high: bbox.high,
}}));
"""
    proc = subprocess.run(
        ["node", "-e", script],
        check=True,
        capture_output=True,
        text=True,
        env={
            "NODE_PATH": str(node_modules),
            "PATH": "/usr/bin:/bin:/usr/local/bin:"
            + str(Path(shutil.which("node") or "node").parent),
        },
    )
    data = json.loads(proc.stdout)
    assert data["chainCount"] == 1
    assert data["endless"] is True
    # 6 inner slot corners at 1.20 mm, 3 outer wall bends at 2.50 mm, 1 center-wall fillet at 2.60 mm, 1 inner elbow at 5.80 mm
    assert data["radii"] == [
        1.2,
        1.2,
        1.2,
        1.2,
        1.2,
        1.2,
        2.5,
        2.5,
        2.5,
        2.6,
        5.8,
    ]
    assert math.isclose(data["low"][0], -(19.5 / 2.0 + 2.0), abs_tol=1e-4)
    assert math.isclose(data["high"][0], 19.5 / 2.0 + 2.0, abs_tol=1e-4)
    assert math.isclose(data["low"][1], -31.0, abs_tol=1e-4)
    assert math.isclose(data["high"][1], 31.0, abs_tol=1e-4)
