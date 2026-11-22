const m = require("makerjs");

// Lenovo ThinkPad TrackPoint controller PCB outline.
// Coordinates match trackpoint_mount.js (t460s) with Y negated for Maker.js (+Y up).
const BOARD_SEGMENTS = [
  [38.25, 12.25, 22.25, 12.25],
  [22.25, 2.75, 22.25, 12.25],
  [22.25, -2.75, 22.25, 2.75],
  [22.25, 2.75, 6.25, 2.75],
  [22.25, -2.75, 6.25, -2.75],
  [38.25, -22.25, 38.25, 12.25],
  [38.25, -22.25, 22.25, -22.25],
  [22.25, -22.25, 22.25, -2.75],
  [6.25, -2.75, 6.25, 2.75],
];

module.exports = (config, name, points, outlines, units) => {
  for (const key of Object.keys(config)) {
    throw new Error(`Unexpected key "${key}" in ${name}!`);
  }

  const paths = {};
  BOARD_SEGMENTS.forEach((s, i) => {
    paths[`s${i}`] = new m.paths.Line([s[0], -s[1]], [s[2], -s[3]]);
  });
  const shape = { paths };

  return [
    () => {
      const placed = m.model.clone(shape);
      const bbox = m.measure.modelExtents(placed);
      return [placed, { low: bbox.low, high: bbox.high }];
    },
    units,
  ];
};
