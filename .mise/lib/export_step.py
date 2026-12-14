"""Export STEP files inside a private build directory."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from tp_keycap import model_pose, read_board, sha256_file

MACRO = Path(__file__).with_name("freecad_keycaps.FCMacro")
MAC_APP = Path("/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd")


def freecad(job, path, log):
    executable = os.environ.get("FREECAD_CMD", "freecadcmd")
    if "FREECAD_CMD" not in os.environ and MAC_APP.is_file():
        executable = str(MAC_APP)
    result = path.with_name("result.json")
    result.unlink(missing_ok=True)
    path.write_text(json.dumps(job))
    env = dict(os.environ, KB_FREECAD_JOB=str(path))
    with log.open("ab") as stream:
        status = subprocess.run(
            [executable, str(MACRO)],
            env=env,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=False,
        )
    # FreeCAD can return zero even when a macro raises an exception.
    if status.returncode or not result.is_file():
        raise ValueError(f"FreeCAD {job['operation']} failed")
    try:
        return json.loads(result.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("invalid FreeCAD result") from exc


def prepare(pcb, manifest, directory, job, log):
    inputs = manifest["inputs"]
    mesh, digest = next(iter(manifest["sources"].items()))
    source = Path(mesh)
    if source.name != Path(inputs["uncut_keycap"]).name:
        raise ValueError("manifest does not identify one neutral keycap mesh")
    if len(manifest["sources"]) != 1 or sha256_file(source) != digest:
        raise ValueError("neutral keycap mesh does not match manifest")
    board = read_board(
        pcb,
        inputs["tp_ref"],
        inputs["copper_separation_mm"],
        model_pose(inputs["keycap_rotation_deg"], inputs["keycap_offset_mm"]),
    )
    poses = {target.ref: target.pose for target in board.targets}
    cuts = manifest["cuts"]
    for ref, cut in cuts.items():
        wrl = f"tp_keycap_{ref}.wrl"
        if ref not in poses or cut["kicad_model"] != wrl:
            raise ValueError(f"invalid keycap manifest entry: {ref}")
        if not (directory / wrl).is_file():
            raise ValueError(f"missing preview model: {wrl}")
    models = freecad(
        {
            "operation": "cut",
            "source": mesh,
            "cuts": cuts,
            "directory": str(directory),
            "protected": inputs["protected_boxes_mm"],
        },
        job,
        log,
    )
    for ref, model in models.items():
        pose = poses[ref]
        cut = cuts[ref]
        x, y = cut["cutter_center_mm"]
        model["axis"] = pose.apply((x, y, 0))[:2]
        model["centroid"] = pose.apply(tuple(model["centroid"]))[:2]
    if models.keys() != cuts.keys():
        raise ValueError("FreeCAD did not export every keycap")
    return models


def export(directory: Path):
    directory = directory.resolve()
    env = dict(os.environ)
    if models_dir := env.get("KB_3DMODEL_DIR"):
        env["KB_3DMODEL_DIR"] = str(Path(models_dir).resolve())
    caps = directory / "models"
    manifest_path = caps / "manifest.json"
    if caps.exists() and not manifest_path.is_file():
        raise ValueError("missing keycap manifest")
    try:
        manifest = (
            json.loads(manifest_path.read_text()) if caps.exists() else None
        )
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("invalid keycap manifest") from exc
    boards = sorted((directory / "pcbs").glob("*.kicad_pcb"))
    if not boards:
        raise ValueError("no built PCB to export")
    cut_board = None
    if manifest is not None:
        digest = manifest["pcb_sha256"]
        matches = [p for p in boards if sha256_file(p) == digest]
        if len(matches) != 1:
            raise ValueError("keycap manifest does not match one built PCB")
        if manifest["cuts"]:
            cut_board = matches[0]
    caps.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        job = Path(tmp) / "job.json"
        for pcb in boards:
            output = caps / pcb.with_suffix(".step").name
            log = output.with_suffix(".step.log")
            try:
                options = []
                models = {}
                if pcb == cut_board:
                    models = prepare(pcb, manifest, caps, job, log)
                    options = ["--subst-models"]
                with log.open("ab") as stream:
                    subprocess.run(
                        [
                            "kicad-cli",
                            "pcb",
                            "export",
                            "step",
                            *options,
                            "-o",
                            str(output),
                            str(pcb),
                        ],
                        stdout=stream,
                        stderr=subprocess.STDOUT,
                        check=True,
                        env=env,
                    )
                with output.open("rb") as stream:
                    if not stream.read(14).startswith(b"ISO-10303-21;"):
                        raise ValueError("KiCad did not write a STEP file")
                if pcb == cut_board:
                    freecad(
                        {
                            "operation": "verify",
                            "assembly": str(output),
                            "models": models,
                        },
                        job,
                        log,
                    )
            except (OSError, ValueError, subprocess.CalledProcessError):
                if log.is_file():
                    message = log.read_text(errors="replace")[-6000:]
                    print(message, file=sys.stderr)
                raise


def main():
    try:
        export(Path(sys.argv[1]))
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        StopIteration,
        subprocess.CalledProcessError,
    ) as exc:
        print(f"STEP export failed: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
