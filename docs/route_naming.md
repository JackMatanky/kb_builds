# Ergogen PCB Routing Naming Methodology

## 1. Purpose

This methodology defines a consistent naming convention for PCB routing
definitions in Ergogen.

Route identifiers MUST describe the electrical connection, related component,
geometric placement, and routing purpose.

The methodology has five objectives:

1. Make route identifiers clear, concise, and predictable.
2. Keep related route identifiers together.
3. Distinguish source geometry from mirrored geometry.
4. Support reusable segments and specialized routes without redundant names.
5. Apply consistent naming rules to component routing and standalone electrical
   connections.

The methodology uses the principles of ASD-STE100 Simplified Technical English:
short sentences, consistent terminology, explicit instructions, and one meaning
for each technical term.

## 2. General Rules

All route identifiers MUST follow these rules:

1. Use lowercase `snake_case`.
2. End each identifier with `_route`.
3. Use the same token for the same concept.
4. Keep tokens in the specified order.
5. Omit optional tokens that do not add useful information.
6. Do not repeat information that another token already supplies.
7. Do not encode the complete route geometry in the identifier.
8. Do not copy the complete `where` selection into the identifier.
9. Use the shortest identifier that remains clear and unique.
10. Preserve the naming structure of mirrored counterparts.

**Primary rule:** A route identifier MUST describe what the route does, not how
its implementation is constructed.

## 3. Naming Grammar

### 3.1. Component-oriented routing

Use this convention for routes associated with a component or a group of
components.

```text
<component>_<net>_<side>_[<group>_][<position>_]<identifier>_route
```

The `<identifier>` is either a segment or a scope:

```text
<identifier> := <segment> | <scope>
```

A route MAY contain both a scope and a segment when each identifies a distinct
property of the route.

In that case, use this order:

```text
<component>_<net>_<side>_[<group>_][<position>_]<scope>_<segment>_route
```

The following fields are mandatory:

- `component`
- `net`
- `side`, when separate source and mirrored definitions exist
- At least one meaningful `group`, `segment`, or `scope`
- `route` suffix

A `position` alone does not satisfy the identification requirement.

### 3.2. Standalone net routing

Use a separate convention for connections that do not belong to one component.

```text
net_<net>_[<group>_][<scope>_][<segment>_]route
```

The `net_` prefix distinguishes standalone electrical routing from
component-oriented routing.

At least one of `group`, `scope`, or `segment` MUST identify the routing
purpose.

Examples:

```yaml
net_vcc_main_route:
net_gnd_main_route:
net_rst_link_route:
net_bat_main_route:
```

Add a `src` or `mir` token after `<net>` only when separate source and mirrored
definitions are necessary.

### 3.3. Specialized component routing

Use the component-oriented convention for specialized components.

Examples:

```yaml
key_fnet_src_top_start_route:
diode_fnet_src_top_start_route:
diode_arr_r1_link_route:
mcu_vcc_main_route:
```

The component name identifies the hardware to which the route belongs.

Do not add a `net` or `side` token when it has no useful meaning. Such
exceptions MUST use a documented component-specific pattern.

## 4. Token Definitions

### 4.1. Component

The `component` token identifies the component or component category associated
with the route.

| Token       | Meaning                       |
| ----------- | ----------------------------- |
| `key`       | Keyboard switch               |
| `diode`     | Individual diode              |
| `diode_f`   | Front-side individual diode   |
| `diode_b`   | Back-side individual diode    |
| `diode_arr` | Diode array                   |
| `mcu`       | Microcontroller               |
| `reset`     | Reset switch or reset circuit |
| `power`     | Power switch or power circuit |
| `bat`       | Battery or battery connector  |
| `oled`      | Display                       |
| `tp`        | Trackpoint-related component  |

Rules:

1. Use the shortest clear component name.
2. Use the same component token throughout the configuration.
3. Do not use a generic token when a specific component name is available.
4. Use `diode_f` and `diode_b` when the front-side and back-side diodes have
   separate routes.
5. Use `diode_arr`, not `array`, for diode-array routing.
6. Use `net_` for standalone routes that do not belong to one component.

The component token describes the associated hardware. It does not identify the
electrical net.

### 4.2. Net

The `net` token identifies the electrical net or the Ergogen parameter that
supplies it.

| Token  | Meaning                    |
| ------ | -------------------------- |
| `fnet` | Net supplied by `from_net` |
| `tnet` | Net supplied by `to_net`   |
| `vcc`  | VCC supply                 |
| `gnd`  | Ground                     |
| `rst`  | Reset                      |
| `bat`  | Battery supply             |
| `raw`  | Raw power supply           |

Rules:

1. Use `fnet` for routes that use `{{from_net}}`.
2. Use `tnet` for routes that use `{{to_net}}`.
3. Use the established net name for other electrical connections.
4. Do not use routing structures, such as `bus` or `array`, as net tokens unless
   these are actual net names.
5. Do not mix `fnet` with `from`, `from_net`, or `fn`.
6. Do not mix `tnet` with `to`, `to_net`, or `tn`.

The net token MUST describe electrical connectivity. It MUST NOT describe route
geometry.

### 4.3. Side

The `side` token identifies the relation between the route and Ergogen's
original geometry.

| Token | Meaning           |
| ----- | ----------------- |
| `src` | Source geometry   |
| `mir` | Mirrored geometry |

Rules:

1. Use `src` for routes associated with original, unmirrored points.
2. Use `mir` for routes associated with mirrored points.
3. Do not use `left` or `right` to identify the keyboard half.
4. Do not interpret `src` and `mir` as fixed physical left and right positions.
5. Omit the side token when one route definition applies to both geometries.
6. Use identical remaining tokens for corresponding source and mirrored routes.
7. Do not use the side token for front or back copper. Use `diode_f` or
   `diode_b` for that purpose.

Examples:

```yaml
key_fnet_src_c1_c2_r1_route:
key_fnet_mir_c1_c2_r1_route:
```

**Mirror invariant:** Two corresponding mirrored route identifiers MUST differ
only in the `side` token.

The physical trace geometry MAY differ because of mirroring or footprint
orientation.

### 4.4. Group

The `group` token identifies a logical collection of related routes.

A group can identify:

- A key cluster.
- A column pair.
- A routing region.
- A reusable routing pattern.
- A component subsystem.

Examples:

| Group    | Meaning                                |
| -------- | -------------------------------------- |
| `thumb`  | Thumb-cluster routes                   |
| `c1_c2`  | Routes associated with columns 1 and 2 |
| `c2_c3`  | Routes associated with columns 2 and 3 |
| `matrix` | General matrix routing, when needed    |
| `main`   | Main connection group                  |
| `aux`    | Auxiliary connection group             |

Rules:

1. Use a group when several routes share a meaningful relationship.
2. Use the same group name for all members of that collection.
3. Do not include a group that duplicates the component token.
4. Do not use arbitrary names such as `group1` when a meaningful name is
   available.
5. Do not use a complete point-selection expression as a group name.
6. Omit the group when the remaining tokens identify the route clearly.

For example:

```yaml
key_fnet_src_c1_c2_start_route:
key_fnet_src_c1_c2_r1_route:
key_fnet_src_c1_c2_r2_route:
```

Here, `c1_c2` identifies the shared group. The final token distinguishes the
routes.

A group does not necessarily describe the physical trace path.

### 4.5. Position

The `position` token describes the route's local position relative to a
component or reference geometry.

| Token    | Meaning          |
| -------- | ---------------- |
| `top`    | Upper position   |
| `bottom` | Lower position   |
| `left`   | Left position    |
| `right`  | Right position   |
| `center` | Central position |
| `inner`  | Inward position  |
| `outer`  | Outward position |

Rules:

1. Use position only when it distinguishes the route from related routes.
2. Interpret position relative to the associated component or documented
   reference frame.
3. Do not use position to identify the keyboard half.
4. Keep position separate from group.
5. Do not use position as a substitute for segment or scope.

Examples:

```yaml
key_tnet_src_top_start_route:
key_tnet_src_top_mid_route:

key_tnet_src_left_start_route:
key_tnet_src_left_mid_route:

key_tnet_src_right_start_route:
key_tnet_src_right_mid_route:
```

These examples use `top`, `left`, and `right` as local positions.

They do not identify different keyboard halves.

A group and a position MAY occur together:

```yaml
key_tnet_src_thumb_top_start_route:
key_tnet_src_thumb_left_start_route:
```

Here, `thumb` is the group. `top` and `left` are positions within that group.

### 4.6. Segment

The `segment` token identifies a distinct part of a routing pattern.

| Token   | Meaning              |
| ------- | -------------------- |
| `start` | Initial segment      |
| `mid`   | Intermediate segment |
| `end`   | Final segment        |

Use segment names when a routing pattern has distinct parts.

Examples:

```yaml
key_tnet_src_top_start_route:
key_tnet_src_top_mid_route:
key_tnet_src_top_end_route:
```

Rules:

1. Use `start` for the initial part of a routing pattern.
2. Use `mid` for an intermediate part.
3. Use `end` for the final part.
4. A pattern does not need all three segments.
5. Use a segment token only when it adds useful information.
6. Do not add a segment token solely because another route reuses that segment.

**Segment invariant:** The segment token describes the named route. It does not
describe the route's implementation dependencies.

### 4.7. Scope

The `scope` token identifies the specific application of a route.

It can identify a row, column, key, or another meaningful subdivision.

Examples:

| Scope       | Meaning         |
| ----------- | --------------- |
| `r1`        | Row 1           |
| `r2`        | Row 2           |
| `r3`        | Row 3           |
| `c1`        | Column 1        |
| `c2`        | Column 2        |
| `thumb_in`  | Inner thumb key |
| `thumb_out` | Outer thumb key |

Rules:

1. Use scope when multiple routes belong to the same group but apply to
   different locations.
2. Use established row and column identifiers.
3. Keep the scope as short as possible.
4. Do not reproduce the complete `where` expression.
5. Omit scope when the route is general and the remaining tokens identify it
   clearly.
6. Do not include a segment token solely because a scoped route reuses that
   segment.

For example:

```yaml
key_fnet_src_c1_c2_r1_route:
key_fnet_src_c1_c2_r2_route:
key_fnet_src_c1_c2_r3_route:
```

The scope identifies the applicable row. The group identifies the related column
pair.

## 5. Reusable Routing Patterns

A reusable segment can provide the geometry for several specialized routes.

The route names MUST distinguish the reusable segment from the complete routes
that use it.

### 5.1. Correct naming

```yaml
key_fnet_src_c1_c2_start_route:

key_fnet_src_c1_c2_r1_route:
key_fnet_src_c1_c2_r2_route:
key_fnet_src_c1_c2_r3_route:
```

Interpretation:

| Identifier                       | Meaning                        |
| -------------------------------- | ------------------------------ |
| `key_fnet_src_c1_c2_start_route` | Shared initial routing segment |
| `key_fnet_src_c1_c2_r1_route`    | Complete row-1-specific route  |
| `key_fnet_src_c1_c2_r2_route`    | Complete row-2-specific route  |
| `key_fnet_src_c1_c2_r3_route`    | Complete row-3-specific route  |

The row-specific routes MAY reuse the `start` segment, but they do not inherit
its name.

### 5.2. Incorrect naming

```yaml
key_fnet_src_c1_c2_start_route:

key_fnet_src_c1_c2_start_r1_route:
key_fnet_src_c1_c2_start_r2_route:
```

These names are incorrect when the scoped routes describe complete connections
rather than row-specific start segments.

They incorrectly carry `start` into routes whose responsibilities extend beyond
that segment.

### 5.3. Valid combinations of scope and segment

A scope and segment MAY occur together when the route is genuinely a scoped
segment.

For example:

```yaml
key_fnet_src_c1_c2_r1_start_route:
key_fnet_src_c1_c2_r1_mid_route:
key_fnet_src_c1_c2_r1_end_route:
```

Each identifier now describes a specific segment of the row-1 route.

This is different from a complete row-1 route that reuses a general start
segment.

**Reuse invariant:** A route's name MUST describe its own responsibility. It
MUST NOT expose reusable implementation details that do not identify that
responsibility.

## 6. General Routing and Point Selection

The `where` property specifies which Ergogen points receive a routing
definition.

The route identifier MUST describe the routing purpose. It does not need to
enumerate every selected point.

Consider:

```yaml
key_fnet_src_r1_route:
  what: ceoloide/utility_router
  where: /^matrix_c[1-5]_r1/
  params:
    net: "{{from_net}}"
    route: "b(3.275, 5.95)(3.275, 22.875)"

key_fnet_src_r2_route:
  what: ceoloide/utility_router
  where: /^matrix_c[2-4]_r2/
  params:
    net: "{{from_net}}"
    route: "b(3.275, 5.95)(3.275, 22.875)"
```

The names identify two row-specific routing definitions.

The `where` expressions specify their exact application:

- Row 1, columns 1–5.
- Row 2, columns 2–4.

The route coordinates define the generated local geometry.

Do not use identifiers such as:

```yaml
key_fnet_src_c1_c5_r1_r3_link_route:
key_fnet_src_c2_c4_r2_r3_link_route:
```

unless these tokens genuinely identify the route's logical group and purpose.

**Selection invariant:** The route identifier describes the logical routing
responsibility. The `where` expression defines its exact point selection.

## 7. Naming by Routing Category

### 7.1. Key routing

Use:

```text
key_<net>_<side>_[<group>_][<position>_]<identifier>_route
```

Examples:

```yaml
key_fnet_src_r1_route:
key_fnet_src_r2_route:

key_fnet_src_c1_c2_start_route:
key_fnet_src_c1_c2_r1_route:
key_fnet_src_c1_c2_r2_route:

key_tnet_src_top_start_route:
key_tnet_src_top_mid_route:
key_tnet_src_left_start_route:
key_tnet_src_left_mid_route:
```

The route identifier MUST distinguish its electrical net, geometry, and routing
responsibility.

### 7.2. Individual diode routing

Use the component-oriented convention when the electrical net is relevant.

```yaml
diode_fnet_src_start_route:
diode_fnet_mir_start_route:

diode_tnet_src_end_route:
diode_tnet_mir_end_route:
```

A simplified diode-specific identifier MAY be used when the net is fixed or
already established by the routing context.

```yaml
diode_src_start_route:
diode_mir_start_route:
```

Use one form consistently for equivalent diode routes.

When the front-side and back-side diodes have separate routes, keep `f` and `b`
in the component token:

```yaml
diode_f_tnet_via_route:
diode_b_tnet_via_route:
diode_f_colrow_route:
diode_b_colrow_route:
diode_tnet_row_link_route:
```

These routes serve the same nets on two copper sides. The `f` and `b` tokens
name the placement of each diode footprint. Do not use `src` or `mir` for
front or back copper.

### 7.3. Diode-array routing

Use `diode_arr` as the component identifier.

```yaml
diode_arr_r1_link_route:
diode_arr_r2_link_route:
diode_arr_column_link_route:
```

When the electrical net is relevant, include it:

```yaml
diode_arr_fnet_r1_route:
diode_arr_tnet_c1_route:
```

Add `src` or `mir` only when separate source and mirrored definitions exist.

The array's physical placement does not by itself require a side token.

### 7.4. Other component routing

For MCU, battery, reset, power, display, and similar components, use
component-specific identifiers.

Examples:

```yaml
mcu_vcc_main_route:
mcu_gnd_main_route:

reset_rst_link_route:

power_vcc_main_route:

bat_bat_main_route:
```

The connection names MUST identify the relevant component and electrical
purpose.

Do not add a side token when the component has no mirrored counterpart.

### 7.5. Standalone net routing

Use:

```text
net_<net>_[<group>_][<scope>_][<segment>_]route
```

Examples:

```yaml
net_vcc_main_route:
net_gnd_main_route:
net_rst_link_route:
```

Use this convention when the connection is not primarily associated with one
component.

Do not use a component prefix for a route that serves several unrelated
components unless one component is the clear routing reference.

## 8. Mirror Naming Rules

Corresponding source and mirrored routes MUST preserve identical names except
for the side token.

Correct:

```yaml
key_fnet_src_c1_c2_r1_route:
key_fnet_mir_c1_c2_r1_route:

key_tnet_src_top_start_route:
key_tnet_mir_top_start_route:
```

Incorrect:

```yaml
key_fnet_src_c1_c2_r1_route:
key_fnet_mir_c2_c1_r1_route:
```

Do not reverse the logical group name only because the route is mirrored.

The names describe the same logical relationship in two geometries.

For routes without a mirrored counterpart, the side token still identifies the
geometry in which the route exists.

## 9. Identifier Construction Procedure

Use the following procedure when naming a new routing definition.

### Step 1. Identify the routing category

Determine whether the route belongs to a component or a standalone electrical
net.

Use the component-oriented grammar for component routing.

Use the `net_` grammar for standalone net routing.

### Step 2. Identify the electrical connection

Determine the electrical net or Ergogen net parameter.

Use `fnet`, `tnet`, or the established net identifier.

### Step 3. Identify the geometry

Determine whether the route applies to source geometry, mirrored geometry, or
both.

Use `src` or `mir` when separate definitions exist.

Otherwise, omit the side token.

### Step 4. Identify the logical group

Determine whether the route belongs to a reusable collection.

Add a group token only when it provides useful information.

### Step 5. Identify the local position

Determine whether the route's position relative to a component distinguishes it
from other routes.

Add `top`, `bottom`, `left`, `right`, or another established position token when
necessary.

### Step 6. Identify the route's responsibility

Determine whether the route is:

- A reusable segment.
- A scoped route.
- A scoped segment.

Use the corresponding segment and scope tokens.

Do not copy segment names from implementation dependencies.

### Step 7. Remove redundant tokens

Remove each optional token that does not help identify the route.

Do not remove a token if its removal makes the identifier ambiguous.

### Step 8. Validate symmetry and uniqueness

Verify that:

- The identifier is unique.
- The tokens appear in the specified order.
- The name identifies the intended routing responsibility.
- Mirrored counterparts differ only in `src` and `mir`.

## 10. Search and Organization

The naming convention MUST support searches by component, net, side, group,
scope, and segment.

### Find all source from-net key routes

```bash
rg 'key_fnet_src_.*_route'
```

### Find all mirrored to-net key routes

```bash
rg 'key_tnet_mir_.*_route'
```

### Find all routes in the `c1_c2` group

```bash
rg 'key_.*_c1_c2_.*_route'
```

### Find source and mirrored counterparts

```bash
rg 'c1_c2_r1_route'
```

### Find reusable start segments

```bash
rg '_start_route'
```

### Find diode-array routes

```bash
rg 'diode_arr_.*_route'
```

Place related definitions close to one another in the configuration.

When possible, organize definitions in this order:

1. Reusable general segments.
2. Specialized or scoped routes.
3. Corresponding mirrored definitions.
4. Related component connections.

Source and mirrored counterparts SHOULD be adjacent when this does not disrupt a
more useful logical grouping.

## 11. Validation Checklist

Before adding or renaming a route, verify all applicable conditions.

### Structure

- [ ] The identifier follows the correct naming grammar.
- [ ] The identifier uses lowercase `snake_case`.
- [ ] The identifier ends with `_route`.
- [ ] The tokens follow the required order.
- [ ] At least one meaningful group, scope, or segment is present.

### Semantics

- [ ] The component token identifies the associated hardware.
- [ ] The net token identifies the electrical connection or net parameter.
- [ ] The side token identifies source or mirrored geometry.
- [ ] The group token identifies a meaningful collection.
- [ ] The position token describes local placement.
- [ ] The segment token describes the named route's actual segment.
- [ ] The scope token describes the applicable specialization.

### Reuse

- [ ] The identifier does not reproduce its implementation.
- [ ] The identifier does not include inherited segment names without a semantic
      reason.
- [ ] Reusable segments and complete scoped routes have distinct names.
- [ ] The identifier does not duplicate the `where` expression.

### Mirroring

- [ ] Source and mirrored counterparts use `src` and `mir`.
- [ ] Corresponding identifiers differ only in the side token.
- [ ] Local positions are not confused with keyboard halves.

### Consistency

- [ ] The identifier is unique.
- [ ] Existing standardized tokens are reused.
- [ ] No redundant tokens remain.
- [ ] The identifier remains understandable without inspecting the routing
      coordinates.

## 12. Core Invariants

The following invariants are mandatory.

| Invariant           | Rule                                                                       |
| ------------------- | -------------------------------------------------------------------------- |
| Electrical identity | The net token identifies electrical connectivity, not routing geometry.    |
| Component identity  | The component token identifies the associated hardware.                    |
| Geometry            | `src` and `mir` identify original and mirrored geometries.                 |
| Mirror symmetry     | Corresponding mirrored identifiers differ only in the side token.          |
| Grouping            | A group identifies related routes, not necessarily a physical path.        |
| Position            | A position identifies local placement, not the keyboard half.              |
| Segmentation        | A segment identifies a part of the named route.                            |
| Scope               | A scope identifies a specific application or specialization.               |
| Reuse               | Names do not expose implementation dependencies.                           |
| Selection           | The `where` expression, not the identifier, defines exact point selection. |
| Conciseness         | Optional tokens are used only when they add necessary information.         |
| Uniqueness          | Every identifier identifies one routing definition.                        |

## 13. Final Naming Reference

| Routing type         | Naming pattern                                                            |
| -------------------- | ------------------------------------------------------------------------- |
| Component route      | `<component>_<net>_<side>_[<group>_][<position>_]<identifier>_route`      |
| Reusable segment     | `<component>_<net>_<side>_[<group>_][<position>_]<segment>_route`         |
| Scoped route         | `<component>_<net>_<side>_[<group>_][<position>_]<scope>_route`           |
| Scoped segment       | `<component>_<net>_<side>_[<group>_][<position>_]<scope>_<segment>_route` |
| Standalone net route | `net_<net>_[<group>_][<scope>_][<segment>_]route`                         |

For component routes, omit `<side>` when one definition serves both geometries.
For specialized component types, omit `<net>` only when its identity is fixed
and unambiguous within a documented component-specific pattern.

**Governing principle:** Each identifier MUST describe the route's own
electrical identity, geometric relationship, and routing responsibility. It MUST
NOT describe implementation details that belong in the route definition itself.
