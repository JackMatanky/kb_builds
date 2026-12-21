/**
 * Hirose FH34SRJ-8S-0.5SH 8-pin 0.5 mm FFC/FPC connector outline.
 *
 * - Footprint: `conn_ffc_hirose_8p.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Connector housing center. +Y points toward the FFC ribbon entry.
 *
 * Parameters (YAML):
 * - `side`: F (default) or B. B reflects the pin numbering and the pin 1 marker.
 *
 * Output Geometry:
 * - A 6.0 x 3.8 mm housing rectangle, two 0.4 x 0.8 mm shield pads,
 *   eight 0.3 x 0.8 mm contacts, and a pin 1 dot marker.
 *
 * Top view (not to scale):
 * ```text
 *                                     +Y
 *         pin 1 dot                    ^
 *               o                      |
 *        +---------------------+       |
 *        |                     |       |
 *   +--+ |                     | +--+  3.8 mm
 *   |S2| |  8 contacts, 0.5 mm  | |S1|  |
 *   +--+ |        pitch         | +--+  |
 *        |                     |       |
 *        +---------------------+       |
 *        <-------- 6.0 mm ----->       |
 *       O: housing center. +Y points toward the ribbon entry.
 * ```
 *
 * Usage:
 * ```yaml
 * outlines:
 *   _trackpoint_ffc:
 *     - what: conn_ffc_hirose_8p
 *       where: trackpoint_ffc
 * ```
 */

const m = require("makerjs");

const ALLOWED_KEYS = new Set(["side"]);
const VALID_SIDES = new Set(["F", "B"]);
const PIN_COUNT = 8;
const CONTACT_PITCH = 0.5;

const HOUSING = { width: 6, height: 3.8, y: 0.1 };
const SHIELD = { width: 0.4, height: 0.8, x: 2.75, y: -1.25 };
const CONTACT = { width: 0.3, height: 0.8, y: 1.25 };
const PIN1_DOT = { x: 1.75, y: 2.55, r: 0.1 };
// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const centeredRect = (w, h, cx = 0, cy = 0) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [cx - w / 2, cy - h / 2]);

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
  const contacts = Object.fromEntries(
    Array.from({ length: PIN_COUNT }, (_, i) => {
      const cx = side === "F"
        ? ((PIN_COUNT - 1) / 2 - i) * CONTACT_PITCH
        : (i - (PIN_COUNT - 1) / 2) * CONTACT_PITCH;
      return [
        `contact_${i + 1}`,
        centeredRect(CONTACT.width, CONTACT.height, cx, CONTACT.y),
      ];
    }),
  );
  const shape = {
    models: {
      housing: centeredRect(HOUSING.width, HOUSING.height, 0, HOUSING.y),
      shield_left: centeredRect(SHIELD.width, SHIELD.height, -SHIELD.x, SHIELD.y),
      shield_right: centeredRect(SHIELD.width, SHIELD.height, SHIELD.x, SHIELD.y),
      pin1_dot: new m.paths.Circle(
        [side === "F" ? PIN1_DOT.x : -PIN1_DOT.x, PIN1_DOT.y],
        PIN1_DOT.r,
      ),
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
