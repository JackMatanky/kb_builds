"""Unit tests for tp_keycap pose math and OpenSCAD source generation."""

import pytest  # ty: ignore[import-not-found]
from tp_keycap import (
    Pose,
    build_scad,
    check_wall,
    footprint_pose,
    mat_mul,
    mat_vec,
    model_pose,
    rot_x,
    rot_z,
    validate_binary_stl,
)


def test_pose_apply_and_compose_roundtrip() -> None:
    outer = Pose(3.0, 4.0, 1.0, rot_z(90.0))
    inner = Pose(1.0, 0.0, 0.5, rot_x(180.0))
    composed = outer.compose(inner)
    assert composed.apply((0.0, 0.0, 0.0)) == outer.apply(
        inner.apply((0.0, 0.0, 0.0))
    )
    p = (1.5, -2.0, 3.0)
    restored = composed.inverse().apply(composed.apply(p))
    for got, want in zip(restored, p, strict=True):
        assert got == pytest.approx(want)


def test_multmatrix_rows_match_pose_matrix() -> None:
    pose = Pose(3.0, 4.0, 1.0, mat_mul(rot_z(30.0), rot_x(180.0)))
    rows = pose.multmatrix_rows()
    v = (1.0, 2.0, 3.0)
    got = pose.apply(v)
    for i in range(3):
        assert got[i] == pytest.approx(
            sum(rows[i][j] * v[j] for j in range(3)) + rows[i][3]
        )


def test_back_side_flip_negates_y_and_z() -> None:
    pose = footprint_pose((10.0, 20.0), 0.0, "B.Cu")
    got = pose.apply((1.0, 2.0, 3.0))
    assert got == pytest.approx((11.0, 18.0, -3.0))


def test_model_pose_applies_offset_after_rotation() -> None:
    pose = model_pose((0.0, 0.0, 90.0), (5.0, 0.0, 1.0))
    got = pose.apply((1.0, 0.0, 0.0))
    # Rotation first (z -90 maps x to -y), then the offset.
    assert got == pytest.approx((5.0, -1.0, 1.0))


def test_mesh_scad_embeds_multmatrix_and_imports() -> None:
    pose = Pose(1.0, 2.0, 3.0, rot_z(90.0))
    source = build_scad(
        "mesh", "cap.stl", "tp.stl", pose.multmatrix_rows(), (0, 0), 10.0
    )
    assert 'import("cap.stl")' in source
    assert "multmatrix(" in source
    assert 'import("tp.stl")' in source
    assert "difference()" in source


def test_bore_scad_embeds_cylinder() -> None:
    source = build_scad("bore", "cap.stl", "unused", [[0]], (1.0, 2.0), 10.4)
    assert "cylinder(h = 40.0000, d = 10.4000" in source
    assert "translate([1.0000, 2.0000," in source


def test_check_wall_flags_and_passes() -> None:
    assert check_wall((0.0, 0.0), 5.0, 1.0) == []
    assert len(check_wall((8.0, 0.0), 5.0, 1.0)) == 1


def test_validate_binary_stl_counts_and_rejects() -> None:
    header = b"tp_keycap test".ljust(80, b"\0")
    count = 3
    body = bytes(50 * count)
    data = header + count.to_bytes(4, "little") + body
    assert validate_binary_stl(data) == count
    with pytest.raises(Exception, match="!="):
        validate_binary_stl(data + b"\0")


def test_rotation_matrices_are_right_handed() -> None:
    got = mat_vec(rot_z(90.0), (1.0, 0.0, 0.0))
    assert got == pytest.approx((0.0, 1.0, 0.0))
    got = mat_vec(rot_x(90.0), (0.0, 1.0, 0.0))
    assert got == pytest.approx((0.0, 0.0, 1.0))
    identity = mat_mul(rot_z(30.0), rot_z(-30.0))
    assert identity[0] == pytest.approx((1.0, 0.0, 0.0))
    assert identity[2] == pytest.approx((0.0, 0.0, 1.0))
