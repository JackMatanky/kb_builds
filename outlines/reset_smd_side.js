"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD tactile reset switch outline.
 *
 * - Footprint: `ceoloide/reset_switch_smd_side.js` (Y negated for Maker.js +Y
 *   up).
 * - Origin: Switch body center. +Y points toward the side button.
 *
 * Parameters (YAML):
 * @param {boolean} [cutout=true]  `true` draws the combined clearance;
 *   `false` draws the switch body and the actuator.
 *
 * Output Geometry:
 * - `cutout: true`: A 3.0 x 1.5 mm actuator clearance rectangle.
 * - `cutout: false`: A 3.5 x 2.9 mm body, 2.6 x 1.0 mm actuator, and SMD feet.
 *
 * Example:
 * ```yaml
 * outlines:
 *   _reset:
 *     - what: reset_smd_side
 *       where: reset
 *       cutout: false
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["cutout"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const cutout = Boolean(config.cutout ?? true);

  const shape = cutout
    ? m.model.moveRelative(new m.models.Rectangle(3.0, 1.5), [-1.5, 1.5])
    : {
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
