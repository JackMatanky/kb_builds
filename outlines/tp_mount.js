"use strict";

const m = require("makerjs");

/**
 * Lenovo ThinkPad TrackPoint mounting outline.
 *
 * - Footprint: `trackpoint_mount.js`.
 * - Coordinates: Maker.js +Y points up, opposite to footprint +Y.
 * - Origin: TrackPoint stick center. +Y points toward the top mounting ear.
 *
 * Parameters (YAML):
 * @param {string} [model="t460s"] Variant: `t460s`, `x240`, or `t430`.
 * @param {boolean} [include_mounts=true] Include mount and standoff holes.
 * @param {number} [screw_y=9.5] Mount hole offset in mm.
 *
 * @param {number} [stick_radius] Positive stick hole radius in mm.
 * @param {number} [cap_radius] Positive cap clearance radius in mm.
 *
 * Output Geometry:
 * - Body perimeter, stick hole, cap clearance circle, and optional mounting
 *   holes.
 *
 * Top view (not to scale):
 * ```text
 *   t460s                        +Y
 *                                 ^
 *       +---------+               |
 *       |   (o)   |               |
 *       |         |               |
 *      /           \              |
 *     |    ( O )    |------------ +X
 *      \           /
 *       |   (o)   |
 *       +---------+
 *
 *   x240
 *       +---------------+
 *       |      (o)      |
 *       |               +-------+
 *       |     ( O )     |       |
 *       |               +-------+
 *       |      (o)      |
 *       +---------------+
 *
 *   t430
 *       +----------------+
 *      /       (o)       |
 *     /               +--+
 *    |                |--+
 *    |       ( O )    |  |
 *    |                |--+
 *     \               +--+
 *      \       (o)       |
 *       +----------------+
 *
 *   O: stick center. The circles around O are stick and cap outlines.
 *   (o): optional concentric mount pad and drill circles.
 *   +Y points up and +X points right. Shapes are not to scale.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _trackpoint:
 *     - what: tp_mount
 *       where: trackpoint
 *       stick_radius: tp_hole_stick_r
 *       cap_radius: tp_hole_cap_r
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set([
  "model",
  "include_mounts",
  "screw_y",
  "stick_radius",
  "cap_radius",
]);

const DEFAULTS = {
  model: "t460s",
  include_mounts: true,
  screw_y: 9.5,
};

const MOUNT_DRILL_RADIUS = 1.1;
const MOUNT_PAD_RADIUS = 1.9;

const MODELS = {
  t460s: {
    stick_radius: 1.75,
    cap_radius: 3.7,
    body: [
      { from: [2.75, 6.5], to: [6.25, 3] },
      { from: [2.75, 11.5], to: [-2.75, 11.5] },
      { from: [-6.25, 3], to: [-6.25, -3] },
      { from: [6.25, 3], to: [6.25, -3] },
      { from: [2.75, -11.5], to: [-2.75, -11.5] },
      { from: [2.75, 6.5], to: [2.75, 11.5] },
      { from: [-2.75, 6.5], to: [-2.75, 11.5] },
      { from: [-2.75, -11.5], to: [-2.75, -6.5] },
      { from: [2.75, -11.5], to: [2.75, -6.5] },
      { from: [-2.75, 6.5], to: [-6.25, 3] },
      { from: [6.25, -3], to: [2.75, -6.5] },
      { from: [-6.25, -3], to: [-2.75, -6.5] },
    ],
  },
  x240: {
    stick_radius: 2.75,
    cap_radius: 4.0,
    body: [
      { from: [12.25, -6.5], to: [6.75, -6.5] },
      { from: [12.25, 6.5], to: [6.75, 6.5] },
      { from: [12.25, 6.5], to: [12.25, -6.5] },
      { from: [6.75, 11.5], to: [-6.75, 11.5] },
      { from: [6.75, -11.5], to: [-6.75, -11.5] },
      { from: [-6.75, 11.5], to: [-6.75, -11.5] },
      { from: [6.75, 11.5], to: [6.75, -11.5] },
    ],
  },
  t430: {
    stick_radius: 1.85,
    cap_radius: 3.7,
    body: [
      { from: [-4.5, -12.75], to: [-9.5, -7.25] },
      { from: [-9.5, 7.25], to: [-4.5, 12.75] },
      { from: [6.5, 8], to: [6.5, -8] },
      { from: [9.5, -8], to: [9.5, -12.75] },
      { from: [-9.5, 7.25], to: [-9.5, -7.25] },
      { from: [9.5, -12.75], to: [-4.5, -12.75] },
      { from: [9.5, 12.75], to: [-4.5, 12.75] },
      { from: [9.5, -8], to: [6.5, -8] },
      { from: [9.5, 8], to: [9.5, 12.75] },
      { from: [9.5, 8], to: [6.5, 8] },
      { from: [8.5, 5.5], to: [8.5, -5.5] },
      { from: [8.5, -5.5], to: [6.5, -5.5] },
      { from: [8.5, 5.5], to: [6.5, 5.5] },
    ],
  },
};

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const fromSegments = (segments) => ({
  paths: Object.fromEntries(
    segments.map(({ from: [x1, y1], to: [x2, y2] }, i) => [
      `s${i}`,
      new m.paths.Line([x1, -y1], [x2, -y2]),
    ]),
  ),
});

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

  const model = config.model ?? DEFAULTS.model;
  if (!Object.hasOwn(MODELS, model)) {
    throw new Error(
      `Unknown model '${model}' in ${name}; expected one of ${Object.keys(MODELS).join(", ")}!`,
    );
  }

  const {
    stick_radius: defaultStick,
    cap_radius: defaultCap,
    body,
  } = MODELS[model];
  const include_mounts = Boolean(
    config.include_mounts ?? DEFAULTS.include_mounts,
  );
  const screw_y = resolveNum(config.screw_y, DEFAULTS.screw_y, units);
  const stick_radius = resolveNum(config.stick_radius, defaultStick, units);
  const cap_radius = resolveNum(config.cap_radius, defaultCap, units);

  if (stick_radius <= 0 || cap_radius <= 0) {
    throw new Error(`Stick and cap radii must be positive in ${name}!`);
  }

  return { body, include_mounts, screw_y, stick_radius, cap_radius };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const buildShape = ({
  body,
  include_mounts,
  screw_y,
  stick_radius,
  cap_radius,
}) => {
  const shape = {
    models: { body: fromSegments(body) },
    paths: {
      stick: new m.paths.Circle([0, 0], stick_radius),
      cap: new m.paths.Circle([0, 0], cap_radius),
      ...(include_mounts && {
        top_drill: new m.paths.Circle([0, screw_y], MOUNT_DRILL_RADIUS),
        top_pad: new m.paths.Circle([0, screw_y], MOUNT_PAD_RADIUS),
        bot_drill: new m.paths.Circle([0, -screw_y], MOUNT_DRILL_RADIUS),
        bot_pad: new m.paths.Circle([0, -screw_y], MOUNT_PAD_RADIUS),
      }),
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
