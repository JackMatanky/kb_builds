<!-- Source: refs/ergogen/ergogen-docs.md (Outlines) and ceoloide/ergogen v4.3.0 src/outlines.js, src/svg.js, src/filter.js -->
# Outlines

The `outlines` section combines 2D shapes into named outlines exported as DXF and SVG.

## 1. Parts and Operations

Each outline is a list of parts (or a map of named parts). Common part keys:
- `what`: Shape type (default `outline`).
- `operation`: `add` (default), `subtract`, `intersect`, or `stack`.
- `where`: Point filter selecting where to place the shape.
- `asym`: `source` (default), `clone`, or `both`.
- `bound`: `true` enables automatic binding to adjacent keys.
- `expand`: Offset distance in mm (or `"[x, y]"` / string).
- `fillet`: Corner rounding radius in mm.

## 2. Filtering (`where`)

- `true`: Matches all points.
- `name` or `/regex/`: Matches `point.meta.name` or `tags`.
- Array `[a, b]`: Union (OR) of filters.
- `{ and: [...] }` or `{ or: [...] }`: Boolean combinations.
- **4.3.0 behavior:** When both halves of a mirrored pair match a filter, only the source half is cloned.

## 3. Built-in Shapes

- `rectangle`: `size: [w, h]`, `corner`, `bevel`.
- `circle`: `radius`.
- `polygon`: `points: [...]` (list of anchors).
- `path`: `points: [...]`, `bevel` (open or closed makerjs path).
- `outline`: `name: <other_outline>`.
- `hull`: `points: [...]`, `concavity` (default `50`), `extend` (default `true`), `symmetric` (default `true` in 4.3.0, mirrors hull across mirrored points).

## 4. SVG Outlines (`what: svg`, 4.3.0+)

Import closed SVG path data in millimetres:

```yaml
outlines:
  cutout:
    - what: svg
      where: mcu
      paths: M 0 0 L 18 0 L 18 33 L 0 33 Z
      origin: [9, 16.5]
      flip_horizontally: false
      flip_vertically: false
      resist: false
```

Rules for `what: svg` and bundled `outlines/*.svg`:
- **Closed paths only:** Every `<path>` `d` attribute must be a closed shape.
- **Millimetres only:** Without a `viewBox`, 1 unit equals 1 mm. A `viewBox` must start at `0 0` and match `width`/`height` up to `1e-4`.
- **Unsupported features:** Transforms, clipping, masking, markers, filters, and nested viewports are rejected.

## 5. Built-in Outline Library (4.3.0+)

Use any library shape directly as `what: <name>`:
- Switches: `alps`, `choc_v1`, `choc_v2`, `choc_hotswap_socket`, `mx`, `mx_hotswap_socket`
- Components: `oled`, `promicro`, `rgb`, `rotary`, `scrollwheel`, `trrs`, `jstph`
- Utilities: `debug` (point orientation arrows), `ergogen_logo`
