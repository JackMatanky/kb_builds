"use strict";

const m = require("makerjs");

/**
 * Serpentine flex-bridge outline for Ergogen.
 *
 * Builds a single closed, watertight Maker.js path for N parallel torsional
 * legs with 180-degree U-turns and mirrored left/right exits (X-mirrored for
 * even `legs`, 180-degree rotated via X+Y mirror for odd `legs`).
 *
 * - Coordinates: Maker.js +Y points up.
 * - Origin: Center of bridge `(0, 0)` (`x` in `[-W_gap/2, +W_gap/2]`,
 *   nominal envelope `y` in `[-height/2, +height/2]`, where
 *   `W_gap = legs * width + (legs + 1) * slot_width`).
 * - Mirroring: Uses `m.model.mirror` for the right exit, top U-turns, and
 *   odd-leg mirrored placements (`point.meta.mirrored`).
 * - Wall funnel geometry:
 *   - `wall_fillet = 0`: flush exit (`turn_fillet` outer, `slot_fillet` inner).
 *   - `wall_fillet > 0`: equal-flare curved funnel tangent to both the arm and
 *     the island wall (vertical at `0 deg` or tilted by `left_wall_angle` for a
 *     splayed wing). When the lower slot is tight (`reach < wall_fillet`), the
 *     lower curve cleanly caps the slot (`R = reach / 2`) while the upper edge
 *     keeps the full `wall_fillet` funnel.
 *
 * Parameters (YAML):
 * @param {number} [legs=2] Number of parallel torsional legs (`>= 1`, integer).
 * @param {number} [width=6.0] Leg width in mm (`> 0`).
 * @param {number} [slot_width=2.5] Slot width between legs in mm (`>= 1.0`).
 * @param {number} [height=62.0] Nominal bridge envelope height in mm (`> 2 * width`).
 * @param {number} [turn_fillet] U-turn outer fillet in mm (`>= 0`).
 *   Defaults to `0.48 * min(slot_width, width)`.
 * @param {number} [exit_y] Exit centerline in local Y (defaults to flush top).
 * @param {number} [reach=slot_width] Horizontal span from outer leg face to
 *   island wall in mm (`> 0`).
 * @param {number} [left_reach=reach] Optional left-wall span in mm (`> 0`).
 * @param {number} [left_wall_angle=0] Optional left-wall tilt from +Y in degrees
 *   (`(-45, 45)`). Positive leans right as Y increases (e.g. `22` for a `-22` wing).
 * @param {number} [bend_fillet] Inner 90-deg exit bend radius in mm (`>= 0`).
 * @param {number} [wall_fillet=0] Curved funnel flare length along wall in mm (`>= 0`).
 * @param {number} [top_wall_fillet=wall_fillet] Optional taller upper wall flare in mm
 *   (`>= wall_fillet`); uses an exact G1 tangent biarc without moving the lower funnel.
 * @param {number} [embed=2.0] Straight overlap depth past wall in mm (`>= 0`).
 *
 * Example:
 * ```yaml
 * outlines:
 *   _neck_main:
 *     - what: flex_bridge
 *       where: neck_main
 *       asym: both
 *       legs: neck_main_legs
 *       width: neck_main_w
 *       slot_width: neck_slot_w
 *       height: center_h
 *       turn_fillet: neck_turn_fillet
 *       exit_y: neck_exit_y
 *       wall_fillet: neck_wall_fillet
 *       left_reach: neck_wing_reach
 *       left_wall_angle: mirror_angle
 * ```
 */

// ----------------------------------------------------------- //
//                          Constants                          //
// ----------------------------------------------------------- //

const ALLOWED_KEYS = new Set([
  "legs",
  "width",
  "slot_width",
  "height",
  "turn_fillet",
  "exit_y",
  "reach",
  "left_reach",
  "left_wall_angle",
  "bend_fillet",
  "wall_fillet",
  "top_wall_fillet",
  "embed",
]);

const DEFAULTS = {
  legs: 2,
  width: 6.0,
  slotWidth: 2.5,
  height: 62.0,
  leftWallAngle: 0,
  wallFillet: 0,
  embed: 2.0,
};

const AUTO_FILLET_RATIO = 0.48;
const MAX_WALL_ANGLE = 45;
const DEG = Math.PI / 180;
const EPS = 1e-6;

// ----------------------------------------------------------- //
//                           Helpers                           //
// ----------------------------------------------------------- //

const normalizeDeg = (deg) => ((deg % 360) + 360) % 360;

const normalizeArcs = (model) => {
  for (const path of Object.values(model.paths ?? {})) {
    if (path.type !== "arc") continue;
    const sweep = normalizeDeg(path.endAngle - path.startAngle);
    path.startAngle = normalizeDeg(path.startAngle);
    path.endAngle = path.startAngle + sweep;
  }
  for (const child of Object.values(model.models ?? {})) {
    normalizeArcs(child);
  }
  return model;
};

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

const addLine = (paths, id, a, b) => {
  if (Math.hypot(b[0] - a[0], b[1] - a[1]) > EPS) {
    paths[id] = new m.paths.Line(a, b);
  }
};

const addArc = (paths, id, center, radius, startDeg, endDeg) => {
  if (radius > EPS) {
    paths[id] = new m.paths.Arc(center, radius, startDeg, endDeg);
  }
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

const parseBounded = (raw, fallback, check, expect, label, units) => {
  const val = resolveNum(raw, fallback, units);
  assert(check(val), `Invalid ${label} "${raw}"; expected ${expect}!`);
  return val;
};

const resolveExitSpec = (reach, wallAngle, p, label) => {
  const { width, slotFillet, turnFillet, wallFillet, topWallFillet, bendFillet } =
    p;
  const alpha = wallAngle * DEG;
  const halfShift = (width / 2) * Math.tan(alpha);

  // Horizontal room from the wall corner to the leg face on top (xR) and bottom (xL).
  const spanTop = width + reach - halfShift;
  const spanBot = reach + halfShift;
  assert(
    spanTop > EPS && spanBot > EPS,
    `Invalid ${label} wall geometry; wall intersects leg!`,
  );

  if (wallFillet <= EPS && topWallFillet <= EPS) {
    const bendIn =
      bendFillet !== undefined
        ? Math.min(bendFillet, spanBot)
        : Math.min(slotFillet, spanBot);
    const bendOut =
      bendFillet !== undefined
        ? Math.min(bendIn + width, spanTop)
        : Math.min(turnFillet, spanTop);
    return {
      reach,
      wallAngle,
      flareTop: 0,
      flareBot: 0,
      bendIn,
      bendOut,
      biarcTop: false,
    };
  }

  assert(
    wallFillet <= spanTop + EPS,
    `Invalid ${label} wall_fillet (${wallFillet}); exceeds top span (${spanTop.toFixed(2)})!`,
  );

  const minBend = bendFillet ?? slotFillet;
  let flareBot;
  let bendIn;
  if (wallFillet <= EPS) {
    bendIn =
      bendFillet !== undefined
        ? Math.min(bendFillet, spanBot)
        : Math.min(slotFillet, spanBot);
    flareBot = 0;
  } else if (spanBot >= wallFillet + minBend - EPS) {
    flareBot = wallFillet;
    bendIn = bendFillet !== undefined ? bendFillet : spanBot - flareBot;
  } else {
    // Tight uniform slot: cap the bottom of the slot cleanly as a semicircle.
    assert(
      bendFillet === undefined || bendFillet <= spanBot + EPS,
      `Invalid ${label} bend_fillet (${bendFillet}); exceeds bottom span (${spanBot.toFixed(2)})!`,
    );
    bendIn = bendFillet !== undefined ? bendFillet : spanBot / 2;
    flareBot = spanBot - bendIn;
  }

  const flareTop = topWallFillet;
  const biarcTop = flareTop > wallFillet + EPS;
  const baseBendOut = Math.min(bendIn + width, spanTop - wallFillet);
  const bendOut = biarcTop ? Math.max(turnFillet, baseBendOut) : baseBendOut;
  return { reach, wallAngle, flareTop, flareBot, bendIn, bendOut, biarcTop };
};

const parseConfig = (config = {}, name, units = {}) => {
  const unknown = Object.keys(config).find((k) => !ALLOWED_KEYS.has(k));
  assert(unknown === undefined, `Unexpected key "${unknown}" in ${name}!`);

  const legs = parseBounded(
    config.legs,
    DEFAULTS.legs,
    (v) => Number.isInteger(v) && v >= 1,
    "integer >= 1",
    `${name}.legs`,
    units,
  );
  const width = parseBounded(
    config.width,
    DEFAULTS.width,
    (v) => v > 0,
    "> 0",
    `${name}.width`,
    units,
  );
  const slotWidth = parseBounded(
    config.slot_width,
    DEFAULTS.slotWidth,
    (v) => v >= 1.0,
    ">= 1.0",
    `${name}.slot_width`,
    units,
  );
  const height = parseBounded(
    config.height,
    DEFAULTS.height,
    (v) => v > 2 * width,
    "> 2 * width",
    `${name}.height`,
    units,
  );

  const slotFillet = AUTO_FILLET_RATIO * Math.min(slotWidth, width);
  const maxTurn = width + slotWidth / 2;
  const turnFillet = parseBounded(
    config.turn_fillet,
    slotFillet,
    (v) => v >= 0 && v <= maxTurn,
    `in [0, ${maxTurn}]`,
    `${name}.turn_fillet`,
    units,
  );

  const topFlushY = height / 2 - width / 2;
  const exitY = parseBounded(
    config.exit_y,
    topFlushY,
    (v) => Math.abs(v) <= topFlushY + EPS,
    `within [-${topFlushY}, ${topFlushY}]`,
    `${name}.exit_y`,
    units,
  );
  const reach = parseBounded(
    config.reach,
    slotWidth,
    (v) => v > 0,
    "> 0",
    `${name}.reach`,
    units,
  );
  const leftReach = parseBounded(
    config.left_reach,
    reach,
    (v) => v > 0,
    "> 0",
    `${name}.left_reach`,
    units,
  );
  const leftWallAngle = parseBounded(
    config.left_wall_angle,
    DEFAULTS.leftWallAngle,
    (v) => Math.abs(v) < MAX_WALL_ANGLE,
    `within (-${MAX_WALL_ANGLE}, ${MAX_WALL_ANGLE})`,
    `${name}.left_wall_angle`,
    units,
  );
  const wallFillet = parseBounded(
    config.wall_fillet,
    DEFAULTS.wallFillet,
    (v) => v >= 0,
    ">= 0",
    `${name}.wall_fillet`,
    units,
  );
  const topWallFillet = parseBounded(
    config.top_wall_fillet,
    wallFillet,
    (v) => v >= wallFillet - EPS,
    `>= wall_fillet (${wallFillet})`,
    `${name}.top_wall_fillet`,
    units,
  );
  const bendFillet =
    config.bend_fillet !== undefined
      ? parseBounded(
          config.bend_fillet,
          0,
          (v) => v >= 0,
          ">= 0",
          `${name}.bend_fillet`,
          units,
        )
      : undefined;
  const embed = parseBounded(
    config.embed,
    DEFAULTS.embed,
    (v) => v >= 0,
    ">= 0",
    `${name}.embed`,
    units,
  );

  const base = {
    legs,
    width,
    slotWidth,
    height,
    slotFillet,
    turnFillet,
    exitY,
    wallFillet,
    topWallFillet,
    bendFillet,
    embed,
  };
  const leftExit = resolveExitSpec(
    leftReach,
    leftWallAngle,
    base,
    `${name}.left`,
  );
  const rightExit = resolveExitSpec(reach, 0, base, `${name}.right`);
  const symmetricExits =
    Math.abs(leftReach - reach) < EPS && Math.abs(leftWallAngle) < EPS;

  return { ...base, leftExit, rightExit, symmetricExits };
};

// ----------------------------------------------------------- //
//                          Geometry                           //
// ----------------------------------------------------------- //

const buildLeftExit = (xL, xR, spec, p) => {
  const { exitY, width, embed } = p;
  const { reach, wallAngle, flareTop, flareBot, bendIn, bendOut } = spec;
  const alpha = wallAngle * DEG;
  const cosA = Math.cos(alpha);
  const sinA = Math.sin(alpha);
  const tanA = Math.tan(alpha);

  const xWall = xL - reach;
  const yTop = exitY + width / 2;
  const yBot = exitY - width / 2;
  const xCornerTop = xWall + (width / 2) * tanA;
  const xCornerBot = xWall - (width / 2) * tanA;

  // Bottom flare radius tangent to horizontal arm and wall tilted by wallAngle.
  const rWallBot = flareBot * Math.tan((Math.PI / 2 + alpha) / 2);
  const xTanBot = xCornerBot + flareBot;

  const pWallTop = [xCornerTop + flareTop * sinA, yTop + flareTop * cosA];
  const pWallBot = [xCornerBot - flareBot * sinA, yBot - flareBot * cosA];
  const pCapTop = [pWallTop[0] - embed * cosA, pWallTop[1] + embed * sinA];
  const pCapBot = [pWallBot[0] - embed * cosA, pWallBot[1] + embed * sinA];

  const wallContactDeg = 180 - wallAngle;
  const paths = {};
  addLine(paths, "cap", pCapBot, pCapTop);
  addLine(paths, "top_emb", pCapTop, pWallTop);
  if (spec.biarcTop) {
    // Exact G1 tangent biarc from vertical leg face (xR, yTop - bendOut) to pWallTop.
    const cxOut = xR - bendOut;
    const cyOut = yTop - bendOut;
    const vx = pWallTop[0] - cxOut;
    const vy = pWallTop[1] - cyOut;
    const denom = 2 * (bendOut - (vx * cosA - vy * sinA));
    assert(denom > EPS, "Top funnel biarc geometry is degenerate!");
    const rWallTop = (vx * vx + vy * vy - bendOut * bendOut) / denom;
    assert(rWallTop > EPS, "Top funnel biarc radius must be positive!");
    const cxWall = pWallTop[0] + rWallTop * cosA;
    const cyWall = pWallTop[1] - rWallTop * sinA;
    const midDeg = Math.atan2(cyWall - cyOut, cxWall - cxOut) / DEG;
    addArc(
      paths,
      "top_wall",
      [cxWall, cyWall],
      rWallTop,
      wallContactDeg,
      midDeg + 180,
    );
    addArc(paths, "top_bend", [cxOut, cyOut], bendOut, 0, midDeg);
  } else {
    const rWallTop = flareTop * Math.tan((Math.PI / 2 - alpha) / 2);
    const xTanTop = xCornerTop + flareTop;
    addArc(
      paths,
      "top_wall",
      [xTanTop, yTop + rWallTop],
      rWallTop,
      wallContactDeg,
      270,
    );
    addLine(paths, "top_arm", [xTanTop, yTop], [xR - bendOut, yTop]);
    addArc(paths, "top_bend", [xR - bendOut, yTop - bendOut], bendOut, 0, 90);
  }
  addLine(paths, "bot_emb", pCapBot, pWallBot);
  addArc(
    paths,
    "bot_wall",
    [xTanBot, yBot - rWallBot],
    rWallBot,
    90,
    wallContactDeg,
  );
  addLine(paths, "bot_arm", [xTanBot, yBot], [xL - bendIn, yBot]);
  addArc(paths, "bot_bend", [xL - bendIn, yBot - bendIn], bendIn, 0, 90);
  return { paths };
};

const buildUTurn = (xLeft, xRight, p, isTop) => {
  const { width, height, turnFillet, slotFillet } = p;
  const yBot = -height / 2;
  const yIn = yBot + width;
  const xInL = xLeft + width;
  const xInR = xRight - width;

  const paths = {};
  addArc(
    paths,
    "ol",
    [xLeft + turnFillet, yBot + turnFillet],
    turnFillet,
    180,
    270,
  );
  addLine(paths, "ob", [xLeft + turnFillet, yBot], [xRight - turnFillet, yBot]);
  addArc(
    paths,
    "or",
    [xRight - turnFillet, yBot + turnFillet],
    turnFillet,
    270,
    360,
  );
  addArc(
    paths,
    "il",
    [xInL + slotFillet, yIn + slotFillet],
    slotFillet,
    180,
    270,
  );
  addLine(paths, "ib", [xInL + slotFillet, yIn], [xInR - slotFillet, yIn]);
  addArc(
    paths,
    "ir",
    [xInR - slotFillet, yIn + slotFillet],
    slotFillet,
    270,
    360,
  );
  const model = { paths };
  return isTop ? normalizeArcs(m.model.mirror(model, false, true)) : model;
};

const buildBridge = (p) => {
  const { legs, width, slotWidth, height, turnFillet, slotFillet } = p;
  const { exitY, leftExit: lSpec, rightExit: rSpec, symmetricExits } = p;

  const gap = legs * width + (legs + 1) * slotWidth;
  const pitch = width + slotWidth;
  const yBot = -height / 2;
  const yTop = height / 2;
  const yTopArm = exitY + width / 2;
  const yBotArm = exitY - width / 2;
  const xL = (i) => -gap / 2 + slotWidth + i * pitch;
  const xR = (i) => xL(i) + width;

  const leftExit = buildLeftExit(xL(0), xR(0), lSpec, p);
  const rightBase = symmetricExits
    ? m.model.clone(leftExit)
    : buildLeftExit(xL(0), xR(0), rSpec, p);
  const rightExit = normalizeArcs(
    m.model.mirror(rightBase, true, legs % 2 === 1),
  );

  const models = { left_exit: leftExit, right_exit: rightExit };
  for (let i = 0; i < legs - 1; i += 1) {
    models[`turn_${i}`] = buildUTurn(xL(i), xR(i + 1), p, i % 2 === 1);
  }

  const legPaths = {};
  for (let i = 0; i < legs; i += 1) {
    const isLast = i === legs - 1;
    const even = i % 2 === 0;

    const lLo =
      isLast && even
        ? -yTopArm + rSpec.bendOut
        : even
          ? yBot + turnFillet
          : yBot + width + slotFillet;
    const lHi =
      i === 0
        ? yBotArm - lSpec.bendIn
        : isLast && !even
          ? yTopArm - rSpec.bendOut
          : even
            ? yTop - width - slotFillet
            : yTop - turnFillet;

    const rLo =
      isLast && even
        ? -yBotArm + rSpec.bendIn
        : even
          ? yBot + width + slotFillet
          : yBot + turnFillet;
    const rHi =
      i === 0
        ? yTopArm - lSpec.bendOut
        : isLast && !even
          ? yBotArm - rSpec.bendIn
          : even
            ? yTop - turnFillet
            : yTop - width - slotFillet;

    assert(
      lHi >= lLo - EPS && rHi >= rLo - EPS,
      "Exit bend exceeds leg height!",
    );
    addLine(legPaths, `leg_${i}_l`, [xL(i), lLo], [xL(i), lHi]);
    addLine(legPaths, `leg_${i}_r`, [xR(i), rLo], [xR(i), rHi]);
  }
  models.legs = { paths: legPaths };

  return { shape: { models }, sx: gap, sy: height };
};

// ----------------------------------------------------------- //
//                           Export                            //
// ----------------------------------------------------------- //

module.exports = (config = {}, name, _points, _outlines, units = {}) => {
  const params = parseConfig(config, name, units);
  const { shape, sx, sy } = buildBridge(params);

  const primary = { shape, bbox: m.measure.modelExtents(shape) };
  const needsMirror = !params.symmetricExits || params.legs % 2 === 1;
  const mirroredShape = needsMirror
    ? normalizeArcs(m.model.mirror(m.model.clone(shape), true, false))
    : shape;
  const mirrored = {
    shape: mirroredShape,
    bbox: m.measure.modelExtents(mirroredShape),
  };

  return [
    (point) => cloneVariant(point?.meta?.mirrored ? mirrored : primary),
    { ...units, sx, sy },
  ];
};
