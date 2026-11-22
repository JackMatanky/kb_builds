const m = require("makerjs");

// Seeed Studio XIAO / XIAO nRF52840 Plus outline (17.78 x 20.955 mm body + USB-C overhang).
// Coordinates match mcu_xiao_nrf52840_plus.js with Y negated for Maker.js (+Y up).
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["cutout"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const cutout = config.cutout === undefined ? true : Boolean(config.cutout);

  const usb = m.model.moveRelative(
    new m.models.RoundRectangle(9, 7.35, 0.5),
    [-4.5, 4.701],
  );

  let shape;
  if (cutout) {
    shape = usb;
  } else {
    const body = m.model.moveRelative(
      new m.models.RoundRectangle(17.78, 20.955, 1.905),
      [-8.89, -10.414],
    );
    shape = { models: { body, usb } };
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
