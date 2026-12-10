# Build circular TrackPoint keycap previews

**Goal:** `mise run build <config>` produces the normal PCB and a KiCad preview with custom circular notches.

**Design:** Ergogen resolves switch and TrackPoint positions. The existing `tp_keycap` code cuts the meshes after Ergogen and before the build publishes its output. The normal PCB stays separate from the prototype.

**Scope:** Start with Rufous Flex 3i SW. Validate Rufous, Flex 3i, Flex 5i, and Berryline TP before you enable each. Berryline TB must still build without cutter inputs or mesh dependencies.

## 1. Define the config contract

- [ ] Use an explicit `meta.tp_keycap` block. First test that the pinned Ergogen version accepts it.
- [ ] Select the TrackPoint footprint by reference. Get the axis from its cap model origin, including the XY offset.
- [ ] Set the nominal cap radius and radial allowance. The cut radius is their sum.
- [ ] Put the approved neutral mesh, its mounting pose, and stem protection in a reusable profile beside the configs.
- [ ] Resolve the profile path from the config directory. Resolve the mesh path from the profile directory.
- [ ] Do not use `/tmp`, a home directory, or a viewer cache for source assets.
- [ ] Reject missing profiles, invalid dimensions, and missing or ambiguous axes. Name the config and invalid field in the error.

Proposed metadata with illustrative values only:

```yaml
meta:
  tp_keycap:
    tp_ref: TP1
    cap_radius_mm: 4.25
    radial_allowance_mm: 1.10
    profile: ./tp_keycap/mbk.json
```

Confirm the dimensions against the physical cap, its movement, and the supplier process. The earlier pilot used a 10.7 mm cutter. That result does not approve these values for production.

## 2. Add the radius-driven cut to `tp_keycap`

- [ ] Add geometry tests before changing `.mise/lib/tp_keycap.py`. Include a rotated back-side switch and a nonzero cap offset.
- [ ] Reuse the board reader and the model transforms. Use a vertical TrackPoint axis for this workflow.
- [ ] Apply one cylinder at the same board XY to every compatible switch. Transform the axis into each neutral keycap frame.
- [ ] Extend the cylinder beyond each mesh's Z bounds. This gives a full-height cut without a STEP-derived height window.
- [ ] Cut only actual mesh intersections. Do not use a list of switch references.
- [ ] Use an approved uncut mesh. Do not use the stock notched STEP as the source.
- [ ] Keep stem protection and solid validation. Reject cuts that remove the cap, split the mesh, or reach protected material.
- [ ] Export STL and WRL models. Write a preview PCB with relative model paths.
- [ ] Change only the model entry for each cut keycap. Record the axis, radius, changed references, and mesh identity in the manifest.
- [ ] Report a zero-cut result explicitly. Keep the standalone task and share the cutter and export code.

The cylinder spans the full keycap height, so vertical switch travel does not change the notch. The allowance still needs to cover lateral movement. Check that the cap and extension fit inside the same radial envelope.

## 3. Integrate with `.mise/tasks/build`

- [ ] Test configs with and without `meta.tp_keycap`. Without the block, skip the cutter and its dependencies.
- [ ] Run the cutter against the staged PCB, not the previous build. Select the PCB that contains the named TrackPoint.
- [ ] Fail if no PCB matches or more than one PCB matches. Do not select the first file by default.
- [ ] Put the preview and models in a `tp_keycaps/` subdirectory. Keep the model paths valid after a directory move.
- [ ] Finish the cutter before the build archives or replaces its output. Preserve the previous output if the cutter fails.
- [ ] Test default and explicit output paths. Preserve the rule that explicit output does not create an archive.
- [ ] Print the final preview path after a successful build. Do not print the staging path.

Expected output:

```text
output/config_3i_sw/
  jacked_rufous_flex_3i_sw.kicad_pcb
  tp_keycaps/
    jacked_rufous_flex_3i_sw_preview.kicad_pcb
    tp_keycap_S23.stl
    tp_keycap_S23.wrl
    ...
    manifest.json
```

## 4. Verify and release

- [ ] Run focused cutter, preview, and build tests. Then run `mise run test` and `mise run lint`.
- [ ] Build Flex 3i SW. Compare S23, S24, and S26 with the pilot. Investigate any difference in key selection.
- [ ] Compare the preview PCB with the normal PCB. Only the selected keycap model entries may differ.
- [ ] Open the published preview in KiCad 8. Check the FFC, notch alignment, and model paths after the staging move.
- [ ] Force a cutter error after a successful build. Confirm that the previous PCB and preview do not change.
- [ ] Move the TrackPoint in a test fixture. Confirm that the cut moves and the key selection changes when expected.
- [ ] Enable each remaining board after its geometry and preview checks pass. Keep unverified configs on the normal build path.
- [ ] Update `README.md` with the build command, config fields, output paths, and failure behavior.
- [ ] Measure the walls and test a physical sample before you place a production order. A successful build does not prove physical fit.
