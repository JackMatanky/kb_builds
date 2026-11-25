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
 * - `cutout: true`: A 2.0 x 3.8 mm actuator travel slot.
 * - `cutout: false`: A 2.6 x 6.7 mm switch body, actuator polygon, and SMD feet.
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
    ? m.model.moveRelative(new m.models.Rectangle(2.0, 3.8), [1.1, -1.9])
    : {
        models: {
          body: m.model.moveRelative(
            new m.models.Rectangle(2.6, 6.7),
            [-1.305, -3.35],
          ),
          foot1: m.model.moveRelative(
            new m.models.Rectangle(0.9, 0.4),
            [-2.205, 1.3],
          ),
          foot2: m.model.moveRelative(
            new m.models.Rectangle(0.9, 0.4),
            [-2.205, -1.7],
          ),
          foot3: m.model.moveRelative(
            new m.models.Rectangle(0.9, 0.4),
            [-2.205, -3.2],
          ),
          tabTopLeft: m.model.moveRelative(
            new m.models.Rectangle(0.66, 0.5),
            [-1.305, 3.35],
          ),
          tabTopRight: m.model.moveRelative(
            new m.models.Rectangle(0.66, 0.5),
            [0.635, 3.35],
          ),
          tabBotLeft: m.model.moveRelative(
            new m.models.Rectangle(0.66, 0.5),
            [-1.305, -3.85],
          ),
          tabBotRight: m.model.moveRelative(
            new m.models.Rectangle(0.66, 0.5),
            [0.635, -3.85],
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
