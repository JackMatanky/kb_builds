const m = require("makerjs");

// Lenovo ThinkPad TrackPoint mounting outline ('t460s', 'x240', or 't430').
// Coordinates match trackpoint_mount.js with Y negated for Maker.js (+Y up).
const MODELS = {
  t460s: {
    stick_radius: 1.75,
    cap_radius: 3.7,
    body: [
      [2.75, 6.5, 6.25, 3],
      [2.75, 11.5, -2.75, 11.5],
      [-6.25, 3, -6.25, -3],
      [6.25, 3, 6.25, -3],
      [2.75, -11.5, -2.75, -11.5],
      [2.75, 6.5, 2.75, 11.5],
      [-2.75, 6.5, -2.75, 11.5],
      [-2.75, -11.5, -2.75, -6.5],
      [2.75, -11.5, 2.75, -6.5],
      [-2.75, 6.5, -6.25, 3],
      [6.25, -3, 2.75, -6.5],
      [-6.25, -3, -2.75, -6.5],
    ],
  },
  x240: {
    stick_radius: 2.75,
    cap_radius: 4.0,
    body: [
      [12.25, -6.5, 6.75, -6.5],
      [12.25, 6.5, 6.75, 6.5],
      [12.25, 6.5, 12.25, -6.5],
      [6.75, 11.5, -6.75, 11.5],
      [6.75, -11.5, -6.75, -11.5],
      [-6.75, 11.5, -6.75, -11.5],
      [6.75, 11.5, 6.75, -11.5],
    ],
  },
  t430: {
    stick_radius: 1.85,
    cap_radius: 3.7,
    body: [
      [-4.5, -12.75, -9.5, -7.25],
      [-9.5, 7.25, -4.5, 12.75],
      [6.5, 8, 6.5, -8],
      [9.5, -8, 9.5, -12.75],
      [-9.5, 7.25, -9.5, -7.25],
      [9.5, -12.75, -4.5, -12.75],
      [9.5, 12.75, -4.5, 12.75],
      [9.5, -8, 6.5, -8],
      [9.5, 8, 9.5, 12.75],
      [9.5, 8, 6.5, 8],
      [8.5, 5.5, 8.5, -5.5],
      [8.5, -5.5, 6.5, -5.5],
      [8.5, 5.5, 6.5, 5.5],
    ],
  },
};

const fromSegments = (segments) => {
  const paths = {};
  segments.forEach((s, i) => {
    paths[`s${i}`] = new m.paths.Line([s[0], -s[1]], [s[2], -s[3]]);
  });
  return { paths };
};

const resolveNum = (val, fallback, units) => {
  if (val === undefined) return fallback;
  if (typeof val === "number") return val;
  if (
    typeof val === "string" &&
    Object.prototype.hasOwnProperty.call(units, val)
  ) {
    return units[val];
  }
  const parsed = Number(val);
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

  const model = config.model === undefined ? "t460s" : config.model;
  if (!Object.prototype.hasOwnProperty.call(MODELS, model)) {
    throw new Error(
      `Unknown model '${model}' in ${name}; expected one of ${Object.keys(MODELS).join(", ")}!`,
    );
  }
  const def = MODELS[model];
  const include_mounts =
    config.include_mounts === undefined ? true : Boolean(config.include_mounts);
  const screw_y = resolveNum(config.screw_y, 9.5, units);
  const stick_radius =
    resolveNum(config.stick_radius, 0, units) || def.stick_radius;
  const cap_radius = resolveNum(config.cap_radius, 0, units) || def.cap_radius;

  const paths = {
    stick: new m.paths.Circle([0, 0], stick_radius),
    cap: new m.paths.Circle([0, 0], cap_radius),
  };
  if (include_mounts) {
    paths.top_drill = new m.paths.Circle([0, screw_y], 1.1);
    paths.top_pad = new m.paths.Circle([0, screw_y], 1.9);
    paths.bot_drill = new m.paths.Circle([0, -screw_y], 1.1);
    paths.bot_pad = new m.paths.Circle([0, -screw_y], 1.9);
  }

  const shape = {
    models: { body: fromSegments(def.body) },
    paths,
  };

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
