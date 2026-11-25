"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD power switch case clearance.
 *
 * - Footprint: `ceoloide/power_switch_smd_side.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Footprint origin. +X points toward the toggle.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 2.5 x 3.5 mm actuator travel slot.
 * - The slot allows 0.35 mm at each end for 1.5 mm of travel.
 * - It allows 0.5 mm on each side along the actuator projection.
 * - Verify the travel and fit before fabrication.
 *
 * Top view with component for context (not to scale):
 * The output contains only the clearance.
 * ```text
 *                         +X
 *                          ^
 *                 +-----------------------+
 *                 |  +-------+   +-------+|  slot: 2.5 x 3.5 mm
 *                 |  |       |   |       ||  actuator positions
 *                 |  +-------+   +-------+|  1.5 x 1.3 mm each
 *        [ ] +----+-----------------------+----------+ [ ]
 *            |                                       |
 *            |                   O                   |  body: 2.6 x 6.7 mm
 *            |                                       |
 *        [ ] +---------------------------------------+ [ ]
 *                    |_|      |_|      |_|  feet
 *        +Y <--------------------+
 *        O: footprint origin. The shown travel is an assumption.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _power_cutout:
 *     - what: power_smd_side_switch
 *       where: power
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }
  const shape = m.model.moveRelative(
    new m.models.Rectangle(2.5, 3.5),
    [0.795, -1.75],
  );
  const bbox = m.measure.modelExtents(shape);
  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
