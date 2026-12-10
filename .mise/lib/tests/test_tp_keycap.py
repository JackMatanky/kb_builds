"""Unit tests for tp_keycap pose math and validation helpers."""

import pytest  # ty: ignore[import-not-found]
from tp_keycap import (
    Pose,
    cut_cap,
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


def test_model_pose_applies_offset_after_rotation() -> None:
    pose = model_pose((0.0, 0.0, 90.0), (5.0, 0.0, 1.0))
    got = pose.apply((1.0, 0.0, 0.0))
    # Rotation first (z -90 maps x to -y), then the offset.
    assert got == pytest.approx((5.0, -1.0, 1.0))


def test_front_footprint_pose_lifts_half_separation() -> None:
    pose = footprint_pose((10.0, 20.0), 90.0, "F.Cu", 3.2)
    got = pose.apply((1.0, 2.0, 3.0))
    assert got[2] == pytest.approx(3.2 / 2.0 + 3.0)


def test_back_side_flip_negates_y_and_z() -> None:
    pose = footprint_pose((10.0, 20.0), 0.0, "B.Cu", 3.2)
    got = pose.apply((1.0, 2.0, 3.0))
    assert got == pytest.approx((11.0, -22.0, -3.0 - 3.2 / 2.0))


def test_footprint_pose_rejects_unknown_layer() -> None:
    with pytest.raises(Exception, match="layer"):
        footprint_pose((0.0, 0.0), 0.0, "Cu", 1.6)


def test_cut_cap_subtracts_cylinder_and_rejects_bad_cuts() -> None:
    import trimesh  # ty: ignore[import-not-found]

    cap = trimesh.creation.box(extents=[20, 20, 4])
    # A cutter far from the cap leaves it unchanged.
    away = [(50.0, 50.0)]
    assert cut_cap(cap, away, diameter=4.0, z_lo=-2, z_hi=2) is None
    # A cutter that reaches a protected volume raises.
    with pytest.raises(Exception, match="protected"):
        cut_cap(
            cap,
            [(0.0, 0.0)],
            diameter=8.0,
            z_lo=-2,
            z_hi=2,
            protected=[((-2, -2, -2), (2, 2, 2))],
        )
    cut = cut_cap(cap, [(0.0, 0.0)], diameter=8.0, z_lo=-2, z_hi=2)
    assert cut is not None
    assert cut.volume < cap.volume
    assert cut.is_volume and cut.body_count == 1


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
