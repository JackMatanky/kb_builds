// kb_board: the Ergogen kicad8 PCB template with a checked header.
//
// Based on ceoloide/ergogen commit 69ac799, src/templates/kicad8.js.
// Stock sha256: e658bc96f65e7f57ff82e3d6b65d9ae1f11154cdd289d2f70d8f4e45490ffb11
// A test compares this hash with the pinned file. A pin bump that changes
// kicad8.js fails that test. Review the change, port it, and update the hash.
//
// Only the header changes. convert_outline, layers, setup and body text stay
// identical to stock. With no params the output matches stock kicad8.
//
// Config:
//   pcbs:
//     <name>:
//       template: kb_board
//       params:                  # all keys optional
//         paper: A4              # A5 A4 A3 A2 A1 A0, default A3
//         thickness: 1.6         # mm, number above 0 up to 10, default 1.6
//         date: "2026-01-01"     # quoted YYYY-MM-DD, default is today
//         comments:              # up to 9 title block comment lines
//           - "text"
//
// Loader limits: the CLI loader allows only makerjs and package.json in
// require. The GUI runs this file in a worker. Do not use fs or process.
const m = require("makerjs");
const version = require("../../package.json").version;

module.exports = {
  convert_outline: (model, layer) => {
    const grs = [];
    const xy = (val) => `${val[0]} ${-val[1]}`;
    m.model.walk(model, {
      onPath: (wp) => {
        const p = wp.pathContext;
        switch (p.type) {
          case "line":
            grs.push(
              `(gr_line (start ${xy(p.origin)}) (end ${xy(p.end)}) (layer ${layer}) (stroke (width 0.15) (type default)))`,
            );
            break;
          case "arc":
            const arc_center = p.origin;
            const angle_start =
              p.startAngle > p.endAngle ? p.startAngle - 360 : p.startAngle;
            const angle_diff = Math.abs(p.endAngle - angle_start);
            const arc_start = m.point.rotate(
              m.point.add(arc_center, [p.radius, 0]),
              angle_start,
              arc_center,
            );
            const arc_mid = m.point.rotate(
              arc_start,
              angle_diff / 2,
              arc_center,
            );
            const arc_end = m.point.rotate(arc_start, angle_diff, arc_center);
            grs.push(
              `(gr_arc (start ${xy(arc_start)}) (mid ${xy(arc_mid)}) (end ${xy(arc_end)}) (layer ${layer}) (stroke (width 0.15) (type default)))`,
            );
            break;
          case "circle":
            const circle_center = p.origin;
            const circle_end = m.point.add(circle_center, [p.radius, 0]);
            grs.push(
              `(gr_circle (center ${xy(circle_center)}) (end ${xy(circle_end)}) (layer ${layer}) (stroke (width 0.15) (type default)) (fill none))`,
            );
            break;
          default:
            throw new Error(`Can't convert path type "${p.type}" to kicad!`);
        }
      },
    });
    return grs.join("\n");
  },

  body: (params) => {
    const PAPER = ["A5", "A4", "A3", "A2", "A1", "A0"];
    const KEYS = ["paper", "thickness", "date", "comments"];
    const MAX_COMMENTS = 9;

    const check_params = (params) => {
      const where = `kb_board template, pcbs.${params.name}.params`;
      const fail = (msg) => {
        throw new Error(`${where}: ${msg}`);
      };
      const custom =
        params.custom === undefined || params.custom === null ? {} : params.custom;
      if (typeof custom !== "object" || Array.isArray(custom)) {
        fail("must be an object");
      }
      for (const key of Object.keys(custom)) {
        if (!KEYS.includes(key)) {
          fail(`unexpected key "${key}", allowed keys: ${KEYS.join(", ")}`);
        }
      }
      const paper = custom.paper ?? "A3";
      if (!PAPER.includes(paper)) {
        fail(
          `paper must be one of ${PAPER.join(", ")}, got ${JSON.stringify(paper)}`,
        );
      }
      const thickness = custom.thickness ?? 1.6;
      if (typeof thickness !== "number" || !(thickness > 0 && thickness <= 10)) {
        fail(
          `thickness must be a number above 0 and up to 10, got ${JSON.stringify(thickness)}`,
        );
      }
      const date = custom.date ?? new Date().toISOString().slice(0, 10);
      if (typeof date !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(date)) {
        fail(
          `date must be a quoted YYYY-MM-DD string, got ${JSON.stringify(date)}`,
        );
      }
      const comments = custom.comments ?? [];
      if (!Array.isArray(comments) || comments.length > MAX_COMMENTS) {
        fail(`comments must be an array of at most ${MAX_COMMENTS} strings`);
      }
      const comment_text = comments
        .map((text, i) => {
          if (typeof text !== "string" || text === "" || /[\r\n]/.test(text)) {
            fail(`comments[${i}] must be a non-empty single-line string`);
          }
          const escaped = text.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
          return `\n    (comment ${i + 1} "${escaped}")`;
        })
        .join("");
      return { paper, thickness, date, comment_text };
    };

    const custom = check_params(params);
    const net_text = params.nets.join("\n");
    const footprint_text = params.footprints.join("\n");
    const outline_text = Object.values(params.outlines).join("\n");

    return `

(kicad_pcb
  (version 20240108)
  (generator "ergogen")
  (generator_version "${version}")
  (general
    (thickness ${custom.thickness})
    (legacy_teardrops no)
  )
  (paper "${custom.paper}")
  (title_block
    (title "${params.name}")
    (date "${custom.date}")
    (rev "${params.version}")
    (company "${params.author}")${custom.comment_text}
  )

  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings")
    (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1")
    (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user)
    (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )

  (setup
    (pad_to_mask_clearance 0.05)
    (allow_soldermask_bridges_in_footprints no)
    (pcbplotparams
      (layerselection 0x00010fc_ffffffff)
      (plot_on_all_layers_selection 0x0000000_00000000)
      (disableapertmacros no)
      (usegerberextensions no)
      (usegerberattributes yes)
      (usegerberadvancedattributes yes)
      (creategerberjobfile yes)
      (dashed_line_dash_ratio 12.000000)
      (dashed_line_gap_ratio 3.000000)
      (svgprecision 4)
      (plotframeref no)
      (viasonmask no)
      (mode 1)
      (useauxorigin no)
      (hpglpennumber 1)
      (hpglpenspeed 20)
      (hpglpendiameter 15.000000)
      (pdf_front_fp_property_popups yes)
      (pdf_back_fp_property_popups yes)
      (dxfpolygonmode yes)
      (dxfimperialunits yes)
      (dxfusepcbnewfont yes)
      (psnegative no)
      (psa4output no)
      (plotreference yes)
      (plotvalue yes)
      (plotfptext yes)
      (plotinvisibletext no)
      (sketchpadsonfab no)
      (subtractmaskfromsilk no)
      (outputformat 1)
      (mirror no)
      (drillshape 1)
      (scaleselection 1)
      (outputdirectory "")
    )
  )

  ${net_text}

  ${footprint_text}
  ${outline_text}

)

`;
  },
};
