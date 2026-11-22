"use strict";

const m = require("makerjs");

/**
 * Seeed Studio XIAO / XIAO nRF52840 Plus outline.
 *
 * - Footprint: `mcu_xiao_nrf52840_plus.js` (Y negated for Maker.js +Y up).
 * - Origin: Module center. +Y points toward the USB-C port.
 *
 * Parameters (YAML):
 * @param {boolean} [cutout=true]  `true` draws the USB-C port cutout;
 *   `false` draws the PCB body and the USB-C port.
 *
 * Output Geometry:
 * - `cutout: true`: A 9.0 x 7.35 mm rounded rectangle (R0.5) for the USB-C
 *   port.
 * - `cutout: false`: A 17.78 x 20.955 mm PCB body (R1.905) and the USB-C
 *   port.
 *
 * Example:
 * ```yaml
 * outlines:
 *   _mcu:
 *     - what: mcu_xiao
 *       where: mcu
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

  const usb = m.model.moveRelative(
    new m.models.RoundRectangle(9, 7.35, 0.5),
    [-4.5, 4.701],
  );

  const shape = cutout
    ? usb
    : {
        models: {
          body: m.model.moveRelative(
            new m.models.RoundRectangle(17.78, 20.955, 1.905),
            [-8.89, -10.414],
          ),
          usb,
        },
      };

  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
