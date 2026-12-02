"use strict";

const m = require("makerjs");

/**
 * SOD-123 surface-mount diode, 1N4148W nominal dimensions.
 *
 * - Footprint: `ceoloide/diode_tht_sod123.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Diode body center. Cathode is at -X (footprint pad 1).
 * - Source: `kb_parts/diode_tht_sod123/diode_1n4148w_t4.webp`.
 *
 * Parameters (YAML): None.
 *
 * Output Geometry:
 * - Body: 2.70 x 1.55 mm. Overall length: 3.70 mm.
 * - Two 0.55 mm wide terminals, each extending 0.50 mm from the body.
 * - Cathode band: visual estimate. The source does not give dimensions.
 * - Terminals show the component metal, not PCB copper pads.
 *
 * Top view (not to scale):
 * ```text
 *                         +Y
 *                          ^
 *              +-----------------------+
 *              |  | |                  |  body: 2.70 x 1.55
 *         +----+  | |        O         +----+
 *         |    |  | |                  |    |  terminals: 0.55 wide
 *         +----+  | |                  +----+----> +X
 *              +-----------------------+
 *                 band       O: body center
 *         |<---------- 3.70 mm ----------->|
 *         cathode (pad 1)        anode (pad 2)
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _diode:
 *     - what: diode_tht_sod123
 *       where: diode
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const RECTS = {
  body: { w: 2.7, h: 1.55, x: -1.35, y: -0.775 },
  cathode: { w: 0.5, h: 0.55, x: -1.85, y: -0.275 },
  anode: { w: 0.5, h: 0.55, x: 1.35, y: -0.275 },
  band: { w: 0.15, h: 1.55, x: -1.05, y: -0.775 },
};

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const rect = ({ w, h, x, y }) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [x, y]);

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
    Object.entries(RECTS).map(([part, spec]) => [part, rect(spec)]),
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
