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
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set();
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const screen = m.model.moveRelative(
    new m.models.Rectangle(10.8, 25.3),
    [-5.4, -13.4],
  );

  const shape = {
    models: {
      body: m.model.moveRelative(
        new m.models.RoundRectangle(14, 36, 0.5),
        [-7, -18],
      ),
      screen,
      header: m.model.moveRelative(
        new m.models.RoundRectangle(12.82, 2.66, 0.1),
        [-6.41, -18.03],
      ),
    },
  };

  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
