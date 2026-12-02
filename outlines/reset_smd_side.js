"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD tactile reset switch.
 *
 * - Footprint: `ceoloide/reset_switch_smd_side.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Switch body center. +Y points toward the button.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 3.5 x 2.9 mm body, 2.6 x 1 mm actuator, and feet.
 * - Use `reset_smd_side_button` for the actuator clearance.
 *
 * Top view (not to scale):
 * ```text
 *                    +Y
 *                     ^
 *                +----------+  clearance: 3.0 x 1.5
 *                | button   |  button: 2.6 x 1.0
 *           +----+----------+----+
 *       foot|                    |foot
 *           |         O          |  body: 3.5 x 2.9
 *       foot|                    |foot
 *           +--------------------+----> +X
 *       O: switch body center.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _reset:
 *     - what: reset_smd_side
 *       where: reset
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const RECTS = {
  body: { w: 3.5, h: 2.9, x: -1.75, y: -1.15 },
  footLeft1: { w: 0.6, h: 0.7, x: -2.35, y: 0.55 },
  footLeft2: { w: 0.6, h: 0.7, x: -2.35, y: -0.95 },
  footRight1: { w: 0.6, h: 0.7, x: 1.75, y: 0.55 },
  footRight2: { w: 0.6, h: 0.7, x: 1.75, y: -0.95 },
  actuator: { w: 2.6, h: 1.0, x: -1.3, y: 1.75 },
};

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const rect = ({ w, h, x, y }) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [x, y]);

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

const SHAPE = {
  models: Object.fromEntries(
    Object.entries(RECTS).map(([part, spec]) => [part, rect(spec)]),
  ),
};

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
