const m = require("makerjs");

// Kailh Choc switch outline (PG1350 v1 / PG1353 v2).
// cutout: true (default) emits the switchplate opening (13.8x13.8 for v1, 14x14 for v2).
// cutout: false emits the 15x15 physical switch housing with center stem hole.
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["model", "cutout"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const MODELS = {
    v1: { cutout: 13.8, stem_radius: 3.429 / 2 },
    v2: { cutout: 14.0, stem_radius: 5.0 / 2 },
  };

  const model_name = config.model === undefined ? "v1" : String(config.model);
  const spec = MODELS[model_name];
  if (!spec) {
    throw new Error(
      `Invalid model "${model_name}" in ${name}; expected "v1" or "v2"!`,
    );
  }

  const cutout = config.cutout === undefined ? true : Boolean(config.cutout);

  let shape;
  if (cutout) {
    shape = m.model.moveRelative(
      new m.models.Rectangle(spec.cutout, spec.cutout),
      [-spec.cutout / 2, -spec.cutout / 2],
    );
  } else {
    const housing = m.model.moveRelative(
      new m.models.Rectangle(15, 15),
      [-7.5, -7.5],
    );
    const stem = {
      paths: {
        circle: new m.paths.Circle([0, 0], spec.stem_radius),
      },
    };
    shape = { models: { housing, stem } };
  }

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
