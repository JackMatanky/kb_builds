const m = require("makerjs");

// 12-pin 0.5 mm VIK FFC keyboard connector outline ('h', 'hm', or 'v').
// Coordinates match conn_ffc_vik_kb_12p.js with Y negated for Maker.js (+Y up).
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

  const model = config.model === undefined ? "h" : config.model;
  if (!Object.prototype.hasOwnProperty.call(MODELS, model)) {
    throw new Error(
      `Unknown model '${model}' in ${name}; expected one of ${Object.keys(MODELS).join(", ")}!`,
    );
  }

  const def = MODELS[model];
  const housing = m.model.moveRelative(
    new m.models.Rectangle(def.housing.width, def.housing.height),
    [-def.housing.width / 2, -def.housing.height / 2],
  );
  const shield_left = m.model.moveRelative(
    new m.models.Rectangle(def.shield.width, def.shield.height),
    [
      -def.shield.x - def.shield.width / 2,
      def.shield.y - def.shield.height / 2,
    ],
  );
  const shield_right = m.model.moveRelative(
    new m.models.Rectangle(def.shield.width, def.shield.height),
    [def.shield.x - def.shield.width / 2, def.shield.y - def.shield.height / 2],
  );

  const shape = { models: { housing, shield_left, shield_right } };

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
