"use strict";

const m = require("makerjs");

/**
 * TrackPoint 0805 passive array outline.
 *
 * - Footprint: `kb_footprints/ergogen/trackpoint_reset.js`.
 * - Coordinates: Maker.js +Y points up.
 * - Origin: Array center. Components stack vertically along Y.
 *
 * Parameters (YAML):
 * @param {number} [components=4] Count of 0805 components (integer `1..6`).
 * @param {number} [space=0.585] Pad-to-pad space in mm (`>= 0.585`).
 *
 * Output Geometry:
 * - Courtyard: `3.36 x ((components - 1) * (1.025 + space) + 3.145)` mm.
 * - At default values, the courtyard is `3.36 x 7.975` mm.
 * - Stacked `2.0 x 1.25` mm 0805 component bodies.
 *
 * Top view (not to scale):
 * ```text
 *                        +Y
 *                         ^
 *               +-------------------+
 *               |   +-----------+   |
 *               |   | component |   |  2.0 x 1.25
 *               |   +-----------+   |
 *               |   +-----------+   |
 *               |   | component |   |  pitch: 1.025 + space
 *               |   +-----------+   |
 *               |---------O---------|----> +X
 *               |   +-----------+   |
 *               |   | component |   |
 *               |   +-----------+   |
 *               |   +-----------+   |
 *               |   | component |   |
 *               |   +-----------+   |
 *               +-------------------+
 *               courtyard: 3.36 wide. 4 components shown.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _trackpoint_reset:
 *     - what: tp_reset
 *       where: trackpoint_reset
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["components", "space"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const components = Number(config.components ?? 4);
  if (!Number.isInteger(components) || components < 1 || components > 6) {
    throw new Error(
      `Invalid components "${config.components}" in ${name}; expected integer 1..6!`,
    );
  }

  const space = Number(config.space ?? 0.585);
  if (!Number.isFinite(space) || space < 0.585) {
    throw new Error(
      `Invalid space "${config.space}" in ${name}; expected >= 0.585!`,
    );
  }

  const PAD_WIDTH = 1.025;
  const COURT_WIDTH = 3.36;
  const COURT_END_MARGIN = 3.145;
  const BODY_WIDTH = 2.0;
  const BODY_HEIGHT = 1.25;

  const pitch = PAD_WIDTH + space;
  const court_height = (components - 1) * pitch + COURT_END_MARGIN;

  const courtyard = m.model.moveRelative(
    new m.models.Rectangle(COURT_WIDTH, court_height),
    [-COURT_WIDTH / 2, -court_height / 2],
  );

  const bodies = Object.fromEntries(
    Array.from({ length: components }, (_, i) => {
      const y = ((components - 1) / 2 - i) * pitch;
      return [
        `body_${i + 1}`,
        m.model.moveRelative(new m.models.Rectangle(BODY_WIDTH, BODY_HEIGHT), [
          -BODY_WIDTH / 2,
          y - BODY_HEIGHT / 2,
        ]),
      ];
    }),
  );

  const shape = { models: { courtyard, ...bodies } };
  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
