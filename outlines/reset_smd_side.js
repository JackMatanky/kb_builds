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
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set();
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const shape = {
    models: {
      body: m.model.moveRelative(
        new m.models.Rectangle(3.5, 2.9),
        [-1.75, -1.15],
      ),
      footLeft1: m.model.moveRelative(
        new m.models.Rectangle(0.6, 0.7),
        [-2.35, 0.55],
      ),
      footLeft2: m.model.moveRelative(
        new m.models.Rectangle(0.6, 0.7),
        [-2.35, -0.95],
      ),
      footRight1: m.model.moveRelative(
        new m.models.Rectangle(0.6, 0.7),
        [1.75, 0.55],
      ),
      footRight2: m.model.moveRelative(
        new m.models.Rectangle(0.6, 0.7),
        [1.75, -0.95],
      ),
      actuator: m.model.moveRelative(
        new m.models.Rectangle(2.6, 1.0),
        [-1.3, 1.75],
      ),
    },
  };

  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
