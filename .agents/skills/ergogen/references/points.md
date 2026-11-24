<!-- Source: refs/ergogen/ergogen-docs.md (Points) and ceoloide/ergogen v4.3.0 src/points.js, src/anchor.js -->
# Points

The `points` section places named 2D coordinates (`x`, `y`, `r`) for keys, mounting holes, and components.

## 1. Hierarchy

```yaml
points:
  zones:
    matrix:
      anchor:
        shift: [0, 0]
      key:
        padding: 19
        spread: 19
      columns:
        pinky:
          key.stagger: 0
        ring:
          key.stagger: 5
      rows:
        bottom:
        home:
        top:
```

- **Inheritance:** `points.key` -> `zone.key` -> `column.key` -> `row` (key-level).
- **Point names:** `<zone>_<col>_<row>` (or `<col>_<row>` if only one zone, or custom `name`).

## 2. Reserved Fields (4.3.0+)

Ergogen 4.3.0 rejects structural keys placed at the wrong level:
- `key` cannot appear inside a key-level config.
- `zones` can only appear directly under `points`.
- `columns` can only appear directly under a zone.
- `rows` can only appear directly under a zone or a column.
- `zone`, `col`, and `row` are reserved for engine-managed metadata in key blocks.

## 3. Anchors

An anchor positions a zone, column, or point relative to existing points.

- `ref`: Single point name or list of point names.
- `aggregate`: `{ method: average | intersect }` when `ref` is a list.
- `orient`: Rotate before shifting.
- `shift`: `[x, y]` offset in the current orientation.
- `rotate`: Rotate after shifting.
- `affect`: String of characters from `x`, `y`, `r` (default `xyr`).
- `resist`: `true` ignores mirror flipping on the anchor.

## 4. Key Attributes

Common key-level attributes:
- `width`, `height`: Keycap/switch footprint size (default `18`).
- `padding`: Vertical spacing between rows (default `19`).
- `spread`: Horizontal spacing between columns (default `19`).
- `stagger`: Vertical offset for a column.
- `splay`: Rotation angle for a column.
- `origin`: `[x, y]` pivot for `splay`.
- `autobind`: Distance (default `10`) for automatic outline binding.
- `skip`: `true` omits the point from output.
- `asym`: `both` (default), `source`, or `clone` for mirroring.

## 5. Mirroring and Adjustments

Set `points.mirror` (or `zone.mirror`) to mirror points across a vertical axis:

```yaml
points:
  mirror:
    ref: matrix_inner_home
    distance: 20
```

- Mirrored points receive the `mirror_` prefix.
- In 4.3.0, `mirror` overrides on a key can relabel `zone`, `col`, or `row`, but cannot restructure `columns` or `rows`.
- The mirror `distance` or axis is type-checked as a number.
- Use `points.rotate` to rotate all points globally after mirroring.
