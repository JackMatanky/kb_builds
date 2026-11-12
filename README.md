# kb_builds

Reproducible Ergogen builds and a KiCad DRC gate for the keyboard boards.
This is one git repo. It holds the tooling and the board folders
(`kb_jacked_rufous`, `kb_jacked_berryline`, `kb_snak`), each imported with its
full history. `kb_footprints` is a separate repo and stays a sibling of this
folder.

## Setup

```sh
mise install        # ergogen 4.3.0 (pinned SHA), ceoloide footprints, node, uv
```

`kicad-cli` must be on `PATH`. Its version is printed in each gate header but
not pinned, so compare DRC counts only within one machine and run.

## Tasks

| Task | What it does |
|---|---|
| `mise run gate <config>` | Build the board with `kb_footprints` at `--base` (default `HEAD`) and at the working tree, run DRC on both, compare. |
| `mise run -c all` | `gate` for every board listed in `mise.toml`; `-c` keeps going after a failure. |
| `mise run build <config> <out>` | Build the PCBs only. |
| `mise run assemble <config> <dest>` | Assemble the Ergogen input folder only. |
| `mise run drc <pcb_dir> <report_dir>` | DRC every PCB in a folder. |
| `mise run test` / `mise run lint` | pytest / shellcheck + shfmt. |

Paths are relative to this folder, or absolute. Flags of `gate`, `build` and
`assemble`:

| Flag | Default | Meaning |
|---|---|---|
| `--root <dir>` | the config's folder | Board folder copied into the Ergogen input. |
| `--ref <ref>` | working tree | Take the whole board folder from this ref of its repo. |
| `--footprints <dir>` | `../kb_footprints` | `kb_footprints` repo (a sibling of this folder); its `ergogen/*.js` are injected. |
| `--ceoloide <dir>` | the mise tool | ceoloide footprints. |
| `--base <ref>` | `HEAD` | (`gate`) baseline ref of `kb_footprints`. |

Exit codes: 0 pass, 1 worse DRC count or new violation signature, 2 tooling,
build or input error.

## How a build is assembled

The board folder is copied to a temporary folder, minus its own
`footprints/kb_footprints` and `footprints/ceoloide`. The pinned ceoloide
footprints go to `footprints/ceoloide`. The `kb_footprints` `*.js` files go to
`footprints/kb_footprints/ergogen/` when the config names them
`kb_footprints/ergogen/<name>`, or to `footprints/` when it uses bare names.
Boards therefore need no submodules.

## Adding a board

Add one line to `[tasks.all]` in `mise.toml`:

```toml
{ task = "gate", args = ["kb_snak/28_nice_nano_view/01_input/config.yaml", "--root", "kb_snak/28_nice_nano_view"] }
```

Use `--root` when the board's `footprints/` folder is not next to the config.
The config must use at least one `kb_footprints` footprint, or the gate stops
with exit 2.

## Pins

`mise.toml` pins Ergogen (`ceoloide/ergogen` branch `v4.3.0`, by SHA, because
it has no tags and is not on npm) and `ceoloide/ergogen-footprints`. Change a
pin and its `version` together.
