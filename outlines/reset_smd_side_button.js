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
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }
  const shape = m.model.moveRelative(
    new m.models.Rectangle(3, 1.5),
    [-1.5, 1.5],
  );
  const bbox = m.measure.modelExtents(shape);
  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
