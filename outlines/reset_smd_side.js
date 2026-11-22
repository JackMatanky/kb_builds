"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD tactile reset switch outline.
 *
 * Footprint: ceoloide/reset_switch_smd_side.js (Y negated for Maker.js +Y up)
 * Origin:    Switch body center; +Y toward the side-actuated button
 *
 * Parameters (YAML):
 * @param {boolean} [cutout=true]  `true` for combined body + button clearance;
 *   `false` for body + actuator.
 *
 * Output Geometry:
 * - `cutout: true`  — 4.7 x 4.5 mm clearance rectangle
 * - `cutout: false` — 4.7 x 3.5 mm body + 2.6 x 1.0 mm actuator rectangle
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
    ? m.model.moveRelative(new m.models.Rectangle(4.7, 4.5), [-2.35, -1.75])
    : {
        models: {
          body: m.model.moveRelative(
            new m.models.Rectangle(4.7, 3.5),
            [-2.35, -1.75],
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
