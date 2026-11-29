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

module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["model", "side"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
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
  if (side !== "F" && side !== "B") {
    throw new Error(`Unknown side '${side}' in ${name}!`);
  }
  const { housing: hSpec, shield, contact } = MODELS[model];
  const housing = m.model.moveRelative(
    new m.models.Rectangle(hSpec.width, hSpec.height),
    [-hSpec.width / 2, -hSpec.height / 2],
  );
  const shield_left = m.model.moveRelative(
    new m.models.Rectangle(shield.width, shield.height),
    [-shield.x - shield.width / 2, shield.y - shield.height / 2],
  );
  const shield_right = m.model.moveRelative(
    new m.models.Rectangle(shield.width, shield.height),
    [shield.x - shield.width / 2, shield.y - shield.height / 2],
  );

  const shape = { models: { housing, shield_left, shield_right } };
  for (let i = 0; i < 12; i++) {
    const pin = side === "F" ? i : 11 - i;
    shape.models[`contact_${i + 1}`] = m.model.moveRelative(
      new m.models.Rectangle(contact.width, contact.height),
      [(i - 5.5) * 0.5 - contact.width / 2,
        contact.y[pin % contact.y.length] - contact.height / 2],
    );
  }
  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
