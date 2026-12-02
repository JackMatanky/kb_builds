"use strict";

const m = require("makerjs");

/**
 * 12-pin 0.5 mm VIK FFC keyboard connector outline.
 *
 * - Footprint: `conn_ffc_vik_kb_12p.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: Connector housing center.
 *
 * Parameters (YAML):
 * @param {string} [model="h"] Connector variant (`h`, `hm`, or `v`).
 * @param {string} [side="F"] PCB face (`F` or `B`).
 *
 * Output Geometry:
 * - `h`: An 11.0 x 6.5 mm housing and two 1.8 x 2.0 mm shield pads.
 * - `hm`: A 7.7 x 3.35 mm housing and two 0.3 x 1.15 mm shield pads.
 * - `v`: An 11.6 x 3.0 mm housing and two 1.8 x 2.0 mm shield pads.
 *
 * Top views (not to scale):
 * ```text
 *   h: 11.0 x 6.5 mm
 *                +Y
 *                 ^
 *    +-------------------------+
 *    |                         |
 *    |            O            |
 *    | +---+             +---+ |
 *    | |   |             |   | |
 *    +-+---+-------------+---+-+
 *      shield: 1.8 x 2.0 mm
 *
 *   hm: 7.7 x 3.35 mm
 *              +Y
 *               ^
 *    +-------------------+
 *    |                   |
 *    |         O         |
 *    | | |           | | |
 *    | | |           | | |
 *    +-+-+-----------+-+-+
 *      shield: 0.3 x 1.15 mm
 *
 *   v: 11.6 x 3.0 mm
 *                +Y
 *                 ^
 *    +---------------------------+
 *    |  +---+             +---+  |
 *    |  |   |      O      |   |  |----> +X
 *    |  +---+             +---+  |
 *    +---------------------------+
 *       shield: 1.8 x 2.0 mm
 *
 *   O: housing center. Each diagram uses +X to the right.
 *   The sketches show the shield pads. The outline also includes 12 contacts.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _vik:
 *     - what: conn_ffc_vik_kb_12p
 *       where: vik
 *       model: hm
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set(["model", "side"]);
const VALID_SIDES = new Set(["F", "B"]);
const PIN_COUNT = 12;
const CONTACT_PITCH = 0.5;

const MODELS = {
  h: {
    housing: { width: 11, height: 6.5 },
    shield: { width: 1.8, height: 2, x: 4.55, y: -0.686 },
    contact: { width: 0.28, height: 1.25, y: [2.038] },
  },
  hm: {
    housing: { width: 7.7, height: 3.35 },
    shield: { width: 0.3, height: 1.15, x: 3.635, y: -0.7 },
    contact: { width: 0.3, height: 0.65, y: [2.11] },
  },
  v: {
    housing: { width: 11.6, height: 3 },
    shield: { width: 1.8, height: 2, x: 4.35, y: 0 },
    contact: { width: 0.4, height: 1.35, y: [-1, 1] },
  },
};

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

  const model = config.model ?? "h";
  if (!Object.hasOwn(MODELS, model)) {
    throw new Error(
      `Unknown model '${model}' in ${name}; expected one of ${Object.keys(MODELS).join(", ")}!`,
    );
  }

  const side = config.side ?? "F";
  if (!VALID_SIDES.has(side)) {
    throw new Error(`Unknown side '${side}' in ${name}!`);
  }

  return { model, side };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const buildVariant = (model, side) => {
  const { housing: hSpec, shield, contact } = MODELS[model];
  const contacts = Object.fromEntries(
    Array.from({ length: PIN_COUNT }, (_, i) => {
      const pin = side === "F" ? i : PIN_COUNT - 1 - i;
      const cx = (i - (PIN_COUNT - 1) / 2) * CONTACT_PITCH;
      const cy = contact.y[pin % contact.y.length];
      return [
        `contact_${i + 1}`,
        centeredRect(contact.width, contact.height, cx, cy),
      ];
    }),
  );
  const shape = {
    models: {
      housing: centeredRect(hSpec.width, hSpec.height),
      shield_left: centeredRect(
        shield.width,
        shield.height,
        -shield.x,
        shield.y,
      ),
      shield_right: centeredRect(
        shield.width,
        shield.height,
        shield.x,
        shield.y,
      ),
      ...contacts,
    },
  };
  return { shape, bbox: m.measure.modelExtents(shape) };
};

const VARIANTS = Object.fromEntries(
  Object.keys(MODELS).map((model) => [
    model,
    Object.fromEntries(
      [...VALID_SIDES].map((side) => [side, buildVariant(model, side)]),
    ),
  ]),
);

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  const { model, side } = parseConfig(config, name);
  return [() => cloneVariant(VARIANTS[model][side]), units];
};
