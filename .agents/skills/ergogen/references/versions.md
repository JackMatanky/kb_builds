<!-- Source: ceoloide/ergogen v4.3.0 (568d7ae) and kb_builds/mise.toml pin (69ac799) -->
# Ergogen Versions and Feature Gate

Both the `v4.3.0` tag (`568d7ae`) and the `kb_builds/mise.toml` pin (`69ac799`) share identical `src/` code.
Check `meta.engine` in `config.yaml` and run `ergogen --version` before using 4.3.0 features.

## Runtime Requirements

- **Node.js:** `>=24` (updated from 14.4+ in 4.0-4.2).
- **YAML parser:** `js-yaml` 4 (YAML 1.2 rules, stricter than `js-yaml` 3).
- **Hull:** `ceoloide/hull` fork (needed for `hull.symmetric`).

## Feature Matrix (4.0 to 4.3.0)

| Feature | Minimum Version | Notes |
|---|---|---|
| `meta.engine`, `units`, `points`, `outlines`, `cases`, `pcbs` | 4.0.0 | Core pipeline |
| `template: kicad8` | 4.1.0 | Default template remains `kicad5` |
| `$concat(...)` preprocessing | 4.3.0 | Runs last, after `$extends` and `$params` |
| `$extends` caching, array `$unset`, cycle detection | 4.3.0 | Rewritten inheritance engine |
| `triangle_sss(...)` and `triangle_asa(...)` solvers | 4.3.0 | Available in any math formula |
| `what: svg` outlines | 4.3.0 | Closed paths in mm, strict `viewBox` |
| Built-in outline library (`mx`, `choc_v1`, `promicro`, etc.) | 4.3.0 | Usable directly as `what: <name>` |
| `hull.symmetric` (default `true`) | 4.3.0 | Mirrored points yield mirrored hulls |
| Folder bundle `outlines/*.svg` and `outlines/*.js` | 4.3.0 | Plus `inject('outline', name, fn)` API |
| Reserved field checks in `points` | 4.3.0 | Rejects `key`/`zones`/`columns`/`rows` at wrong level |
| Mirror axis type-check and relabel-only overrides | 4.3.0 | Mirror overrides cannot restructure hierarchy |
| Filter `and`/`or` deduplication on mirrored pairs | 4.3.0 | Clones source half only when both match |
| Symlink cycle detection in folder bundles | 4.3.0 | Throws error on cyclic symlinks |
