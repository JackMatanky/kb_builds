---
name: ergogen
description: "Ergogen v4 keyboard configs: write, debug, or migrate config.yaml (points, outlines, cases, PCBs, $extends, $concat, SVG outlines), or run CLI bundles. Footprint .js files go to ergogen-footprint-creator."
---
# Ergogen

Ergogen v4 (`ceoloide/ergogen` v4.3.0) keyboard layout, outline, case, and PCB generator.

## 1. Pin

Read `meta.engine` in `config.yaml` and check `ergogen --version`.
Mark any 4.3.0-only feature before relying on it.
*Done when* the installed version is known and 4.3.0 features are confirmed.

## 2. Route

Load only the reference file needed for the current task:
- Version gate and 4.0 to 4.3 feature matrix -> `references/versions.md`
- Preprocessing (`$extends`, `$params`, `$concat`, `units`, `triangle_sss`/`triangle_asa`, YAML 1.2) -> `references/preprocessing.md`
- Points (`zones`, `columns`, `rows`, `anchor`, `mirror`, reserved fields) -> `references/points.md`
- Outlines (`rectangle`, `polygon`, `hull`, `what: svg`, outline library, `where` filters) -> `references/outlines.md`
- Cases (`.jscad` extrusions) -> `references/cases.md`
- PCBs (`kicad5` vs `kicad8`, `footprints`, `{{...}}` params) -> `references/pcbs.md`
- CLI flags and `mise` tasks -> `references/cli.md`
- Folder bundles (`footprints/`, `templates/`, `outlines/`) -> `references/bundles.md`
- Debug outputs and error-to-cause table -> `references/debugging.md`
- Community examples and tracer config -> `references/examples.md`
- Built-in and local footprint list -> `references/footprint-catalog.md`

## 3. Build by Stage

Build and check one stage at a time:
1. **Points:** Run `ergogen <input> -o <out> -d` and inspect `points/demo.svg`.
2. **Outlines:** Inspect `outlines/<name>.svg`.
3. **Cases or PCBs:** Inspect `cases/<name>.jscad` or `pcbs/<name>.kicad_pcb`.

*Done when* the build exits 0 and each stage output matches the design intent.

## 4. Check

Run `ergogen` or `mise run build` to check changes.
If you cannot run commands, label each claim `read-only, not executed`.

## 5. Gotchas

- Quote math formulas that contain commas inside YAML flow arrays (such as `["triangle_asa(75, notch, 75)", 0]`).
- Pass the input folder when custom footprints, templates, or outlines exist. A standalone `config.yaml` loads only built-in assets.
- Set `template: kicad8` and `meta.engine: 4.1.0` for `kb_footprints` and `ceoloide` footprints (`kicad5` is the default).
- Set `asym: both` or `resist: true` when mirrored points should keep or resist mirror transforms.
- Use `true` and `false` instead of `yes`/`no`/`on`/`off` (YAML 1.2 in `js-yaml` 4).
