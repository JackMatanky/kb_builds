"use strict";

const m = require("makerjs");

/**
 * Straight flex-bridge leg outline for Ergogen.
 *
 * - Coordinates: Maker.js +Y points up.
 * - Origin: Geometric center `(0, 0)` (`x` in `[-width/2, +width/2]`,
 *   `y` in `[-(length/2 + overlap), +(length/2 + overlap)]`).
 * - Shape units: Exposes `sx = width` and `sy = length` (mechanical leg length
 *   excluding overlap) for downstream `adjust.shift` expressions.
 *
 * Parameters (YAML):
 * @param {number} [width=4.4] Beam width in mm (`> 0`).
 * @param {number} [length=45] Mechanical leg length in mm (`> 0`).
 * @param {number} [overlap=0] Extension added to each end in mm (`>= 0`) for
 *   clean Maker.js boolean unions with `flex_bend` / entry pads.
 *
 * Top view (not to scale):
 * ```text
 *         +Y
 *          ^
 *       +-----+  +(length / 2 + overlap)
 *       |     |
 *       |  O  |-----> +X
 *       |     |
 *       +-----+  -(length / 2 + overlap)
 *       <- w ->
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _neck_main:
 *     - what: flex_leg
 *       where: neck_main
 *       asym: both
 *       width: neck_main_w
 *       length: neck_main_l
 *       adjust.shift: [-(0.5(neck_slot_w) + 0.5(neck_main_w)), 0]
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set(["width", "length", "overlap"]);

const DEFAULTS = {
  width: 4.4,
  length: 45,
  overlap: 0,
};

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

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

const assert = (condition, message) => {
  if (!condition) throw new Error(message);
};

const assertAllowedKeys = (config, allowed, name) => {
  const unknown = Object.keys(config).find((key) => !allowed.has(key));
  assert(unknown === undefined, `Unexpected key "${unknown}" in ${name}!`);
};

const parseConfig = (config = {}, name, units = {}) => {
  assertAllowedKeys(config, ALLOWED_KEYS, name);

  const { width: rawWidth, length: rawLength, overlap: rawOverlap } = config;

  const width = resolveNum(rawWidth, DEFAULTS.width, units);
  assert(
    Number.isFinite(width) && width > 0,
    `Invalid width "${rawWidth}" in ${name}; expected > 0!`,
  );

  const length = resolveNum(rawLength, DEFAULTS.length, units);
  assert(
    Number.isFinite(length) && length > 0,
    `Invalid length "${rawLength}" in ${name}; expected > 0!`,
  );

  const overlap = resolveNum(rawOverlap, DEFAULTS.overlap, units);
  assert(
    Number.isFinite(overlap) && overlap >= 0,
    `Invalid overlap "${rawOverlap}" in ${name}; expected >= 0!`,
  );

  return { width, length, overlap };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const buildShape = ({ width, length, overlap }) => {
  const totalH = length + 2 * overlap;
  const halfW = width / 2;
  const halfH = totalH / 2;
  const shape = m.model.moveRelative(new m.models.Rectangle(width, totalH), [
    -halfW,
    -halfH,
  ]);
  return {
    shape,
    bbox: { low: [-halfW, -halfH], high: [halfW, halfH] },
  };
};

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  const params = parseConfig(config, name, units);
  const { shape, bbox } = buildShape(params);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    { ...units, sx: params.width, sy: params.length },
  ];
};
