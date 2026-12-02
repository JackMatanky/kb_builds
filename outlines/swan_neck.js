"use strict";

const m = require("makerjs");

/**
 * Parametric serpentine ("swan-neck") flex-bridge outline for Ergogen.
 *
 * - Coordinates: Maker.js +Y points up.
 * - Origin: Geometric center of the serpentine gap
 *   (`x` in `[-W_gap / 2, +W_gap / 2]`, `y` in `[-H / 2, +H / 2]`),
 *   where `W_gap = legs * leg_width + (legs + 1) * slot_width + 2 * root_flare`
 *   and `H = leg_length + leg_width`.
 *
 * Parameters (YAML):
 * @param {number} [legs=2] Parallel torsion legs (integer `1..8`, `>= 2` recommended).
 * @param {number} [leg_width=4.4] Leg and U-turn bridge width in mm (`> 0`).
 * @param {number} [leg_length=45] Center-to-center leg length in mm (`> leg_width`).
 * @param {number} [slot_width=2.0] Router slot width between legs in mm (`>= 1.0`).
 * @param {number} [corner_fillet=0.95] Inner slot/concave serpentine corner radius in mm
 *   (`0 <= corner_fillet < min(slot_width, leg_width) / 2`). Named
 *   `corner_fillet` rather than `fillet` because Ergogen intercepts and
 *   strips `part.fillet` to run `m.chain.fillet` post-hoc.
 * @param {number} [outer_fillet=corner_fillet] Convex outer wall bend radius in mm
 *   (`>= 0`, `mode="solid"` only). Controls the bottom U-turn and outer top
 *   shoulder (use e.g. `2.0..3.0` on a `6.0 mm` leg to keep a wide diagonal
 *   routing throat for copper buses).
 * @param {number} [inner_bend_fillet=outer_fillet] Convex bend radius in mm
 *   for the mid-entry inner-neck turn (`>= 0`, `mode="solid"` with
 *   `mid_entry_side !== "none"`). Use e.g. `5.5..5.8` with an enlarged
 *   `entry_opening` for a smooth circular elbow into the center island.
 * @param {number} [wall_fillet=0] Concave circular fillet radius where the
 *   entry bridge meets the island wall in mm (`>= 0`, `mode="solid"` with
 *   `root_flare=0` and `mid_entry_side !== "none"`). Sweeps smoothly into the
 *   island wall and rounds the outer/inner slot tops with `corner_fillet`
 *   while keeping all slots equal width `slot_width`.
 * @param {number} [entry_opening=leg_width] Entry opening height into adjacent
 *   islands in mm (`>= leg_width`, `mode="solid"` with `mid_entry_side !== "none"`).
 *   Widens both wing (`yT - entry_opening .. yT`) and center
 *   (`mid_entry_y +/- entry_opening / 2`) openings without widening slots.
 * @param {string} [entry_side="top"] Entry tab Y side (`"top"` or `"bottom"`).
 * @param {number} [tab_overlap=1.5] Tab extension past `+/- W_gap / 2` into
 *   adjacent islands in mm (`>= 0`). Used in `mode="solid"`.
 * @param {number} [root_flare=0] Triangular teardrop flare run into outer slots
 *   in mm (`>= 0`). Adds `root_flare` to each outer slot so the tab flares
 *   smoothly by `1.5 * root_flare` toward the slot side with tangent entry
 *   arcs while keeping a full `slot_width` clear slot next to each outer leg.
 * @param {number} [root_flare_outer=0] Outward teardrop flare height on the
 *   outer tab edge in mm (`>= 0`). Requires `root_flare > 0`.
 * @param {string} [mode="solid"] `"solid"` (serpentine bridge) or `"slots"`
 *   (subtractive slot cutouts for carving a fuller unibody outline).
 * @param {number} [slot_overhang=0] Open-mouth slot extension past `+/- H / 2`
 *   in mm (`>= 0`, `mode="slots"` only). Extends open mouths cleanly past flat
 *   or curved outer board edges so subtraction leaves zero slivers.
 * @param {string} [mid_entry_side="none"] Asymmetric mid-height entry side
 *   (`"none"`, `"left"`, or `"right"`, `legs=2` only). On `"right"`, the outer
 *   left leg runs full height (`-H/2..+H/2`) and the inner right leg exits
 *   horizontally at `mid_entry_y` (mirror for `"left"`), with zero protrusion
 *   above or below `+/- H / 2`.
 * @param {number} [mid_entry_y=0] Centerline Y of the mid-height entry bridge
 *   relative to origin `(0, 0)` in mm (`mid_entry_side !== "none"` only).
 *
 * Output Geometry:
 * - `mode="solid"`: One closed watertight contour of `legs` parallel beams
 *   joined by alternating U-turns, rounded at inner corners by `corner_fillet`,
 *   outer wall bends by `outer_fillet`, and mid-entry inner elbow by
 *   `inner_bend_fillet`, with optional uniform-slot `entry_opening` /
 *   `wall_fillet` or G1-tangent teardrop `root_flare`, and optional asymmetric
 *   mid-height center entry (`mid_entry_side`).
 * - `mode="slots"`: `legs + 1` closed slot cutouts (`slot_width` wide, corner
 *   radius `corner_fillet`). When `mid_entry_side` is `"left"` or `"right"`,
 *   the middle slot includes a horizontal T-branch across the inner leg at
 *   `mid_entry_y +/- (leg_width / 2)`.
 *
 * Top view (not to scale):
 * ```text
 *                                            +Y
 *                                             ^
 *   symmetric solid (legs=2, top)               asymmetric solid (mid_entry_side="right")
 *                 <---------- W_gap --------->|           <---- W_gap ---->
 *        tab_ov  f   s   w    s    w   s   f  |        ov   s   w   s   w   s  ov
 *       +-----+                               |     +----+---------+            +H/2
 *       |      \__                         __ |     |               \  (outer_fillet)
 *       |         +---------+   +---------+   |     |   wing         |         |
 *       |                   |   |             |     |  opening       |         |
 *       |      __/----+     |   |     +----\_ |     +---+  ,-.       |         | (wall_fillet)
 *       |     /       |     |   |     |       |         |  |  |  L1  |    ,----+` (inner_bend_fillet)
 *       +----+        |     | O |     |       |            |  |      |   /    center
 *                     |     |   |     |       |            |  |      |  |    opening
 *                     |     +---+     |       |            |  |      |  |  ,-. +--+
 *                     |               |       |            |  |      |  |  | |
 *                     +---------------+       |            |  |  U   |  |  | |
 *                                             |            |   `----'   |    |  -H/2
 *       ----------------------------------------------> +X
 *
 *       O: gap center (0, 0). s: uniform slot_width, w: leg_width.
 *       Inner slot corners use `corner_fillet`; outer U-turn/shoulder bends use
 *       `outer_fillet`; inner mid-entry elbow uses `inner_bend_fillet`; island
 *       wall transitions use `wall_fillet` (uniform slots) or `root_flare`.
 * ```
 *
 * Example:
 * ```yaml
 * outlines:
 *   # Asymmetric solid mid-entry main swan-neck (uniform slots, circular inner bend):
 *   _neck_main_left:
 *     - what: swan_neck
 *       where: neck_main_left
 *       legs: 2
 *       leg_width: 6.0
 *       leg_length: 56
 *       slot_width: 2.5
 *       corner_fillet: 1.2
 *       outer_fillet: 2.5
 *       inner_bend_fillet: 5.8
 *       wall_fillet: 2.6
 *       entry_opening: 11.0
 *       entry_side: top
 *       mid_entry_side: right
 *       mid_entry_y: 9.0
 *       tab_overlap: 2.0
 *
 *   # Symmetric solid thumb swan-neck:
 *   _neck_thumb_left:
 *     - what: swan_neck
 *       where: neck_thumb_left
 *       legs: 2
 *       leg_width: 4.6
 *       leg_length: 25
 *       slot_width: 2.0
 *       corner_fillet: 0.95
 *       root_flare: 2.2
 *       root_flare_outer: 1.8
 *       entry_side: top
 *       tab_overlap: 2.0
 * ```
 */
module.exports = (config, name, points, outlines, units) => {
  const allowed = new Set([
    "legs",
    "leg_width",
    "leg_length",
    "slot_width",
    "corner_fillet",
    "outer_fillet",
    "inner_bend_fillet",
    "wall_fillet",
    "entry_opening",
    "entry_side",
    "tab_overlap",
    "root_flare",
    "root_flare_outer",
    "mode",
    "slot_overhang",
    "mid_entry_side",
    "mid_entry_y",
  ]);
  for (const key of Object.keys(config)) {
    if (!allowed.has(key)) {
      throw new Error(`Unexpected key "${key}" in ${name}!`);
    }
  }

  const legs = resolveNum(config.legs, 2, units);
  if (!Number.isInteger(legs) || legs < 1 || legs > 8) {
    throw new Error(
      `Invalid legs "${config.legs}" in ${name}; expected integer 1..8!`,
    );
  }

  const legWidth = resolveNum(config.leg_width, 4.4, units);
  if (!Number.isFinite(legWidth) || legWidth <= 0) {
    throw new Error(
      `Invalid leg_width "${config.leg_width}" in ${name}; expected > 0!`,
    );
  }

  const legLength = resolveNum(config.leg_length, 45, units);
  if (!Number.isFinite(legLength) || legLength <= legWidth) {
    throw new Error(
      `Invalid leg_length "${config.leg_length}" in ${name}; expected > leg_width!`,
    );
  }

  const slotWidth = resolveNum(config.slot_width, 2.0, units);
  if (!Number.isFinite(slotWidth) || slotWidth < 1.0) {
    throw new Error(
      `Invalid slot_width "${config.slot_width}" in ${name}; expected >= 1.0!`,
    );
  }

  const fillet = resolveNum(config.corner_fillet, 0.95, units);
  const maxFillet = Math.min(slotWidth, legWidth) / 2;
  if (!Number.isFinite(fillet) || fillet < 0 || fillet >= maxFillet) {
    throw new Error(
      `Invalid corner_fillet "${config.corner_fillet}" in ${name}; expected 0 <= corner_fillet < ${maxFillet}!`,
    );
  }

  const outerFillet = resolveNum(config.outer_fillet, fillet, units);
  if (!Number.isFinite(outerFillet) || outerFillet < 0) {
    throw new Error(
      `Invalid outer_fillet "${config.outer_fillet}" in ${name}; expected >= 0!`,
    );
  }

  const innerBendFillet = resolveNum(
    config.inner_bend_fillet,
    outerFillet,
    units,
  );
  if (!Number.isFinite(innerBendFillet) || innerBendFillet < 0) {
    throw new Error(
      `Invalid inner_bend_fillet "${config.inner_bend_fillet}" in ${name}; expected >= 0!`,
    );
  }

  const wallFillet = resolveNum(config.wall_fillet, 0, units);
  if (!Number.isFinite(wallFillet) || wallFillet < 0) {
    throw new Error(
      `Invalid wall_fillet "${config.wall_fillet}" in ${name}; expected >= 0!`,
    );
  }

  const entryOpening = resolveNum(config.entry_opening, legWidth, units);
  if (!Number.isFinite(entryOpening) || entryOpening < legWidth) {
    throw new Error(
      `Invalid entry_opening "${config.entry_opening}" in ${name}; expected >= leg_width (${legWidth})!`,
    );
  }

  const entrySide = config.entry_side ?? "top";
  if (entrySide !== "top" && entrySide !== "bottom") {
    throw new Error(
      `Invalid entry_side "${entrySide}" in ${name}; expected "top" or "bottom"!`,
    );
  }

  const tabOverlap = resolveNum(config.tab_overlap, 1.5, units);
  if (!Number.isFinite(tabOverlap) || tabOverlap < 0) {
    throw new Error(
      `Invalid tab_overlap "${config.tab_overlap}" in ${name}; expected >= 0!`,
    );
  }

  const rootFlare = resolveNum(config.root_flare, 0, units);
  if (!Number.isFinite(rootFlare) || rootFlare < 0) {
    throw new Error(
      `Invalid root_flare "${config.root_flare}" in ${name}; expected >= 0!`,
    );
  }

  const rootFlareOuter = resolveNum(config.root_flare_outer, 0, units);
  if (!Number.isFinite(rootFlareOuter) || rootFlareOuter < 0) {
    throw new Error(
      `Invalid root_flare_outer "${config.root_flare_outer}" in ${name}; expected >= 0!`,
    );
  }

  const mode = config.mode ?? "solid";
  if (mode !== "solid" && mode !== "slots") {
    throw new Error(
      `Invalid mode "${mode}" in ${name}; expected "solid" or "slots"!`,
    );
  }

  const slotOverhang = resolveNum(config.slot_overhang, 0, units);
  if (!Number.isFinite(slotOverhang) || slotOverhang < 0) {
    throw new Error(
      `Invalid slot_overhang "${config.slot_overhang}" in ${name}; expected >= 0!`,
    );
  }

  const midEntrySide = config.mid_entry_side ?? "none";
  if (
    midEntrySide !== "none" &&
    midEntrySide !== "left" &&
    midEntrySide !== "right"
  ) {
    throw new Error(
      `Invalid mid_entry_side "${midEntrySide}" in ${name}; expected "none", "left", or "right"!`,
    );
  }

  const midEntryY = resolveNum(config.mid_entry_y, 0, units);
  if (!Number.isFinite(midEntryY)) {
    throw new Error(
      `Invalid mid_entry_y "${config.mid_entry_y}" in ${name}; expected finite number!`,
    );
  }

  const height = legLength + legWidth;
  const clearSlotLen = legLength - legWidth;
  if (clearSlotLen <= 2 * fillet) {
    throw new Error(
      `Clear slot length (${clearSlotLen}) in ${name} must exceed 2 * corner_fillet (${2 * fillet})!`,
    );
  }
  if (rootFlare * 2.25 >= clearSlotLen - fillet) {
    throw new Error(
      `root_flare (${rootFlare}) in ${name} exceeds available slot height (${clearSlotLen})!`,
    );
  }

  if (midEntrySide !== "none") {
    if (legs !== 2) {
      throw new Error(
        `mid_entry_side="${midEntrySide}" in ${name} currently requires legs=2!`,
      );
    }
    const openH = mode === "solid" ? entryOpening : legWidth;
    if (height - legWidth - openH <= 2 * fillet) {
      throw new Error(
        `entry_opening (${entryOpening}) in ${name} leaves insufficient outer slot length for H=${height}, w=${legWidth}!`,
      );
    }
    const yCanonical = entrySide === "top" ? midEntryY : -midEntryY;
    const minMidY = -height / 2 + legWidth + openH / 2 + 2 * fillet;
    const topReserve =
      mode === "slots"
        ? slotWidth + 2 * fillet
        : rootFlare > 0
          ? rootFlare * 2.25
          : wallFillet;
    const maxMidY = height / 2 - openH / 2 - topReserve;
    if (yCanonical < minMidY || yCanonical > maxMidY) {
      throw new Error(
        `mid_entry_y (${midEntryY}) in ${name} out of range for H=${height}, w=${legWidth}, s=${slotWidth}, entry_opening=${openH}!`,
      );
    }
  }

  let shape;
  if (mode === "solid") {
    const { pts, radii } =
      midEntrySide !== "none"
        ? buildAsymmetricSerpentinePolygon(
            legWidth,
            height,
            slotWidth,
            tabOverlap,
            entrySide === "top",
            midEntrySide === "left",
            midEntryY,
            fillet,
            outerFillet,
            innerBendFillet,
            wallFillet,
            entryOpening,
            rootFlare,
            rootFlareOuter,
          )
        : buildSerpentinePolygon(
            legs,
            legWidth,
            height,
            slotWidth,
            tabOverlap,
            entrySide === "top",
            fillet,
            outerFillet,
            rootFlare,
            rootFlareOuter,
          );
    shape = buildFilletedPolygon(pts, radii);
  } else {
    shape = buildSlotsModel(
      legs,
      legWidth,
      height,
      slotWidth,
      fillet,
      entrySide === "top",
      rootFlare,
      slotOverhang,
      midEntrySide,
      midEntryY,
    );
  }

  const bbox = m.measure.modelExtents(shape);

  return [
    () => [m.model.clone(shape), { low: [...bbox.low], high: [...bbox.high] }],
    units,
  ];
};

function approxEq(a, b, eps = 1e-6) {
  return Math.abs(a - b) <= eps;
}

function resolveNum(val, fallback, units) {
  if (val === undefined) return fallback;
  const value =
    typeof val === "string" && units && Object.hasOwn(units, val)
      ? units[val]
      : val;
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
}

/**
 * Build a closed path with tangent circular fillets at selected vertices of a
 * simple polygon (supports 90-degree serpentine corners, large circular outer
 * bends paired with concave island-wall fillets, and teardrop flare angles).
 *
 * Uses a 2-pass per-edge trim budget (`d[i] + d[j] <= 0.995 * edgeLen`) so
 * adjacent fillets never collide while asymmetric pairs keep their exact radii.
 *
 * @param {Array<[number, number]>} pts Polygon vertices in CCW order.
 * @param {Array<number>} radii Per-vertex fillet radius in mm (0 = sharp).
 * @returns {object} Maker.js model containing lines and tangent fillet arcs.
 */
function buildFilletedPolygon(pts, radii) {
  const n = pts.length;
  const paths = {};
  let pathIdx = 0;

  const geom = new Array(n);
  const desiredTrim = new Array(n).fill(0);
  const edgeLen = new Array(n);

  for (let i = 0; i < n; i++) {
    const prev = pts[(i - 1 + n) % n];
    const curr = pts[i];
    const next = pts[(i + 1) % n];
    const radius = radii[i] || 0;

    const v1x = prev[0] - curr[0];
    const v1y = prev[1] - curr[1];
    const len1 = Math.hypot(v1x, v1y);
    const u1x = v1x / len1;
    const u1y = v1y / len1;

    const v2x = next[0] - curr[0];
    const v2y = next[1] - curr[1];
    const len2 = Math.hypot(v2x, v2y);
    const u2x = v2x / len2;
    const u2y = v2y / len2;
    edgeLen[i] = len2;

    const cross = u1x * u2y - u1y * u2x;
    if (radius <= 0 || Math.abs(cross) < 1e-6) {
      geom[i] = null;
      continue;
    }

    const dot = Math.max(-1, Math.min(1, u1x * u2x + u1y * u2y));
    const alpha = Math.acos(dot);
    const halfAlpha = alpha / 2;
    const tanHalf = Math.tan(halfAlpha);
    const sinHalf = Math.sin(halfAlpha);

    const bx = u1x + u2x;
    const by = u1y + u2y;
    const bLen = Math.hypot(bx, by);
    if (bLen < 1e-9 || tanHalf < 1e-9 || sinHalf < 1e-9) {
      geom[i] = null;
      continue;
    }

    desiredTrim[i] = radius / tanHalf;
    geom[i] = { u1x, u1y, u2x, u2y, tanHalf, sinHalf, bx, by, bLen };
  }

  // Per-edge proportional budget so adjacent fillets never overlap on any edge.
  const vertexScale = new Array(n).fill(1);
  for (let i = 0; i < n; i++) {
    const j = (i + 1) % n;
    const sum = desiredTrim[i] + desiredTrim[j];
    const maxSum = edgeLen[i] * 0.995;
    if (sum > maxSum && sum > 0) {
      const s = maxSum / sum;
      if (s < vertexScale[i]) vertexScale[i] = s;
      if (s < vertexScale[j]) vertexScale[j] = s;
    }
  }

  const trimIn = new Array(n);
  const trimOut = new Array(n);
  const arcs = new Array(n).fill(null);

  for (let i = 0; i < n; i++) {
    const curr = pts[i];
    const g = geom[i];
    if (!g) {
      trimIn[i] = curr;
      trimOut[i] = curr;
      continue;
    }

    const d = desiredTrim[i] * vertexScale[i];
    const r = d * g.tanHalf;
    if (r < 1e-5) {
      trimIn[i] = curr;
      trimOut[i] = curr;
      continue;
    }

    const distCenter = r / g.sinHalf;
    const center = [
      curr[0] + (g.bx / g.bLen) * distCenter,
      curr[1] + (g.by / g.bLen) * distCenter,
    ];
    const pIn = [curr[0] + g.u1x * d, curr[1] + g.u1y * d];
    const pOut = [curr[0] + g.u2x * d, curr[1] + g.u2y * d];

    const normDeg = (deg) => ((deg % 360) + 360) % 360;
    const aIn = normDeg(
      (Math.atan2(pIn[1] - center[1], pIn[0] - center[0]) * 180) / Math.PI,
    );
    const aOut = normDeg(
      (Math.atan2(pOut[1] - center[1], pOut[0] - center[0]) * 180) / Math.PI,
    );

    const diff = normDeg(aOut - aIn);
    const startAngle = diff <= 180 ? aIn : aOut;
    const sweep = diff <= 180 ? diff : 360 - diff;
    const endAngle = startAngle + sweep;

    const arc = new m.paths.Arc(center, r, startAngle, endAngle);
    // Use Maker.js's own rounded arc endpoints so adjacent lines and arcs share
    // bit-for-bit identical vertices (avoids ~1e-8 mm mismatches during union).
    const [arcStart, arcEnd] = m.point.fromArc(arc);
    trimIn[i] = diff <= 180 ? arcStart : arcEnd;
    trimOut[i] = diff <= 180 ? arcEnd : arcStart;
    arcs[i] = arc;
  }

  for (let i = 0; i < n; i++) {
    const a = trimOut[i];
    const b = trimIn[(i + 1) % n];
    if (!approxEq(a[0], b[0]) || !approxEq(a[1], b[1])) {
      paths[`l_${pathIdx++}`] = new m.paths.Line(a, b);
    }
    const nextArc = arcs[(i + 1) % n];
    if (nextArc) {
      paths[`a_${pathIdx++}`] = nextArc;
    }
  }

  return { paths };
}

/**
 * Build an asymmetric 2-leg solid serpentine polygon: outer leg runs full
 * height `[-h/2, +h/2]` (connecting to wing at top/bottom flush with `+/-h/2`),
 * inner leg rises from the U-turn to `midEntryY` and exits horizontally into
 * the center island with separate outer wall bends (`outerFillet`), circular
 * inner-neck bend (`innerBendFillet`), enlarged side openings (`entryOpening`),
 * and either uniform-slot circular wall blends (`wallFillet`) or teardrop
 * flares (`rootFlare`), with zero protrusion past `+/- h / 2`.
 */
function buildAsymmetricSerpentinePolygon(
  w,
  h,
  s,
  ov,
  entryTop,
  flipX,
  midEntryY,
  fillet,
  outerFillet,
  innerBendFillet,
  wallFillet,
  entryOpening,
  rootFlare,
  rootFlareOuter,
) {
  const f = rootFlare;
  const fOut = f > 0 ? rootFlareOuter : 0;
  const fDrop = f * 1.5;
  const fWall = f > 0 ? f * 0.75 : 0;
  const fWallOut = fOut > 0 ? fOut * 0.6 : 0;
  const flareKneeR = Math.max(fillet, f * 1.6);
  const flareWallR = Math.max(fillet, f * 1.5);

  const openH = entryOpening;
  const flipY = !entryTop;
  const yMid = flipY ? -midEntryY : midEntryY;
  const yMidT = yMid + openH / 2;
  const yMidB = yMid - openH / 2;

  const wGap = 2 * w + 3 * s + 2 * f;
  const xWallL = -wGap / 2;
  const xWallR = wGap / 2;
  const xL = xWallL - ov;
  const xR = xWallR + ov;
  const yT = h / 2;
  const yB = -h / 2;
  const ySlot0T = yT - openH;

  const leg0L = xWallL + f + s;
  const leg0R = leg0L + w;
  const leg1L = leg0R + s;
  const leg1R = leg1L + w;

  // Canonical CW polygon (entry_side="top", mid_entry_side="right").
  const cw = [];
  if (f > 0 && fOut > 0) {
    cw.push({ pt: [xL, yT + fOut + fWallOut], r: 0 });
    cw.push({ pt: [xWallL, yT + fOut + fWallOut], r: 0 });
    cw.push({ pt: [xWallL, yT + fOut], r: flareWallR });
    cw.push({ pt: [xWallL + f, yT], r: flareKneeR });
  } else {
    cw.push({ pt: [xL, yT], r: 0 });
  }

  // Down inner wall of leg 0, across bottom U-turn, up inner wall of leg 1.
  cw.push({ pt: [leg0R, yT], r: outerFillet });
  cw.push({ pt: [leg0R, yB + w], r: fillet });
  cw.push({ pt: [leg1L, yB + w], r: fillet });
  cw.push({ pt: [leg1L, yMidT], r: innerBendFillet });

  // Center mid-entry top edge into center wall (xWallR).
  if (f > 0) {
    cw.push({ pt: [xWallR - f, yMidT], r: flareKneeR });
    cw.push({ pt: [xWallR, yMidT + fDrop], r: flareWallR });
    cw.push({ pt: [xWallR, yMidT + fDrop + fWall], r: 0 });
    cw.push({ pt: [xR, yMidT + fDrop + fWall], r: 0 });
  } else if (wallFillet > 0) {
    const topLead = Math.min(wallFillet + 0.5, yT - yMidT);
    cw.push({ pt: [xWallR, yMidT], r: wallFillet });
    cw.push({ pt: [xWallR, yMidT + topLead], r: 0 });
    cw.push({ pt: [xR, yMidT + topLead], r: 0 });
  } else {
    cw.push({ pt: [xR, yMidT], r: 0 });
  }

  // Center mid-entry bottom edge meeting the inner slot top (yMidB).
  if (f > 0) {
    cw.push({ pt: [xR, yMidB - fDrop - fWall], r: 0 });
    cw.push({ pt: [xWallR, yMidB - fDrop - fWall], r: 0 });
    cw.push({ pt: [xWallR, yMidB - fDrop], r: flareWallR });
    cw.push({ pt: [xWallR - f, yMidB], r: flareKneeR });
  } else if (wallFillet > 0) {
    const botLead = fillet + 0.5;
    cw.push({ pt: [xR, yMidB - botLead], r: 0 });
    cw.push({ pt: [xWallR, yMidB - botLead], r: 0 });
    cw.push({ pt: [xWallR, yMidB], r: fillet });
  } else {
    cw.push({ pt: [xR, yMidB], r: 0 });
  }

  // Down outer wall of leg 1, across flush bottom, up outer wall of leg 0.
  cw.push({ pt: [leg1R, yMidB], r: fillet });
  cw.push({ pt: [leg1R, yB], r: outerFillet });
  cw.push({ pt: [leg0L, yB], r: outerFillet });
  cw.push({ pt: [leg0L, ySlot0T], r: fillet });

  // Wing top-tab bottom edge meeting the outer slot top (ySlot0T).
  if (f > 0) {
    cw.push({ pt: [xWallL + f, ySlot0T], r: flareKneeR });
    cw.push({ pt: [xWallL, ySlot0T - fDrop], r: flareWallR });
    cw.push({ pt: [xWallL, ySlot0T - fDrop - fWall], r: 0 });
    cw.push({ pt: [xL, ySlot0T - fDrop - fWall], r: 0 });
  } else if (wallFillet > 0) {
    const wingLead = fillet + 0.5;
    cw.push({ pt: [xWallL, ySlot0T], r: fillet });
    cw.push({ pt: [xWallL, ySlot0T - wingLead], r: 0 });
    // Bevel back up to ySlot0T inside the wing overlap so slanted wing edges stay clean.
    cw.push({ pt: [xL, ySlot0T], r: 0 });
  } else {
    cw.push({ pt: [xL, ySlot0T], r: 0 });
  }

  const cleanCw = [];
  for (const item of cw) {
    const prev = cleanCw[cleanCw.length - 1];
    if (
      !prev ||
      !approxEq(prev.pt[0], item.pt[0]) ||
      !approxEq(prev.pt[1], item.pt[1])
    ) {
      cleanCw.push(item);
    }
  }

  let items = cleanCw.reverse(); // CCW
  items = items.map(({ pt: [x, y], r }) => ({
    pt: [flipX ? -x : x, flipY ? -y : y],
    r,
  }));
  if (flipX !== flipY) {
    items = items.reverse();
  }

  return {
    pts: items.map((it) => it.pt),
    radii: items.map((it) => it.r),
  };
}

/**
 * Build polygon vertices (CCW) and per-vertex fillet radii for a serpentine
 * bridge with optional smooth G1-tangent triangular teardrop root flares.
 */
function buildSerpentinePolygon(
  legs,
  w,
  h,
  s,
  ov,
  entryTop,
  fillet,
  outerFillet,
  rootFlare,
  rootFlareOuter,
) {
  const f = rootFlare;
  const fOut = f > 0 ? rootFlareOuter : 0;
  const fDrop = f * 1.5; // Triangular teardrop height toward the slot side.
  const fWall = f > 0 ? f * 0.75 : 0; // Vertical wall lead-in for tangent blend.
  const fWallOut = fOut > 0 ? fOut * 0.6 : 0;
  const flareKneeR = Math.max(fillet, f * 1.6);
  const flareWallR = Math.max(fillet, f * 1.5);

  const wGap = legs * w + (legs + 1) * s + 2 * f;
  const xWallL = -wGap / 2;
  const xWallR = wGap / 2;
  const xL = xWallL - ov;
  const xR = xWallR + ov;
  const yT = h / 2;
  const yB = -h / 2;

  const legL = (i) => xWallL + f + s + i * (w + s);
  const legR = (i) => legL(i) + w;

  // Store {pt: [x, y], r: filletRadius} in CW order, then reverse to CCW.
  const upper = [];
  if (f > 0 && fOut > 0) {
    upper.push({ pt: [xL, yT + fOut + fWallOut], r: 0 });
    upper.push({ pt: [xWallL, yT + fOut + fWallOut], r: 0 });
    upper.push({ pt: [xWallL, yT + fOut], r: flareWallR });
    upper.push({ pt: [xWallL + f, yT], r: flareKneeR });
  } else {
    upper.push({ pt: [xL, yT], r: 0 });
  }

  for (let i = 0; i < legs; i++) {
    const isBottomBridgeNext = i % 2 === 0;
    if (i < legs - 1) {
      if (isBottomBridgeNext) {
        upper.push({ pt: [legR(i), yT], r: outerFillet });
        upper.push({ pt: [legR(i), yB + w], r: fillet });
        upper.push({ pt: [legL(i + 1), yB + w], r: fillet });
        upper.push({ pt: [legL(i + 1), yT], r: outerFillet });
      }
    } else if (legs % 2 === 0) {
      // Even legs: exit tab at top (yT - w .. yT).
      if (f > 0 && fOut > 0) {
        upper.push({ pt: [xWallR - f, yT], r: flareKneeR });
        upper.push({ pt: [xWallR, yT + fOut], r: flareWallR });
        upper.push({ pt: [xWallR, yT + fOut + fWallOut], r: 0 });
        upper.push({ pt: [xR, yT + fOut + fWallOut], r: 0 });
      } else {
        upper.push({ pt: [xR, yT], r: 0 });
      }
    } else {
      // Odd legs: exit tab at bottom (yB .. yB + w).
      upper.push({ pt: [legR(i), yT], r: outerFillet });
      upper.push({ pt: [legR(i), yB + w], r: fillet });
      if (f > 0) {
        upper.push({ pt: [xWallR - f, yB + w], r: flareKneeR });
        upper.push({ pt: [xWallR, yB + w + fDrop], r: flareWallR });
        upper.push({ pt: [xWallR, yB + w + fDrop + fWall], r: 0 });
        upper.push({ pt: [xR, yB + w + fDrop + fWall], r: 0 });
      } else {
        upper.push({ pt: [xR, yB + w], r: 0 });
      }
    }
  }

  const lower = [];
  if (legs % 2 === 0) {
    // Exit tab at top: bottom edge flares downward into right island wall.
    if (f > 0) {
      lower.push({ pt: [xR, yT - w - fDrop - fWall], r: 0 });
      lower.push({ pt: [xWallR, yT - w - fDrop - fWall], r: 0 });
      lower.push({ pt: [xWallR, yT - w - fDrop], r: flareWallR });
      lower.push({ pt: [xWallR - f, yT - w], r: flareKneeR });
    } else {
      lower.push({ pt: [xR, yT - w], r: 0 });
    }
    lower.push({ pt: [legR(legs - 1), yT - w], r: fillet });
    lower.push({ pt: [legR(legs - 1), yB], r: outerFillet });
  } else {
    // Exit tab at bottom: outer bottom edge optionally flares down by fOut.
    if (f > 0 && fOut > 0) {
      lower.push({ pt: [xR, yB - fOut - fWallOut], r: 0 });
      lower.push({ pt: [xWallR, yB - fOut - fWallOut], r: 0 });
      lower.push({ pt: [xWallR, yB - fOut], r: flareWallR });
      lower.push({ pt: [xWallR - f, yB], r: flareKneeR });
    } else {
      lower.push({ pt: [xR, yB], r: 0 });
    }
  }

  for (let i = legs - 1; i >= 0; i--) {
    if (i > 0) {
      const isTopBridgePrev = i % 2 === 0;
      if (isTopBridgePrev) {
        lower.push({ pt: [legL(i), yB], r: outerFillet });
        lower.push({ pt: [legL(i), yT - w], r: fillet });
        lower.push({ pt: [legR(i - 1), yT - w], r: fillet });
        lower.push({ pt: [legR(i - 1), yB], r: outerFillet });
      }
    } else {
      lower.push({ pt: [legL(0), yB], r: outerFillet });
      lower.push({ pt: [legL(0), yT - w], r: fillet });
      if (f > 0) {
        lower.push({ pt: [xWallL + f, yT - w], r: flareKneeR });
        lower.push({ pt: [xWallL, yT - w - fDrop], r: flareWallR });
        lower.push({ pt: [xWallL, yT - w - fDrop - fWall], r: 0 });
        lower.push({ pt: [xL, yT - w - fDrop - fWall], r: 0 });
      } else {
        lower.push({ pt: [xL, yT - w], r: 0 });
      }
    }
  }

  const cw = upper.concat(lower);
  const cleanCw = [];
  for (const item of cw) {
    const prev = cleanCw[cleanCw.length - 1];
    if (
      !prev ||
      !approxEq(prev.pt[0], item.pt[0]) ||
      !approxEq(prev.pt[1], item.pt[1])
    ) {
      cleanCw.push(item);
    }
  }

  let items = cleanCw.reverse();
  if (!entryTop) {
    items = items.map(({ pt: [x, y], r }) => ({ pt: [x, -y], r })).reverse();
  }

  return {
    pts: items.map((it) => it.pt),
    radii: items.map((it) => it.r),
  };
}

/**
 * Transform a CCW vertex list + radii with optional X and/or Y reflection,
 * preserving CCW winding order.
 */
function transformSlotItems(items, flipX, flipY) {
  let out = items.map(({ pt: [x, y], r }) => ({
    pt: [flipX ? -x : x, flipY ? -y : y],
    r,
  }));
  if (flipX !== flipY) {
    out = out.reverse();
  }
  return buildFilletedPolygon(
    out.map((it) => it.pt),
    out.map((it) => it.r),
  );
}

/**
 * Build subtractive slot cutouts for carving a swan-neck out of a fuller
 * unibody outline. Supports optional open-mouth overhang (`slotOverhang`) and
 * asymmetric mid-height entry (`midEntrySide`: `"left"` or `"right"`).
 */
function buildSlotsModel(
  legs,
  w,
  h,
  s,
  fillet,
  entryTop,
  rootFlare,
  slotOverhang,
  midEntrySide,
  midEntryY,
) {
  const wGap = legs * w + (legs + 1) * s + 2 * rootFlare;
  const yT = h / 2;
  const yB = -h / 2;
  const models = {};

  if (midEntrySide !== "none") {
    // Canonical orientation: entry_side="top", mid_entry_side="right"
    // (wing connects at top-left, inner leg exits mid-right into center).
    const flipX = midEntrySide === "left";
    const flipY = !entryTop;
    const yMid = flipY ? -midEntryY : midEntryY;
    const xSlot0L = -wGap / 2 + rootFlare;
    const xSlot0R = xSlot0L + s;
    const xSlot1L = xSlot0R + w;
    const xSlot1R = xSlot1L + s;
    const xSlot2L = xSlot1R + w;
    const xSlot2R = xSlot2L + s;

    const mouthR = slotOverhang > 0 ? 0 : fillet;

    // Outer slot (open at bottom, closed rounded top at yT - w).
    const slot0 = [
      { pt: [xSlot0L, yB - slotOverhang], r: mouthR },
      { pt: [xSlot0R, yB - slotOverhang], r: mouthR },
      { pt: [xSlot0R, yT - w], r: fillet },
      { pt: [xSlot0L, yT - w], r: fillet },
    ];

    // Middle T-branched slot (open at top, closed rounded bottom at yB + w,
    // horizontal branch across inner leg at [yMid + w/2, yMid + w/2 + s]).
    const yBranchB = yMid + w / 2;
    const yBranchT = yBranchB + s;
    const slot1 = [
      { pt: [xSlot1L, yB + w], r: fillet },
      { pt: [xSlot1R, yB + w], r: fillet },
      { pt: [xSlot1R, yBranchB], r: fillet },
      { pt: [xSlot2R, yBranchB], r: fillet },
      { pt: [xSlot2R, yBranchT], r: fillet },
      { pt: [xSlot1R, yBranchT], r: fillet },
      { pt: [xSlot1R, yT + slotOverhang], r: mouthR },
      { pt: [xSlot1L, yT + slotOverhang], r: mouthR },
    ];

    // Inner slot (open at bottom, closed rounded top at yMid - w/2).
    const slot2 = [
      { pt: [xSlot2L, yB - slotOverhang], r: mouthR },
      { pt: [xSlot2R, yB - slotOverhang], r: mouthR },
      { pt: [xSlot2R, yMid - w / 2], r: fillet },
      { pt: [xSlot2L, yMid - w / 2], r: fillet },
    ];

    models.slot_0 = transformSlotItems(slot0, flipX, flipY);
    models.slot_1 = transformSlotItems(slot1, flipX, flipY);
    models.slot_2 = transformSlotItems(slot2, flipX, flipY);
    return { models };
  }

  for (let i = 0; i <= legs; i++) {
    const x0 = -wGap / 2 + rootFlare + i * (w + s);
    const x1 = x0 + s;
    const openBottom = entryTop ? i % 2 === 0 : i % 2 === 1;
    const mouthR = slotOverhang > 0 ? 0 : fillet;
    const y0 = openBottom ? yB - slotOverhang : yB + w;
    const y1 = openBottom ? yT - w : yT + slotOverhang;
    const rB = openBottom ? mouthR : fillet;
    const rT = openBottom ? fillet : mouthR;
    models[`slot_${i}`] = buildFilletedPolygon(
      [
        [x0, y0],
        [x1, y0],
        [x1, y1],
        [x0, y1],
      ],
      [rB, rB, rT, rT],
    );
  }
  return { models };
}
