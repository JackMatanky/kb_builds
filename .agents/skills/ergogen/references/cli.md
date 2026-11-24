<!-- Source: ceoloide/ergogen v4.3.0 src/cli.js and kb_builds/mise.toml -->
# Ergogen CLI

Run `ergogen --help` for the full flag list.

## Common Commands

```sh
# Build a folder bundle (loads custom footprints, templates, and outlines)
ergogen <input_dir> -o <output_dir>

# Build with debug artifacts (points/demo.svg, points/points.yaml, source/canonical.yaml)
ergogen <input_dir> -o <output_dir> -d

# In kb_builds, use mise tasks
mise run build <config> out/<name>
mise run gate <config>
```

## Key Behavior

- **Folder vs file:** Pass the input folder, not `config.yaml`, when the board uses custom footprints, templates, or outlines. A standalone `config.yaml` loads no bundle assets.
- **Output layout:**
  - `points/`: `points.yaml`, `demo.svg`, `demo.dxf`, `units.yaml` (with `-d`).
  - `outlines/`: `<name>.dxf` and `<name>.svg`.
  - `cases/`: `<name>.jscad`.
  - `pcbs/`: `<name>.kicad_pcb`.
  - `source/`: `raw.txt` and `canonical.yaml` (with `-d`).
- **Symlink cycles (4.3.0+):** Cyclic symlinks inside an input folder throw an error.
