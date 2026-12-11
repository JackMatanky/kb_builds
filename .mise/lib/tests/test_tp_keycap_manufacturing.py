"""Check the geometry and publication contracts of the keycap task."""

from pathlib import Path

import pytest  # ty: ignore[import-not-found]
from tp_keycap import TpKeycapError, cut_cap, export_kicad_model, stl_mesh
import trimesh  # ty: ignore[import-not-found]


def test_config_cut_uses_transformed_axis_and_full_cap_height():
    from tp_keycap import footprint_pose, radius_cutter

    pose = footprint_pose((10, -20), 90, "B.Cu", 1.28)
    axis = pose.apply((2, 3, 15))
    center, diameter, lo, hi = radius_cutter(
        pose.inverse(), axis, 5.35, (-1.5, 4.0)
    )
    assert center == pytest.approx((2, 3))
    assert diameter == pytest.approx(10.7)
    assert lo < -1.5 and hi > 4.0


def test_circular_cutter_removes_round_region():
    cap = trimesh.creation.box(extents=[20, 20, 4])
    cut = cut_cap(cap, [(0, 0)], diameter=8.0, z_lo=-2, z_hi=2, protected=None)
    assert cut is not None
    assert cut.is_volume
    assert cut.volume < cap.volume


def test_circular_cutter_protected_volume_raises():
    cap = trimesh.creation.box(extents=[20, 20, 4])
    protect = [((-2.0, -2.0, -2.0), (2.0, 2.0, 2.0))]
    with pytest.raises(TpKeycapError, match="protected"):
        cut_cap(cap, [(0, 0)], diameter=8.0, z_lo=-2, z_hi=2, protected=protect)


def test_circular_cutter_outside_cap_returns_none():
    cap = trimesh.creation.box(extents=[20, 20, 4])
    assert (
        cut_cap(cap, [(50, 50)], diameter=4.0, z_lo=-2, z_hi=2, protected=None)
        is None
    )


def test_degenerate_stl_does_not_pass(tmp_path: Path):
    stl = tmp_path / "invalid.stl"
    stl.write_bytes(bytes(80) + (1).to_bytes(4, "little") + bytes(50))
    with pytest.raises(TpKeycapError):
        stl_mesh(stl)


def test_kicad_preview_exports_vrml_in_tenths_of_an_inch(tmp_path: Path):
    mesh = trimesh.Trimesh(
        vertices=[(2.54, -5.08, 0), (0, 0, 2.54), (0, 2.54, 0)],
        faces=[(0, 1, 2)],
        process=False,
    )
    model = export_kicad_model(mesh, tmp_path / "cap")
    assert model == tmp_path / "cap.wrl"
    text = model.read_text()
    assert text.startswith("#VRML V2.0 utf8\n")
    assert "1 -2 0," in text
    assert "0 1 2 -1," in text


def test_resolved_radius_ignores_unselected_preset(tmp_path: Path):
    from tp_keycap import resolved_cap_radius

    canonical = tmp_path / "source"
    canonical.mkdir()
    (canonical / "canonical.yaml").write_text(
        "settings: {}\npresets: {trackpoint_cap: {tp_cap_cutout_r: 4.25}}\n"
    )
    assert resolved_cap_radius(tmp_path) is None


@pytest.mark.parametrize("value", ["4.25", "4.5", "0", ".inf", "true"])
def test_resolved_radius_uses_evaluated_units(tmp_path: Path, value: str):
    from tp_keycap import resolved_cap_radius

    (tmp_path / "source").mkdir()
    (tmp_path / "points").mkdir()
    (tmp_path / "source/canonical.yaml").write_text(
        "settings: {trackpoint: {tp_cap_cutout_r: cap_diameter / 2}}\n"
    )
    (tmp_path / "points/units.yaml").write_text(f"tp_cap_cutout_r: {value}\n")
    if value in {"4.25", "4.5"}:
        assert resolved_cap_radius(tmp_path) == float(value)
    else:
        with pytest.raises(TpKeycapError, match="tp_cap_cutout_r"):
            resolved_cap_radius(tmp_path)
