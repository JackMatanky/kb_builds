"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD power slide switch.
 *
 * - Footprint: `ceoloide/power_switch_smd_side.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Footprint origin. +X points toward the toggle.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 2.6 x 6.7 mm body, actuator, feet, and tabs.
 * - Use `power_smd_side_switch` for the actuator clearance.
 *
 * Top view (not to scale):
 * ```text
 *                         +X
 *                          ^
 *                         +-------+
 *                         |       |  actuator: 1.5 x 1.3 mm
 *                         +-------+
 *        [ ] +---------------------------------------+ [ ]
 *            |                                       |
 *            |                   O                   |  body: 2.6 x 6.7 mm
 *            |                                       |
 *        [ ] +---------------------------------------+ [ ]
 *                    |_|      |_|      |_|  feet
 *        +Y <--------------------+
 *        O: footprint origin. The actuator is in one position.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _power:
 *     - what: power_smd_side
 *       where: power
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
        [2.795, -0.35],
        [2.795, -1.2],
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
