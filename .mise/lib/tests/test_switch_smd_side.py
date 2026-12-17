"""Check switch outlines against the footprint's signal pads."""

import json

import pytest  # ty: ignore[import-not-found]
from test_flex_bridge import REPO_ROOT, _run_node


@pytest.mark.parametrize(
    ("side", "expected"),
    [("F", [-2.25, 0.75, 2.25]), ("B", [-2.25, -0.75, 2.25])],
)
def test_feet_match_signal_pad_centres(side, expected):
    outline = REPO_ROOT / "outlines" / "switch_smd_side.js"
    result = _run_node(f"""
        const m = require('makerjs');
        const make = require({json.dumps(str(outline))});
        const [build] = make({{side: {json.dumps(side)}}}, 'power');
        const [shape] = build();
        const centres = ['foot1', 'foot2', 'foot3'].map(name => {{
          const {{low, high}} = m.measure.modelExtents(shape.models[name]);
          return (low[1] + high[1]) / 2;
        }}).sort((a, b) => a - b);
        const actuator = m.measure.modelExtents(shape.models.actuator);
        console.log(JSON.stringify({{centres, actuator: [actuator.low[1], actuator.high[1]]}}));
    """)
    geometry = json.loads(result.stdout)
    assert geometry["centres"] == pytest.approx(expected)
    actuator = [-1.4, -0.1] if side == "F" else [0.1, 1.4]
    assert geometry["actuator"] == pytest.approx(actuator)
