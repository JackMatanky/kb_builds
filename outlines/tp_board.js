"use strict";

const m = require("makerjs");

/**
 * Lenovo ThinkPad TrackPoint controller PCB outline.
 *
 * - Footprint: `trackpoint_mount.js` (t460s).
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: TrackPoint stick center. The controller PCB sits to +X.
 *
 * Parameters (YAML):
 * None. An extra key throws an error.
 *
 * Output Geometry:
 * - Closed perimeter of the L-shaped `t460s` TrackPoint controller PCB.
 * - An internal line that matches the footprint's board drawing.
 *
 * Top view (not to scale):
 * ```text
 *                    +Y
 *                     ^
 *                     |       +------------+
 *                     |       |            |
 *              +--------------+            |
 *           O  |      |                    |
 *     ----------+-----+                    +----> +X
 *                             |            |
 *                             |            |
 *                             +------------+
 *       O: TrackPoint stick center. PCB perimeter is not to scale.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _tp_board:
 *     - what: tp_board
 *       where: trackpoint
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const BOARD_SEGMENTS = [
  { from: [38.25, 12.25], to: [22.25, 12.25] },
  { from: [22.25, 2.75], to: [22.25, 12.25] },
  { from: [22.25, -2.75], to: [22.25, 2.75] },
  { from: [22.25, 2.75], to: [6.25, 2.75] },
  { from: [22.25, -2.75], to: [6.25, -2.75] },
  { from: [38.25, -22.25], to: [38.25, 12.25] },
  { from: [38.25, -22.25], to: [22.25, -22.25] },
  { from: [22.25, -22.25], to: [22.25, -2.75] },
  { from: [6.25, -2.75], to: [6.25, 2.75] },
];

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
  paths: Object.fromEntries(
    BOARD_SEGMENTS.map(({ from: [x1, y1], to: [x2, y2] }, i) => [
      `s${i}`,
      new m.paths.Line([x1, -y1], [x2, -y2]),
    ]),
  ),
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
