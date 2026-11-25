"use strict";

const m = require("makerjs");

/**
 * USB-C case clearance for the Seeed XIAO module.
 *
 * - Footprint: `mcu_xiao_nrf52840_plus.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Module center. +Y points toward the USB-C port.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - A 9 x 7.35 mm rounded rectangle with a 0.5 mm corner radius.
 *
 * Top view with component for context (not to scale):
 * The output contains only the clearance.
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
 *   _mcu_cutout:
 *     - what: mcu_xiao_usb
 *       where: mcu
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }
  const shape = m.model.moveRelative(
    new m.models.RoundRectangle(9, 7.35, 0.5),
    [-4.5, 4.701],
  );
  const bbox = m.measure.modelExtents(shape);
  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
