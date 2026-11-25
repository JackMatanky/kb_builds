"use strict";

const m = require("makerjs");

/**
 * Seeed Studio XIAO / XIAO nRF52840 Plus module.
 *
 * - Footprint: `mcu_xiao_nrf52840_plus.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Module center. +Y points toward the USB-C port.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 17.78 x 20.955 mm PCB with 1.905 mm corner radius and the USB-C port.
 * - Use `mcu_xiao_usb` for the USB-C clearance.
 *
 * Top view (not to scale):
 * ```text
 *                       +Y
 *                        ^
 *                +---------------+
 *                | USB clearance |  9.0 x 7.35
 *       +--------+---------------+--------+
 *       |        |               |        |
 *       |        +---------------+        |
 *       |                                 |
 *       |                                 |
 *       |                O                |  PCB: 17.78 x 20.955
 *       |                                 |
 *       |                                 |
 *       |                                 |
 *       |                                 |
 *       +---------------------------------+----> +X
 *       O: module center. Clearance corner radius: 0.5 mm.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _mcu:
 *     - what: mcu_xiao
 *       where: mcu
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set();
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const usb = m.model.moveRelative(
    new m.models.RoundRectangle(9, 7.35, 0.5),
    [-4.5, 4.701],
  );

  const shape = {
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
