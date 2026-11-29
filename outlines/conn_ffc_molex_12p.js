"use strict";

const m = require("makerjs");

/**
 * Molex 200528-0120 12-pin 1.0 mm FFC/FPC connector outline.
 *
 * - Footprint: `conn_ffc_molex_12p.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Connector housing center. +Y points toward the FFC ribbon entry.
 *
 * Parameters (YAML):
 * - `side`: F (default) or B. B reflects the pin 1 marker.
 *
 * Output Geometry:
 * - An 18.0 x 5.3 mm housing rectangle, two 2.0 x 1.3 mm mounting tabs,
 *   twelve 0.5 x 1.1 mm contacts, and a pin 1 triangle marker.
 *
 * Top view (not to scale):
 * ```text
 *                  pin 1 marker       +Y
 *                    /\               ^
 *                   /__\              |
 *        <---------- 18.0 mm ---------> |
 *        +-----------------------------+
 *        |                             |
 *        |                             |  5.3 mm
 *       +-+--+          O          +--+-+
 *       | |  |                     |  | |
 *       +-+--+---------------------+--+-+----> +X
 *         ^                           ^
 *         2.0 x 1.3 mm mounting tabs
 *       O: housing center. +Y points toward the ribbon entry.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _trackpoint_ffc:
 *     - what: conn_ffc_molex_12p
 *       where: trackpoint_ffc
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    if (key !== "side") throw new Error(`Unexpected key "${key}" in ${name}!`);
  }
  const side = config.side ?? "F";
  if (side !== "F" && side !== "B") {
    throw new Error(`Unknown side '${side}' in ${name}!`);
  }

  const housing = m.model.moveRelative(
    new m.models.Rectangle(18, 5.3),
    [-9, -2.65],
  );
  const tab_left = m.model.moveRelative(
    new m.models.Rectangle(2, 1.3),
    [-9.3, -0.9],
  );
  const tab_right = m.model.moveRelative(
    new m.models.Rectangle(2, 1.3),
    [7.3, -0.9],
  );
  const pin1 = new m.models.ConnectTheDots(true, [
    [-6.262, 4.736],
    [-4.738, 4.736],
    [-5.5, 3.72],
  ]);

  const shape = { models: { housing, tab_left, tab_right, pin1 } };
  for (let i = 0; i < 12; i++) {
    shape.models[`contact_${i + 1}`] = m.model.moveRelative(
      new m.models.Rectangle(0.5, 1.1),
      [i - 5.75, 2.45 - 0.55],
    );
  }
  if (side === "B") shape.models.pin1 = m.model.mirror(pin1, true, false);
  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
