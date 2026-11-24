<!-- Source: ceoloide/ergogen v4.3.0 src/prepare.js, src/points.js, src/svg.js, src/assert.js -->
# Debugging Ergogen Configs

## 1. Stage-by-Stage Bisect

Run `ergogen <input> -o <out> -d` and inspect outputs in order:
1. `source/canonical.yaml`: Check that unnesting, `$extends`, `$params`, and `$concat` resolved as expected.
2. `points/units.yaml` and `points/demo.svg`: Check key positions, rotations, and mirror symmetry.
3. `outlines/<name>.svg`: Check 2D shapes, fillets, and cutouts.
4. `pcbs/<name>.kicad_pcb` or `cases/<name>.jscad`: Check footprint placement and 3D extrusions.

## 2. Error-to-Cause Table

| Error Message | Cause | Fix |
|---|---|---|
| `Reserved key "<k>" within field ...` | `key`, `zones`, `columns`, `rows`, `zone`, `col`, or `row` placed at wrong hierarchy level | Move structural key up one level or remove engine-managed key |
| `Circular dependency detected in $concat` / `$extends` | Self-referential or cyclic `$concat` or `$extends` path | Break the cycle in the referenced path |
| `Could not resolve reference "..." in $concat` | Missing dotted path or wrong nesting | Check `source/canonical.yaml` for the exact path |
| `SVG paths need to be closed shapes` | Open `<path>` in `what: svg` or `outlines/*.svg` | Close every subpath with `Z` |
| `Field "width" of SVG outline ... does not match the viewBox` | `viewBox` does not start at `0 0` or differs from `width`/`height` | Export SVG at `0 0` in mm with matching `viewBox` |
| `Symlink cycle detected` | Circular symlink inside input folder | Remove or fix the cyclic symlink |
| `Current ergogen version ... doesn't satisfy config's engine` | `meta.engine` is higher than installed `ergogen --version` | Upgrade ergogen or lower `meta.engine` if compatible |
