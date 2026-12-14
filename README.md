# Keyboard Builds

Source for my custom keyboards, designed with
[Ergogen](https://ergogen.cache.works/) 4.3.0. Each board is an Ergogen config
plus its own footprints. Ergogen turns it into a KiCad PCB, switch plate, and
case outlines.

## Boards

| Board              | Folder                   | What it is                                                                                                                                                                                                                                                                 |
| ------------------ | ------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Jacked Rufous      | `kb_jacked_rufous/`      | "A Rufous style keyboard, on steroids". Choc v1 switches, a TrackPoint with its own reset switch, an FFC connector, a roller encoder, a nice!view display, and a battery connector and power switch.                                                                       |
| Jacked Rufous Flex | `kb_jacked_rufous_flex/` | Flexible `1.2 mm` FR-4 tented prototypes of Jacked Rufous with serpentine PCB flex bridges (`outlines/flex_bridge.js`) and dual roller encoders. Active variant: `config_3i_sw.yaml`. Earlier variants live in `ergogen/versions/`: `config_3i.yaml` and `config_5i.yaml`. |
| Jacked Berryline   | `kb_jacked_berryline/`   | The same Rufous-style layout with a Seeed XIAO nRF52840 Plus, a nice!view display, a TrackPoint, and a battery connector and power switch. Two variants: `config_tp.yaml` and `config_tb.yaml`.                                                                            |
| SNAK               | `kb_snak/`               | "Sisyphus Needed a Keyboard". An older line of 28, 30 and 34 key boards for the nice!nano with a nice!view, and a XIAO version. Each size has its own folder.                                                                                                              |

Each board folder has its `ergogen/` input: the config (and, for some boards,
local footprints). The PCBs are generated from it, so they are not stored in the
repo.

## Footprints

The boards share footprints from two places:

- **`kb_footprints`** (my own, a separate repo next to this folder): the XIAO
  nRF52840 Plus MCU, the Molex TrackPoint FFC connector, the roller encoder, and
  the TrackPoint mount and reset footprints.
- **[ceoloide/ergogen-footprints](https://github.com/ceoloide/ergogen-footprints)**:
  switches, diodes, the nice!view display, the power switch and others, pinned
  to one commit.

A board config names a footprint with `kb_footprints/ergogen/<name>`, or with
the bare file name, or with `ceoloide/<name>`. No git submodules are needed.

## PCB face previews

Rufous, Rufous Flex, and both Berryline configs export `preview_front.svg` and
`preview_back.svg`. These files show component positions on each face in the
same board coordinates. The back preview does not flip the board. Reversible
footprints can appear on both faces. These previews do not show traces or
silkscreen.

From the `kb_builds` root, assemble a config and run Ergogen:

```sh
mise run assemble kb_jacked_rufous/ergogen/config.yaml out/rufous-input
mise exec -- ergogen out/rufous-input -o out/rufous-preview --clean --svg
```

Open the SVGs in `out/rufous-preview/outlines/`. In a nested worktree, add
`--footprints /path/to/kb_footprints` to the `assemble` command.

To check the connector contact geometry:

```sh
NODE_PATH="$(mise where http:ergogen)/node_modules" node --test tests/connector-outlines.test.cjs
```

## Building a board

```sh
mise install                                               # Ergogen, ceoloide footprints, node, uv
mise run build kb_jacked_rufous/ergogen/config.yaml out/rufous
```

That writes the Ergogen output tree to `out/rufous/`: `points/`,
`outlines/`, `cases/`, `source/`, `pcbs/` (one `.kicad_pcb` per board),
and `models/` when the build generates keycap models. `build`, `assemble`
and `gate` take the same flags:

| Flag                 | Default             | Meaning                                                |
| -------------------- | ------------------- | ------------------------------------------------------ |
| `--root <dir>`       | the config's folder | Board folder copied into the Ergogen input.            |
| `--ref <ref>`        | working tree        | Build the board folder as it is at this git ref.       |
| `--footprints <dir>` | `../kb_footprints`  | `kb_footprints` repo; its `ergogen/*.js` are injected. |
| `--ceoloide <dir>`   | the mise tool       | ceoloide footprints.                                   |

`kb_snak` is not wired into the tasks yet; see "Adding a board".

### STEP assembly export

```sh
mise run build kb_jacked_rufous_flex/ergogen/config_3i_sw.yaml --step
```

Use `--step` to add one STEP assembly and export log per PCB. Find them in
`models/`. The built PCB shows the notched keycaps in the KiCad 3D viewer.
The build keeps the STL files, WRL models, STEP models, and editable
`.FCStd` files in `models/`. Each board produces exactly one `.kicad_pcb`.
The flag needs `kicad-cli` on `PATH`. Boards with notched keycaps also need
FreeCAD. The task uses the macOS application bundle or `freecadcmd` on `PATH`.
Set `FREECAD_CMD` to select a different executable. The task uses the selected
footprint repository for 3D models unless you set `KB_3DMODEL_DIR`.

The task checks the notched keycaps in the assembly before it publishes the
build. If export or verification fails, the current build and archives stay
unchanged. This also applies to explicit output paths. The normal build skips
STEP export.

## Autorouting (separate from the footprint gate)

`route` builds into a new retained directory, runs local Freerouting, and checks
the candidate with KiCad. It never overwrites a previous run or gate output.
`mise run all` still runs only the footprint gate.

Install Podman, KiCad with its bundled `pcbnew` Python bindings, and the tools
from `mise install`. Start your existing Podman machine and pull the pinned
Freerouting **2.5.0** image explicitly:

```sh
podman machine start
podman pull ghcr.io/freerouting/freerouting@sha256:6c195891c9b1d62620c140784ab91285b9350d12d905693defe0162eb128cf8e
```

The manifest includes Linux ARM64. Routing never pulls images, starts a VM,
changes VM memory, uploads a board, or enables the image's API server.
Containers run once, without networking, with only the DSN input mounted
read-only and an isolated output directory mounted writable. Each invocation
has a 600-second limit; timeout output is not imported.

Set both paths when automatic discovery cannot find a matching installation:

```sh
export KICAD_CLI="/path/to/KiCad.app/Contents/MacOS/kicad-cli"
export KICAD_PYTHON="/path/to/KiCad.app/Contents/Frameworks/Python.framework/Versions/3.9/bin/python3"
mise run route kb_jacked_rufous/ergogen/config.yaml
mise run -c route-all
mise run route kb_jacked_berryline/ergogen/config_tp.yaml --rules-dir /path/to/rules
```

CLI and bindings must report the same major.minor.patch version. In particular,
an 8.0.9 application cannot supply bindings for a 10.0.8 CLI. Discovery does not
substitute an unverified system Python or presume a container has `pcbnew`.

Before evaluating a router, check whether each real input survives KiCad's
save/reload and zone-refill procedure:

```sh
mise run route kb_jacked_rufous/ergogen/config.yaml --check-only
mise run route kb_jacked_berryline/ergogen/config_tp.yaml --check-only
mise run route kb_jacked_berryline/ergogen/config_tb.yaml --check-only
```

This mode builds and checks preservation, retaining diagnostic DRC, but never
starts a router or requires an available Podman image/VM. Exit 0 means the
feasibility check passed, not that a routed board is complete; exit 2 means
the check failed. Its summaries include `check_only` and `feasibility_verified`
when successful and do not contain a routed candidate.

The precision policy is **exact semantic geometry preservation**, in KiCad's
integer coordinate units. UUID regeneration and zone fill-cache changes are
allowed; a 1 nm change to protected geometry is not. No tolerance is applied.
A different precision budget requires a deliberate contract change and new
acceptance tests; passing DRC alone cannot authorize it.

`route` accepts the same `--root`, `--ref`, `--footprints` and `--ceoloide`
flags as `build`. `--rules-dir` defaults to the config's directory. Supply
`<board-stem>.kicad_pro` and, when applicable, `<board-stem>.kicad_dru` there.
An explicit missing directory, or custom rules without a matching project,
is an input error. Missing rule files remain recorded, not synthesized.
Ergogen defaults are not a confirmed manufacturer specification.

Each run prints its `out/routes/<config-path-with-slashes-replaced>/<run-id>/`
directory. It retains `generated/` and per-board `input/`, `work/`,
`candidates/`, `reports/`, and `logs/`, plus `metadata.json`. Metadata records
source revisions/dirty states, hashes, tools, image, arguments, and outcomes.
Dirty sources and external ceoloide overrides do not imply reproducibility.
Available tool versions and independent probe failures are recorded before
building, including on build errors. The selected image must match the
supported release pin and the locally inspected manifest identity. Changing
the image requires updating both `mise.toml` and the supported release in
`route.py`; an arbitrary digest cannot inherit the version label.

The matching KiCad bindings refill baseline and candidate zones and check
existing tracks/arcs/vias, original lock states, footprints/pads, nets, outline,
zones/keepouts and settings. Preservation failures are errors. The original
generated PCB remains untouched. DRC comparison uses occurrence multisets,
including coordinates and all reported severities, not only violation counts.
Changed coordinates or an extra occurrence count as new violations.

| Outcome      | Exit | Meaning                                                                                                 |
| ------------ | ---- | ------------------------------------------------------------------------------------------------------- |
| `complete`   | 0    | All boards preserve data, verify rule coverage, have valid outlines, no opens and no new DRC instances. |
| `incomplete` | 1    | A preserved candidate exists, but opens, outline/DRC problems or unverified rules remain.               |
| `error`      | 2    | Inputs, tooling, router, exchange, preservation or report comparison failed.                            |

Errors take precedence; other boards continue after a per-board failure.
Invalid outlines disqualify completion but do not suppress DRC reports.
DSN/SES exchange does **not** establish arbitrary `.kicad_pro`/`.kicad_dru`
fidelity. Completion requires explicit rule-coverage evidence for the supported
default-rule subset, plus preservation and original-project DRC. Custom or
unrecognized constraints remain unverified drafts. Missing rules never become
verified implicitly. These labels are routing checks, not manufacturing
approval. Manually review power, USB, connectors and reversible footprints.
The current verified subset is intentionally narrow: KiCad 10.0.8's default
two-layer through-via width/clearance/dimensions, round through-hole pads,
an explicitly default-only project, and an explicitly neutral `(version 1)`
custom-rule file. DSN values must match the audited exporter defaults.
SMD pads, zones/keepouts, nondefault netclasses, local overrides, unknown safety
settings and nonneutral custom rules cannot enter `complete` through this proof.
Other built-in manufacturing checks remain checked by original-project DRC;
coverage evidence does not claim their semantics were all encoded in DSN.

Freerouting is the default because its DSN/SES workflow runs unattended.
OrthoRoute v1.0.0's ORP exporter omits existing copper, actual outlines,
zones/keepouts and full rule information, so it cannot satisfy preservation
for these boards. This is an exchange limitation, not a routing-quality ranking.

KiCad 10.0.8 save/reload moves some rotated-footprint geometry by 1 nm on
Rufous and Berryline TP. Exact preservation rejects those inputs before routing;
no coordinate tolerance is applied.

## Checking a footprint change against the boards

A change in `kb_footprints` must not make any board's KiCad design-rule check
worse. The gate builds each board twice, once with `kb_footprints` at a baseline
ref (default `HEAD`) and once with the working tree. It runs `kicad-cli` DRC on
both and compares them.

```sh
mise run -c all                                         # every board; -c keeps going after a failure
mise run -c flex                                        # active Rufous Flex 3i SW prototype
mise run gate kb_jacked_rufous/ergogen/config.yaml --base HEAD~3
```

Exit 0 passes. Exit 1 means a worse count or a new violation. Exit 2 means a
tooling, build or input error. The gate header prints the `kicad-cli` version,
which is not pinned, so compare counts only within one machine.

Other tasks: `mise run drc <pcb_dir> <report_dir>`,
`mise run assemble <config> <dest>`, `mise run flex-bridge --config <config>`,
`mise run test`, `mise run lint`.

## Adding a board

Add one line to `[tasks.all]` in `mise.toml`:

```toml
{ task = "gate", args = ["kb_snak/28_nice_nano_view/01_input/config.yaml", "--root", "kb_snak/28_nice_nano_view"] }
```

Use `--root` when the board's `footprints/` folder is not next to the config.
The config must use at least one `kb_footprints` footprint, or the gate stops
with exit 2.

## Config notes

Read `config.template.yaml` for a skeleton of a new board config and the Ergogen
4.3.0 patterns these configs follow.

## PCB template

The configs use the `kb_board` PCB template in `templates/kb_board.js`.
It is the stock `kicad8` template with a checked header.
With no `params`, it writes the stock output.
The `settings.board` block sets title block comments from `meta`.
Optional keys are `paper`, `thickness` and `date`.
The file lists all keys and limits.

The assemble step copies `templates/*.js` into each project. A missing file
stops Ergogen with an error, because no config overrides `kicad8`. In the GUI,
add `templates/kb_board.js` as a template and name it `kb_board`.

A test compares the recorded hash in the file with the pinned `kicad8.js`.
If you change the Ergogen pin and `kicad8.js` changes, that test fails.
Port the change to `kb_board.js` and update the hash.

## TrackPoint keycap clearance (`tp_keycap`)

Use this task to make prototype STL files for the Rufous Flex 3i SW.
The task reads switch poses from a built PCB. It checks all compatible
Choc switches and cuts only the caps that intersect the TrackPoint
clearance envelope. It uses separate envelopes for the cap and extension.

```sh
mise run tp_keycap path/to/board.kicad_pcb --spec path/to/measured.json
```

Use a fresh output directory with `--out`. The default is `tp_keycaps`
Use a fresh output directory with `--out`. The default is `models`
next to the PCB. The task publishes the STLs and `manifest.json` together.
It does not write converted meshes next to the model files.

The JSON spec needs these fields:

| Field                  | Value                                                                                        |
| ---------------------- | -------------------------------------------------------------------------------------------- |
| `supplier`             | `jlcpcb` or `pcbway`, for the manifest                                                       |
| `clearance_mm`         | Positive XYZ margins in the neutral keycap frame                                             |
| `key_travel_mm`        | Positive full switch travel along keycap Z                                                   |
| `tp_deflection_mm`     | Positive maximum displacement of the TrackPoint parts                                        |
| `copper_separation_mm` | Positive distance between the outer copper faces                                             |
| `min_wall_mm`          | Positive wall target for manual inspection                                                   |
| `protected_boxes_mm`   | List of `[[xmin,ymin,zmin],[xmax,ymax,zmax]]` boxes for the stems and supports               |
| `tp_ref`               | TrackPoint footprint reference, such as `TP1`                                                |
| `trackpoint_parts`     | Object with `cap` and `extension` entries. Each has `model`, `offset_mm`, and `rotation_deg` |
| `uncut_keycap`         | Path to a neutral, closed, one-solid keycap STL or STEP                                      |
| `keycap_offset_mm`     | XYZ offset of the neutral cap in the switch footprint frame                                  |
| `keycap_rotation_deg`  | XYZ KiCad model rotation for the neutral cap                                                 |

Mesh paths are relative to the spec file. Each TrackPoint part pose uses the
PCB TrackPoint cap model frame, not the footprint origin. Rotations use
KiCad model conventions. The neutral cap's positive Z axis points away
from the switch.

Use a source mesh that you have permission to manufacture.
Infused Kim's [neutral MBK STL][kim-mbk] passes the solid check.
The existing MBK visualization STEP does not pass that check.
Check the source license before you use its mesh for manufacturing.

Boxes are conservative and can remove more material than the rounded
parts need. The task rejects cuts that reach the protected regions.
It does not certify wall thickness or fit. Measure the walls and test
a printed sample through full key and TrackPoint movement before ordering.

[kim-mbk]: https://github.com/infused-kim/kb_keycaps_trackpoint/tree/main/keycaps/mbk

## Repository layout

One git repo. It holds the board folders, each imported with its full history,
and the build tooling: `mise.toml`, `.mise/` (tasks and library) and `tests/`.
`kb_footprints` is a separate repo and stays a sibling of this folder.

## Pins

`mise.toml` pins Ergogen (`ceoloide/ergogen` branch `v4.3.0`, by commit, because
it has no tags and is not on npm) and `ceoloide/ergogen-footprints`. Change a
pin and its `version` together.
