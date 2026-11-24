<!-- Source: ceoloide/ergogen v4.3.0 src/io.js, src/ergogen.js -->
# Folder Bundles and Injections

Passing a directory to `ergogen` loads `config.yaml` (or `config.json`) along with bundled assets.

## Bundle Directory Layout

```
input_dir/
  config.yaml
  footprints/     # *.js footprints -> referenced as what: <name> or <subdir>/<name>
  templates/      # *.js PCB templates -> referenced as template: <name>
  outlines/       # *.svg or *.js (4.3.0+) -> referenced as what: <name>
```

## Bundled Outlines (4.3.0+)

- **SVG files (`outlines/<name>.svg`):** Path data is extracted and validated at bundle load time. Same rules as `what: svg` (closed shapes, mm, valid `viewBox`).
- **JS files (`outlines/<name>.js`):** Must export a function (`module.exports = ...`).
- **Duplicate names:** Having both `<name>.svg` and `<name>.js` in `outlines/` throws a duplicate outline error.

## Programmatic API

When using Ergogen from Node.js:
- `ergogen.inject('footprint', name, fn)`
- `ergogen.inject('template', name, fn)`
- `ergogen.inject('outline', name, fn)` (new in 4.3.0)
