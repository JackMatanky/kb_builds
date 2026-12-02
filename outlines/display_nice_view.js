"use strict";

const m = require("makerjs");

/**
 * nice!view OLED display module outline.
 *
 * - Footprint: `ceoloide/display_nice_view.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: PCB center. +Y points away from the 5-pin header.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 14 x 36 mm PCB, a 10.8 x 25.3 mm screen, and a header.
 * - Use `display_nice_view_screen` for the switchplate cutout.
 *
 * Top view (not to scale):
 * ```text
 *                       +Y
 *                        ^
 *          +---------------------------+
 *          |                           |
 *          | +-----------------------+ |
 *          | |                       | |
 *          | |                       | |
 *          | |                       | |
 *          | |        screen         | |  10.8 x 25.3
 *          | |                       | |
 *          | |          O            | |  PCB: 14 x 36
 *          | |                       | |
 *          | |                       | |
 *          | |                       | |
 *          | |                       | |
 *          | |                       | |
 *          | +-----------------------+ |
 *          |                           |
 *          +-[       header          ]-+----> +X
 *       O: PCB center. Screen is offset from the PCB center.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _oled:
 *     - what: display_nice_view
 *       where: oled
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const BODY = { w: 14, h: 36, r: 0.5, x: -7, y: -18 };
const SCREEN = { w: 10.8, h: 25.3, x: -5.4, y: -13.4 };
const HEADER = { w: 12.82, h: 2.66, r: 0.1, x: -6.41, y: -18.03 };

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const rect = ({ w, h, x, y }) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [x, y]);

const roundRect = ({ w, h, r, x, y }) =>
  m.model.moveRelative(new m.models.RoundRectangle(w, h, r), [x, y]);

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
    body: roundRect(BODY),
    screen: rect(SCREEN),
    header: roundRect(HEADER),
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
