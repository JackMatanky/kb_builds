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

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const RECTS = {
  body: { w: 2.6, h: 6.7, x: -1.305, y: -3.35 },
  foot1: { w: 0.9, h: 0.4, x: -2.205, y: 1.3 },
  foot2: { w: 0.9, h: 0.4, x: -2.205, y: -1.7 },
  foot3: { w: 0.9, h: 0.4, x: -2.205, y: -3.2 },
  tabTopLeft: { w: 0.66, h: 0.5, x: -1.305, y: 3.35 },
  tabTopRight: { w: 0.66, h: 0.5, x: 0.635, y: 3.35 },
  tabBotLeft: { w: 0.66, h: 0.5, x: -1.305, y: -3.85 },
  tabBotRight: { w: 0.66, h: 0.5, x: 0.635, y: -3.85 },
};

const ACTUATOR_POINTS = [
  [1.295, -0.1],
  [2.595, -0.1],
  [2.645, -0.15],
  [2.795, -0.35],
  [2.795, -1.2],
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

const assertNoKeys = (config, name) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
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
