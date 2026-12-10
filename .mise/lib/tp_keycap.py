#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = []
# [tool.ruff]
# line-length = 80
# [tool.ruff.lint]
# select = ["E", "F", "W", "I", "D"]
# ignore = ["D203", "D213", "D400", "D415"]
# [tool.ruff.lint.isort]
# combine-as-imports = true
# [tool.ruff.format]
# quote-style = "double"
# indent-style = "space"
# ///
"""Cut TrackPoint clearance into the marked keycaps of a built PCB.

The task reads footprint poses from a built board, finds every keycap
whose 3D model path contains ``trackpoint_keycap_``, and subtracts the
TrackPoint cap solid from each of them with OpenSCAD. It writes an STL
per key plus a manifest with hashes and supplier values.

Mode ``bore`` cuts a vertical cylinder at the TrackPoint axis instead.
The pilot showed the axis lands outside the neighboring caps, so the
default is the mesh cut.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

# ISO date of the last fetch of the supplier values below.
SUPPLIER_FETCHED = "2026-12-10"

SUPPLIERS: dict[str, dict[str, Any]] = {
    "jlcpcb": {
        "label": "JLCPCB MJF PA12 (jlc3dp.com)",
        "tolerance_small": 0.3,
        "tolerance_large_pct": 0.4,
        "tolerance_switch_mm": 100.0,
        "min_wall": 1.0,
        "assembly_clearance": [0.2, 0.4],
        "sources": [
            "https://jlc3dp.com/help/article/pa12-hp-nylon",
            "https://jlc3dp.com/help/article/multi-jet-fusion",
        ],
    },
    "pcbway": {
        "label": "PCBWay SLS PA12 (pcbway.com)",
        "tolerance_small": 0.25,
        "tolerance_mid": 0.3,
        "tolerance_switch_mm": 100.0,
        "tolerance_mid_switch_mm": 200.0,
        "min_wall": 1.0,
        "assembly_clearance": None,
        "sources": [
            "https://www.pcbway.com/rapid-prototyping/3d-printing/"
            "3d-printing-SLS.html",
        ],
    },
}

DEFAULT_TP_DIAMETER = 9.5  # Kim gen_mbk.scad tp_diameter.
CAP_RIM_HALF_Y = 8.23  # MBK 1u mesh half width, for the rim wall check.


class TpKeycapError(RuntimeError):
    """Fatal task error with a stable message."""


Mat3 = tuple[tuple[float, ...], ...]
Vec3 = tuple[float, float, float]


def deg2rad(deg: float) -> float:
    return deg * math.pi / 180.0


def rot_z(deg: float) -> Mat3:
    """Return a rotation about Z for degrees (CCW, right-handed)."""
    c = math.cos(deg2rad(deg))
    s = math.sin(deg2rad(deg))
    return ((c, -s, 0.0), (s, c, 0.0), (0.0, 0.0, 1.0))


def rot_y(deg: float) -> Mat3:
    c = math.cos(deg2rad(deg))
    s = math.sin(deg2rad(deg))
    return ((c, 0.0, s), (0.0, 1.0, 0.0), (-s, 0.0, c))


def rot_x(deg: float) -> Mat3:
    c = math.cos(deg2rad(deg))
    s = math.sin(deg2rad(deg))
    return ((1.0, 0.0, 0.0), (0.0, c, -s), (0.0, s, c))


def mat_mul(a: Mat3, b: Mat3) -> Mat3:
    return tuple(
        tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3))
        for i in range(3)
    )


def mat_vec(m: Mat3, v: Vec3) -> Vec3:
    return (
        m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
        m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
        m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2],
    )


def transpose(m: Mat3) -> Mat3:
    return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))


@dataclass
class Pose:
    """Rigid pose: 3D translation plus rotation.

    The frame has z up, with its origin on the board top copper
    surface for footprints, and on the model origin for models.
    """

    x: float
    y: float
    z: float = 0.0
    rot: Mat3 = field(default_factory=lambda: rot_z(0.0))

    def apply(self, p: Vec3) -> Vec3:
        r = mat_vec(self.rot, p)
        return (self.x + r[0], self.y + r[1], self.z + r[2])

    def inverse(self) -> Pose:
        inv = transpose(self.rot)
        t = mat_vec(inv, (-self.x, -self.y, -self.z))
        return Pose(t[0], t[1], t[2], inv)

    def compose(self, inner: Pose) -> Pose:
        """Return self * inner: apply inner first, then self."""
        q = mat_mul(self.rot, inner.rot)
        t = self.apply((inner.x, inner.y, inner.z))
        return Pose(t[0], t[1], t[2], q)

    def multmatrix_rows(self) -> list[list[float]]:
        """Return a 3x4 OpenSCAD multmatrix of the pose.

        OpenSCAD transforms mesh vertices given in this pose's local
        frame into the parent frame with these rows. Callers pass the
        composed pose that maps mesh coordinates to the target frame.
        """
        t = [self.x, self.y, self.z]
        return [
            [
                self.rot[i][0],
                self.rot[i][1],
                self.rot[i][2],
                t[i],
            ]
            for i in range(3)
        ]


Vec2 = tuple[float, float]


def footprint_pose(at_xy: Vec2, at_rot: float, layer: str) -> Pose:
    """Map a footprint placement to a board-frame pose.

    KiCad stores the rotation of a B.Cu footprint as seen from the
    back, so the board-frame yaw is negated there. The 3D model of a
    B.Cu footprint is mirrored into board space by a 180 degree flip
    about X (y and z negate). That flip is part of the rotation.
    """
    if layer == "F.Cu":
        return Pose(at_xy[0], at_xy[1], rot=rot_z(at_rot))
    if layer != "B.Cu":
        raise TpKeycapError(f"unsupported layer {layer!r}")
    return Pose(at_xy[0], at_xy[1], rot=mat_mul(rot_z(-at_rot), rot_x(180.0)))


def model_pose(rotate_xyz: Vec3, offset_xyz: Vec3) -> Pose:
    """KiCad 3D model transform as a pose in footprint coordinates.

    KiCad applies the model rotation (order X, then Y, then Z) and
    then the offset. The board frame uses the negated angles.
    """
    rx, ry, rz = rotate_xyz
    q = mat_mul(rot_z(-rz), mat_mul(rot_y(-ry), rot_x(-rx)))
    return Pose(offset_xyz[0], offset_xyz[1], offset_xyz[2], q)


def _key_of(node: Any) -> str | None:
    if isinstance(node, list) and node and isinstance(node[0], str):
        return node[0]
    return None


def _find(node: Any, key: str) -> list[Any]:
    if not isinstance(node, list):
        return []
    return [child for child in node[1:] if _key_of(child) == key]


def _first(node: Any, key: str) -> Any | None:
    found = _find(node, key)
    return found[0] if found else None


def _req(node: Any, key: str) -> Any:
    found = _first(node, key)
    if found is None:
        raise TpKeycapError(f"{key} element missing")
    return found


def _unquote(value: Any) -> str:
    if isinstance(value, str):
        return value.strip('"')
    return str(value)


def _xyz(node: Any) -> Vec3:
    vec = _req(node, "xyz")
    return (float(vec[1]), float(vec[2]), float(vec[3]))


@dataclass
class KeycapTarget:
    """One keycap the task must cut."""

    ref: str
    footprint: str
    stl_in: str  # Mesh path recorded on the footprint.
    pose: Pose  # Cap pose in board frame.
    bore_center: Vec2  # TrackPoint axis point in cap coordinates.
    model_rotate: Vec3
    model_offset: Vec3


@dataclass
class BoardInfo:
    """Cut targets plus the TrackPoint cap model of the board."""

    tp_ref: str
    tp_cap_stl: str  # TrackPoint cap mesh path in board coordinates.
    tp_cap_pose: Pose
    targets: list[KeycapTarget]


def _read_models(fp: Any) -> list[dict[str, Any]]:
    models = []
    for model in _find(fp, "model"):
        offset_node = _first(model, "offset")
        rotate_node = _first(model, "rotate")
        models.append(
            {
                "path": _unquote(model[1]),
                "rotate": _xyz(rotate_node) if rotate_node else (0.0, 0.0, 0.0),
                "offset": _xyz(offset_node) if offset_node else (0.0, 0.0, 0.0),
            }
        )
    return models


def _props(fp: Any) -> dict[str, str]:
    return {
        _unquote(p[1]): _unquote(p[2])
        for p in _find(fp, "property")
        if len(p) >= 3
    }


def _at(fp: Any) -> tuple[Vec2, float]:
    at = _req(fp, "at")
    return (float(at[1]), float(at[2])), float(at[3])


def read_board(pcb: Path, tp_ref: str | None = None) -> BoardInfo:
    """Collect cut targets and the TrackPoint cap model.

    A footprint is a cut target when its 3D model path contains
    ``trackpoint_keycap_``. The TrackPoint mount supplies the cap
    solid to subtract and the bore axis.
    """
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from sexpr import parse_sexpr  # ty: ignore[import-not-found]

    root = parse_sexpr(pcb.read_text(encoding="utf-8"))
    footprints = _find(root, "footprint")
    if not footprints:
        raise TpKeycapError(f"no footprints in {pcb}")

    tp_fp = None
    for fp in footprints:
        ref = _props(fp).get("Reference", "")
        name = _unquote(fp[1])
        if ref == (tp_ref or "") or (
            tp_ref is None and "trackpoint" in name.lower()
        ):
            tp_fp = fp
            break
    if tp_fp is None:
        raise TpKeycapError(
            f"TrackPoint mount {tp_ref or '(auto)'} not found in {pcb}"
        )

    tp_props = _props(tp_fp)
    actual_tp_ref = tp_props.get("Reference", "?")

    def cap_pose(fp: Any, model: dict[str, Any]) -> Pose:
        xy, rot = _at(fp)
        layer = _unquote(_req(fp, "layer")[1])
        return footprint_pose(xy, rot, layer).compose(
            model_pose(model["rotate"], model["offset"])
        )

    tp_caps = [m for m in _read_models(tp_fp) if "trackpoint_cap" in m["path"]]
    if not tp_caps:
        raise TpKeycapError(f"no trackpoint_cap model on {actual_tp_ref}")
    tp_cap = tp_caps[0]

    targets: list[KeycapTarget] = []
    for fp in footprints:
        caps = [
            m for m in _read_models(fp) if "trackpoint_keycap_" in m["path"]
        ]
        if not caps:
            continue
        model = caps[0]
        pose = cap_pose(fp, model)
        tp_axis_board = cap_pose(tp_fp, tp_cap).apply((0.0, 0.0, 0.0))
        axis_cap = pose.inverse().apply(tp_axis_board)
        targets.append(
            KeycapTarget(
                ref=_props(fp).get("Reference", "?"),
                footprint=_unquote(fp[1]),
                stl_in=model["path"],
                pose=pose,
                bore_center=(axis_cap[0], axis_cap[1]),
                model_rotate=model["rotate"],
                model_offset=model["offset"],
            )
        )
    if not targets:
        raise TpKeycapError("no trackpoint_keycap_ models on the board")
    return BoardInfo(
        tp_ref=actual_tp_ref,
        tp_cap_stl=tp_cap["path"],
        tp_cap_pose=cap_pose(tp_fp, tp_cap),
        targets=targets,
    )


def default_clearance(supplier: str) -> float:
    """Start from two times the small-part tolerance of the supplier."""
    return round(2.0 * float(SUPPLIERS[supplier]["tolerance_small"]), 3)


def build_scad(
    mode: str,
    cap_stl: str,
    tp_stl: str,
    tp_rows: list[list[float]],
    bore_xy: Vec2,
    bore_d: float,
    z_min: float = -20.0,
    z_max: float = 20.0,
) -> str:
    """Return the OpenSCAD source that cuts the cap.

    Mode ``mesh`` subtracts the TrackPoint cap solid, transformed from
    board coordinates into the cap frame. Mode ``bore`` subtracts a
    vertical cylinder at the given cap coordinates.
    """
    if mode == "mesh":
        rows = ", ".join(
            "[" + ", ".join(f"{v:.6f}" for v in row) + "]" for row in tp_rows
        )
        cutter = f'multmatrix([{rows}]) import("{tp_stl}");'
    else:
        x, y = bore_xy
        cutter = (
            f"translate([{x:.4f}, {y:.4f}, {z_min:.4f}])\n"
            f"    cylinder(h = {z_max - z_min:.4f}, d = {bore_d:.4f}, "
            "$fn = 128);"
        )
    return f'difference() {{\n  import("{cap_stl}");\n  {cutter}\n}}\n'


def resolve_mesh(path_str: str, refresh: bool = False) -> Path:
    """Return a mesh OpenSCAD can read, converting STEP to STL.

    A .step source converts to a binary STL next to it, once. With
    ``refresh`` an existing conversion is replaced.
    """
    path = Path(path_str)
    if not path.exists():
        raise TpKeycapError(f"cap mesh not found: {path}")
    if path.suffix.lower() != ".step":
        return path
    stl = path.with_suffix(".stl")
    if stl.exists() and not refresh:
        return stl
    proc = subprocess.run(
        [
            "uv",
            "run",
            "--no-project",
            "--with",
            "cadquery",
            "--python",
            "3.12",
            "python",
            "-c",
            "import cadquery as cq, sys; "
            "cq.importers.importStep(sys.argv[1])"
            ".val().exportStl(sys.argv[2]);",
            str(path),
            str(stl),
        ],
        capture_output=True,
        text=True,
        timeout=600,
        check=False,
    )
    if proc.returncode != 0 or not stl.exists():
        raise TpKeycapError(
            f"STEP conversion failed ({proc.returncode}): "
            f"{proc.stderr.strip()[-400:]}"
        )
    return stl


def render(scad_source: str, openscad: str, out_stl: Path) -> int:
    """Render the source to a binary STL in a scratch directory."""
    with tempfile.TemporaryDirectory(prefix="tp_keycap_") as tmp:
        scad_file = Path(tmp) / "cut.scad"
        stl_file = Path(tmp) / "cut.stl"
        scad_file.write_text(scad_source, encoding="utf-8")
        proc = subprocess.run(
            [
                openscad,
                "--export-format",
                "binstl",
                "-o",
                str(stl_file),
                str(scad_file),
            ],
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        if proc.returncode != 0 or not stl_file.exists():
            raise TpKeycapError(
                f"openscad failed ({proc.returncode}): "
                f"{proc.stderr.strip()[-400:]}"
            )
        data = stl_file.read_bytes()
        triangles = validate_binary_stl(data)
        out_stl.parent.mkdir(parents=True, exist_ok=True)
        out_stl.write_bytes(data)
        return triangles


def validate_binary_stl(data: bytes) -> int:
    """Return the triangle count of a binary STL, or raise.

    The count in the header must match the remaining byte count.
    """
    if len(data) < 84:
        raise TpKeycapError("binary STL is shorter than 84 bytes")
    count = int.from_bytes(data[80:84], "little")
    expected = 84 + 50 * count
    if len(data) != expected:
        raise TpKeycapError(
            f"binary STL size {len(data)} != {expected} for {count} triangles"
        )
    return count


def check_wall(bore_xy: Vec2, bore_d: float, min_wall: float) -> list[str]:
    """Warn when the bore could breach the cap rim."""
    x, y = bore_xy
    rim = CAP_RIM_HALF_Y - (math.hypot(x, y) + bore_d / 2.0)
    if rim >= min_wall:
        return []
    return [
        f"bore rim wall {rim:.2f} mm < min wall {min_wall:.2f} mm "
        f"for bore at ({x:.2f}, {y:.2f})"
    ]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def write_manifest(
    out_dir: Path,
    supplier: str,
    mode: str,
    clearance: float,
    min_wall: float,
    board: dict[str, Any],
    board_info: BoardInfo,
    stls: dict[str, Path],
    warnings: list[str],
) -> Path:
    bore_d = float(board.get("tp_diameter", DEFAULT_TP_DIAMETER)) + (
        2.0 * clearance
    )
    manifest = {
        "supplier": SUPPLIERS[supplier],
        "supplier_fetched": SUPPLIER_FETCHED,
        "mode": mode,
        "trackpoint_ref": board_info.tp_ref,
        "trackpoint_cap_stl": board_info.tp_cap_stl,
        "clearance_mm": clearance,
        "min_wall_mm": min_wall,
        "board_overrides": board,
        "warnings": warnings,
        "caps": [
            {
                "ref": t.ref,
                "footprint": t.footprint,
                "stl_in": t.stl_in,
                "stl_out": stls[t.ref].name,
                "bore_center_cap_xy": [
                    round(t.bore_center[0], 4),
                    round(t.bore_center[1], 4),
                ],
                "bore_diameter_mm": round(bore_d, 4),
                "model_rotate_xyz": list(t.model_rotate),
                "model_offset_xyz": list(t.model_offset),
                "sha256": sha256_file(stls[t.ref]),
            }
            for t in board_info.targets
        ],
    }
    path = out_dir / "manifest.json"
    path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def resolve_board_overrides(board_path: Path | None) -> dict[str, Any]:
    if board_path is None:
        return {}
    try:
        data = json.loads(board_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise TpKeycapError(f"invalid JSON in {board_path}") from err
    if not isinstance(data, dict):
        raise TpKeycapError(f"{board_path} must hold a JSON object")
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Cut TrackPoint clearance into marked keycaps."
    )
    parser.add_argument("pcb", type=Path, help="built .kicad_pcb input")
    parser.add_argument(
        "--mode",
        choices=("mesh", "bore"),
        default="mesh",
        help="mesh subtracts the TP cap solid; bore cuts a cylinder",
    )
    parser.add_argument(
        "--supplier", choices=sorted(SUPPLIERS), default="jlcpcb"
    )
    parser.add_argument(
        "--clearance",
        type=float,
        default=None,
        help="radial assembly clearance in mm (default: 2x tolerance)",
    )
    parser.add_argument("--min-wall", type=float, default=1.0)
    parser.add_argument(
        "--board",
        type=Path,
        default=None,
        help="JSON board file with overrides (tp_diameter, tp_ref)",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--openscad", default="openscad")
    parser.add_argument("--tp-ref", default=None)
    parser.add_argument(
        "--refresh-conversions",
        action="store_true",
        help="reconvert cached STEP to STL files",
    )
    args = parser.parse_args(argv)

    if shutil.which(args.openscad) is None and not Path(args.openscad).exists():
        raise TpKeycapError(f"openscad not found: {args.openscad}")

    board = resolve_board_overrides(args.board)
    clearance = args.clearance
    if clearance is None:
        clearance = float(
            board.get("clearance", default_clearance(args.supplier))
        )
    tp_diameter = float(board.get("tp_diameter", DEFAULT_TP_DIAMETER))
    tp_ref = args.tp_ref or board.get("tp_ref")
    bore_d = tp_diameter + 2.0 * clearance

    board_info = read_board(args.pcb, tp_ref=tp_ref)
    tp_stl = str(
        resolve_mesh(
            os.path.expandvars(board_info.tp_cap_stl),
            refresh=args.refresh_conversions,
        ).resolve()
    )
    warnings: list[str] = []
    stls: dict[str, Path] = {}
    for t in board_info.targets:
        mesh = resolve_mesh(
            os.path.expandvars(t.stl_in), refresh=args.refresh_conversions
        )
        warnings.extend(check_wall(t.bore_center, bore_d, args.min_wall))
        source = build_scad(
            args.mode,
            str(mesh.resolve()),
            tp_stl,
            t.pose.inverse().compose(board_info.tp_cap_pose).multmatrix_rows(),
            t.bore_center,
            bore_d,
        )
        out = args.out / f"tp_keycap_{t.ref}.stl"
        triangles = render(source, args.openscad, out)
        stls[t.ref] = out
        print(
            f"wrote {out} ({triangles} triangles, mode {args.mode}, "
            f"axis at {t.bore_center[0]:.2f},{t.bore_center[1]:.2f})"
        )
    manifest = write_manifest(
        args.out,
        args.supplier,
        args.mode,
        clearance,
        args.min_wall,
        board,
        board_info,
        stls,
        warnings,
    )
    if args.mode == "bore":
        for w in warnings:
            print(f"warning: {w}", file=sys.stderr)
    print(f"manifest: {manifest}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except TpKeycapError as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2) from None
