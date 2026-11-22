const m = require("makerjs");

// TrackPoint 0805 passive array outline matching kb_footprints/ergogen/trackpoint_reset.js.
// Draws the courtyard boundary (3.36 x 7.975 mm at defaults) and stacked 0805 component bodies.
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set(["components", "space"]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const components =
    config.components === undefined ? 4 : Number(config.components);
  if (!Number.isInteger(components) || components < 1 || components > 6) {
    throw new Error(
      `Invalid components "${config.components}" in ${name}; expected integer 1..6!`,
    );
  }

  const space = config.space === undefined ? 0.585 : Number(config.space);
  if (!Number.isFinite(space) || space < 0.585) {
    throw new Error(
      `Invalid space "${config.space}" in ${name}; expected >= 0.585!`,
    );
  }

  const PAD_WIDTH = 1.025;
  const COURT_WIDTH = 3.36;
  const COURT_END_MARGIN = 3.145;
  const BODY_WIDTH = 2.0;
  const BODY_HEIGHT = 1.25;

  const pitch = PAD_WIDTH + space;
  const court_height = (components - 1) * pitch + COURT_END_MARGIN;

  const courtyard = m.model.moveRelative(
    new m.models.Rectangle(COURT_WIDTH, court_height),
    [-COURT_WIDTH / 2, -court_height / 2],
  );

  const models = { courtyard };
  for (let i = 0; i < components; i++) {
    const y = ((components - 1) / 2 - i) * pitch;
    models[`body_${i + 1}`] = m.model.moveRelative(
      new m.models.Rectangle(BODY_WIDTH, BODY_HEIGHT),
      [-BODY_WIDTH / 2, y - BODY_HEIGHT / 2],
    );
  }

  const shape = { models };

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
