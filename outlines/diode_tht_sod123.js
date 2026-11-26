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
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }

  const rectangle = (width, height, x, y) =>
    m.model.moveRelative(new m.models.Rectangle(width, height), [x, y]);
  const shape = {
    models: {
      body: rectangle(2.7, 1.55, -1.35, -0.775),
      cathode: rectangle(0.5, 0.55, -1.85, -0.275),
      anode: rectangle(0.5, 0.55, 1.35, -0.275),
      band: rectangle(0.15, 1.55, -1.05, -0.775),
    },
  };
  const bbox = m.measure.modelExtents(shape);
  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
