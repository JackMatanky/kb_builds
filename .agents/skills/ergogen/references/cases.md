<!-- Source: refs/ergogen/ergogen-docs.md (Cases) and ceoloide/ergogen v4.3.0 src/cases.js -->
# Cases

The `cases` section extrudes 2D `outlines` into 3D OpenJSCAD (`.jscad`) models.

## 1. Structure

```yaml
cases:
  bottom:
    - name: board_outline
      extrude: 2
      shift: [0, 0, 0]
      rotate: [0, 0, 0]
      operation: add
```

## 2. Part Keys

- `what`: `outline` (default) or `case` (reference another case).
- `name`: Name of the outline or case.
- `extrude`: Height in mm along the Z axis.
- `shift`: `[x, y, z]` translation in mm.
- `rotate`: `[rx, ry, rz]` rotation in degrees.
- `operation`: `add` (default), `subtract`, `intersect`, or `union`.

## 3. Exporting and Previewing

- Ergogen writes `.jscad` files to `output/cases/`.
- Open `.jscad` files in OpenJSCAD or convert to STL/STEP with external CAD tools.
