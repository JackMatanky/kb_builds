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

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set(["side"]);
const VALID_SIDES = new Set(["F", "B"]);
const PIN_COUNT = 12;

const HOUSING = { w: 18, h: 5.3, x: -9, y: -2.65 };
const TAB_LEFT = { w: 2, h: 1.3, x: -9.3, y: -0.9 };
const TAB_RIGHT = { w: 2, h: 1.3, x: 7.3, y: -0.9 };
const CONTACT = { w: 0.5, h: 1.1, x0: -5.75, y: 2.45 - 0.55 };
const PIN1_POINTS = [
  [-6.262, 4.736],
  [-4.738, 4.736],
  [-5.5, 3.72],
];

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const rect = ({ w, h, x, y }) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [x, y]);

const cloneVariant = ({ shape, bbox }) => [
  m.model.clone(shape),
  { low: [...bbox.low], high: [...bbox.high] },
];

// ----------------------------------------------------------- //
//                           Checks                            //
// ----------------------------------------------------------- //

const parseConfig = (config, name) => {
  for (const key of Object.keys(config)) {
    if (!ALLOWED_KEYS.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }
  const side = config.side ?? "F";
  if (!VALID_SIDES.has(side)) {
    throw new Error(`Unknown side '${side}' in ${name}!`);
  }
  return { side };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const buildVariant = (side) => {
  const pin1Base = new m.models.ConnectTheDots(true, PIN1_POINTS);
  const pin1 = side === "B" ? m.model.mirror(pin1Base, true, false) : pin1Base;
  const contacts = Object.fromEntries(
    Array.from({ length: PIN_COUNT }, (_, i) => [
      `contact_${i + 1}`,
      rect({ w: CONTACT.w, h: CONTACT.h, x: i + CONTACT.x0, y: CONTACT.y }),
    ]),
  );
  const shape = {
    models: {
      housing: rect(HOUSING),
      tab_left: rect(TAB_LEFT),
      tab_right: rect(TAB_RIGHT),
      pin1,
      ...contacts,
    },
  };
  return { shape, bbox: m.measure.modelExtents(shape) };
};

const VARIANTS = Object.fromEntries(
  [...VALID_SIDES].map((side) => [side, buildVariant(side)]),
);

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  const { side } = parseConfig(config, name);
  return [() => cloneVariant(VARIANTS[side]), units];
};
