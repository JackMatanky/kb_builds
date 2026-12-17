"use strict";

const m = require("makerjs");

/**
 * Side-actuated SMD slide switch.
 *
 * - Footprints: `ceoloide/power_switch_smd_side.js` and
 *   `kb_footprints/ergogen/switch_smd_side.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Footprint origin. +X points toward the toggle.
 *
 * Parameters (YAML): side: F (default) or B.
 *
 * Output Geometry:
 * - A 2.6 x 6.7 mm body, actuator, feet, and tabs.
 * - Use `switch_smd_side_actuator` for the actuator clearance.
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
 *     - what: switch_smd_side
 *       where: power
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const RECTS = {
  body: { w: 2.6, h: 6.7, x: -1.305, y: -3.35 },
  foot1: { w: 0.9, h: 0.4, x: -2.205, y: -2.45 },
  foot2: { w: 0.9, h: 0.4, x: -2.205, y: 0.55 },
  foot3: { w: 0.9, h: 0.4, x: -2.205, y: 2.05 },
  tabTopLeft: { w: 0.66, h: 0.5, x: -1.305, y: 3.35 },
  tabTopRight: { w: 0.66, h: 0.5, x: 0.635, y: 3.35 },
  tabBotLeft: { w: 0.66, h: 0.5, x: -1.305, y: -3.85 },
  tabBotRight: { w: 0.66, h: 0.5, x: 0.635, y: -3.85 },
};

const ACTUATOR_POINTS = [
  [1.295, -0.1],
  [2.595, -0.1],
  [2.645, -0.15],
  [2.845, -0.35],
  [2.845, -1.2],
  [2.645, -1.4],
  [1.295, -1.4],
];

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const rect = ({ w, h, x, y }) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [x, y]);

// ----------------------------------------------------------- //
//                           Checks                            //
// ----------------------------------------------------------- //

const checkConfig = (config, name) => {
  for (const key of Object.keys(config)) {
    if (key !== "side") throw new Error(`Unexpected key "${key}" in ${name}!`);
  }
  if (config.side !== undefined && config.side !== "F" && config.side !== "B") {
    throw new Error(`side must be "F" or "B" in ${name}!`);
  }
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const SHAPE = {
  models: {
    ...Object.fromEntries(
      Object.entries(RECTS).map(([part, spec]) => [part, rect(spec)]),
    ),
    actuator: new m.models.ConnectTheDots(true, ACTUATOR_POINTS),
  },
};

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  checkConfig(config, name);
  const shape = config.side === "B" ? m.model.mirror(SHAPE, false, true) : SHAPE;
  const bbox = m.measure.modelExtents(shape);
  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
