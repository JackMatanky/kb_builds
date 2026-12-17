"""Unit tests for flex_bridge.py and outlines/flex_bridge.js."""

from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path
from typing import Any

import flex_bridge
import pytest  # ty: ignore[import-not-found]

REPO_ROOT = Path(__file__).resolve().parents[3]
FLEX_BRIDGE_JS = REPO_ROOT / "outlines" / "flex_bridge.js"
RUFOUS_VERSIONS = REPO_ROOT / "kb_jacked_rufous" / "ergogen" / "versions"
CONFIG_3I = RUFOUS_VERSIONS / "config_charlieplex_flex_3_island.yaml"
CONFIG_5I = RUFOUS_VERSIONS / "config_charlieplex_flex_5_island.yaml"
CONFIG_3I_SW = (
    REPO_ROOT / "kb_jacked_rufous_flex" / "ergogen" / "config_3i_sw.yaml"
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


def test_mechanics_main_symmetric_bridge() -> None:
    bridge = flex_bridge.BridgeSpec(
        legs=2,
        leg_width=6.0,
        leg_length=42.89,
        thickness=1.2,
        slot_width=2.5,
        root_flare=3.75,
    )
    r0 = flex_bridge.solve_mechanics(bridge, dz_err=0.0)
    r5 = flex_bridge.solve_mechanics(bridge, dz_err=0.5)
    assert math.isclose(r0.w_gap, 27.0, abs_tol=1e-6)
    assert r0.safe and r0.eps_vm_pct < 0.18
    assert r5.safe and r5.eps_vm_pct < 0.32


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
  h: 62.0
  s: 2.5
outlines:
  _bridge:
    - what: flex_bridge
      legs: 2
      width: w
      slot_width: s
      height: h
      exit_y: 15.0
      reach: 6.0
      wall_fillet: 2.5
""",
        encoding="utf-8",
    )
    entries = flex_bridge.audit_config_yaml(cfg)
    assert len(entries) == 1
    e: dict[str, Any] = entries[0]
    assert e["outline"] == "_bridge"
    assert e["legs"] == 2
    assert math.isclose(float(e["leg_width"]), 6.0)
    assert math.isclose(float(e["slot_width"]), 2.5)
    assert math.isclose(float(e["fillet"]), 1.2)
    assert math.isclose(float(e["root_flare"]), 3.5)
    assert e["leg_lengths"] == [43.0, 43.0]


def test_audit_live_rufous_flex_configs() -> None:
    e3: list[dict[str, Any]] = flex_bridge.audit_config_yaml(CONFIG_3I)
    assert [e["outline"] for e in e3] == ["_neck_main"]
    assert e3[0]["legs"] == 2
    assert math.isclose(float(e3[0]["leg_width"]), 6.0)
    assert math.isclose(float(e3[0]["slot_width"]), 3.0)
    assert math.isclose(float(e3[0]["root_flare"]), 0.93)
    assert e3[0]["leg_lengths"] == [32.5, 32.5]

    e5: list[dict[str, Any]] = flex_bridge.audit_config_yaml(CONFIG_5I)
    assert [e["outline"] for e in e5] == ["_neck_main", "_neck_thumb"]
    assert e5[0]["leg_lengths"] == [32.5, 32.5]
    assert e5[1]["legs"] == 4
    assert math.isclose(float(e5[1]["leg_width"]), 4.0)
    assert math.isclose(float(e5[1]["slot_width"]), 2.5)
    assert math.isclose(float(e5[1]["root_flare"]), 0.075)
    assert e5[1]["leg_lengths"] == [18.4, 18.4, 23.0, 23.0]
    thumb_bridge = flex_bridge.BridgeSpec(
        legs=4,
        leg_width=4.0,
        leg_length=23.0,
        thickness=1.2,
        slot_width=2.5,
        fillet=1.2,
        root_flare=float(e5[1]["root_flare"]),
        angle_deg=10.0,
    )
    thumb_res = flex_bridge.solve_mechanics(
        thumb_bridge, dz_err=0.0, leg_lengths=e5[1]["leg_lengths"]
    )
    assert thumb_res.safe

    if CONFIG_3I_SW.exists():
        e3sw: list[dict[str, Any]] = flex_bridge.audit_config_yaml(CONFIG_3I_SW)
        assert [e["outline"] for e in e3sw] == ["_neck_main"]
        assert e3sw[0]["legs"] == 2
        assert math.isclose(float(e3sw[0]["leg_width"]), 6.0)
        assert math.isclose(float(e3sw[0]["slot_width"]), 3.0)
        assert e3sw[0]["leg_lengths"] == [32.5, 32.5]
        main_bridge = flex_bridge.BridgeSpec(
            legs=2,
            leg_width=6.0,
            leg_length=32.5,
            thickness=1.2,
            slot_width=3.0,
            fillet=1.44,
            root_flare=float(e3sw[0]["root_flare"]),
            angle_deg=10.0,
        )
        assert flex_bridge.solve_mechanics(
            main_bridge, dz_err=0.0, leg_lengths=e3sw[0]["leg_lengths"]
        ).safe


# ----------------- outlines/flex_bridge.js Tests ----------------- #


@pytest.mark.parametrize("legs", [1, 2, 3, 4])
@pytest.mark.parametrize("mirrored", [False, True])
def test_flex_bridge_js_watertight_n_legs_and_mirroring(
    legs: int, mirrored: bool
) -> None:
    pt = (
        "{ meta: { mirrored: true } }"
        if mirrored
        else "{ meta: { mirrored: false } }"
    )
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BRIDGE_JS))});
const [fn, shapeUnits] = gen({{
  legs: {legs},
  width: 5.0,
  slot_width: 2.5,
  height: 50.0,
  turn_fillet: 2.0,
}}, 'test_n', {{}}, {{}}, {{}});
const [model, bbox] = fn({pt});
const chains = m.model.findChains(model);
const arcs = [];
m.model.walk(model, {{
  onPath: (wp) => {{ if (wp.pathContext.type === 'arc') arcs.push(wp.pathContext); }},
}});
const maxSweep = Math.max(0, ...arcs.map((a) => ((a.endAngle - a.startAngle) % 360 + 360) % 360));
const nonNegStart = arcs.every((a) => a.startAngle >= 0 && a.startAngle < 360 && a.endAngle > a.startAngle);
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  maxSweep,
  nonNegStart,
  low: bbox.low,
  high: bbox.high,
  shapeUnits,
}}));
"""
    data = json.loads(_run_node(script).stdout)
    expected_gap = legs * 5.0 + (legs + 1) * 2.5
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert data["nonNegStart"] is True
    assert data["maxSweep"] < 180.0
    assert math.isclose(data["shapeUnits"]["sx"], expected_gap, abs_tol=1e-6)
    assert math.isclose(data["shapeUnits"]["sy"], 50.0, abs_tol=1e-6)
    assert math.isclose(data["low"][1], -25.0, abs_tol=1e-4)
    assert math.isclose(data["high"][1], 25.0, abs_tol=1e-4)


def test_flex_bridge_js_symmetric_concentric_g1_funnel() -> None:
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BRIDGE_JS))});
const [fn] = gen({{
  legs: 2,
  width: 6.0,
  slot_width: 2.5,
  height: 62.0,
  turn_fillet: 2.5,
  exit_y: 15.14,
  reach: 6.25,
  wall_fillet: 2.5,
}}, 'main', {{}}, {{}}, {{}});
const [model, bbox] = fn({{ meta: {{ mirrored: false }} }});
const chains = m.model.findChains(model);
const arcs = [];
const lines = [];
m.model.walk(model, {{
  onPath: (wp) => {{
    if (wp.pathContext.type === 'arc') arcs.push(wp.pathContext);
    if (wp.pathContext.type === 'line') lines.push(wp.pathContext);
  }},
}});
const rIn = arcs.filter((a) => Math.abs(a.radius - 3.75) < 1e-4);
const rOut = arcs.filter((a) => Math.abs(a.radius - 9.75) < 1e-4);
const rWall = arcs.filter((a) => Math.abs(a.radius - 2.5) < 1e-4);
const leftIn = rIn.find((a) => a.origin[0] < 0);
const leftOut = rOut.find((a) => a.origin[0] < 0);
const centerDist = Math.hypot(leftIn.origin[0] - leftOut.origin[0], leftIn.origin[1] - leftOut.origin[1]);
const minLineLen = Math.min(...lines.map((l) => m.measure.pathLength(l)));
console.log(JSON.stringify({{
  chainCount: chains.length,
  endless: chains.every((c) => c.endless),
  symX: Math.abs(bbox.low[0] + bbox.high[0]),
  rInCount: rIn.length,
  rOutCount: rOut.length,
  rWallAndTurnCount: rWall.length,
  centerDist,
  minLineLen,
}}));
"""
    data = json.loads(_run_node(script).stdout)
    assert data["chainCount"] == 1
    assert data["endless"] is True
    assert data["symX"] < 1e-9
    assert data["rInCount"] == 2
    assert data["rOutCount"] == 2
    # 4 wall-funnel arcs (2.5) + 2 outer U-turn arcs (2.5).
    assert data["rWallAndTurnCount"] == 6
    # Strictly concentric 90-deg bend (R_out - R_in === width).
    assert data["centerDist"] < 1e-9
    # No sub-0.1 mm micro-lines (exact G1 inflections collapse arm lines cleanly).
    assert data["minLineLen"] >= 0.099


def test_flex_bridge_js_validation() -> None:
    bad_configs = [
        "{ legs: 0 }",
        "{ legs: 1.5 }",
        "{ width: -1 }",
        "{ slot_width: 0.5 }",
        "{ height: 10, width: 6 }",
        "{ turn_fillet: -1 }",
        "{ reach: 0 }",
        "{ wall_fillet: 12, reach: 3 }",
        "{ bend_fillet: 5, wall_fillet: 2, reach: 4 }",
        "{ left_wall_angle: 50 }",
        "{ right_wall_angle: -50 }",
        "{ wall_fillet: 5, top_wall_fillet: 3 }",
        "{ flip_y: 1 }",
        "{ unknown_param: 1 }",
    ]
    for bad in bad_configs:
        proc = _run_node(
            f"const gen = require({json.dumps(str(FLEX_BRIDGE_JS))}); gen({bad}, 'bad', {{}}, {{}}, {{}});",
            expect_fail=True,
        )
        assert proc.returncode != 0, f"expected failure for {bad}"


def test_flex_bridge_js_angled_wing_funnel_and_mirror() -> None:
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BRIDGE_JS))});
const [fn] = gen({{
  legs: 2,
  width: 6.5,
  slot_width: 2.5,
  height: 62.0,
  turn_fillet: 2.5,
  exit_y: 15.14,
  wall_fillet: 5.5,
  top_wall_fillet: 9.6,
  left_reach: 7.03,
  left_wall_angle: 22,
}}, 'main', {{}}, {{}}, {{}});
const [leftM, leftBox] = fn({{ meta: {{ mirrored: false }} }});
const [rightM, rightBox] = fn({{ meta: {{ mirrored: true }} }});
const lc = m.model.findChains(leftM);
const rc = m.model.findChains(rightM);
console.log(JSON.stringify({{
  leftChains: lc.length,
  rightChains: rc.length,
  leftEndless: lc.every((c) => c.endless),
  rightEndless: rc.every((c) => c.endless),
  mirrorLowHigh: Math.abs(leftBox.low[0] + rightBox.high[0]),
  mirrorHighLow: Math.abs(leftBox.high[0] + rightBox.low[0]),
}}));
"""
    data = json.loads(_run_node(script).stdout)
    assert data["leftChains"] == 1 and data["leftEndless"] is True
    assert data["rightChains"] == 1 and data["rightEndless"] is True
    assert data["mirrorLowHigh"] < 1e-6
    assert data["mirrorHighLow"] < 1e-6


def test_flex_bridge_js_dual_angled_funnels_and_mirror() -> None:
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BRIDGE_JS))});
const [fn] = gen({{
  legs: 2,
  width: 4.6,
  slot_width: 3.0,
  height: 39.8,
  turn_fillet: 2.5,
  reach: 4.75,
  left_reach: 1.71,
  left_wall_angle: 34,
  right_wall_angle: 22,
  wall_fillet: 2.2,
  top_wall_fillet: 3.5,
}}, 'thumb', {{}}, {{}}, {{}});
const [leftM, leftBox] = fn({{ meta: {{ mirrored: false }} }});
const [rightM, rightBox] = fn({{ meta: {{ mirrored: true }} }});
const lc = m.model.findChains(leftM);
const rc = m.model.findChains(rightM);
const lines = [];
m.model.walk(leftM, {{
  onPath: (wp) => {{ if (wp.pathContext.type === 'line') lines.push(wp.pathContext); }},
}});
console.log(JSON.stringify({{
  leftChains: lc.length,
  rightChains: rc.length,
  leftEndless: lc.every((c) => c.endless),
  rightEndless: rc.every((c) => c.endless),
  mirrorLowHigh: Math.abs(leftBox.low[0] + rightBox.high[0]),
  mirrorHighLow: Math.abs(leftBox.high[0] + rightBox.low[0]),
  minLineLen: Math.min(...lines.map((l) => m.measure.pathLength(l))),
}}));
"""
    data = json.loads(_run_node(script).stdout)
    assert data["leftChains"] == 1 and data["leftEndless"] is True
    assert data["rightChains"] == 1 and data["rightEndless"] is True
    assert data["mirrorLowHigh"] < 1e-6
    assert data["mirrorHighLow"] < 1e-6
    assert data["minLineLen"] >= 0.099


def test_flex_bridge_js_flip_y_and_mirror() -> None:
    script = f"""
const m = require('makerjs');
const gen = require({json.dumps(str(FLEX_BRIDGE_JS))});
const [fn] = gen({{
  legs: 3,
  width: 2.8,
  slot_width: 2.5,
  height: 29.0,
  turn_fillet: 2.2,
  exit_y: 9.1,
  reach: 2.55,
  left_reach: 5.39,
  left_wall_angle: 43,
  wall_fillet: 2.5,
  flip_y: true,
}}, 'sw', {{}}, {{}}, {{}});
const [leftM, leftBox] = fn({{ meta: {{ mirrored: false }} }});
const [rightM, rightBox] = fn({{ meta: {{ mirrored: true }} }});
const lc = m.model.findChains(leftM);
const rc = m.model.findChains(rightM);
const leftExitBox = m.measure.modelExtents(leftM.models.left_exit);
const rightExitBox = m.measure.modelExtents(leftM.models.right_exit);
console.log(JSON.stringify({{
  leftChains: lc.length,
  rightChains: rc.length,
  leftEndless: lc.every((c) => c.endless),
  rightEndless: rc.every((c) => c.endless),
  leftExitNegY: leftExitBox.high[1] < 0,
  rightExitPosY: rightExitBox.low[1] > 0,
  mirrorLowHigh: Math.abs(leftBox.low[0] + rightBox.high[0]),
  mirrorHighLow: Math.abs(leftBox.high[0] + rightBox.low[0]),
}}));
"""
    data = json.loads(_run_node(script).stdout)
    assert data["leftChains"] == 1 and data["leftEndless"] is True
    assert data["rightChains"] == 1 and data["rightEndless"] is True
    assert data["leftExitNegY"] is True
    assert data["rightExitPosY"] is True
    assert data["mirrorLowHigh"] < 1e-6
    assert data["mirrorHighLow"] < 1e-6
