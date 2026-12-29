"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD switch case clearance.
 *
 * - Footprints: `ceoloide/power_switch_smd_side.js` and
 *   `kb_footprints/ergogen/switch_smd_side.js`.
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
 *     - what: switch_smd_side_actuator
 *       where: power
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const SLOT = { w: 2.5, h: 3.5, r: 0.05, x: 0.795, y: -1.75 };

// ----------------------------------------------------------- //
//                           Checks                            //
// ----------------------------------------------------------- //

const assertNoKeys = (config, name) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

// RoundRectangle avoids Maker.js outline() returning null at -90 deg.
const SHAPE = m.model.moveRelative(
  new m.models.RoundRectangle(SLOT.w, SLOT.h, SLOT.r),
  [SLOT.x, SLOT.y],
);

const BBOX = m.measure.modelExtents(SHAPE);

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  assertNoKeys(config, name);
  return [
    () => [m.model.clone(SHAPE), { low: [...BBOX.low], high: [...BBOX.high] }],
    units,
  ];
};
