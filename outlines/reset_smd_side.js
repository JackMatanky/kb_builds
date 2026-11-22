const m = require("makerjs");

// Side-actuated SMD tactile reset switch outline.
// Coordinates match ceoloide/reset_switch_smd_side.js with Y negated for Maker.js (+Y up).
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["cutout"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const cutout = config.cutout === undefined ? true : Boolean(config.cutout);

  let shape;
  if (cutout) {
    shape = m.model.moveRelative(
      new m.models.Rectangle(4.7, 4.5),
      [-2.35, -1.75],
    );
  } else {
    const body = m.model.moveRelative(
      new m.models.Rectangle(4.7, 3.5),
      [-2.35, -1.75],
    );
    const actuator = m.model.moveRelative(
      new m.models.Rectangle(2.6, 1.0),
      [-1.3, 1.75],
    );
    shape = { models: { body, actuator } };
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
