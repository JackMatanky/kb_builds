<!-- Source: refs/ergogen/ergogen-docs.md (Preprocessing, Units) and ceoloide/ergogen v4.3.0 src/prepare.js, src/assert.js -->
# Preprocessing, Units, and Math

Ergogen runs four preprocessing passes in strict order before evaluating `units`:
1. `unnest`
2. `inherit` (`$extends`)
3. `parameterize` (`$params`, `$args`, `$skip`)
4. `concat` (`$concat`)

## 1. Unnesting (Dot Notation)

Any object key containing `.` expands into nested objects.

```yaml
points.zones.matrix.columns.pinky.key.stagger: 5
```

This expands to `{ points: { zones: { matrix: { columns: { pinky: { key: { stagger: 5 } } } } } } }`.

## 2. Inheritance (`$extends`)

Use `$extends` in any object to inherit values from another declaration by its full dotted path.

```yaml
top:
  parent:
    a: 1
    b: 2
child:
  $extends: top.parent
  c: 3
```

Rules in 4.3.0:
- **Multiple targets:** Pass a list (`$extends: [base.a, base.b]`). Duplicate targets apply once.
- **Local fields win:** Local fields apply last, so `$unset` removes inherited keys and array slots.
- **Pure alias:** A block with only `$extends` resolves to its target, regardless of type.
- **Cycle detection:** Circular `$extends` chains throw an error.

To remove an inherited key or array element, set its value to `$unset`.

## 3. Parameterization (`$params`, `$args`, `$skip`)

Define placeholders with `$params` and supply values with `$args`. Ergogen replaces every occurrence of each parameter name in the declaration.

```yaml
template_col:
  $params: [stagger_val]
  key.stagger: stagger_val
col_a:
  $extends: template_col
  $args: [12]
```

Use `$skip: true` on an abstract parent declaration so Ergogen skips it when `$args` are not yet supplied.

## 4. String Concatenation (`$concat`, 4.3.0+)

`$concat(...)` joins strings after `$extends` and `$params` finish.

- **Arguments:** Quoted string literals (`"..."` or `'...'`), dotted config references (`meta.name`), nested `$concat(...)` calls, or empty arguments.
- **Allowed reference types:** String, number, or boolean. Objects and arrays throw an error.
- **Errors:** Circular references, unresolved paths, or missing closing parentheses throw an error.

```yaml
meta:
  board: rufous
  version: 2
  full_name: $concat(meta.board, "-v", meta.version)
```

## 5. Units and Math Formulas

Define variables in `units:` and reference them in any numeric string expression. Ergogen evaluates string values as `mathjs` expressions when possible.

### Trigonometry Solvers (4.3.0+)

Two `makerjs` solvers are available in any math expression (angles in degrees):
- `triangle_sss(opposite_side, side, other_side)`: Returns the angle opposite `opposite_side`.
- `triangle_asa(opposite_angle, side, other_angle)`: Returns the length opposite `opposite_angle`, where `side` lies between the two angles.

All arguments must be positive finite numbers that form a valid triangle.
Quote formulas that contain commas inside YAML flow arrays:

```yaml
shift: ["triangle_asa(75, notch, 75)", 0]
```

## 6. YAML 1.2 Traps (`js-yaml` 4 in 4.3.0+)

- `on`, `off`, `yes`, and `no` are strings in YAML 1.2, not booleans. Use `true` and `false`.
- Quote strings that contain `: ` or `#` so the parser does not treat them as mappings or comments.
