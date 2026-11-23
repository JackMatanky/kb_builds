# Ergogen Config Notes

These notes cover the pinned Ergogen 4.3.0 (`ceoloide/ergogen`, branch `v4.3.0`).
Each rule comes from a test build of the Jacked Rufous and Jacked Berryline configs.
Read `config.yaml.tmpl` for the matching skeleton.

## Preprocessing

- Ergogen runs `unnest`, `$extends`, `$params` and `$skip`, then `$concat`. All of them work inside one file.
- Ergogen has no include feature. A board needs one config file.
- `$extends` accepts a list of targets. The last target wins.
- Arrays merge by index. A column `tags: [pinky]` replaces a zone `tags: [key]`. Write tags as objects: `tags.key: true`.
- `$unset` removes an inherited key. Use it when a child needs `routes` and the parent has `route`, or the reverse.
- `$skip: true` removes an object. `$skip: false` leaves a `$skip` key in the object, and zones reject it. Do not use `$skip` as a switch.
- `$params` and `$args` replace text in the JSON of an object. Pick a token that nothing else uses, such as `PART`.
- A template with `$params` and no `$args` leaves an empty key behind, for example `templates: {}`.

## Units

- Ergogen evaluates units in order. The built-in `$default_*` units come first, so they cannot read your units.
- Use `points.key` for the default width, height, padding and spread.
- Units hold numbers only. A string unit such as a footprint name fails.
- A unit cannot read a value from a point. Radii and sizes that depend on point positions need unit math.

## Points

- Set `from_net` on the column. Override only the rows that differ.
- A key-level `adjust` cannot reference points of other zones. Use the zone `anchor` for that.
- Share a key block with `key.$extends: points.zones.<zone>.key`. Do not use YAML anchors.
- A zone mirror must exist before a later zone anchors to a `mirror_*` point. Define the mirror once and share it with `mirror.$extends`.
- Mirroring one zone gives the same axis as `ref` plus `distance / 2`. A zone that sits on the center line can reuse the same mirror.
- `where: key` selects every switch point, because every switch zone sets the `key` tag.

## Outlines

- The string shorthand `^name` stacks an outline. `name` adds it. `-name` subtracts it. `~name` intersects it.
- A `path` outline with an `arc` segment builds an arch from three anchors. Close the shape with a `line` segment.
- A `polygon` outline accepts anchors, so it can use named corner points.

## Footprints and routes

- Inherit a route entry with `$extends: pcbs.<name>.footprints.<entry>`. Do not use `<<:`.
- Keep route strings, `where` selectors and net names as they are. `AGENTS.md` reserves them for the board owner.
- A diode preset does not drive the footprints. The `diode*` entries must match the chosen preset.

## Proving a refactor

1. Build the board before the change with `mise run assemble <config> <dir>`, then `ergogen <dir> -o <out> --debug`.
2. Build it again after the change.
3. Compare `source/canonical.yaml`, `points/points.yaml`, `outlines/*.dxf` and the `.kicad_pcb` file.
4. Run `mise run drc` on both PCBs and compare the counts.
5. A change that only restructures the config must give the same points, outlines and copper.

`mise run gate` compares kb_footprints refs, not config changes. Its signature list changes between runs on the same files, so do not use it as proof of a config refactor.
