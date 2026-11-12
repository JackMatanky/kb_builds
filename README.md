# Keyboard Builds

Source for my custom keyboards, designed with [Ergogen](https://ergogen.cache.works/)
4.3.0. Each board is an Ergogen config plus its own footprints. Ergogen turns
it into a KiCad PCB, switch plate, and case outlines.

## Boards

| Board | Folder | What it is |
|---|---|---|
| Jacked Rufous | `kb_jacked_rufous/` | "A Rufous style keyboard, on steroids". Choc v1 switches, a TrackPoint with its own reset switch, an FFC connector, a roller encoder, a nice!view display, and a battery connector and power switch. |
| Jacked Berryline | `kb_jacked_berryline/` | The same Rufous-style layout with a Seeed XIAO nRF52840 Plus, a nice!view display, a TrackPoint, and a battery connector and power switch. Two variants: `config_tp.yaml` and `config_tb.yaml`. |
| SNAK | `kb_snak/` | "Sisyphus Needed a Keyboard". An older line of 28, 30 and 34 key boards for the nice!nano with a nice!view, and a XIAO version. Each size has its own folder. |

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

A board config names a footprint with `kb_footprints/ergogen/<name>`, or with the
bare file name, or with `ceoloide/<name>`. No git submodules are needed.

## Building a board

```sh
mise install                                               # Ergogen, ceoloide footprints, node, uv
mise run build kb_jacked_rufous/ergogen/config.yaml out/rufous
```

That writes the board's `.kicad_pcb` file to `out/rufous/`. `build`, `assemble`
and `gate` take the same flags:

| Flag | Default | Meaning |
|---|---|---|
| `--root <dir>` | the config's folder | Board folder copied into the Ergogen input. |
| `--ref <ref>` | working tree | Build the board folder as it is at this git ref. |
| `--footprints <dir>` | `../kb_footprints` | `kb_footprints` repo; its `ergogen/*.js` are injected. |
| `--ceoloide <dir>` | the mise tool | ceoloide footprints. |

`kb_snak` is not wired into the tasks yet; see "Adding a board".

## Checking a footprint change against the boards

A change in `kb_footprints` must not make any board's KiCad design-rule check
worse. The gate builds each board twice, once with `kb_footprints` at a baseline
ref (default `HEAD`) and once with the working tree. It runs `kicad-cli` DRC on
both and compares them.

```sh
mise run -c all                                         # every board; -c keeps going after a failure
mise run gate kb_jacked_rufous/ergogen/config.yaml --base HEAD~3
```

Exit 0 passes. Exit 1 means a worse count or a new violation. Exit 2 means a
tooling, build or input error. The gate header prints the `kicad-cli` version,
which is not pinned, so compare counts only within one machine.

Other tasks: `mise run drc <pcb_dir> <report_dir>`,
`mise run assemble <config> <dest>`, `mise run test`, `mise run lint`.

## Adding a board

Add one line to `[tasks.all]` in `mise.toml`:

```toml
{ task = "gate", args = ["kb_snak/28_nice_nano_view/01_input/config.yaml", "--root", "kb_snak/28_nice_nano_view"] }
```

Use `--root` when the board's `footprints/` folder is not next to the config.
The config must use at least one `kb_footprints` footprint, or the gate stops
with exit 2.

## Repository layout

One git repo. It holds the board folders, each imported with its full history,
and the build tooling: `mise.toml`, `.mise/` (tasks and library) and `tests/`.
`kb_footprints` is a separate repo and stays a sibling of this folder.

## Pins

`mise.toml` pins Ergogen (`ceoloide/ergogen` branch `v4.3.0`, by commit, because
it has no tags and is not on npm) and `ceoloide/ergogen-footprints`. Change a
pin and its `version` together.
