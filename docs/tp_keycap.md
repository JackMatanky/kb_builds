# TrackPoint keycap clearance (`tp_keycap`)

The `tp_keycap` task makes prototype STL files for the Jacked Rufous boards.
The task reads the switch poses from a built PCB. It checks all compatible Choc
switches. It cuts only the keycaps that touch the TrackPoint clearance
envelope. The task uses separate envelopes for the cap and the extension.

```sh
mise run tp_keycap path/to/board.kicad_pcb --spec path/to/measured.json
```

Use the `--out` option to set the output directory. Use a fresh directory.
The default is `tp_keycaps` next to the PCB. The task publishes the STL files
and `manifest.json` together. The task does not write converted meshes next to
the model files.

## Spec file

The JSON spec file needs these fields:

| Field                  | Value                                                                                        |
| ---------------------- | -------------------------------------------------------------------------------------------- |
| `supplier`             | `jlcpcb` or `pcbway`, for the manifest                                                       |
| `clearance_mm`         | Positive XYZ margins in the neutral keycap frame                                             |
| `key_travel_mm`        | Positive full switch travel along keycap Z                                                   |
| `tp_deflection_mm`     | Positive maximum displacement of the TrackPoint parts                                        |
| `copper_separation_mm` | Positive distance between the outer copper faces                                             |
| `min_wall_mm`          | Positive wall target for manual inspection                                                   |
| `protected_boxes_mm`   | List of `[[xmin,ymin,zmin],[xmax,ymax,zmax]]` boxes for the stems and supports               |
| `tp_ref`               | TrackPoint footprint reference, such as `TP1`                                                |
| `trackpoint_parts`     | Object with `cap` and `extension` entries. Each has `model`, `offset_mm`, and `rotation_deg` |
| `uncut_keycap`         | Path to a neutral, closed, one-solid keycap STL or STEP                                      |
| `keycap_offset_mm`     | XYZ offset of the neutral cap in the switch footprint frame                                  |
| `keycap_rotation_deg`  | XYZ KiCad model rotation for the neutral cap                                                 |

Mesh paths are relative to the spec file. Each TrackPoint part pose uses the
frame of the PCB TrackPoint cap model. It does not use the footprint origin.
Rotations use the KiCad model conventions. The positive Z axis of the neutral
cap points away from the switch.

## Source mesh

Use a source mesh that you have permission to manufacture. The
[neutral MBK STL][kim-mbk] from Infused Kim passes the solid check. The
existing MBK visualization STEP does not pass the solid check. Check the source
license before you use a mesh for manufacturing.

## Limits

The protected boxes are conservative. They can remove more material than the
rounded parts need. The task rejects cuts that reach the protected regions. The
task does not certify the wall thickness or the fit. Before you order, measure
the walls. Test a printed sample through the full key and TrackPoint movement.

[kim-mbk]: https://github.com/infused-kim/kb_keycaps_trackpoint/tree/main/keycaps/mbk
