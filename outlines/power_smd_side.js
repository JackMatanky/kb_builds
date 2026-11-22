"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD power slide switch outline.
 *
 * - Footprint: `ceoloide/power_switch_smd_side.js` (Y negated for Maker.js +Y
 *   up).
 * - Origin: Footprint origin. +X points toward the side toggle.
 *
 * Parameters (YAML):
 * @param {boolean} [cutout=true]  `true` draws the combined clearance;
 *   `false` draws the switch body and the actuator.
 *
 * Output Geometry:
 * - `cutout: true`: A 4.4 x 6.7 mm clearance rectangle.
 * - `cutout: false`: A 2.6 x 6.7 mm switch body and an actuator polygon.
 *
 * Example:
 * ```yaml
 * outlines:
 *   _power:
 *     - what: power_smd_side
 *       where: power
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
    ? m.model.moveRelative(new m.models.Rectangle(4.4, 6.7), [-1.305, -3.35])
    : {
        models: {
          body: m.model.moveRelative(
            new m.models.Rectangle(2.6, 6.7),
            [-1.305, -3.35],
          ),
          actuator: new m.models.ConnectTheDots(true, [
            [1.295, -0.1],
            [2.595, -0.1],
            [2.645, -0.15],
            [2.845, -0.35],
            [2.845, -1.2],
            [2.645, -1.4],
            [1.295, -1.4],
          ]),
        },
      };

  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
