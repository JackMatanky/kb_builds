# Jacked Rufous

"A Rufous style keyboard, on steroids." It has Choc v1 switches and a TrackPoint
with its own reset switch. It also has an FFC connector, a roller encoder, and a
nice!view display. A battery connector and a power switch complete the board.

## Files

| Path                                | Purpose                                                      |
| ----------------------------------- | ------------------------------------------------------------ |
| `ergogen/config.yaml`               | Main board config. It is a flex board with flex bridges.     |
| `ergogen/config_proto_flex_fb.yaml` | Flex prototype with serpentine flex bridges.                 |
| `ergogen/versions/`                 | Older and retired configs, kept for reference.               |
| `ergogen/tp_keycap/`                | Inputs for the TrackPoint keycap clearance task.             |
| `zmk/jacked_rufous.overlay`         | ZMK devicetree overlay for the board.                        |
| `diode_matrix.md`                   | Switch matrix, encoder pinout and mechanical layout notes.   |
| `assets/`                           | Diagrams for the matrix and scan principle.                  |
| `output/`                           | Generated PCBs and archives. Not source.                     |

## Build

From `kb_builds/`:

```sh
mise run build kb_jacked_rufous/ergogen/config.yaml out/rufous
mise run gate  kb_jacked_rufous/ergogen/config.yaml
```

## Notes

- Both configs build each flex bridge with `outlines/flex_bridge.js`.
  See `diode_matrix.md` for sizing and layout.
- Use `mise run tp_keycap` to cut TrackPoint keycaps. See `../docs/tp_keycap.md`.
- Footprints come from `kb_footprints` (XIAO, TrackPoint, encoder, FFC) and ceoloide.
