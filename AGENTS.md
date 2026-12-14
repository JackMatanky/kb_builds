# kb_builds

Builds, checks, and autoroutes the ergogen keyboard boards: `kb_jacked_rufous`, `kb_jacked_rufous_flex` (active 3i_sw; older 3i and 5i in `ergogen/versions/`), `kb_jacked_berryline` (tb and tp), and `kb_snak`.
The sibling repository `../kb_footprints` supplies the custom footprints.

## Commands

- `mise run build <config>` builds a board to `<board>/output/<config stem>` and archives the old build. Use it for every build. Add an output dir argument to build elsewhere.
- `mise run gate <config>` compares DRC against a baseline.
- `mise run all` gates every production board. Run it before each commit.
- `mise run flex` gates the three `kb_jacked_rufous_flex` prototypes.
- `mise run flex-bridge --config <config>` audits serpentine flex bridges for DRC trace packing and bending strain.
- `mise run drc <pcb_dir> <report_dir>` runs DRC on a built board.
- `mise run test` and `mise run lint` check the tooling.

## Rules

- Run tasks from the main checkout. A worktree cannot find `../kb_footprints`, so pass `--footprints <absolute path>` there. Never copy `kb_footprints` into a worktree.
- Rename and reorganize route entries. Leave route strings, `where` selectors, and net names to the user, who fixes routes by hand.
- Prove a rename safe with a clean build, identical copper, and equal DRC counts against the pre-rename build.
- Keep `out/`, `.cache/`, and `.worktrees/` ignored. This repository tracks each `kb_*` board folder with its history.
- Write prose in Simplified Technical English: active voice, short sentences, no semicolons.

## Output convention

- Every board under `kb_builds` keeps builds in `<board>/output/`, except `kb_snak`. It is an old board, and the user no longer works on it, so it keeps its `NN_<mcu>/02_output/` layout.
- The current build of a config lives in `output/<config stem>/`.
- A build holds the Ergogen output tree: `points/`, `outlines/`, `cases/`, `source/`, `pcbs/` with one `.kicad_pcb` per board, and `models/` for generated keycap STL, WRL, STEP, and `.FCStd` files. `--step` adds a PCB STEP assembly to `models/`.
- Before a rebuild, `mise run build` moves the old build to `output/_archive/<stem>.<YYYYMMDD>-<HHMMSS>/`.
- Never edit or delete anything in `output/_archive/`.

## Pointers

- Read `docs/route_naming.md` before you add or rename a route entry.
- Read `kb_jacked_rufous/diode_matrix.md` or `kb_jacked_rufous_flex/diode_matrix.md` before you change a diode array.
- Read the header of `templates/kb_board.js` before you change the PCB template.
- Read `README.md` for autorouting, the footprint-change check, and the pin tables.
