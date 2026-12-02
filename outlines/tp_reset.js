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

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set(["components", "space"]);

const DEFAULTS = {
  components: 4,
  space: 0.585,
};

const MIN_COMPONENTS = 1;
const MAX_COMPONENTS = 6;
const MIN_SPACE = 0.585;

const PAD_WIDTH = 1.025;
const COURT_WIDTH = 3.36;
const COURT_END_MARGIN = 3.145;
const BODY_WIDTH = 2.0;
const BODY_HEIGHT = 1.25;

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const centeredRect = (w, h, cx = 0, cy = 0) =>
  m.model.moveRelative(new m.models.Rectangle(w, h), [cx - w / 2, cy - h / 2]);

const resolveNum = (val, fallback, units = {}) => {
  if (val === undefined) return fallback;
  const value =
    typeof val === "string" && Object.hasOwn(units, val) ? units[val] : val;
  const parsed =
    typeof value === "number" || (typeof value === "string" && value.trim())
      ? Number(value)
      : NaN;
  if (!Number.isFinite(parsed)) {
    throw new Error(
      `Expected numeric value or unit name, got ${JSON.stringify(val)}`,
    );
  }
  return parsed;
};

// ----------------------------------------------------------- //
//                           Checks                            //
// ----------------------------------------------------------- //

const parseConfig = (config, name, units) => {
  for (const key of Object.keys(config)) {
    if (!ALLOWED_KEYS.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const components = resolveNum(config.components, DEFAULTS.components, units);
  if (
    !Number.isInteger(components) ||
    components < MIN_COMPONENTS ||
    components > MAX_COMPONENTS
  ) {
    throw new Error(
      `Invalid components "${config.components}" in ${name}; expected integer ${MIN_COMPONENTS}..${MAX_COMPONENTS}!`,
    );
  }

  const space = resolveNum(config.space, DEFAULTS.space, units);
  if (space < MIN_SPACE) {
    throw new Error(
      `Invalid space "${config.space}" in ${name}; expected >= ${MIN_SPACE}!`,
    );
  }

  return { components, space };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const buildShape = ({ components, space }) => {
  const pitch = PAD_WIDTH + space;
  const courtHeight = (components - 1) * pitch + COURT_END_MARGIN;
  const bodies = Object.fromEntries(
    Array.from({ length: components }, (_, i) => [
      `body_${i + 1}`,
      centeredRect(
        BODY_WIDTH,
        BODY_HEIGHT,
        0,
        ((components - 1) / 2 - i) * pitch,
      ),
    ]),
  );
  const shape = {
    models: {
      courtyard: centeredRect(COURT_WIDTH, courtHeight),
      ...bodies,
    },
  };
  return { shape, bbox: m.measure.modelExtents(shape) };
};

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  const { shape, bbox } = buildShape(parseConfig(config, name, units));
  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
