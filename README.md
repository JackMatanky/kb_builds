# Keyboard Builds

Source for my custom keyboards, designed with
[Ergogen](https://ergogen.cache.works/) 4.3.0. Each board is an Ergogen config
that turns into a KiCad PCB, a switch plate, and case outlines. PCBs are
generated, so build output is not the source of truth.

## Builds

| Build            | Folder                 | Summary                                                                                                       |
| ---------------- | ---------------------- | ------------------------------------------------------------------------------------------------------------- |
| Jacked Rufous    | `kb_jacked_rufous/`    | Rufous-style split on a flexible 1.2 mm FR-4 PCB. It has Choc v1 switches, TrackPoint, roller encoder and nice!view. |
| Jacked Berryline | `kb_jacked_berryline/` | Same layout on a Seeed XIAO nRF52840 Plus. Two variants: `config_tp.yaml` (TrackPoint), `config_tb.yaml` (trackball FFC). |
| SNAK             | `kb_snak/`             | "Sisyphus Needed a Keyboard": older 28, 30 and 34 key boards for the nice!nano or XIAO, each size in its own folder. |

Each build folder has its own `README.md` with the details: configs, variants,
files and build notes.

## Footprints

Boards use footprints from three places:

- **`kb_footprints`**: my own repo, a sibling folder of this one.
- **[ceoloide/ergogen-footprints](https://github.com/ceoloide/ergogen-footprints)**:
  switches, diodes, display, power switch and others, pinned to one commit.
- **Local footprints** inside a board's own folder (mainly older boards).

A config names a footprint as `kb_footprints/ergogen/<name>`, a bare file
name, or `ceoloide/<name>`. No git submodules are needed.

## Common tasks

Run everything with `mise` from this folder. Pins for Ergogen and the ceoloide
footprints live in `mise.toml`.

```sh
mise install                                               # tools
mise run build kb_jacked_rufous/ergogen/config.yaml out/rufous
mise run -c all                                            # footprint gate for every build
```

| Task                    | Purpose                                                          |
| ----------------------- | ---------------------------------------------------------------- |
| `build <config> <out>`  | Run Ergogen and write `points/`, `outlines/`, `cases/`, `pcbs/`. |
| `assemble <config> <dir>` | Build the Ergogen input folder without running Ergogen.        |
| `gate <config>`         | Compare KiCad DRC with and without your `kb_footprints` change.  |
| `drc <pcb_dir> <report>` | Run KiCad DRC on a built PCB.                                   |
| `route` / `route-all`   | Autoroute one board or all boards. See `docs/autorouting.md`.    |
| `flex-bridge`           | Generate flex bridge outlines for the flex prototypes.           |
| `tp_keycap <pcb>`       | Cut TrackPoint keycap STLs. See `docs/tp_keycap.md`.             |
| `test`, `lint`          | Run the test suite and linters.                                  |

Run `mise tasks` for the current list and `mise run <task> --help` for flags.

## Repository layout

```text
kb_builds/
├── kb_jacked_rufous/      build folder (README inside)
├── kb_jacked_berryline/   build folder (README inside)
├── kb_snak/               build folder (README inside)
├── templates/             shared PCB template
├── docs/                  shared notes
├── mise.toml, .mise/      tasks and library
└── tests/
```

A build folder keeps its `ergogen/` input in git. Generated PCBs go to
`output/` and are not the source.

## Adding a build

1. Create `kb_<name>/ergogen/config.yaml`, starting from `config.template.yaml`.
2. Add a `gate` line to `[tasks.all]` in `mise.toml`. Use `--root` if the
   board's `footprints/` folder is not next to the config.
3. Add a `README.md` to the new folder.
