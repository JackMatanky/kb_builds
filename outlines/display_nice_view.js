"use strict";

const m = require("makerjs");

/**
 * nice!view OLED display outline.
 *
 * - Footprint: `ceoloide/display_nice_view.js` (Y negated for Maker.js +Y up).
 * - Origin: Module PCB center. +Y points away from the 5-pin header.
 *
 * Parameters (YAML):
 * @param {boolean} [cutout=true]  `true` draws the active screen cutout;
 *   `false` draws the PCB, active screen, and header.
 *
 * Output Geometry:
 * - `cutout: true`: A 10.8 x 25.3 mm active screen rectangle.
 * - `cutout: false`: A 14 x 36 mm PCB (R0.5), the active screen, and a
 *   12.82 x 2.66 mm 5-pin header box.
 *
 * Example:
 * ```yaml
 * outlines:
 *   _oled:
 *     - what: display_nice_view
 *       where: oled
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

  const screen = m.model.moveRelative(
    new m.models.Rectangle(10.8, 25.3),
    [-5.4, -13.4],
  );

  const shape = cutout
    ? screen
    : {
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
