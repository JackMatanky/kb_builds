const m = require("makerjs");

// Side-actuated SMD power slide switch outline.
// Coordinates match ceoloide/power_switch_smd_side.js with Y negated for Maker.js (+Y up).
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
      new m.models.Rectangle(4.4, 6.7),
      [-1.305, -3.35],
    );
  } else {
    const body = m.model.moveRelative(
      new m.models.Rectangle(2.6, 6.7),
      [-1.305, -3.35],
    );
    const actuator = new m.models.ConnectTheDots(true, [
      [1.295, -0.1],
      [2.595, -0.1],
      [2.645, -0.15],
      [2.845, -0.35],
      [2.845, -1.2],
      [2.645, -1.4],
      [1.295, -1.4],
    ]);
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
