"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD reset switch case clearance.
 *
 * - Footprint: `ceoloide/reset_switch_smd_side.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Switch body center. +Y points toward the button.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 3 x 1.5 mm actuator clearance rectangle.
 *
 * Top view with component for context (not to scale):
 * The output contains only the clearance.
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
 *   _reset_cutout:
 *     - what: reset_smd_side_button
 *       where: reset
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const BUTTON = { w: 3, h: 1.5, x: -1.5, y: 1.5 };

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

const SHAPE = m.model.moveRelative(new m.models.Rectangle(BUTTON.w, BUTTON.h), [
  BUTTON.x,
  BUTTON.y,
]);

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
