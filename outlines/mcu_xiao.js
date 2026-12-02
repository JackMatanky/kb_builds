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

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const PARTS = {
  body: { w: 17.78, h: 20.955, r: 1.905, x: -8.89, y: -10.414 },
  usb: { w: 9, h: 7.35, r: 0.5, x: -4.5, y: 4.701 },
};

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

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
  models: Object.fromEntries(
    Object.entries(PARTS).map(([part, spec]) => [part, roundRect(spec)]),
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
