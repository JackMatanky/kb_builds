"use strict";

const m = require("makerjs");

/**
 * Parametric flex-bridge bend (`angle: 90` L-elbow or `angle: 180` U-turn)
 * for Ergogen.
 *
 * - Coordinates: Maker.js +Y points up.
 * - `angle: 180` (U-turn): Opens toward `+Y`, symmetric across `x = 0` (slot
 *   centerline), outer bottom wall flush at `y = 0`. Rotate `180` deg via
 *   `adjust.rotate` for a top U-turn.
 * - `angle: 90` (L-elbow): Outer convex corner at `(0, 0)`, vertical arm along
 *   `-Y` (`x` in `[0, width]`), horizontal arm along `+X` (`y` in `[-width, 0]`).
 *   Automatically X-mirrors when placed on a mirrored Ergogen point
 *   (`point.meta.mirrored`). Because both arms share `width`, `adjust.rotate: -90`
 *   maps `(in: -Y, out: +X)` cleanly to `(in: -Y, out: -X)`.
 * - Automatic inner fillet:
 *   - `angle: 180`: `0.48 * min(slot_width, width)` — smooth circular slot
 *     bottom that never collapses to a degenerate 180-degree half-circle.
 *   - `angle: 90`: `max(0, outer_fillet - width)` — concentric constant-width
 *     inner curve when `outer_fillet > width`, else sharp (`0`).
 *
 * Parameters (YAML):
 * @param {number} [angle=180] Bend angle in degrees (`90` or `180`).
 * @param {number} [width=4.4] Beam/leg width in mm (`> 0`).
 * @param {number} [slot_width=2.0] Slot gap between parallel legs in mm
 *   (`>= 1.0`, `angle: 180` only).
 * @param {number} [outer_fillet] Convex outer bend radius in mm (`>= 0`).
 *   Defaults to automatic inner fillet (`180`) or `0.48 * width` (`90`).
 * @param {number} [overlap=1.0] Straight arm stub extension past arc tangents
 *   in mm (`>= 0`) so boolean unions with `flex_leg` / entries avoid tangent
 *   seams.
 *
 * Top view (not to scale):
 * ```text
 *                 +Y                                    +Y
 *                  ^                                     ^
 *   angle: 180     |                     angle: 90       |
 *   +---+     +---+  y = arm             (0,0) outer     |
 *   |   |     |   |                      ,-------------> +X
 *   |   |  s  |   |                     /   (outer_fillet)
 *   |   `-----'   |  y = width         |     +---------+ y = -width
 *   \_____w+s____/   y = 0 (origin)    |     | (inner)
 *         O                            |  w  |
 *   --------------> +X                 +-----+           y = -arm
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   _neck_main:
 *     - what: flex_bend
 *       where: neck_main
 *       asym: both
 *       angle: 180
 *       width: neck_main_w
 *       slot_width: neck_slot_w
 *       outer_fillet: neck_turn_fillet
 *       adjust.shift: [0, -0.5(neck_main_h)]
 *     - what: flex_bend
 *       where: neck_main
 *       asym: both
 *       angle: 90
 *       width: neck_main_w
 *       outer_fillet: neck_exit_bend_fillet
 *       adjust.shift: [0.5(neck_slot_w), neck_exit_y + 0.5(neck_tab_w)]
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set([
  "angle",
  "width",
  "slot_width",
  "outer_fillet",
  "overlap",
]);

const DEFAULTS = {
  angle: 180,
  width: 4.4,
  slotWidth: 2.0,
  overlap: 1.0,
};

const AUTO_FILLET_RATIO = 0.48;
const TRIM_BUDGET = 0.995;
const EPS = 1e-6;
const MIN_FILLET_RADIUS = 1e-5;

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const approxEq = (a, b, eps = EPS) => Math.abs(a - b) <= eps;

const normalizeDeg = (deg) => ((deg % 360) + 360) % 360;

const resolveNum = (val, fallback, units = {}) => {
  if (val === undefined) return fallback;
  const value =
    typeof val === "string" && Object.hasOwn(units, val) ? units[val] : val;
  const parsed =
    typeof value === "number" || (typeof value === "string" && value.trim())
      ? Number(value)
      : NaN;
  if (!Number.isFinite(parsed)) {
    throw new Error(
      `Expected numeric value or unit name, got ${JSON.stringify(val)}`,
    );
  }
  return parsed;
};

const cloneVariant = ({ shape, bbox: { low, high } }) => [
  m.model.clone(shape),
  { low: [...low], high: [...high] },
];

// ----------------------------------------------------------- //
//                           Checks                            //
// ----------------------------------------------------------- //

const assert = (condition, message) => {
  if (!condition) throw new Error(message);
};

const assertAllowedKeys = (config, allowed, name) => {
  const unknown = Object.keys(config).find((key) => !allowed.has(key));
  assert(unknown === undefined, `Unexpected key "${unknown}" in ${name}!`);
};

const parseConfig = (config = {}, name, units = {}) => {
  assertAllowedKeys(config, ALLOWED_KEYS, name);

  const {
    angle: rawAngle,
    width: rawWidth,
    slot_width: rawSlotWidth,
    outer_fillet: rawOuterFillet,
    overlap: rawOverlap,
  } = config;

  const angle = resolveNum(rawAngle, DEFAULTS.angle, units);
  assert(
    angle === 90 || angle === 180,
    `Invalid angle "${rawAngle}" in ${name}; expected 90 or 180!`,
  );

  const width = resolveNum(rawWidth, DEFAULTS.width, units);
  assert(
    Number.isFinite(width) && width > 0,
    `Invalid width "${rawWidth}" in ${name}; expected > 0!`,
  );

  assert(
    angle !== 90 || rawSlotWidth === undefined,
    `slot_width is only valid for angle=180 in ${name} (got angle=90)!`,
  );

  const slotWidth =
    angle === 180 ? resolveNum(rawSlotWidth, DEFAULTS.slotWidth, units) : 0;
  assert(
    angle !== 180 || (Number.isFinite(slotWidth) && slotWidth >= 1.0),
    `Invalid slot_width "${rawSlotWidth}" in ${name}; expected >= 1.0!`,
  );

  const defaultOuter =
    angle === 180
      ? AUTO_FILLET_RATIO * Math.min(slotWidth, width)
      : AUTO_FILLET_RATIO * width;
  const outerFillet = resolveNum(rawOuterFillet, defaultOuter, units);
  assert(
    Number.isFinite(outerFillet) && outerFillet >= 0,
    `Invalid outer_fillet "${rawOuterFillet}" in ${name}; expected >= 0!`,
  );

  const overlap = resolveNum(rawOverlap, DEFAULTS.overlap, units);
  assert(
    Number.isFinite(overlap) && overlap >= 0,
    `Invalid overlap "${rawOverlap}" in ${name}; expected >= 0!`,
  );

  return { angle, width, slotWidth, outerFillet, overlap };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const BEND_SPECS = {
  180: ({ width, slotWidth, outerFillet, overlap }) => {
    // Automatic inner slot fillet: circular without collapsing to a 180-deg semicircle.
    const innerFillet = AUTO_FILLET_RATIO * Math.min(slotWidth, width);
    const halfSlot = slotWidth / 2;
    const xOuterL = -(halfSlot + width);
    const xOuterR = halfSlot + width;
    const yTop = Math.max(width + innerFillet, outerFillet) + overlap;

    return {
      items: [
        { pt: [xOuterL, 0], r: outerFillet },
        { pt: [xOuterR, 0], r: outerFillet },
        { pt: [xOuterR, yTop], r: 0 },
        { pt: [halfSlot, yTop], r: 0 },
        { pt: [halfSlot, width], r: innerFillet },
        { pt: [-halfSlot, width], r: innerFillet },
        { pt: [-halfSlot, yTop], r: 0 },
        { pt: [xOuterL, yTop], r: 0 },
      ],
      sx: 2 * width + slotWidth,
      sy: yTop,
    };
  },

  90: ({ width, outerFillet, overlap }) => {
    // Automatic concentric inner curve when outer_fillet > width, else sharp (0).
    const innerFillet = Math.max(0, outerFillet - width);
    const arm = Math.max(width + innerFillet, outerFillet) + overlap;

    return {
      items: [
        { pt: [0, -arm], r: 0 },
        { pt: [width, -arm], r: 0 },
        { pt: [width, -width], r: innerFillet },
        { pt: [arm, -width], r: 0 },
        { pt: [arm, 0], r: 0 },
        { pt: [0, 0], r: outerFillet },
      ],
      sx: arm,
      sy: arm,
    };
  },
};

const mirrorItemsX = (items) =>
  items.map(({ pt: [x, y], r }) => ({ pt: [-x, y], r })).toReversed();

// ---------------------- Fillet Polygon --------------------- //

const analyzeVertex = (items) => {
  const n = items.length;
  return ({ pt: curr, r: radius = 0 }, i) => {
    const [px, py] = items[(i - 1 + n) % n].pt;
    const [cx, cy] = curr;
    const [nx, ny] = items[(i + 1) % n].pt;

    const v1x = px - cx;
    const v1y = py - cy;
    const len1 = Math.hypot(v1x, v1y);
    const u1x = v1x / len1;
    const u1y = v1y / len1;

    const v2x = nx - cx;
    const v2y = ny - cy;
    const len2 = Math.hypot(v2x, v2y);
    const u2x = v2x / len2;
    const u2y = v2y / len2;

    const cross = u1x * u2y - u1y * u2x;
    if (radius <= 0 || Math.abs(cross) < EPS) {
      return { curr, edgeLen: len2, desiredTrim: 0, geom: null };
    }

    const dot = Math.max(-1, Math.min(1, u1x * u2x + u1y * u2y));
    const halfAlpha = Math.acos(dot) / 2;
    const tanHalf = Math.tan(halfAlpha);
    const sinHalf = Math.sin(halfAlpha);

    const bx = u1x + u2x;
    const by = u1y + u2y;
    const bLen = Math.hypot(bx, by);
    if (bLen < 1e-9 || tanHalf < 1e-9 || sinHalf < 1e-9) {
      return { curr, edgeLen: len2, desiredTrim: 0, geom: null };
    }

    return {
      curr,
      edgeLen: len2,
      desiredTrim: radius / tanHalf,
      geom: { u1x, u1y, u2x, u2y, tanHalf, sinHalf, bx, by, bLen },
    };
  };
};

const computeVertexScales = (vertices) => {
  const n = vertices.length;
  const edgeScales = vertices.map(({ edgeLen, desiredTrim }, i) => {
    const sum = desiredTrim + vertices[(i + 1) % n].desiredTrim;
    const maxSum = edgeLen * TRIM_BUDGET;
    return sum > maxSum && sum > 0 ? maxSum / sum : 1;
  });
  return vertices.map((_, i) =>
    Math.min(edgeScales[(i - 1 + n) % n], edgeScales[i]),
  );
};

const resolveCorner = ({ curr, desiredTrim, geom }, scale) => {
  if (!geom) {
    return { trimIn: curr, trimOut: curr, arc: null };
  }

  const d = desiredTrim * scale;
  const r = d * geom.tanHalf;
  if (r < MIN_FILLET_RADIUS) {
    return { trimIn: curr, trimOut: curr, arc: null };
  }

  const [cx, cy] = curr;
  const distCenter = r / geom.sinHalf;
  const center = [
    cx + (geom.bx / geom.bLen) * distCenter,
    cy + (geom.by / geom.bLen) * distCenter,
  ];
  const [pInX, pInY] = [cx + geom.u1x * d, cy + geom.u1y * d];
  const [pOutX, pOutY] = [cx + geom.u2x * d, cy + geom.u2y * d];

  const aIn = normalizeDeg(
    (Math.atan2(pInY - center[1], pInX - center[0]) * 180) / Math.PI,
  );
  const aOut = normalizeDeg(
    (Math.atan2(pOutY - center[1], pOutX - center[0]) * 180) / Math.PI,
  );

  const diff = normalizeDeg(aOut - aIn);
  const ccw = diff <= 180;
  const startAngle = ccw ? aIn : aOut;
  const sweep = ccw ? diff : 360 - diff;

  const arc = new m.paths.Arc(center, r, startAngle, startAngle + sweep);
  const [arcStart, arcEnd] = m.point.fromArc(arc);

  return {
    trimIn: ccw ? arcStart : arcEnd,
    trimOut: ccw ? arcEnd : arcStart,
    arc,
  };
};

/**
 * Build a closed path with tangent circular fillets at selected polygon vertices
 * using a per-edge trim budget (`d[i] + d[j] <= 0.995 * edgeLen`) and
 * `m.point.fromArc` endpoint snapping for watertight Maker.js unions.
 *
 * @param {Array<{pt: [number, number], r?: number}>} items CCW vertices & radii.
 * @returns {{paths: Record<string, object>}} Maker.js model of lines and arcs.
 */
const buildFilletedPolygon = (items) => {
  const vertices = items.map(analyzeVertex(items));
  const scales = computeVertexScales(vertices);
  const corners = vertices.map((vertex, i) => resolveCorner(vertex, scales[i]));
  const n = corners.length;

  const entries = corners.flatMap(({ trimOut: a }, i) => {
    const nextIdx = (i + 1) % n;
    const { trimIn: b, arc } = corners[nextIdx];
    const hasLine = !approxEq(a[0], b[0]) || !approxEq(a[1], b[1]);
    return [
      ...(hasLine ? [[`l_${i}`, new m.paths.Line(a, b)]] : []),
      ...(arc ? [[`a_${nextIdx}`, arc]] : []),
    ];
  });

  return { paths: Object.fromEntries(entries) };
};

const buildVariant = (items) => {
  const shape = buildFilletedPolygon(items);
  return { shape, bbox: m.measure.modelExtents(shape) };
};

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  const params = parseConfig(config, name, units);
  const { items, sx, sy } = BEND_SPECS[params.angle](params);

  const primary = buildVariant(items);
  const mirrored =
    params.angle === 90 ? buildVariant(mirrorItemsX(items)) : primary;

  return [
    (point) => cloneVariant(point?.meta?.mirrored ? mirrored : primary),
    { ...units, sx, sy },
  ];
};
