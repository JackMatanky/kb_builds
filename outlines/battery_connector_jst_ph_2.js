const m = require("makerjs");

// JST PH 2-pin right-angle battery connector outline.
// Coordinates match ceoloide/battery_connector_jst_ph_2.js with Y negated for Maker.js (+Y up).
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }

  const shape = new m.models.ConnectTheDots(true, [
    [-2.95, -6.25],
    [2.95, -6.25],
    [2.95, 1.35],
    [2.25, 1.35],
    [2.25, -0.25],
    [-2.25, -0.25],
    [-2.25, 1.35],
    [-2.95, 1.35],
  ]);

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
