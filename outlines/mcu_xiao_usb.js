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

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const USB = { w: 9, h: 7.35, r: 0.5, x: -4.5, y: 4.701 };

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

const SHAPE = m.model.moveRelative(
  new m.models.RoundRectangle(USB.w, USB.h, USB.r),
  [USB.x, USB.y],
);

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
