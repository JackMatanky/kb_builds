# Jacked Berryline

The Rufous-style layout on a Seeed XIAO nRF52840 Plus, with a nice!view display,
a battery connector and a power switch.

## Variants

| Config                | Pointing device                          |
| --------------------- | ---------------------------------------- |
| `ergogen/config_tp.yaml` | TrackPoint with FFC connector and reset. |
| `ergogen/config_tb.yaml` | Trackball, wired through an 8-pin FFC.   |

`ergogen/versions/config.yaml` is an older config kept for reference.

## Build

From `kb_builds/`:

```sh
mise run build kb_jacked_berryline/ergogen/config_tp.yaml out/berryline-tp
mise run gate  kb_jacked_berryline/ergogen/config_tb.yaml
```

Both variants export `preview_front.svg` and `preview_back.svg`. They show
component positions only, without traces or silkscreen.

## Notes

- `output/` holds generated PCBs and timestamped archives. It is not source.
- Footprints: `mcu_xiao_plus`, `conn_ffc_hirose_8p` and `switch_smd_side` from
  `kb_footprints`, plus ceoloide parts.
