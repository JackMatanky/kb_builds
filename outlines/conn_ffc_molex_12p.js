const m = require("makerjs");

// Molex 200528-0120 12-pin 1.0 mm FFC/FPC connector outline (18 x 5.3 mm housing + mounting tabs + pin 1 marker).
// Coordinates match conn_ffc_molex_12p.js with Y negated for Maker.js (+Y up).
module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }

  const housing = m.model.moveRelative(
    new m.models.Rectangle(18, 5.3),
    [-9, -2.65],
  );
  const tab_left = m.model.moveRelative(
    new m.models.Rectangle(2, 1.3),
    [-9.3, -0.9],
  );
  const tab_right = m.model.moveRelative(
    new m.models.Rectangle(2, 1.3),
    [7.3, -0.9],
  );
  const pin1 = new m.models.ConnectTheDots(true, [
    [-6.262, 4.736],
    [-4.738, 4.736],
    [-5.5, 3.72],
  ]);

  const shape = { models: { housing, tab_left, tab_right, pin1 } };

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
