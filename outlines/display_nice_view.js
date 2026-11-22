const m = require("makerjs");

// nice!view OLED display outline (14 x 36 mm PCB, 10.8 x 25.3 mm active screen, 5-pin header box).
// Coordinates match ceoloide/display_nice_view.js with Y negated for Maker.js (+Y up).
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["cutout"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const cutout = config.cutout === undefined ? true : Boolean(config.cutout);

  const screen = m.model.moveRelative(
    new m.models.Rectangle(10.8, 25.3),
    [-5.4, -13.4],
  );

  let shape;
  if (cutout) {
    shape = screen;
  } else {
    const body = m.model.moveRelative(
      new m.models.RoundRectangle(14, 36, 0.5),
      [-7, -18],
    );
    const header = m.model.moveRelative(
      new m.models.RoundRectangle(12.82, 2.66, 0.1),
      [-6.41, -18.03],
    );
    shape = { models: { body, screen, header } };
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
