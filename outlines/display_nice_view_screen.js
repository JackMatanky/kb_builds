"use strict";

const m = require("makerjs");

/**
 * nice!view screen cutout.
 *
 * - Footprint: `ceoloide/display_nice_view.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: PCB center. +Y points away from the header.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 10.8 x 25.3 mm screen rectangle.
 *
 * Top view with component for context (not to scale):
 * The output contains only the clearance.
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
 *   _oled_screen:
 *     - what: display_nice_view_screen
 *       where: oled
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const SCREEN = { w: 10.8, h: 25.3, x: -5.4, y: -13.4 };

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

const SHAPE = m.model.moveRelative(new m.models.Rectangle(SCREEN.w, SCREEN.h), [
  SCREEN.x,
  SCREEN.y,
]);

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
