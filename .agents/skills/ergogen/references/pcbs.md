<!-- Source: refs/ergogen/ergogen-docs.md (PCBs) and ceoloide/ergogen v4.3.0 src/pcbs.js, meta/kicad8.js -->
# PCBs

The `pcbs` section generates un-routed KiCad `.kicad_pcb` files from outlines and footprints.

## 1. Structure

```yaml
meta:
  engine: 4.1.0
pcbs:
  main:
    template: kicad8
    outlines:
      main:
        outline: board_outline
    footprints:
      switches:
        what: mx
        where: true
        params:
          from: "{{colrow}}"
          to: "{{row}}"
```

## 2. Templates

- `kicad5` is the default if `template` is omitted.
- `kicad8` (available since Ergogen 4.1.0) outputs KiCad 8 `.kicad_pcb` files.
- Custom footprints in `kb_footprints` and `ceoloide/ergogen-footprints` target `kicad8`. Always set `template: kicad8` and `meta.engine: 4.1.0` or higher when using them.

## 3. Footprints and Templating

- `what`: Footprint name (built-in or `ns:stem` from a folder bundle).
- `where`: Point filter selecting placement points.
- `asym`: `source` (default), `clone`, or `both`.
- `params`: Key-value map passed to the footprint. Supports `{{...}}` string templating against point metadata (such as `{{name}}`, `{{colrow}}`, `{{row}}`).
- `adjust`: Anchor adjustment applied to the placement point.

## 4. Authoring Custom Footprints

For writing, converting, or migrating footprint `.js` files (`module.exports = { params, body }`), use the `ergogen-footprint-creator` skill in `kb_footprints/.agents/skills/ergogen-footprint-creator/`.
