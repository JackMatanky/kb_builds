# kb_builds

Builds, checks, and autoroutes the ergogen keyboard boards: `kb_jacked_rufous`, `kb_jacked_berryline` (tb and tp), and `kb_snak`.
The sibling repository `../kb_footprints` supplies the custom footprints.

## Commands

- `mise run build <config> out/<name>` builds one board.
- `mise run gate <config>` compares DRC against a baseline.
- `mise run all` gates every board. Run it before each commit.
- `mise run drc <pcb_dir> <report_dir>` runs DRC on a built board.
- `mise run test` and `mise run lint` check the tooling.

## Rules

- Run tasks from the main checkout. A worktree cannot find `../kb_footprints`, so pass `--footprints <absolute path>` there. Never copy `kb_footprints` into a worktree.
- Rename and reorganize route entries. Leave route strings, `where` selectors, and net names to the user, who fixes routes by hand.
- Prove a rename safe with a clean build, identical copper, and equal DRC counts against the pre-rename build.
- Keep `out/`, `.cache/`, and `.worktrees/` ignored. This repository tracks each `kb_*` board folder with its history.
- Write prose in Simplified Technical English: active voice, short sentences, no semicolons.

## Pointers

- Read `docs/route_naming.md` before you add or rename a route entry.
- Read `docs/ergogen_config_notes.md` before you change a config. It lists the engine limits and how to prove a refactor.
- Read `kb_jacked_rufous/diode_matrix.md` before you change the diode array.
- Read `README.md` for autorouting, the footprint-change check, and the pin tables.
