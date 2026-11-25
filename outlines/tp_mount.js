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
 *       stick_radius: tp_stick_hole_radius
 *       cap_radius: tp_cap_hole_radius
 * ```
 */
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

const fromSegments = (segments) => ({
  paths: Object.fromEntries(
    segments.map(({ from: [x1, y1], to: [x2, y2] }, i) => [
      `s${i}`,
      new m.paths.Line([x1, -y1], [x2, -y2]),
    ]),
  ),
});

const resolveNum = (val, fallback, units) => {
  if (val === undefined) return fallback;
  const value = typeof val === "string" && Object.hasOwn(units, val)
    ? units[val]
    : val;
  const parsed = typeof value === "number" || (typeof value === "string" && value.trim())
    ? Number(value)
    : NaN;
  if (!Number.isFinite(parsed)) {
    throw new Error(
      `Expected numeric value or unit name, got ${JSON.stringify(val)}`,
    );
  }
  return parsed;
};

module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set([
    "model",
    "include_mounts",
    "screw_y",
    "stick_radius",
    "cap_radius",
  ]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const model = config.model ?? "t460s";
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
  const include_mounts = Boolean(config.include_mounts ?? true);
  const screw_y = resolveNum(config.screw_y, 9.5, units);
  const stick_radius = resolveNum(config.stick_radius, defaultStick, units);
  const cap_radius = resolveNum(config.cap_radius, defaultCap, units);
  if (stick_radius <= 0 || cap_radius <= 0) {
    throw new Error(`Stick and cap radii must be positive in ${name}!`);
  }

  const paths = {
    stick: new m.paths.Circle([0, 0], stick_radius),
    cap: new m.paths.Circle([0, 0], cap_radius),
    ...(include_mounts && {
      top_drill: new m.paths.Circle([0, screw_y], 1.1),
      top_pad: new m.paths.Circle([0, screw_y], 1.9),
      bot_drill: new m.paths.Circle([0, -screw_y], 1.1),
      bot_pad: new m.paths.Circle([0, -screw_y], 1.9),
    }),
  };

  const shape = {
    models: { body: fromSegments(body) },
    paths,
  };
  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};
