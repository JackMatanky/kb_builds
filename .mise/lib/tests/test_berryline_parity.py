"""Temporary parity checks for kb_jacked_berryline TP and TB configs.

Remove or relax this test when config_tb.yaml diverges to move its
outline inward over the thumb cluster for the trackball.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
import yaml

from conftest import REPO

BERRYLINE = REPO / "kb_jacked_berryline/ergogen"
TP_CONFIG = BERRYLINE / "config_tp.yaml"
TB_CONFIG = BERRYLINE / "config_tb.yaml"

# Footprints expected to differ between TrackPoint and Trackball variants.
VARIANT_FOOTPRINTS = frozenset({"mcu", "tp_stick", "tp_ffc", "tp_reset", "tb_ffc"})
VARIANT_MCU_PINS = frozenset({"D7", "D8", "D9", "D17", "D18"})


def _load(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def configs() -> tuple[dict[str, Any], dict[str, Any]]:
    return _load(TP_CONFIG), _load(TB_CONFIG)


def test_shared_templates_and_cases_match(
    configs: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    tp, tb = configs
    assert tp["templates"] == tb["templates"]
    assert tp["cases"] == tb["cases"]


def test_shared_matrix_and_thumb_zones_match(
    configs: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    tp, tb = configs
    assert tp["points.key"] == tb["points.key"]
    assert tp["points.zones"]["matrix"] == tb["points.zones"]["matrix"]
    assert tp["points.zones"]["thumb"] == tb["points.zones"]["thumb"]


def test_shared_footprints_and_routes_match(
    configs: tuple[dict[str, Any], dict[str, Any]],
) -> None:
    tp, tb = configs
    tp_fps = tp["pcbs"]["jacked_berryline_tp"]["footprints"]
    tb_fps = tb["pcbs"]["jacked_berryline_tb"]["footprints"]

    shared_keys = (set(tp_fps) | set(tb_fps)) - VARIANT_FOOTPRINTS
    assert set(tp_fps) - VARIANT_FOOTPRINTS == shared_keys
    assert set(tb_fps) - VARIANT_FOOTPRINTS == shared_keys

    for key in sorted(shared_keys):
        assert tp_fps[key] == tb_fps[key], f"footprint/route {key!r} drifted"

    tp_mcu = {k: v for k, v in tp_fps["mcu"]["params"].items() if k not in VARIANT_MCU_PINS}
    tb_mcu = {k: v for k, v in tb_fps["mcu"]["params"].items() if k not in VARIANT_MCU_PINS}
    assert tp_mcu == tb_mcu
