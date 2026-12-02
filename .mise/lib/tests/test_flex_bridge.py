"""Unit tests for flex_bridge.py, outlines/flex_bend.js, and outlines/flex_leg.js."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import flex_bridge
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
FLEX_BEND_JS = REPO_ROOT / "outlines" / "flex_bend.js"
FLEX_LEG_JS = REPO_ROOT / "outlines" / "flex_leg.js"
CONFIG_3I = (
    REPO_ROOT / "kb_jacked_rufous_flex" / "ergogen" / "config_3island.yaml"
)
CONFIG_5I = (
    REPO_ROOT / "kb_jacked_rufous_flex" / "ergogen" / "config_5island.yaml"
)


def _find_ergogen_node_modules() -> Path | None:
    ergogen_bin = shutil.which("ergogen")
    if ergogen_bin:
        real = Path(ergogen_bin).resolve()
        candidate = real.parents[1] / "node_modules"
        if (candidate / "makerjs").is_dir():
            return candidate
    return None


def _run_node(
    script: str, expect_fail: bool = False
) -> subprocess.CompletedProcess[str]:
    node_modules = _find_ergogen_node_modules()
    if node_modules is None:
        pytest.skip("ergogen node_modules with makerjs not on PATH")
    node_bin = shutil.which("node") or "node"
    return subprocess.run(
        [node_bin, "-e", script],
        check=not expect_fail,
        capture_output=True,
        text=True,
        env={
            "NODE_PATH": str(node_modules),
            "PATH": "/usr/bin:/bin:/usr/local/bin:"
            + str(Path(node_bin).parent),
        },
    )


# ----------------- Python Calculator Tests ----------------- #


def test_trace_packing_14_nets() -> None:
    tp = flex_bridge.compute_trace_packing(
        flex_bridge.TraceSpec(total_nets=14, power_nets=2),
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
    tp = flex_bridge.compute_trace_packing(
        flex_bridge.TraceSpec(total_nets=7, power_nets=1),
        leg_width=4.6,
        fillet=1.2,
    )
    assert tp.max_per_layer == 4
    assert math.isclose(tp.min_width, 2.55, abs_tol=1e-6)
    assert math.isclose(tp.stagger_width, 2.75, abs_tol=1e-6)


def test_mechanics_n1_fails_on_misalignment_n2_passes() -> None:
    n1 = flex_bridge.BridgeSpec(
        legs=1, leg_width=4.4, leg_length=45.0, thickness=1.2, slot_width=2.0
    )
    n2 = flex_bridge.BridgeSpec(
        legs=2, leg_width=4.4, leg_length=45.0, thickness=1.2, slot_width=2.0
    )

    r1_err = flex_bridge.solve_mechanics(n1, dz_err=0.5)
    assert not r1_err.safe
    assert r1_err.eps_vm_pct > 3.0

    r2_ideal = flex_bridge.solve_mechanics(n2, dz_err=0.0)
    assert math.isclose(r2_ideal.w_gap, 14.8, abs_tol=1e-6)
    assert r2_ideal.safe
    assert r2_ideal.eps_vm_pct < 0.20

    r2_half = flex_bridge.solve_mechanics(n2, dz_err=0.5)
    assert r2_half.eps_vm_pct < 0.40


def test_mechanics_main_asymmetric_uniform_slot() -> None:
    bridge = flex_bridge.BridgeSpec(
        legs=2, leg_width=6.0, leg_length=56.0, thickness=1.2, slot_width=2.5
    )
    r0 = flex_bridge.solve_mechanics(
        bridge, dz_err=0.0, leg_lengths=[39.5, 56.0]
    )
    r5 = flex_bridge.solve_mechanics(
        bridge, dz_err=0.5, leg_lengths=[39.5, 56.0]
    )
    assert math.isclose(r0.w_gap, 19.5, abs_tol=1e-6)
    assert r0.safe and r0.eps_vm_pct < 0.20
    assert r5.safe and r5.eps_vm_pct < 0.35


def test_mechanics_thumb_uniform_slot() -> None:
    bridge = flex_bridge.BridgeSpec(
        legs=2, leg_width=4.6, leg_length=25.0, thickness=1.2, slot_width=2.5
    )
    r0 = flex_bridge.solve_mechanics(bridge, dz_err=0.0)
    assert math.isclose(r0.w_gap, 16.7, abs_tol=1e-6)
    assert r0.safe and r0.eps_vm_pct < 0.30


def test_mechanics_warped30_baseline() -> None:
    w30 = flex_bridge.BridgeSpec(
        legs=4, leg_width=7.0, leg_length=53.0, thickness=1.0, slot_width=2.0
    )
    res = flex_bridge.solve_mechanics(
        w30, dz_err=0.0, leg_lengths=[53.0, 53.0, 25.5, 25.5]
    )
    assert math.isclose(res.w_gap, 38.0, abs_tol=1e-6)
    assert res.safe
    assert res.eps_vm_pct < 0.15


def test_audit_config_yaml_synthetic(tmp_path: Path) -> None:
    cfg = tmp_path / "sample.yaml"
    cfg.write_text(
        """units:
  w: 6.0
  l: 56
  s: 2.5
  outer_l: l - w
  inner_l: 33.5
outlines:
  _bridge_raw:
    - what: flex_leg
      width: w
      length: outer_l
    - what: flex_leg
      width: w
      length: inner_l
    - what: flex_bend
      angle: 180
      width: w
      slot_width: s
  _bridge:
    - name: _bridge_raw
      fillet: 1.2
""",
        encoding="utf-8",
    )
    entries = flex_bridge.audit_config_yaml(cfg)
    assert len(entries) == 1
    e = entries[0]
    assert e["outline"] == "_bridge_raw"
    assert e["legs"] == 2
    assert math.isclose(float(e["leg_width"]), 6.0)
    assert math.isclose(float(e["slot_width"]), 2.5)
    assert math.isclose(float(e["fillet"]), 1.2)
    assert e["leg_lengths"] == [39.5, 56.0]


def test_audit_live_rufous_flex_configs() -> None:
    e3 = flex_bridge.audit_config_yaml(CONFIG_3I)
    assert [e["outline"] for e in e3] == ["_neck_main_raw"]
    assert e3[0]["legs"] == 2
    assert math.isclose(float(e3[0]["leg_width"]), 6.0)
    assert math.isclose(float(e3[0]["slot_width"]), 2.5)
    assert e3[0]["leg_lengths"] == [39.5, 56.0]

    e5 = flex_bridge.audit_config_yaml(CONFIG_5I)
    assert [e["outline"] for e in e5] == ["_neck_main_raw", "_neck_thumb_raw"]
    assert math.isclose(float(e5[1]["leg_width"]), 4.6)
    assert math.isclose(float(e5[1]["slot_width"]), 2.5)
    assert e5[1]["leg_lengths"] == [25.0, 25.0]


# ----------------- outlines/flex_leg.js Tests ----------------- #


@pytest.mark.parametrize(
    "width,length,overlap", [(6.0, 50.0, 1.0), (4.6, 20.4, 0.0)]
)
def test_flex_leg_js_closed_chain_and_extents(
    width: float, length: float, overlap: float
) -> None:
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_LEG_JS))});
const [fn, shapeUnits] = gen({{ width: {width}, length: {length}, overlap: {overlap} }}, 'test_leg', {{}}, {{}}, {{}});
const [model, bbox] = fn();
const chains = m.model.findChains(model);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  low: bbox.low,
  high: bbox.high,
  shapeUnits,
}}));
"""
    data = json.loads(_run_node(script).stdout)
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert math.isclose(data["low"][0], -width / 2.0, abs_tol=1e-4)
    assert math.isclose(data["high"][0], width / 2.0, abs_tol=1e-4)
    assert math.isclose(data["low"][1], -(length / 2.0 + overlap), abs_tol=1e-4)
    assert math.isclose(data["high"][1], length / 2.0 + overlap, abs_tol=1e-4)
    assert math.isclose(data["shapeUnits"]["sx"], width, abs_tol=1e-6)
    assert math.isclose(data["shapeUnits"]["sy"], length, abs_tol=1e-6)


def test_flex_leg_js_validation() -> None:
    for bad in (
        "{ width: -1 }",
        "{ length: 0 }",
        "{ overlap: -0.5 }",
        "{ foo: 1 }",
    ):
        proc = _run_node(
            f"const gen = require({json.dumps(str(FLEX_LEG_JS))}); gen({bad}, 'bad', {{}}, {{}}, {{}});",
            expect_fail=True,
        )
        assert proc.returncode != 0


# ----------------- outlines/flex_bend.js Tests ----------------- #


@pytest.mark.parametrize(
    "width,slot_width,outer_fillet",
    [
        (6.0, 2.5, 2.5),
        (4.6, 2.5, 2.5),
        (4.4, 2.0, 0.0),
        (6.0, 2.0, 5.0),
    ],
)
def test_flex_bend_js_180_closed_and_auto_inner_fillet(
    width: float, slot_width: float, outer_fillet: float
) -> None:
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BEND_JS))});
const [fn, shapeUnits] = gen({{
  angle: 180,
  width: {width},
  slot_width: {slot_width},
  outer_fillet: {outer_fillet},
  overlap: 1.0,
}}, 'test_u', {{}}, {{}}, {{}});
const [model, bbox] = fn();
const chains = m.model.findChains(model);
const arcs = Object.values(model.paths || {{}}).filter((p) => p.type === 'arc');
const maxSweep = Math.max(0, ...arcs.map((a) => ((a.endAngle - a.startAngle) % 360 + 360) % 360));
const nonNegStart = arcs.every((a) => a.startAngle >= 0 && a.startAngle < 360 && a.endAngle > a.startAngle);
const radii = arcs.map((a) => Number(a.radius.toFixed(4))).sort((a, b) => a - b);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  maxSweep,
  nonNegStart,
  radii,
  low: bbox.low,
  high: bbox.high,
  shapeUnits,
}}));
"""
    data = json.loads(_run_node(script).stdout)
    expected_inner = round(0.48 * min(slot_width, width), 4)
    expected_radii = sorted(
        [expected_inner, expected_inner]
        + (
            [round(outer_fillet, 4), round(outer_fillet, 4)]
            if outer_fillet > 0
            else []
        )
    )
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert data["nonNegStart"] is True
    assert data["maxSweep"] < 180.0
    assert data["radii"] == expected_radii
    expected_half_x = width + slot_width / 2.0
    assert math.isclose(data["low"][0], -expected_half_x, abs_tol=1e-4)
    assert math.isclose(data["high"][0], expected_half_x, abs_tol=1e-4)
    assert math.isclose(data["low"][1], 0.0, abs_tol=1e-4)
    assert math.isclose(
        data["shapeUnits"]["sx"], 2 * width + slot_width, abs_tol=1e-6
    )


@pytest.mark.parametrize(
    "width,outer_fillet,mirrored",
    [
        (6.0, 2.5, False),
        (6.0, 2.5, True),
        (6.0, 5.8, False),
        (6.0, 5.8, True),
        (4.6, 7.0, False),
        (4.6, 7.0, True),
    ],
)
def test_flex_bend_js_90_elbow_and_mirroring(
    width: float, outer_fillet: float, mirrored: bool
) -> None:
    pt = (
        "{ meta: { mirrored: true } }"
        if mirrored
        else "{ meta: { mirrored: false } }"
    )
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BEND_JS))});
const [fn, shapeUnits] = gen({{
  angle: 90,
  width: {width},
  outer_fillet: {outer_fillet},
  overlap: 1.0,
}}, 'test_l', {{}}, {{}}, {{}});
const [model, bbox] = fn({pt});
const chains = m.model.findChains(model);
const arcs = Object.values(model.paths || {{}}).filter((p) => p.type === 'arc');
const radii = arcs.map((a) => Number(a.radius.toFixed(4))).sort((a, b) => a - b);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  radii,
  low: bbox.low,
  high: bbox.high,
  shapeUnits,
}}));
"""
    data = json.loads(_run_node(script).stdout)
    expected_inner = round(max(0.0, outer_fillet - width), 4)
    expected_radii = sorted(
        ([round(outer_fillet, 4)] if outer_fillet > 0 else [])
        + ([expected_inner] if expected_inner > 0 else [])
    )
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert data["radii"] == expected_radii
    arm = max(width, outer_fillet) + 1.0
    assert math.isclose(data["high"][1], 0.0, abs_tol=1e-4)
    assert math.isclose(data["low"][1], -arm, abs_tol=1e-4)
    if mirrored:
        assert math.isclose(data["low"][0], -arm, abs_tol=1e-4)
        assert math.isclose(data["high"][0], 0.0, abs_tol=1e-4)
    else:
        assert math.isclose(data["low"][0], 0.0, abs_tol=1e-4)
        assert math.isclose(data["high"][0], arm, abs_tol=1e-4)


def test_flex_bend_js_validation() -> None:
    bad_configs = [
        "{ angle: 45 }",
        "{ angle: 90, slot_width: 2.0 }",
        "{ angle: 180, slot_width: 0.5 }",
        "{ angle: 180, width: 0 }",
        "{ angle: 180, outer_fillet: -1 }",
        "{ angle: 180, overlap: -0.5 }",
        "{ unknown_param: 1 }",
    ]
    for bad in bad_configs:
        proc = _run_node(
            f"const gen = require({json.dumps(str(FLEX_BEND_JS))}); gen({bad}, 'bad', {{}}, {{}}, {{}});",
            expect_fail=True,
        )
        assert proc.returncode != 0, f"expected failure for {bad}"


def test_composed_bridge_union_is_watertight() -> None:
    script = f"""
const m = require('makerjs');
const bend = require({json.dumps(str(FLEX_BEND_JS))});
const leg = require({json.dumps(str(FLEX_LEG_JS))});

const w = 4.6, l = 25.0, h = l + w, s = 2.5, r = 2.5;
const legL = l - w;
const [mkLeg] = leg({{ width: w, length: legL, overlap: 1.0 }}, 'l', {{}}, {{}}, {{}});
const [mkU] = bend({{ angle: 180, width: w, slot_width: s, outer_fillet: r }}, 'u', {{}}, {{}}, {{}});
const [mkL] = bend({{ angle: 90, width: w, outer_fillet: r }}, 'e', {{}}, {{}}, {{}});

let acc = m.model.moveRelative(mkLeg()[0], [-(s / 2 + w / 2), 0]);
acc = m.model.combineUnion(acc, m.model.moveRelative(mkLeg()[0], [s / 2 + w / 2, 0]));
acc = m.model.combineUnion(acc, m.model.moveRelative(mkU()[0], [0, -h / 2]));
acc = m.model.combineUnion(acc, m.model.moveRelative(m.model.rotate(mkL()[0], -90), [-s / 2, h / 2]));
acc = m.model.combineUnion(acc, m.model.moveRelative(mkL()[0], [s / 2, h / 2]));

const chains = m.model.findChains(acc);
let zeroArcs = 0;
m.model.walk(acc, {{
  onPath: ({{ pathContext: p }}) => {{
    if (p.type === 'arc') {{
      const len = p.radius * Math.abs(p.endAngle - p.startAngle) * Math.PI / 180;
      if (len < 1e-4) zeroArcs++;
    }}
  }},
}});
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  zeroArcs,
}}));
"""
    data = json.loads(_run_node(script).stdout)
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert data["zeroArcs"] == 0
