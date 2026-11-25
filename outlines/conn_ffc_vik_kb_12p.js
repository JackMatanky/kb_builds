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
 *   The two rectangles inside each housing are the shield pads.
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
  },
  hm: {
    housing: { width: 7.7, height: 3.35 },
    shield: { width: 0.3, height: 1.15, x: 3.635, y: -0.7 },
  },
  v: {
    housing: { width: 11.6, height: 3 },
    shield: { width: 1.8, height: 2, x: 4.35, y: 0 },
  },
};

module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["model"]);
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

  const { housing: hSpec, shield } = MODELS[model];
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
  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
