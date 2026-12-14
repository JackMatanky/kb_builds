#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.13"
# dependencies = [
#   "trimesh>=4", "manifold3d>=0.3", "numpy", "scipy>=1.14", "PyYAML>=6",
# ]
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
"""Cut TrackPoint clearance into neutral keycaps for a built PCB.

Check every compatible Choc switch against the swept envelope of the
TrackPoint cap and extension. Publish prototype STLs and a manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from os.path import relpath
from pathlib import Path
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


Vec2 = tuple[float, float]


def footprint_pose(
    at_xy: Vec2, at_rot: float, layer: str, separation: float
) -> Pose:
    """Map KiCad board coordinates to the STEP export frame."""
    rot = rot_z(at_rot)
    if layer == "F.Cu":
        z = separation / 2.0
    elif layer == "B.Cu":
        rot = mat_mul(rot, rot_x(180.0))
        z = -separation / 2.0
    else:
        raise TpKeycapError(f"unsupported layer {layer!r}")
    return Pose(at_xy[0], -at_xy[1], z, rot)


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
    """One Choc switch whose cap may need a cut."""

    ref: str
    pose: Pose  # Cap pose in board frame, origin at the cap underside.


@dataclass
class BoardInfo:
    """The TrackPoint mount pose plus every switch target."""

    tp_ref: str
    tp_pose: Pose
    targets: list[KeycapTarget]


def _read_models(fp: Any) -> list[dict[str, Any]]:
    models = []
    for model in _find(fp, "model"):
        offset_node = _first(model, "offset")
        rotate_node = _first(model, "rotate")
        scale_node = _first(model, "scale")
        models.append(
            {
                "path": _unquote(model[1]),
                "rotate": _xyz(rotate_node) if rotate_node else (0.0, 0.0, 0.0),
                "offset": _xyz(offset_node) if offset_node else (0.0, 0.0, 0.0),
                "scale": _xyz(scale_node) if scale_node else (1.0, 1.0, 1.0),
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
    return (float(at[1]), float(at[2])), float(at[3]) if len(at) > 3 else 0.0


def read_board(
    pcb: Path, tp_ref: str, separation: float, keycap_pose: Pose
) -> BoardInfo:
    """Read the TrackPoint mount and every compatible Choc switch pose."""
    from sexpr import parse_sexpr  # ty: ignore[import-not-found]

    root = parse_sexpr(pcb.read_text(encoding="utf-8"))
    footprints = _find(root, "footprint")
    mounts = [fp for fp in footprints if _props(fp).get("Reference") == tp_ref]
    if len(mounts) != 1 or "trackpoint_mount" not in _unquote(mounts[0][1]):
        raise TpKeycapError(f"expected one TrackPoint mount named {tp_ref}")

    def placement(fp: Any) -> Pose:
        xy, angle = _at(fp)
        layer = _unquote(_req(fp, "layer")[1])
        return footprint_pose(xy, angle, layer, separation)

    mount = mounts[0]
    caps = [m for m in _read_models(mount) if "trackpoint_cap" in m["path"]]
    if len(caps) != 1 or caps[0]["scale"] != (1.0, 1.0, 1.0):
        raise TpKeycapError(f"expected one unit-scale cap model on {tp_ref}")
    tp_pose = placement(mount).compose(
        model_pose(caps[0]["rotate"], caps[0]["offset"])
    )
    targets: list[KeycapTarget] = []
    refs: set[str] = set()
    for fp in footprints:
        if _unquote(fp[1]).split(":")[-1] != "switch_choc_v1_v2":
            continue
        ref = _props(fp).get("Reference", "")
        if not ref.isascii() or not ref.isalnum() or ref in refs:
            raise TpKeycapError(
                f"invalid or duplicate switch reference: {ref!r}"
            )
        refs.add(ref)
        targets.append(KeycapTarget(ref, placement(fp).compose(keycap_pose)))
    if not targets:
        raise TpKeycapError("no compatible Choc switches found")
    return BoardInfo(tp_ref, tp_pose, targets)


def radius_cutter(
    inverse: Pose, axis: Vec3, radius: float, z_bounds: tuple[float, float]
) -> tuple[tuple[float, float], float, float, float]:
    """Map the TrackPoint axis to the cap and span its full height."""
    if not math.isfinite(radius) or radius <= 0:
        raise TpKeycapError("cut radius must be positive and finite")
    local = inverse.apply(axis)
    return (local[0], local[1]), 2 * radius, z_bounds[0] - 1, z_bounds[1] + 1


def cut_cap(
    cap: Any,
    centers: list[tuple[float, float]],
    diameter: float,
    z_lo: float,
    z_hi: float,
    protected: list[tuple[Vec3, Vec3]] | None = None,
) -> Any | None:
    """Cut circular notches from the cap mesh with trimesh booleans.

    Returns ``None`` when no cylinder touches the cap. Raise when a cylinder
    reaches a protected volume, such as a switch stem support.
    """
    import trimesh  # ty: ignore[import-not-found]

    radius = diameter / 2.0
    mid_z = (z_lo + z_hi) / 2.0
    height = z_hi - z_lo
    cut_any = False

    for cx, cy in centers:
        cyl = trimesh.creation.cylinder(
            radius=radius, height=height, sections=64
        )
        cyl.apply_translation((cx, cy, mid_z))

        cyl_lo, cyl_hi = cyl.bounds
        cap_lo, cap_hi = cap.bounds
        if any(
            cyl_hi[i] <= cap_lo[i] or cyl_lo[i] >= cap_hi[i] for i in range(3)
        ):
            continue

        for plo, phi in protected or []:
            dx = max(plo[0] - cx, 0.0, cx - phi[0])
            dy = max(plo[1] - cy, 0.0, cy - phi[1])
            z_overlap = min(cyl_hi[2], phi[2]) > max(cyl_lo[2], plo[2])
            if math.hypot(dx, dy) < radius and z_overlap:
                raise TpKeycapError(
                    f"cutter reaches a protected volume near {plo}"
                )

        cut = cap.difference(cyl, engine="manifold")
        if cut is None or len(cut.faces) == 0:
            raise TpKeycapError("cutter removes the entire keycap")
        if cut.volume >= cap.volume - 1e-6:
            continue
        if not cut.is_volume or cut.body_count != 1:
            raise TpKeycapError("cut must leave one closed solid")
        cap = cut
        cut_any = True

    if not cut_any:
        return None
    return cap


def stl_mesh(path: Path) -> Any:
    """Load a binary STL and reject a malformed or empty file."""
    import trimesh  # ty: ignore[import-not-found]

    data = path.read_bytes()
    validate_binary_stl(data)
    mesh = trimesh.load_mesh(path, file_type="stl")
    if not mesh.is_volume or mesh.body_count != 1:
        raise TpKeycapError(
            f"mesh must be one closed positive-volume solid: {path}"
        )
    return mesh


def resolve_mesh(path: Path, converted: Path) -> Path:
    """Convert a STEP source to STL within the run's private directory."""
    if path.suffix.lower() == ".stl":
        return path
    if path.suffix.lower() not in {".step", ".stp"}:
        raise TpKeycapError(f"unsupported mesh source: {path}")
    if not converted.exists():
        subprocess.run(
            [
                "uv",
                "run",
                "--no-project",
                "--python",
                "3.12",
                "--with",
                "cadquery==2.8.0",
                "python",
                "-c",
                "import cadquery as c, sys; "
                "c.exporters.export(c.importers.importStep(sys.argv[1]), "
                "sys.argv[2], tolerance=0.01, angularTolerance=0.1)",
                str(path),
                str(converted),
            ],
            check=True,
            timeout=180,
        )
    return converted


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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    digest.update(path.read_bytes())
    return digest.hexdigest()


def number(value: Any, name: str, *, signed: bool = False) -> float:
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or (not signed and value < 0)
    ):
        raise TpKeycapError(f"invalid {name}: {value!r}")
    return float(value)


def vector(value: Any, name: str, *, signed: bool = False) -> Vec3:
    if not isinstance(value, list) or len(value) != 3:
        raise TpKeycapError(f"{name} must contain three numbers")
    return (
        number(value[0], name, signed=signed),
        number(value[1], name, signed=signed),
        number(value[2], name, signed=signed),
    )


def export_kicad_model(mesh: Any, path: Path) -> Path:
    """Write a VRML model in KiCad's 2.54 mm units."""
    vertices = "\n".join(
        " ".join(f"{float(value) / 2.54:.9g}" for value in vertex) + ","
        for vertex in mesh.vertices
    )
    faces = "\n".join(
        " ".join(str(int(index)) for index in face) + " -1,"
        for face in mesh.faces
    )
    model = path.with_suffix(".wrl")
    model.write_text(
        "#VRML V2.0 utf8\nShape {\n"
        " appearance Appearance {\n"
        "  material Material { diffuseColor 0.2 0.2 0.2 }\n }\n"
        " geometry IndexedFaceSet { solid TRUE\n"
        f"  coord Coordinate {{ point [\n{vertices}\n  ] }}\n"
        f"  coordIndex [\n{faces}\n  ]\n }}\n}}\n",
        encoding="utf-8",
    )
    return model


def generate(
    pcb: Path,
    spec: Path,
    out: Path,
    *,
    radius: float | None = None,
    tp_ref: str | None = None,
) -> Path:
    """Publish measured or radius-based prototype parts and a preview."""
    try:
        data = json.loads(spec.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise TpKeycapError(f"cannot read spec {spec}: {exc}") from exc
    if not isinstance(data, dict):
        raise TpKeycapError("spec must contain one JSON object")
    supplier = data["supplier"]
    if supplier not in SUPPLIERS:
        raise TpKeycapError(f"unknown supplier: {supplier}")
    if radius is None:
        clearance = vector(data["clearance_mm"], "clearance_mm")
        travel = number(data["key_travel_mm"], "key_travel_mm")
        deflection = number(data["tp_deflection_mm"], "tp_deflection_mm")
    else:
        clearance, travel, deflection = (1.0, 1.0, 1.0), 1.0, 1.0
    separation = number(data["copper_separation_mm"], "copper_separation_mm")
    wall = number(data["min_wall_mm"], "min_wall_mm")
    if min(*clearance, travel, deflection, separation, wall) <= 0:
        raise TpKeycapError(
            "clearance, motion, separation and wall must be positive"
        )
    protected = [
        (
            vector(box[0], "protected minimum", signed=True),
            vector(box[1], "protected maximum", signed=True),
        )
        for box in data["protected_boxes_mm"]
        if isinstance(box, list) and len(box) == 2
    ]
    if (
        not protected
        or len(protected) != len(data["protected_boxes_mm"])
        or any(
            any(a >= b for a, b in zip(lo, hi, strict=True))
            for lo, hi in protected
        )
    ):
        raise TpKeycapError(
            "provide valid boxes around the stem and its supports"
        )
    if tp_ref is not None:
        data["tp_ref"] = tp_ref
    if not isinstance(data["tp_ref"], str) or not data["tp_ref"]:
        raise TpKeycapError("tp_ref must identify the TrackPoint mount")
    parts = data.get("trackpoint_parts", {})
    if radius is None and (
        not isinstance(parts, dict) or not {"cap", "extension"} <= parts.keys()
    ):
        raise TpKeycapError(
            "spec must define TrackPoint cap and extension models"
        )
    cap_pose = model_pose(
        vector(data["keycap_rotation_deg"], "keycap rotation", signed=True),
        vector(data["keycap_offset_mm"], "keycap offset", signed=True),
    )
    if any(abs(cap_pose.rot[i][2]) > 1e-8 for i in (0, 1)):
        raise TpKeycapError("keycap travel must lie on the local Z axis")
    board = read_board(pcb, data["tp_ref"], separation, cap_pose)
    if out.exists() or out.is_symlink():
        raise TpKeycapError(
            f"output already exists: {out}; choose a new directory"
        )
    out.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        work = Path(tmp)
        stage = work / "output"
        stage.mkdir()
        meshes: dict[Path, Any] = {}
        sources: dict[str, str] = {}

        def load_mesh(source: str) -> Any:
            path = (spec.parent / source).resolve()
            if path not in meshes:
                digest = sha256_file(path)
                converted = work / f"{digest}.stl"
                meshes[path] = stl_mesh(resolve_mesh(path, converted))
                sources[str(path)] = digest
            return meshes[path]

        cap = load_mesh(data["uncut_keycap"])
        tp_parts = []
        for part in parts.values() if radius is None else ():
            transform = board.tp_pose.compose(
                model_pose(
                    vector(part["rotation_deg"], "part rotation", signed=True),
                    vector(part["offset_mm"], "part offset", signed=True),
                )
            )
            tp_parts.append(
                [
                    transform.apply((float(x), float(y), float(z)))
                    for x, y, z in load_mesh(part["model"]).vertices
                ]
            )

        tp_all_points = [p for points in tp_parts for p in points]

        cuts: dict[str, dict[str, str | float | list[Any]]] = {}
        axis = (board.tp_pose.x, board.tp_pose.y, board.tp_pose.z)
        for target in board.targets:
            inverse = target.pose.inverse()
            if radius is not None:
                center, diameter, z_lo, z_hi = radius_cutter(
                    inverse,
                    axis,
                    radius,
                    (float(cap.bounds[0][2]), float(cap.bounds[1][2])),
                )
            else:
                local_points = [inverse.apply(p) for p in tp_all_points]
                zs = [p[2] for p in local_points]
                center = inverse.apply(axis)[:2]
                reach = max(
                    math.hypot(p[0] - center[0], p[1] - center[1])
                    for p in local_points
                )
                diameter = 2 * reach + sum(clearance[:2]) + 2 * deflection
                z_lo = min(zs) - clearance[2] - deflection
                z_hi = max(zs) + clearance[2] + deflection + travel
            try:
                cut = cut_cap(cap, [center], diameter, z_lo, z_hi, protected)
            except TpKeycapError as exc:
                raise TpKeycapError(f"{target.ref}: {exc}") from exc
            if cut is None:
                continue
            stl = stage / f"tp_keycap_{target.ref}.stl"
            cut.export(stl)
            checked = stl_mesh(stl)
            model = export_kicad_model(cut, stage / f"tp_keycap_{target.ref}")
            cuts[target.ref] = {
                "file": stl.name,
                "kicad_model": model.name,
                "removed_volume_mm3": float(cap.volume - checked.volume),
                "cutter_center_mm": list(center),
                "cutter_diameter_mm": diameter,
                "cutter_z_lo_mm": z_lo,
                "cutter_z_hi_mm": z_hi,
            }

        manifest = {
            "status": "prototype_only",
            "supplier_reference": SUPPLIERS[supplier],
            "supplier_reference_date": SUPPLIER_FETCHED,
            "manual_checks": [
                f"Check wall thickness against {wall:g} mm.",
                "Test full key and TrackPoint movement on a physical sample.",
            ],
            "pcb_sha256": sha256_file(pcb),
            "spec_sha256": sha256_file(spec),
            "sources": sources,
            "inputs": data,
            "checked_refs": [target.ref for target in board.targets],
            "cuts": cuts,
        }
        if cuts:
            prefix = Path(relpath(out, pcb.parent))
            models = {
                ref: (prefix / str(cut["kicad_model"])).as_posix()
                for ref, cut in cuts.items()
            }
            pcb.write_text(
                make_preview(
                    pcb.read_text(encoding="utf-8"),
                    models,
                    vector(
                        data["keycap_rotation_deg"],
                        "keycap rotation",
                        signed=True,
                    ),
                    vector(
                        data["keycap_offset_mm"],
                        "keycap offset",
                        signed=True,
                    ),
                ),
                encoding="utf-8",
            )
        manifest["pcb_sha256"] = sha256_file(pcb)
        (stage / "manifest.json").write_text(
            json.dumps(manifest, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        if out.exists() or out.is_symlink():
            raise TpKeycapError(f"output already exists: {out}")
        stage.rename(out)
    return out / "manifest.json"


def _child_spans(source: str):
    """Yield immediate child lists without changing the source text."""
    from sexpr import TOKEN  # ty: ignore[import-not-found]

    depth = start = 0
    for token in TOKEN.finditer(source):
        if token.group(1) == "(":
            if depth == 1:
                start = token.start(1)
            depth += 1
        elif token.group(1) == ")":
            depth -= 1
            if depth == 1:
                yield start, token.end(1)


def make_preview(
    pcb_text: str,
    models: dict[str, str],
    rotate: Vec3,
    offset: Vec3,
) -> str:
    from sexpr import parse_sexpr  # ty: ignore[import-not-found]

    edits: list[tuple[int, int, str]] = []
    found: set[str] = set()
    for start, end in _child_spans(pcb_text):
        block = pcb_text[start:end]
        if not re.match(r"\(\s*footprint\b", block):
            continue
        ref = None
        caps: list[tuple[int, int]] = []
        for left, right in _child_spans(block):
            child = block[left:right]
            if not re.match(r"\(\s*(property|model)\b", child):
                continue
            node = parse_sexpr(child)
            if node[:2] == ["property", '"Reference"']:
                ref = node[2].strip('"')
            if node[0] == "model" and "keycap" in Path(node[1].strip('"')).name:
                caps.append((left, right))
        if ref not in models:
            continue
        if ref in found or len(caps) != 1:
            raise TpKeycapError(f"{ref}: expected exactly one keycap model")
        left, right = caps[0]
        path = json.dumps(f"${{KIPRJMOD}}/{models[ref]}", ensure_ascii=False)
        xyz_offset = " ".join(map(str, offset))
        xyz_rotate = " ".join(map(str, rotate))
        entry = (
            f"(model {path} (offset (xyz {xyz_offset})) "
            f"(scale (xyz 1 1 1)) (rotate (xyz {xyz_rotate})))"
        )
        edits.append((start + left, start + right, entry))
        found.add(ref)
    missing = sorted(models.keys() - found)
    if missing:
        raise TpKeycapError(f"preview refs not found: {', '.join(missing)}")
    out: list[str] = []
    cursor = 0
    for start, end, entry in edits:
        out.extend((pcb_text[cursor:start], entry))
        cursor = end
    out.append(pcb_text[cursor:])
    return "".join(out)


def resolved_cap_radius(output: Path) -> float | None:
    """Read the selected TrackPoint radius from Ergogen debug output."""
    import yaml  # ty: ignore[import-not-found]

    canonical = yaml.safe_load((output / "source/canonical.yaml").read_text())
    settings = canonical.get("settings", {}).get("trackpoint", {})
    if not isinstance(settings, dict) or "tp_cap_cutout_r" not in settings:
        return None
    units = yaml.safe_load((output / "points/units.yaml").read_text())
    value = units.get("tp_cap_cutout_r")
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TpKeycapError("tp_cap_cutout_r must be a number")
    if not math.isfinite(value) or value <= 0:
        raise TpKeycapError("tp_cap_cutout_r must be positive and finite")
    return float(value)


TP_REF = "TP1"
RADIAL_ALLOWANCE_MM = 1.10
DEFAULT_PROFILE = (
    Path(__file__).resolve().parents[2]
    / "kb_jacked_rufous/ergogen/tp_keycap/mbk.json"
)


def generate_from_build(pcb: Path, build: Path) -> Path | None:
    """Publish preview parts when the resolved board selects a cap size."""
    radius = resolved_cap_radius(build)
    if radius is None:
        return None
    ref = TP_REF
    if pcb.is_dir():
        from sexpr import parse_sexpr  # ty: ignore[import-not-found]

        matches = []
        for candidate in pcb.glob("*.kicad_pcb"):
            root = parse_sexpr(candidate.read_text(encoding="utf-8"))
            if any(
                _props(fp).get("Reference") == ref
                and "trackpoint_mount" in _unquote(fp[1])
                for fp in _find(root, "footprint")
            ):
                matches.append(candidate)
        if len(matches) != 1:
            raise TpKeycapError(f"expected one PCB containing {ref}")
        pcb = matches[0]
    return generate(
        pcb,
        DEFAULT_PROFILE,
        build / "models",
        radius=radius + RADIAL_ALLOWANCE_MM,
        tp_ref=ref,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cut TrackPoint clearance.")
    parser.add_argument("pcb", type=Path, help="built KiCad PCB")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--build", type=Path, help="Ergogen debug output")
    mode.add_argument("--spec", type=Path, help="measured JSON inputs")
    parser.add_argument(
        "--out", type=Path, help="new directory for the results"
    )
    args = parser.parse_args(argv)
    if args.build and args.out:
        parser.error("--out is only available with --spec")
    try:
        out = args.out or args.pcb.parent / "tp_keycaps"
        if args.build:
            generate_from_build(args.pcb, args.build)
        else:
            print(generate(args.pcb, args.spec, out))
    except (
        TpKeycapError,
        ValueError,
        OSError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
