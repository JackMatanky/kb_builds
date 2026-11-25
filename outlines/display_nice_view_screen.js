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
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }

  const shape = m.model.moveRelative(
    new m.models.Rectangle(10.8, 25.3),
    [-5.4, -13.4],
  );
  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
