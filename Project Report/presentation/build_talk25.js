// Build the 25-minute talk: Project Report/presentation/MEIF_talk_25min.pptx
//
//   python3 scripts/talk25_assets.py          # full-resolution crops + numbers -> Project Report/presentation/assets/
//   uv run python scripts/talk25_figures.py   # LaTeX equations, figures (needs the MATLAB maps
//                                             # listed in talk25_assets.py's docstring)
//   NODE_PATH=<dir with pptxgenjs, jszip> node Project Report/presentation/build_talk25.js
//
// Same look as build_deck.js (the first talk). Numbers come from results/deck/deck.json and
// Project Report/presentation/assets/numbers.json, or are quoted from Evaluation/*/REPORT.md where noted. Pictures are
// original full-resolution inputs and outputs (no downscaled JPEGs), placed at their own aspect.
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..", "..");
const D = JSON.parse(fs.readFileSync(path.join(ROOT, "results/deck/deck.json"), "utf8"));
const T = JSON.parse(fs.readFileSync(path.join(ROOT, "Project Report/presentation/assets/numbers.json"), "utf8"));
const OUT = process.argv[2] ? path.resolve(process.argv[2]) : path.join(__dirname, "MEIF_talk_25min.pptx");
const N = D.numbers;

const THEME = {
  name: "MEIF",
  headFontFace: "Arial",
  bodyFontFace: "Calibri",
  colors: {
    dk1: "1B1F24", lt1: "FFFFFF", dk2: "1F3A5F", lt2: "F2F3F5",
    accent1: "2F62B0", accent2: "C27A1E", accent3: "23855F", accent4: "B8433A",
    accent5: "6B707B", accent6: "7B61B4", hlink: "2F62B0", folHlink: "7B61B4",
  },
};
const HEX = { ink: "1B1F24", navy: "1F3A5F", panel: "F2F3F5", line: "D9DBE0", muted: "6B707B",
  mertens: "2F62B0", baseline: "C27A1E", robust: "23855F", bad: "B8433A", white: "FFFFFF" };
const MS = ["mertens", "spd_baseline", "spd_robust"];
const MC = { mertens: HEX.mertens, spd_baseline: HEX.baseline, spd_robust: HEX.robust };
const ML = { mertens: "Mertens", spd_baseline: "SPD-MEF baseline", spd_robust: "SPD-MEF robust" };
const f3 = (v) => (v == null ? "–" : (+v).toFixed(3));
const f4 = (v) => (v == null ? "–" : (+v).toFixed(4));
const sgn = (v, d = 3) => (v == null ? "–" : (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(d));

// ---------------------------------------------------------------- picture paths
const EXP = "results/explore/explorer";
function studyRun(study) {
  const report = fs.readFileSync(path.join(ROOT, "Evaluation", study, "REPORT.md"), "utf8");
  const match = /Run `(results\/[^`]+)`/.exec(report);
  if (!match) throw new Error("Missing run directory in the " + study + " report");
  return match[1];
}
const MIS = studyRun("misalignment");
const P = {
  house: ["A", "B", "C", "D"].map((k) => `external/exposure-fusion/house/${k}.jpg`),
  houseMap: (kind, i) => `results/deck/house/${kind}_${i}.png`,
  houseNaive: "results/deck/house/naive.png",
  houseFused: "results/deck/house/pyramid.png",
  houseLap: [0, 1, 2, 3, 4].map((i) => `Project Report/presentation/assets/maps_house/laplacian_0${i}.png`),
  houseRes: "Project Report/presentation/assets/maps_house/residual.png",
  trey: ["external/MEFB/input/TreyRatcliff/under.png", "external/MEFB/input/TreyRatcliff/over.png"],
  treyOut: (m) => `${EXP}/mefb/TreyRatcliff/${m}/fused.png`,
  campus: [0, 1, 2, 3, 4, 5].map((i) => `data/study/deghostingiqa/Campus/${i}.png`),
  campusOut: (m) => `${EXP}/deghostingiqa/Campus/${m}/fused.png`,
  campusCrop: (m) => `Project Report/presentation/assets/campus_${m}_crop.png`,
  campusMap: (k) => `Project Report/presentation/assets/maps_campus/consistent_0${k}.png`,
  campusLatent: (k) => `Project Report/presentation/assets/maps_campus/latent_0${k}.png`,
  archCrop: (m) => `Project Report/presentation/assets/arch_${m}_crop.png`,
  memorialCrop: (m) => `Project Report/presentation/assets/memorial_${m}_crop.png`,
  wt: (tag, m) => `Project Report/presentation/assets/windowtrim_${tag}_${m}_crop.png`,
  wtIn: [0, 1].map((i) => `${MIS}/inputs/WindowTrim/${i}.png`),
  sice: ["0", "2", "3", "4", "6"].map((i) => `data/study/sice/P1_115/${i}.png`),
  cave1: studyRun("ablation") + "/fused/Cave--depth-1.png",
  caveFull: studyRun("static") + "/fused/Cave--mertens.png",
};

// image size from the file header (PNG or JPEG), so pictures keep their own aspect
const sizeCache = {};
function imgSize(rel) {
  if (sizeCache[rel]) return sizeCache[rel];
  const b = fs.readFileSync(path.join(ROOT, rel));
  let wh;
  if (b[0] === 0x89 && b[1] === 0x50) wh = [b.readUInt32BE(16), b.readUInt32BE(20)];
  else {
    let i = 2;
    while (i < b.length) {
      if (b[i] !== 0xff) { i++; continue; }
      const m = b[i + 1], len = b.readUInt16BE(i + 2);
      if (m >= 0xc0 && m <= 0xcf && m !== 0xc4 && m !== 0xc8 && m !== 0xcc) { wh = [b.readUInt16BE(i + 7), b.readUInt16BE(i + 5)]; break; }
      i += 2 + len;
    }
  }
  if (!wh) throw new Error("cannot read size of " + rel);
  return (sizeCache[rel] = wh);
}

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.author = "Itikela Bhaskar, Rachit Mehta, Sarthak Mishra";
pres.title = "Exposure fusion under object motion and misalignment";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
pres.defineSlideMaster({
  title: "TITLE", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 1.9, w: 6.3, h: 1.8, fontSize: 38, bold: true, color: C.text1, valign: "bottom", fontFace: THEME.headFontFace }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.85, w: 6.3, h: 1.0, fontSize: 19, color: C.text2, valign: "top" }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "DIVIDER", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "kicker", type: "body", x: 0.8, y: 2.55, w: 11.7, h: 0.5, fontSize: 16, color: C.accent5, align: "center" }, text: "" } },
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 3.05, w: 11.7, h: 1.2, fontSize: 44, bold: true, color: C.text2, align: "center", fontFace: THEME.headFontFace }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: "FFFFFF" },
  objects: [
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.32, w: 12.1, h: 0.85, fontSize: 28, bold: true, color: C.text1, valign: "middle", fontFace: THEME.headFontFace }, text: "" } },
  ],
});

let currentSection = null;
function section(title) { pres.addSection({ title }); currentSection = title; }
function content(title, opt = {}) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: currentSection });
  s.addText(title, { placeholder: "title" });
  if (opt.optional) text(s, "OPTIONAL", { x: 0.6, y: 0.1, w: 3, h: 0.25, fontSize: 11, bold: true, color: C.accent2, charSpacing: 1 });
  return s;
}
function divider(sec, kicker, title) {
  section(sec);
  const s = pres.addSlide({ masterName: "DIVIDER", sectionTitle: sec });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  return s;
}
function text(s, t, o) {
  s.addText(t, Object.assign({ isTextBox: true, fontSize: 16, color: C.text1, valign: "top", margin: 0, paraSpaceAfter: 6 }, o));
}
function bullets(s, items, o) {
  const runs = items.map((it, i) => {
    const t = typeof it === "string" ? { text: it } : it;
    return { text: t.text, options: Object.assign({ bullet: { indent: 16 }, breakLine: i < items.length - 1 }, t.options || {}) };
  });
  s.addText(runs, Object.assign({ isTextBox: true, fontSize: 16, color: C.text1, valign: "top", margin: 0, paraSpaceAfter: 8 }, o));
}
// place a picture inside a box at its own aspect; align: "c" (centre), "l"/"t" (top-left)
function pic(s, rel, x, y, w, h, o = {}) {
  const [iw, ih] = imgSize(rel);
  const k = Math.min(w / iw, h / ih);
  const pw = iw * k, ph = ih * k;
  const px = o.align === "l" || o.align === "tl" ? x : x + (w - pw) / 2;
  const py = o.align === "t" || o.align === "tl" ? y : y + (h - ph) / 2;
  s.addImage({ path: path.join(ROOT, rel), x: px, y: py, w: pw, h: ph, altText: o.alt || path.basename(rel), objectName: o.name });
  if (o.border) s.addShape(pres.shapes.RECTANGLE, { x: px, y: py, w: pw, h: ph, fill: { type: "none" }, line: { color: o.border, width: 2.25 } });
  return { x: px, y: py, w: pw, h: ph };
}
function caption(s, t, x, y, w, o = {}) {
  text(s, t, Object.assign({ x, y, w, h: 0.32, fontSize: 12, color: C.accent5 }, o));
}
function card(s, x, y, w, h, title, body, color) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.08, fill: { color: HEX.panel }, line: { color: HEX.panel } });
  text(s, title, { x: x + 0.22, y: y + 0.18, w: w - 0.44, h: 0.4, fontSize: 17, bold: true, color: color || C.text1 });
  if (body) text(s, body, { x: x + 0.22, y: y + 0.65, w: w - 0.44, h: h - 0.8, fontSize: 14, color: C.text1 });
}
function stat(s, x, y, w, value, label, color) {
  text(s, value, { x, y, w, h: 0.75, fontSize: 36, bold: true, color: color || C.text2, fontFace: "Arial" });
  text(s, label, { x, y: y + 0.78, w, h: 0.7, fontSize: 13, color: C.accent5 });
}
function arrow(s, x1, y1, x2, y2) {
  s.addShape(pres.shapes.LINE, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, line: { color: HEX.muted, width: 1.5, endArrowType: "triangle" } });
}
// equation text: x_k / x_{k,c} subscripts, c^p / ^{..} superscripts, in Cambria
function eqRuns(str, base = {}) {
  const runs = [];
  let buf = "";
  const flush = () => { if (buf) runs.push({ text: buf, options: Object.assign({}, base) }); buf = ""; };
  for (let i = 0; i < str.length; i++) {
    const ch = str[i];
    if ((ch === "_" || ch === "^") && i + 1 < str.length) {
      flush();
      let t;
      if (str[i + 1] === "{") { const j = str.indexOf("}", i); t = str.slice(i + 2, j); i = j; } else { t = str[i + 1]; i++; }
      runs.push({ text: t, options: Object.assign({}, base, ch === "_" ? { subscript: true } : { superscript: true }) });
    } else buf += ch;
  }
  flush();
  return runs;
}
function eq(s, lines, o) {
  const base = { fontFace: "Cambria", fontSize: o.fontSize || 17, color: o.color || HEX.ink };
  const runs = [];
  lines.forEach((ln, i) => {
    const r = eqRuns(ln, base);
    if (i < lines.length - 1) r[r.length - 1].options.breakLine = true;
    runs.push(...r);
  });
  s.addText(runs, Object.assign({ isTextBox: true, valign: "top", margin: 0, paraSpaceAfter: o.gap == null ? 8 : o.gap }, o, { fontSize: undefined, color: undefined }));
}
const chartBase = {
  catAxisLabelColor: "6B707B", valAxisLabelColor: "6B707B", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt",
  valGridLine: { color: "E6E7EA", size: 0.5 }, catGridLine: { style: "none" }, legendFontSize: 12, legendColor: "3C4049",
  dataLabelFontSize: 11, dataLabelColor: "3C4049", titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt",
};

// ---------------------------------------------------------------- numbers
const st = N.static, dy = N.dynamic, ex = N.exposure, mis = N.misalignment.table, ab = N.ablation.deltas, va = N.validation;
const an = D.analysis || {};
const fmefb = (an.failures || {}).mefb || {};
const trust = an.metric_trust || {};
const rt = N.runtime.table;
const mt = T.misalignment_translation;
const shifts = ["0.0", "0.25", "0.5", "1.0", "2.0", "4.0"];
// per-scene scores read from the study score files (scores.csv)
const SCORE = {
  campus: { mertens: 0.8608, spd_baseline: 0.8765, spd_robust: 0.9606 }, // dynamic study, MEF-SSIMd
  trey: { mertens: 0.9900, spd_baseline: 0.9945 }, // static study, MEF-SSIM
  memorial: { spd_baseline: 0.9575, spd_robust: 0.7689 },
  wt: { clean: { mertens: 0.9660, spd_robust: 0.9397 }, raw4: { mertens: 0.7867, spd_robust: 0.6122 }, ecc4: { mertens: 0.9608, spd_robust: 0.9410 } },
  cave: { depth1: 0.8220, full: 0.9687 }, // ablation and static studies
};
const FIG = JSON.parse(fs.readFileSync(path.join(ROOT, "Project Report/presentation/assets/figures.json"), "utf8"));
// LaTeX equation image at a given point size; returns its size. o.align "c" centres on x.
function eqi(s, name, x, y, pt = 18, o = {}) {
  const rel = `Project Report/presentation/assets/eq/${name === "s_L" ? "s_mean_weight" : name}.png`;
  const [iw, ih] = imgSize(rel);
  const k = (1.25 * pt / 10) / FIG.equations.dpi; // CM math reads small next to Calibri
  let w = iw * k, h = ih * k;
  if (o.maxW && w > o.maxW) { h *= o.maxW / w; w = o.maxW; }
  s.addImage({ path: path.join(ROOT, rel), x: o.align === "c" ? x - w / 2 : x, y, w, h, altText: name });
  return { w, h };
}
const pct1 = (v) => (100 * v < 1 && v > 0 ? (100 * v).toFixed(1) : Math.round(100 * v)) + "%";
const CAMPUS_REJECT = JSON.parse(fs.readFileSync(path.join(ROOT, "Project Report/presentation/assets/maps_campus/result.json"), "utf8")).steps.rejected_fraction;

// ================================================================= 1 title
section("Problem");
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Problem" });
  s.addText("Fusing exposures when the scene moves", { placeholder: "title" });
  s.addText("Mertens vs SPD-MEF under object motion and camera misalignment", { placeholder: "body" });
  text(s, "Itikela Bhaskar  ·  Rachit Mehta  ·  Sarthak Mishra\nDigital Image Processing, IIIT Hyderabad, 2026", { x: 0.8, y: 5.2, w: 6.3, h: 0.8, fontSize: 15, color: C.accent5 });
  P.campus.forEach((f, i) => pic(s, f, 7.55 + i * 0.865, 0.95, 0.82, 0.6));
  pic(s, P.campusOut("spd_robust"), 7.55, 1.75, 5.15, 4.9, { align: "t" });
  caption(s, "Six exposures of a campus walkway with people moving, fused without ghosts", 7.55, 5.2, 5.15);
}

// ================================================================= 2 problem
{
  const s = content("One photo cannot hold the whole scene");
  const lab = ["Shortest exposure", "", "", "Longest exposure"];
  const sub = ["Garden outside visible, room almost black", "Window still fine, shelves dark", "Room readable, window starts to clip", "Bookshelf clear, window blown to white"];
  P.house.forEach((f, i) => {
    const x = 0.6 + i * 3.06;
    pic(s, f, x, 1.45, 2.9, 1.93);
    text(s, sub[i], { x, y: 3.45, w: 2.9, h: 0.55, fontSize: 13, color: C.text1 });
    if (lab[i]) text(s, lab[i], { x, y: 1.2, w: 2.9, h: 0.25, fontSize: 11, color: C.accent5, align: i ? "right" : "left" });
  });
  arrow(s, 3.6, 1.32, 9.6, 1.32);
  bullets(s, [
    "A real room with a sunny window spans a far wider brightness range than one exposure can record.",
    { text: "Under-exposed: highlights keep detail, shadows are crushed to black and noisy." },
    { text: "Over-exposed: shadows keep detail, highlights clip to pure white and the detail there is gone." },
    "Point a phone at a bright window and you must choose which half of the scene to lose.",
  ], { x: 0.6, y: 4.3, w: 12.1, h: 2.5, fontSize: 17 });
}

// ================================================================= 3 exposure fusion
{
  const s = content("Exposure fusion: take several shots, keep the best of each");
  P.house.forEach((f, i) => pic(s, f, 0.6, 1.45 + i * 1.33, 1.85, 1.23));
  text(s, "4 inputs", { x: 0.6, y: 6.75, w: 1.85, h: 0.25, fontSize: 12, color: C.accent5, align: "center" });
  arrow(s, 2.6, 4.0, 3.15, 4.0);
  pic(s, P.houseFused, 3.3, 1.45, 5.3, 5.3, { align: "t" });
  text(s, "Fused (Mertens): window and shelves both readable", { x: 3.3, y: 5.05, w: 5.3, h: 0.3, fontSize: 12, color: C.accent5 });
  bullets(s, [
    "Shoot a bracket: the same scene at several exposure times.",
    "For every pixel, decide how much to trust each shot.",
    "Blend straight into one display-ready 8-bit image.",
    "No HDR radiance map, no camera response curve, no tone mapping: that is what separates multi-exposure fusion (MEF) from HDR imaging.",
  ], { x: 8.95, y: 1.5, w: 3.8, h: 5.2, fontSize: 16 });
}

// ================================================================= 4 the catch
{
  const s = content("The catch: the shots are taken at different moments");
  const W = 2.85, H = W * 270 / 420;
  text(s, "Camera shake", { x: 0.6, y: 1.3, w: 5.9, h: 0.4, fontSize: 19, bold: true, color: C.text2 });
  pic(s, "Project Report/presentation/assets/shake_overlay_clean.png", 0.6, 1.8, W, H);
  pic(s, "Project Report/presentation/assets/shake_overlay_shaken.png", 3.65, 1.8, W, H);
  caption(s, "Two inputs overlaid, tripod: edges coincide", 0.6, 1.84 + H, W, { fontSize: 11 });
  caption(s, `Hand moved ${Math.hypot(...FIG.shake.shift_px).toFixed(0)} px: red / cyan fringes`, 3.65, 1.84 + H, W, { fontSize: 11 });
  const y2 = 1.8 + H + 0.42;
  pic(s, "Project Report/presentation/assets/shake_mertens_clean.png", 0.6, y2, W, H);
  pic(s, "Project Report/presentation/assets/shake_mertens_shaken.png", 3.65, y2, W, H, { border: HEX.bad });
  caption(s, "Fused (Mertens), tripod", 0.6, y2 + H + 0.04, W, { fontSize: 11 });
  caption(s, "Fused, shaken: every edge repeated", 3.65, y2 + H + 0.04, W, { fontSize: 11 });
  text(s, "Moving objects", { x: 6.85, y: 1.3, w: 5.85, h: 0.4, fontSize: 19, bold: true, color: C.text2 });
  const MW = H * 460 / 220;
  pic(s, "Project Report/presentation/assets/motion_overlay.png", 6.85, 1.8, MW, H);
  caption(s, "Two inputs overlaid: the walkers are in different places", 6.85, 1.84 + H, 5.85, { fontSize: 11 });
  pic(s, P.campusCrop("mertens"), 6.85, y2, H * 404 / 196, H, { border: HEX.bad });
  caption(s, "Fused (Mertens): half-transparent ghosts", 6.85, y2 + H + 0.04, 5.85, { fontSize: 11 });
  text(s, "Fusion assumes each pixel shows the same point of the scene in every shot. But a bracket is shot one exposure after another, so hands shake and people, cars and leaves move.", { x: 0.6, y: 6.35, w: 12.1, h: 0.65, fontSize: 15 });
}

// ================================================================= 5 the study
{
  const s = content("This study: two published methods, one controlled comparison");
  const cards = [
    ["Mertens et al. 2007", "Exposure fusion", "Per-pixel quality weights, blended in a Laplacian pyramid. The classic, used in OpenCV.", HEX.mertens],
    ["SPD-MEF baseline (Ma et al. 2017)", "Structural patch decomposition", "Fuses overlapping patches split into strength, structure and mean intensity. No motion handling.", HEX.baseline],
    ["SPD-MEF robust (Ma et al. 2017)", "Same, plus a motion test", "Checks every patch against a reference exposure and replaces the ones that disagree: meant to remove ghosts.", HEX.robust],
  ];
  cards.forEach(([t, k, b], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.45, 3.9, 2.6, t, "", cards[i][3]);
    text(s, k, { x: x + 0.22, y: 2.1, w: 3.46, h: 0.35, fontSize: 14, bold: true, color: C.accent5 });
    text(s, b, { x: x + 0.22, y: 2.5, w: 3.46, h: 1.45, fontSize: 14 });
  });
  text(s, "Questions", { x: 0.6, y: 4.3, w: 5.9, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  bullets(s, [
    "Static scenes: does either method fuse better?",
    "Moving objects: does the motion test really remove ghosts, and at what cost?",
    "Camera shake: how much do a few pixels cost, and does registration fix it?",
  ], { x: 0.6, y: 4.8, w: 5.9, h: 2.0, fontSize: 16 });
  text(s, "What we did", { x: 6.85, y: 4.3, w: 5.85, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  bullets(s, [
    "Re-implemented both and matched the authors' MATLAB code.",
    "Benchmarked all three on three datasets: same inputs, same metric code, paired statistics.",
    "Stress tests: misalignment and registration, number of exposures, ablations, settings.",
  ], { x: 6.85, y: 4.8, w: 5.85, h: 2.0, fontSize: 16 });
}

// ================================================================= Mertens
divider("Mertens", "Method 1", "Mertens exposure fusion (2007)");
{
  const s = content("Step 1: score every pixel with three quality cues");
  const cols = [["Input", null], ["Contrast C", "contrast"], ["Saturation S", "saturation"], ["Well-exposed E", "exposedness"], ["Weight Ŵ", "weight"]];
  const W = 1.62, H = 1.08, x0 = 0.6, gap = 0.12;
  cols.forEach(([lab, kind], c) => {
    const x = x0 + c * (W + gap);
    text(s, lab, { x, y: 1.3, w: W, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
    for (let i = 1; i <= 4; i++) pic(s, kind ? P.houseMap(kind, i) : P.house[i - 1], x, 1.65 + (i - 1) * (H + 0.1), W, H);
  });
  caption(s, "White = high. Contrast and saturation shown with gamma 0.5 so they are visible.", x0, 6.45, 8.6);
  const ex0 = 9.45;
  let ey = 1.4;
  ["m_contrast", "m_sat", "m_expo", "m_weight"].forEach((n) => { ey += eqi(s, n, ex0, ey, 15, { maxW: 3.3 }).h + 0.2; });
  bullets(s, [
    "C: Laplacian filter response, high on edges and texture.",
    "S: spread of the three colour channels, high for vivid colour.",
    "E: high when a value is near mid-grey, low near 0 or 1 (σ = 0.2).",
    "Normalise over the k exposures so weights sum to 1 at every pixel.",
  ], { x: ex0, y: ey + 0.1, w: 3.3, h: 6.9 - ey - 0.1, fontSize: 14 });
}
{
  const s = content("Step 2: blending with these weights directly leaves seams");
  pic(s, P.houseNaive, 0.6, 1.45, 5.9, 3.95);
  pic(s, P.houseFused, 6.8, 1.45, 5.9, 3.95);
  { const e = eqi(s, "m_naive", 0.6, 5.48, 15); text(s, "pixel by pixel: speckle, seams, halos", { x: 0.75 + e.w, y: 5.5, w: 5.9 - e.w - 0.15, h: 0.32, fontSize: 14 }); }
  caption(s, "Same weights, blended level by level in a pyramid", 6.8, 5.45, 5.9, { fontSize: 14, color: C.text1 });
  text(s, "The weight maps are noisy and jump between exposures from one pixel to the next. Each jump becomes a visible edge in the result, and different brightness in neighbouring regions shows up as halos. Mertens' answer is to blend at several scales.", { x: 0.6, y: 6.0, w: 12.1, h: 0.85, fontSize: 15, color: C.accent5 });
}
{
  const s = content("Step 3: blend inside Gaussian and Laplacian pyramids");
  // Laplacian levels of the fused house image at their true relative sizes
  const sc = 3.6 / 752; // inches per pixel for level 0
  let x = 0.6;
  const y0 = 1.5;
  P.houseLap.forEach((f, i) => {
    const [iw, ih] = imgSize(f);
    const w = Math.max(iw * sc, 0.12), h = ih * sc;
    const H0 = 500 * sc;
    if (i === 0) { pic(s, f, x, y0, w, h); x += w + 0.15; }
    else { pic(s, f, x, y0 + (H0 - h), w, h); x += w + 0.12; }
  });
  pic(s, P.houseRes, x, y0 + 500 * sc - 0.2, 0.3, 0.2);
  caption(s, "Laplacian levels L⁰…L⁴ of the fused house image (grey = 0), then the coarse residual: 8 levels in total", 0.6, 4.25, 7.6);
  [["Gaussian", "p_gauss"], ["Laplacian", "p_lap"], ["Fuse each level", "p_fuse"], ["Collapse", "p_collapse"]].forEach(([lab, n], r) => {
    const y = 4.65 + r * 0.58;
    text(s, lab, { x: 0.6, y: y + 0.06, w: 1.6, h: 0.3, fontSize: 14, bold: true, color: C.accent5 });
    eqi(s, n, 2.25, y, 14, { maxW: 6.1 });
  });
  text(s, "Why it works", { x: 8.7, y: 1.4, w: 4.0, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  bullets(s, [
    "Each Laplacian level holds detail of one size: fine texture at the bottom, smooth brightness at the top.",
    "The weights are blurred to the same scale (their Gaussian pyramid), so fine detail switches sharply while large-scale brightness changes smoothly.",
    "Depth = ⌊log₂ min(H, W)⌋ levels. Too few levels and the seams come back (see the ablation).",
    "Cost: a few filters per level. No patches, no matching.",
  ], { x: 8.7, y: 1.9, w: 4.0, h: 5.0, fontSize: 15 });
}
{
  const s = content("Mertens works on static scenes, and ghosts when things move");
  text(s, "Static: sunset, two exposures", { x: 0.6, y: 1.3, w: 5.9, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  P.trey.forEach((f, i) => pic(s, f, 0.6 + i * 1.5, 1.8, 1.4, 0.94));
  arrow(s, 3.65, 2.27, 4.0, 2.27);
  text(s, `MEF-SSIM ${f3(SCORE.trey.mertens)}`, { x: 4.1, y: 2.1, w: 2.4, h: 0.35, fontSize: 14, color: C.accent5 });
  pic(s, P.treyOut("mertens"), 0.6, 2.95, 5.9, 3.94, { align: "tl" });
  text(s, "Moving: campus, six exposures", { x: 6.85, y: 1.3, w: 5.9, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  P.campus.forEach((f, i) => pic(s, f, 6.85 + i * 0.98, 1.8, 0.92, 0.94));
  pic(s, P.campusOut("mertens"), 6.85, 2.95, 5.85, 2.3, { align: "tl" });
  pic(s, P.campusCrop("mertens"), 6.85, 5.35, 3.4, 1.65, { align: "tl", border: HEX.mertens });
  text(s, `Each walker is blended in from every shot it appears in, with partial weight: ghosts.\nMEF-SSIMd ${f3(SCORE.campus.mertens)}`, { x: 10.4, y: 5.35, w: 2.3, h: 1.6, fontSize: 13, color: C.text1 });
}

// ================================================================= SPD-MEF
divider("SPD-MEF", "Method 2  ·  structural patch decomposition", "SPD-MEF (Ma et al. 2017)");
{
  const s = content("SPD-MEF works on overlapping patches, not on pixels");
  const gx = 0.6, gy = 1.55, cell = 0.3, cols = 16, rows = 14;
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    s.addShape(pres.shapes.RECTANGLE, { x: gx + c * cell, y: gy + r * cell, w: cell, h: cell, fill: { color: "FFFFFF" }, line: { color: "E1E3E7", width: 0.5 } });
  }
  const pcol = [HEX.mertens, HEX.baseline, HEX.robust];
  [[3, 3], [5, 3], [3, 5]].forEach(([c, r], i) => {
    s.addShape(pres.shapes.RECTANGLE, { x: gx + c * cell, y: gy + r * cell, w: 7 * cell, h: 7 * cell, fill: { color: pcol[i], transparency: 88 }, line: { color: pcol[i], width: 2 } });
  });
  caption(s, "Three of the windows (drawn small): each starts 2 px after the last, so they overlap heavily", gx, gy + rows * cell + 0.08, cols * cell, { fontSize: 12 });
  text(s, "A patch is a vector", { x: 6.0, y: 1.45, w: 6.7, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  bullets(s, [
    "Take a 21 × 21 window in all three colour channels: one vector of 21·21·3 = 1323 numbers per exposure.",
    "Slide the window 2 px at a time over the whole image. This is not a grid of tiles: every pixel lies in about 11 × 11 = 121 windows.",
    "Fuse each window position on its own (next slide), then rebuild the image by averaging, at every pixel, all the fused patches that cover it.",
    "The averaging is why SPD-MEF has no block seams and does not need a pyramid.",
  ], { x: 6.0, y: 1.95, w: 6.7, h: 4.6, fontSize: 16 });
}
{
  const s = content("Split each patch into strength, structure and mean intensity");
  eqi(s, "s_decomp", 6.67, 1.25, 15, { align: "c", maxW: 8.5 });
  const pw = 3.4;
  pic(s, "Project Report/presentation/assets/patch_where.png", 0.6, 2.75, pw, pw * 500 / 752, { align: "tl" });
  caption(s, "One 21 × 21 patch: trees seen through the window (yellow box), in all four exposures", 0.6, 2.8 + pw * 500 / 752, pw, { h: 0.5 });
  bullets(s, [
    "Strength: how much contrast. Zero when the patch is flat or clipped.",
    "Structure: the pattern with contrast and brightness removed (grey = 0).",
    "Mean intensity: how bright the patch is.",
  ], { x: 0.6, y: 5.6, w: pw, h: 1.4, fontSize: 13, paraSpaceAfter: 4 });
  const PT = FIG.patch, X0 = 5.55, CW = 1.3, G = 0.12, S0 = 1.15;
  const cols = [1, 2, 3, 4, "fused"];
  text(s, "Patch", { x: 4.25, y: 3.0, w: 1.2, h: 0.3, fontSize: 14, bold: true, color: C.accent5 });
  text(s, "Structure", { x: 4.25, y: 4.3, w: 1.2, h: 0.3, fontSize: 14, bold: true, color: C.accent5 });
  const rowsT = [["Strength c", 5.55], ["Mean l", 5.9], ["Structure weight", 6.25], ["Mean weight", 6.6]];
  rowsT.forEach(([t, y]) => text(s, t, { x: 4.25, y, w: 1.35, h: 0.3, fontSize: 13, bold: true, color: C.accent5 }));
  cols.forEach((c, i) => {
    const x = X0 + i * (CW + G) + (c === "fused" ? 0.25 : 0);
    const f = c === "fused";
    text(s, f ? "Fused" : `Exposure ${c}`, { x, y: 2.62, w: CW, h: 0.3, fontSize: 13, bold: true, color: f ? C.accent3 : C.text2, align: "center" });
    pic(s, `Project Report/presentation/assets/${f ? "patch_fused" : "patch_" + c}.png`, x + (CW - S0) / 2, 2.95, S0, S0);
    pic(s, `Project Report/presentation/assets/${f ? "patch_struct_fused" : "patch_struct_" + c}.png`, x + (CW - S0) / 2, 4.25, S0, S0);
    const v = f ? [PT.fused.strength.toFixed(1) + " (max)", PT.fused.mean.toFixed(2), "", ""]
      : [PT.patches[c - 1].strength.toFixed(1), PT.patches[c - 1].mean.toFixed(2), Math.round(100 * PT.structure_weight[c - 1]) + "%", Math.round(100 * PT.mean_weight[c - 1]) + "%"];
    rowsT.forEach(([, y], r) => text(s, v[r], { x, y, w: CW, h: 0.3, fontSize: 14, align: "center", color: f ? C.accent3 : C.text1 }));
  });
  s.addShape(pres.shapes.LINE, { x: X0 + 4 * (CW + G) + 0.06, y: 2.65, w: 0, h: 4.25, line: { color: HEX.line, width: 1 } });
}
{
  const s = content("Fuse each part by its own rule, over the whole image");
  const cols = [["Input", null], ["Strength c", "s"], ["Mean l", "mean"], ["Structure weight", "structure_weight"], ["Mean weight", "mean_weight"]];
  const W = 1.45, H = 0.97, x0 = 0.6, gap = 0.1;
  cols.forEach(([lab, kind], c) => {
    const x = x0 + c * (W + gap);
    text(s, lab, { x, y: 1.3, w: W, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
    for (let i = 1; i <= 4; i++) {
      const f = !kind ? P.house[i - 1] : kind === "s" ? `Project Report/presentation/assets/spd_strength_${i}.png` : `Project Report/presentation/assets/house_spd/maps/${kind}_0${i - 1}.png`;
      pic(s, f, x, 1.65 + (i - 1) * (H + 0.1), W, H);
    }
  });
  caption(s, "White = high, one value per patch position. Strength shown with gamma 0.5.", x0, 1.7 + 4 * (H + 0.1), 7.7);
  const ex = 8.65;
  const rules = [["Strength: keep the largest", "s_c"], ["Structure: average, weighted by strength⁴", "s_s"], ["Mean: prefer mid-grey globally (g) and locally (l)", "s_l"], ["Rebuild the patch, average the overlaps", "s_fused"]];
  let y = 1.3;
  rules.forEach(([t, n]) => {
    text(s, t, { x: ex, y, w: 4.1, h: 0.3, fontSize: 14, bold: true, color: C.text2 });
    y += 0.36;
    y += eqi(s, n, ex, y, 14, { maxW: 4.1 }).h + 0.25;
    if (n === "s_l") y += eqi(s, "s_L", ex, y - 0.12, 13, { maxW: 4.1 }).h + 0.15;
  });
  eqi(s, "s_par", ex, y - 0.05, 12);
}

{
  const s = content("The baseline: as good as Mertens on static scenes, still ghosts");
  text(s, "Static: sunset", { x: 0.6, y: 1.3, w: 5.9, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  pic(s, P.treyOut("spd_baseline"), 0.6, 1.8, 5.9, 3.94, { align: "tl" });
  text(s, `MEF-SSIM ${f3(SCORE.trey.spd_baseline)} (Mertens ${f3(SCORE.trey.mertens)})`, { x: 0.6, y: 5.85, w: 5.9, h: 0.35, fontSize: 14, color: C.accent5 });
  text(s, "Moving: campus", { x: 6.85, y: 1.3, w: 5.9, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  pic(s, P.campusCrop("spd_baseline"), 6.85, 1.8, 5.85, 2.84, { align: "tl", border: HEX.baseline });
  text(s, `MEF-SSIMd ${f3(SCORE.campus.spd_baseline)} (Mertens ${f3(SCORE.campus.mertens)})`, { x: 6.85, y: 4.75, w: 5.85, h: 0.35, fontSize: 14, color: C.accent5 });
  bullets(s, [
    "Nothing in the baseline asks whether the exposures agree.",
    "A walker's patch has strong edges, so its structure gets a large weight (strength⁴) and the ghost stays.",
  ], { x: 6.85, y: 5.25, w: 5.85, h: 1.6, fontSize: 15 });
}
{
  const s = content("Robust step 1: choose a reference exposure");
  const R = FIG.reference, W = 1.95, H = W * 648 / 1011, G = 0.08;
  for (let i = 0; i < 6; i++) {
    const x = 0.6 + i * (W + G);
    const isRef = i + 1 === R.picked;
    text(s, `Exposure ${i + 1}${isRef ? "  ·  reference" : ""}`, { x, y: 1.3, w: W, h: 0.3, fontSize: 13, bold: true, color: isRef ? C.accent3 : C.accent5, align: "center" });
    pic(s, P.campus[i], x, 1.62, W, H, isRef ? { border: HEX.robust } : {});
    pic(s, `Project Report/presentation/assets/ref_bad_${i + 1}.png`, x, 1.72 + H, W, H, isRef ? { border: HEX.robust } : {});
    const sh = R.shares[i];
    text(s, `dark ${pct1(sh.dark)}  ·  bright ${pct1(sh.bright)}`, { x, y: 1.8 + 2 * H, w: W, h: 0.3, fontSize: 12, align: "center", color: isRef ? C.accent3 : C.text1, bold: isRef });
  }
  const yb = 2.3 + 2 * H;
  eqi(s, "r_ref", 0.6, yb, 15, { maxW: 8.5 });
  bullets(s, [
    "Second row: blue = too dark (mean below 0.01), red = too bright (above 0.99), measured on 3 × 3 patches.",
    `Exposure ${R.picked} has almost nothing clipped, so it becomes the reference: every other exposure is compared with it. (With three exposures, the middle one is used.)`,
    "Whatever moves will be shown as the reference saw it.",
  ], { x: 0.6, y: yb + 0.75, w: 12.1, h: 6.95 - yb - 0.75, fontSize: 15 });
}
{
  const s = content("Robust step 2: test every patch, replace the ones that fail");
  const k = 3, W = 2.6, H = W * 648 / 1011, X2 = 0.6 + W + 0.15, X3 = 0.6 + 2 * (W + 0.15);
  const lab = (t, x, y, col) => text(s, t, { x, y, w: W, h: 0.3, fontSize: 13, bold: true, color: col || C.accent5, align: "center" });
  lab("Reference (exposure 2)", 0.6, 1.3, C.accent3);
  pic(s, P.campus[1], 0.6, 1.62, W, H, { border: HEX.robust });
  lab("Real exposure 4", 0.6, 1.75 + H);
  pic(s, P.campus[3], 0.6, 2.07 + H, W, H);
  lab("Patches of exposure 4 that pass", X2, 1.75 + H);
  pic(s, P.campusMap(k), X2, 2.07 + H, W, H);
  caption(s, `white = consistent, black = rejected (${Math.round(100 * CAMPUS_REJECT[k])}%)`, X2, 2.1 + 2 * H, W, { align: "center" });
  lab("Synthetic exposure 4", X3, 1.75 + H, C.accent2);
  pic(s, P.campusLatent(k), X3, 2.07 + H, W, H, { border: HEX.baseline });
  caption(s, "the reference, re-toned to exposure 4's brightness", X3, 2.1 + 2 * H, W, { align: "center", h: 0.5 });
  arrow(s, 0.6 + W + 0.03, 1.62 + H / 2, X2 - 0.03, 1.62 + H / 2);
  arrow(s, X2 + W + 0.03, 1.62 + H / 2, X3 + W / 2, 1.72 + H);
  const pts = FIG.imf_2_to_4;
  s.addChart(pres.charts.LINE, [{ name: "mapping", labels: pts.map((q) => String(q[0])), values: pts.map((q) => q[1]) }],
    Object.assign({}, chartBase, { x: X2, y: 1.3, w: W, h: H + 0.35, chartColors: [HEX.baseline], lineSize: 2, lineDataSymbol: "none", showLegend: false,
      valAxisMinVal: 0, valAxisMaxVal: 255, valAxisMajorUnit: 85, catAxisLabelFrequency: 8, catAxisLabelFontSize: 9, valAxisLabelFontSize: 9,
      showTitle: true, title: "grey level: reference → exposure 4", titleFontSize: 11 }));
  const ex = 9.1, ew = 3.6;
  let y = 1.3;
  [["Structure test (per patch)", "r_struct"], ["Intensity test", "r_int"], ["Synthetic exposure", "r_latent"], ["Replace", "r_replace"]].forEach(([t, n]) => {
    text(s, t, { x: ex, y, w: ew, h: 0.3, fontSize: 14, bold: true, color: C.text2 });
    y += 0.35;
    y += eqi(s, n, ex, y, 14, { maxW: ew }).h + 0.22;
  });
  text(s, "h = histogram matching (an intensity mapping). Where exposure 4 fails, the couple from the reference is used instead, brightened to match.", { x: ex, y: y + 0.05, w: ew, h: 6.95 - y, fontSize: 13, color: C.accent5 });
}

{
  const s = content("Robust SPD-MEF removes the ghosts");
  MS.forEach((m, i) => {
    const x = 0.6 + i * 4.1;
    pic(s, P.campusCrop(m), x, 1.45, 3.9, 1.9, { border: MC[m] });
    text(s, ML[m], { x, y: 3.45, w: 3.9, h: 0.35, fontSize: 16, bold: true, color: MC[m] });
    text(s, `MEF-SSIMd ${f3(SCORE.campus[m])}`, { x, y: 3.8, w: 3.9, h: 0.3, fontSize: 14, color: C.accent5 });
  });
  pic(s, P.campusOut("spd_robust"), 0.6, 4.3, 4.0, 2.6, { align: "tl" });
  bullets(s, [
    "Every person is drawn once, sharp, with no transparent copies.",
    "What you see is the reference's version of each moving region: the couple was in the reference, so it stays. The two girls with backpacks were not in the reference, so they disappear.",
    "The baseline is no better than Mertens here: the patch representation alone does not remove ghosts; the consistency test does.",
  ], { x: 4.95, y: 4.35, w: 7.75, h: 2.6, fontSize: 15 });
}

// ================================================================= benchmark
divider("Benchmark", "How we test", "Datasets, metrics and a first look");
{
  const s = content("Three datasets, each answering one question");
  const ds = [
    ["MEFB", "100 static pairs, 2 exposures", "Static fusion quality; 15 pairs for controlled misalignment.", "The standard MEF benchmark, with 21 other methods' outputs for context. Two very different exposures are the hard case.", P.trey, 2],
    ["SICE (30-scene subset)", "Static; we fuse 2, 3 or 5 exposures", "How many exposures you need, and which ones.", "Long tripod brackets (long side ≤ 1024 px) and a reference image picked from 13 methods' outputs.", P.sice, 3],
    ["DeghostingIQA", "20 moving scenes, 3 to 10 exposures", "Ghosts from people, cars and leaves; later shake plus motion.", "The only dynamic MEF set with human opinion scores (for 9 deghosting methods); source of MEF-SSIMd.", P.campus, 3],
  ];
  ds.forEach(([t, n, q, why, ims, per], i) => {
    const x = 0.6 + i * 4.1;
    card(s, x, 1.45, 3.9, 5.45, t, "", C.text2);
    text(s, n, { x: x + 0.22, y: 2.0, w: 3.46, h: 0.35, fontSize: 15, bold: true, color: C.accent5 });
    const gw = 3.46, tw = (gw - 0.06 * (per - 1)) / per, th = tw * 2 / 3 * (per === 2 ? 1.25 : 1);
    ims.forEach((f, j) => pic(s, f, x + 0.22 + (j % per) * (tw + 0.06), 2.45 + Math.floor(j / per) * (th + 0.06), tw, th));
    const rows = Math.ceil(ims.length / per);
    const y = 2.45 + rows * (th + 0.06) + 0.12;
    text(s, q, { x: x + 0.22, y, w: 3.46, h: 0.85, fontSize: 16, bold: true });
    text(s, why, { x: x + 0.22, y: y + 0.95, w: 3.46, h: 6.8 - y - 0.95, fontSize: 15, color: C.accent5 });
  });
}

{
  const s = content("What MEF-SSIM and MEF-SSIMd measure");
  text(s, "No ground truth exists, so the score is built from the inputs themselves.", { x: 0.6, y: 1.3, w: 5.6, h: 0.35, fontSize: 16, bold: true, color: C.text2 });
  let y = 1.8;
  const step = (t, n) => {
    text(s, t, { x: 0.6, y, w: 5.6, h: 0.3, fontSize: 14 });
    y += 0.36;
    if (n) y += eqi(s, n, 0.95, y, 14).h + 0.18;
  };
  step("1  Desired patch: the best the inputs offer", "q_desired");
  step("2  Compare the fused patch y with it (no brightness term)", "q_ssim");
  step("3  Average over patches and 3 scales: 1 = perfect", null);
  y += 0.15;
  text(s, "MEF-SSIMd (moving scenes): regions are split into static and moving using a reference; a moving region must match one consistent exposure, so ghosts lose points.", { x: 0.6, y, w: 5.6, h: 0.85, fontSize: 14 });
  y += 0.9;
  y += eqi(s, "q_d", 0.95, y, 14).h + 0.2;
  text(s, `Agrees with people within a scene: Spearman ρ = ${f3((trust.mef_ssimd || {}).mean_within_scene_srcc)} (MEF-SSIM only ${f3((trust.mef_ssim || {}).mean_within_scene_srcc)}).`, { x: 0.6, y, w: 5.6, h: 0.6, fontSize: 13, color: C.accent5 });
  const W = 3.0, H = W * 648 / 1011, X = 6.55;
  [["mertens", "Mertens"], ["spd_robust", "SPD-MEF robust"]].forEach(([m, lab], r) => {
    const y = 1.6 + r * (H + 0.75);
    text(s, `${lab}  ·  MEF-SSIMd ${f3(SCORE.campus[m])}`, { x: X, y: y - 0.32, w: 2 * W + 0.15, h: 0.3, fontSize: 14, bold: true, color: MC[m] });
    pic(s, P.campusOut(m), X, y, W, H);
    pic(s, `Project Report/presentation/assets/qmaps/campus_ssimd_${m}.png`, X + W + 0.15, y, W, H);
  });
  caption(s, "Right: the metric's quality map (white = matches what the inputs offer, dark = loses points). Mertens loses exactly where the ghosts are.", X, 1.6 + 2 * H + 0.8, 2 * W + 0.15, { h: 0.5 });
}
{
  const s = content("How to read a score");
  const L0 = 1.0, L1 = 12.3, v0 = 0.6, v1 = 1.0, xs = (v) => L0 + (v - v0) / (v1 - v0) * (L1 - L0), yL = 4.1;
  s.addShape(pres.shapes.LINE, { x: L0, y: yL, w: L1 - L0, h: 0, line: { color: HEX.ink, width: 1.5 } });
  for (let v = 0.6; v <= 1.0001; v += 0.05) {
    s.addShape(pres.shapes.LINE, { x: xs(v), y: yL - 0.06, w: 0, h: 0.12, line: { color: HEX.ink, width: 1 } });
    text(s, v.toFixed(2), { x: xs(v) - 0.3, y: yL + 0.1, w: 0.6, h: 0.25, fontSize: 11, color: C.accent5, align: "center" });
  }
  const ex = [
    [SCORE.wt.raw4.spd_robust, P.wt("raw4", "spd_robust"), "robust, 4 px shift", -1],
    [SCORE.memorial.spd_robust, P.memorialCrop("spd_robust"), "robust, false colour", -1],
    [SCORE.wt.raw4.mertens, P.wt("raw4", "mertens"), "Mertens, 4 px shift", 1],
    [SCORE.wt.clean.mertens, P.wt("clean", "mertens"), "Mertens, aligned", -1],
    [SCORE.trey.spd_baseline, P.treyOut("spd_baseline"), "baseline, sunset", 1],
  ];
  ex.forEach(([v, f, lab, side]) => {
    const x = xs(v), w = 1.75, h = 1.75;
    const y = side < 0 ? yL - 0.35 - h - 0.3 : yL + 0.75;
    const box = pic(s, f, x - w / 2, y, w, h, { align: side < 0 ? "c" : "t" });
    s.addShape(pres.shapes.LINE, { x, y: side < 0 ? box.y + box.h : yL, w: 0, h: side < 0 ? yL - box.y - box.h : box.y - yL, line: { color: HEX.muted, width: 1, dashType: "dash" } });
    s.addShape(pres.shapes.OVAL, { x: x - 0.07, y: yL - 0.07, w: 0.14, h: 0.14, fill: { color: HEX.bad }, line: { color: HEX.bad } });
    text(s, `${f3(v)}  ${lab}`, { x: x - 1.1, y: side < 0 ? box.y - 0.3 : box.y + box.h + 0.03, w: 2.2, h: 0.28, fontSize: 12, align: "center" });
  });
  text(s, "MEF-SSIM of real outputs from our studies", { x: 0.6, y: 6.65, w: 5, h: 0.3, fontSize: 12, color: C.accent5 });
  text(s, "How large is the difference?", { x: 0.6, y: 4.75, w: 4.6, h: 0.35, fontSize: 16, bold: true, color: C.text2 });
  bullets(s, [
    "Most setting changes in our sweeps shift the mean by less than 0.003.",
    "Compare methods on the same scenes using a paired difference and a 95% bootstrap interval.",
    `Static baseline minus Mertens: ${sgn(st.contrasts.spd_baseline_mertens_primary.mean_diff, 4)}. The interval [${sgn(st.contrasts.spd_baseline_mertens_primary.ci_low, 4)}, ${sgn(st.contrasts.spd_baseline_mertens_primary.ci_high, 4)}] includes zero.`,
  ], { x: 0.6, y: 5.1, w: 4.6, h: 1.5, fontSize: 13, paraSpaceAfter: 4 });
}
{
  const s = content("PSNR: how identical are two images? (in decibels)");
  eqi(s, "q_psnr", 0.6, 1.35, 15);
  const W = 2.0;
  [["inf", "original (∞ dB)"], ["40", "40 dB"], ["30", "30 dB"], ["20", "20 dB"]].forEach(([t, lab], i) => {
    const x = 0.6 + i * (W + 0.12);
    pic(s, `Project Report/presentation/assets/psnr_${t}.png`, x, 2.25, W, W);
    text(s, lab, { x, y: 2.3 + W, w: W, h: 0.3, fontSize: 13, bold: true, align: "center" });
  });
  caption(s, "The same crop with added noise at each PSNR (illustration)", 0.6, 2.65 + W, 4 * W + 0.36);
  bullets(s, [
    "It compares two images pixel by pixel; MAX = 1 (or 255).",
    "Identical images: MSE = 0, so PSNR = ∞. Higher is better.",
    "+10 dB = 10× smaller squared error. Above about 40 dB nobody can see a difference; below 20 dB the images look clearly different.",
  ], { x: 0.6, y: 5.25, w: 8.4, h: 1.7, fontSize: 14, paraSpaceAfter: 4 });
  const rows = [["PSNR", "typical error (of 255)", "meaning"], ["∞", "0", "identical"], ["106 dB", "0.001", "our SPD-MEF vs authors' (worst pair)"], ["57 dB", "0.36", "our Mertens vs authors' (worst pair)"], ["40 dB", "2.6", "invisible"], ["30 dB", "8", "visible on close look"], ["15–23 dB", "18–45", "ours vs SICE's reference: a different fusion, not noise"]];
  s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: { bold: i === 0 || j === 0, fontSize: 12, color: i === 0 ? HEX.white : HEX.ink, fill: { color: i === 0 ? HEX.navy : (i === 2 || i === 3 ? "E8F3EE" : "FFFFFF") }, align: j === 2 ? "left" : "center" } }))),
    { x: 9.3, y: 1.35, w: 3.4, colW: [0.85, 0.9, 1.65], border: { type: "solid", pt: 0.5, color: "E1E3E7" }, rowH: 0.62, valign: "middle", margin: 0.05 });
  text(s, "So 57 dB and 106 dB mean our code reproduces the authors' almost exactly.", { x: 9.3, y: 5.95, w: 3.4, h: 0.9, fontSize: 13, color: C.accent3, bold: true });
}

{
  const s = content("First look: one number per method per dataset");
  const rows = [
    ["Dataset", "Metric", "Mertens", "SPD-MEF baseline", "SPD-MEF robust"],
    ["MEFB: 100 static pairs", "MEF-SSIM", st.means.mertens.mean, st.means.spd_baseline.mean, st.means.spd_robust.mean],
    ["SICE: 30 static scenes, 5 exposures", "MEF-SSIM", ex.common.mertens.five, ex.common.spd_baseline.five, ex.common.spd_robust.five],
    ["DeghostingIQA: 20 moving scenes", "MEF-SSIMd", dy.means.mertens.mean, dy.means.spd_baseline.mean, dy.means.spd_robust.mean],
  ];
  const cells = rows.map((r, i) => r.map((c, j) => {
    const isNum = i > 0 && j >= 2;
    const best = isNum && c === Math.max(r[2], r[3], r[4]);
    return { text: isNum ? f3(c) : c, options: { bold: i === 0 || best, fontSize: i === 0 ? 15 : 18, color: i === 0 ? HEX.white : (isNum ? MC[MS[j - 2]] : HEX.ink), fill: { color: i === 0 ? HEX.navy : (i % 2 ? "FFFFFF" : HEX.panel) }, align: isNum ? "center" : "left" } };
  }));
  s.addTable(cells, { x: 0.6, y: 1.55, w: 12.1, colW: [4.0, 1.6, 2.1, 2.2, 2.2], border: { type: "solid", pt: 0.5, color: "E1E3E7" }, rowH: 0.75, valign: "middle", margin: 0.1 });
  bullets(s, [
    "Static scenes: Mertens and the baseline are within 0.002 of each other; robust is clearly lower on MEFB.",
    "Moving scenes: robust is ahead by more than 0.1, the largest gap in the whole study.",
    "The results section explains each of these, and what changes when the camera moves.",
  ], { x: 0.6, y: 4.95, w: 12.1, h: 1.9, fontSize: 17 });
}
{
  const s = content("What we built, and what we did differently");
  card(s, 0.6, 1.45, 3.9, 5.35, "Our own implementations", "", C.text2);
  text(s, "Python ports of both methods, matched to the authors' MATLAB on all 100 MEFB pairs:", { x: 0.82, y: 2.05, w: 3.46, h: 0.8, fontSize: 14 });
  stat(s, 0.82, 2.85, 1.7, `${va.mertens_author.min_db.toFixed(0)} dB`, "Mertens, worst pair", HEX.mertens);
  stat(s, 2.6, 2.85, 1.8, `${va.spd_robust.min_db.toFixed(0)} dB`, "SPD-MEF, worst pair", HEX.robust);
  text(s, "40 dB is already invisible. One deliberate difference: the authors' reference choice indexes the unsorted stack with a sorted position; ours picks the intended exposure (changes one scene).", { x: 0.82, y: 4.55, w: 3.46, h: 2.2, fontSize: 13, color: C.accent5 });
  card(s, 4.7, 1.45, 3.9, 5.35, "A controlled comparison", "", C.text2);
  bullets(s, [
    "Same inputs and resolution for every method.",
    "Every score from the official MATLAB metric code.",
    "Both SPD-MEF variants in every study, not just one.",
    "Paired statistics on every scene, not only means.",
    "All results and every scene browsable in a dashboard.",
  ], { x: 4.92, y: 2.05, w: 3.46, h: 4.6, fontSize: 14 });
  card(s, 8.8, 1.45, 3.9, 5.35, "Beyond the papers", "", C.text2);
  bullets(s, [
    `The MEFB benchmark's "SPD-MEF" is the robust variant: its outputs are closer to robust on ${va.published_variant.robust_closer} of 100 pairs.`,
    "Controlled misalignment, with and without registration (ECC, SIFT).",
    "Camera shake and moving people together.",
    "Ablations, parameter sweeps, and a per-image choice of setting.",
  ], { x: 9.02, y: 2.05, w: 3.46, h: 4.6, fontSize: 14 });
}

// ================================================================= results
divider("Results", "Results", "What we found");
{
  const s = content("Static scenes (MEFB): Mertens and baseline tie, robust loses");
  const m = st.means;
  s.addChart(pres.charts.BAR, [{ name: "MEF-SSIM", labels: ["Mertens", "Baseline", "Robust"], values: [m.mertens.mean, m.spd_baseline.mean, m.spd_robust.mean] }],
    Object.assign({}, chartBase, { x: 0.6, y: 1.4, w: 4.3, h: 3.6, barDir: "col", chartColors: [HEX.mertens, HEX.baseline, HEX.robust], varyColors: true,
      valAxisMinVal: 0.9, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showValue: true, dataLabelFormatCode: "0.000", dataLabelPosition: "outEnd",
      showLegend: false, showTitle: true, title: "Mean MEF-SSIM, 100 MEFB pairs" }));
  const c1 = st.contrasts.spd_baseline_mertens_primary, c2 = st.contrasts.spd_robust_mertens;
  bullets(s, [
    { text: `Baseline − Mertens: ${sgn(c1.mean_diff, 4)}, 95% CI [${sgn(c1.ci_low, 4)}, ${sgn(c1.ci_high, 4)}], ${c1.wins} wins / ${c1.losses} losses. No detectable difference.` },
    { text: `Robust − Mertens: ${sgn(c2.mean_diff, 4)}, CI [${sgn(c2.ci_low, 4)}, ${sgn(c2.ci_high, 4)}]. Robust loses on ${c2.losses} of 100 pairs.` },
    { text: `Why: with only two very different exposures, the consistency test rejects good patches. The loss grows with the share of patches replaced (Spearman ρ = ${(fmefb.gap_vs_rejected || {}).rho}).` },
  ], { x: 5.2, y: 1.5, w: 7.5, h: 3.5, fontSize: 16 });
  pic(s, P.memorialCrop("spd_baseline"), 0.6, 5.1, 2.0, 1.85, { align: "tl" });
  pic(s, P.memorialCrop("spd_robust"), 2.75, 5.1, 2.0, 1.85, { align: "tl" });
  text(s, `Memorial: baseline (${f3(SCORE.memorial.spd_baseline)}) vs robust (${f3(SCORE.memorial.spd_robust)}). The replacements come from a crushed dark exposure, re-toned, so noise turns into false green in the shadows.`, { x: 5.2, y: 5.3, w: 7.5, h: 1.3, fontSize: 15, color: C.accent5 });
}
{
  const s = content("Moving scenes (DeghostingIQA): robust wins all 20");
  MS.forEach((m, i) => {
    pic(s, P.archCrop(m), 0.6 + i * 2.95, 1.45, 2.8, 2.75, { border: MC[m] });
    text(s, ML[m], { x: 0.6 + i * 2.95, y: 4.28, w: 2.8, h: 0.3, fontSize: 14, bold: true, color: MC[m], align: "center" });
  });
  caption(s, "Arch: people walking under the arch", 0.6, 4.6, 8.65);
  const mm = dy.means, cc = dy.contrasts.spd_robust_mertens, cb = dy.contrasts.spd_baseline_mertens;
  s.addChart(pres.charts.BAR, [{ name: "MEF-SSIMd", labels: ["Mertens", "Baseline", "Robust"], values: [mm.mertens.mean, mm.spd_baseline.mean, mm.spd_robust.mean] }],
    Object.assign({}, chartBase, { x: 9.6, y: 1.4, w: 3.2, h: 3.5, barDir: "col", chartColors: [HEX.mertens, HEX.baseline, HEX.robust], varyColors: true,
      valAxisMinVal: 0.7, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showValue: true, dataLabelFormatCode: "0.000", dataLabelPosition: "outEnd", showLegend: false,
      showTitle: true, title: "MEF-SSIMd, 20 scenes" }));
  bullets(s, [
    { text: `Robust − Mertens: ${sgn(cc.mean_diff, 3)}, CI [${sgn(cc.ci_low, 3)}, ${sgn(cc.ci_high, 3)}], better on ${cc.wins} of 20 scenes.` },
    { text: `Baseline − Mertens: only ${sgn(cb.mean_diff, 3)} (${cb.wins} of 20). Patches alone do not remove ghosts; the consistency test does.` },
    { text: `Placed among the database's 9 published deghosting results: median rank ${dy.median_rank.spd_robust} for robust, ${dy.median_rank.mertens} for Mertens and the baseline.` },
  ], { x: 0.6, y: 5.0, w: 12.1, h: 1.9, fontSize: 16 });
}
{
  const s = content("Live: the results dashboard");
  const steps = [
    ["Campus", "Compare Mertens and robust SPD-MEF on the walkers. Open the talk crop or zoom both images together."],
    ["Scene library", "Pick any of the 150 scenes. Inspect its exposures, all three fusion outputs and the scores."],
    ["Camera shake", "Open Readingman and compare the raw, ECC and SIFT results under the same four-pixel shift."],
  ];
  steps.forEach(([t, b], i) => {
    const x = 0.6 + i * 4.1;
    s.addShape(pres.shapes.OVAL, { x, y: 1.6, w: 0.6, h: 0.6, fill: { color: HEX.navy }, line: { color: HEX.navy } });
    text(s, String(i + 1), { x, y: 1.6, w: 0.6, h: 0.6, fontSize: 20, bold: true, color: HEX.white, align: "center", valign: "middle" });
    text(s, t, { x: x + 0.8, y: 1.67, w: 3.0, h: 0.45, fontSize: 19, bold: true, color: C.text2 });
    text(s, b, { x, y: 2.45, w: 3.8, h: 1.6, fontSize: 15 });
  });
  pic(s, P.campusCrop("spd_robust"), 0.6, 4.25, 5.6, 2.6, { align: "tl" });
  text(s, "Open Exposure Atlas", { x: 6.5, y: 4.35, w: 5.6, h: 0.48, fontSize: 21, bold: true,
    hyperlink: { url: "http://127.0.0.1:8020/" } });
  caption(s, "Offline copy: results/atlas/index.html", 6.5, 4.95, 5.6);
}
{
  const s = content("Camera misalignment: shift one exposure, then fuse");
  const L = (arm) => MS.map((m) => ({ name: ML[m], labels: shifts.map((v) => (+v).toString()), values: shifts.map((v) => mt[`${m}/${arm}`][v]) }));
  s.addChart(pres.charts.LINE, L("raw"), Object.assign({}, chartBase, { x: 0.6, y: 1.4, w: 6.3, h: 3.75, chartColors: [HEX.mertens, HEX.baseline, HEX.robust], lineSize: 2.5, lineDataSymbolSize: 7,
    valAxisMinVal: 0.7, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showLegend: true, legendPos: "b", showTitle: true,
    title: "MEF-SSIM vs shift in pixels, no registration (15 MEFB pairs)", showCatAxisTitle: true, catAxisTitle: "translation (px)", catAxisTitleFontSize: 12, catAxisTitleColor: "6B707B" }));
  bullets(s, [
    "15 aligned MEFB pairs. Only the darker exposure moves: translations of 0.25 to 4 px and rotations of 0.1 to 1°, in 3 random directions (the same three for every pair).",
    "Scored against the clean, aligned inputs, with a 24 px border cropped.",
    `At 4 px: Mertens ${f3(mis["mertens/raw"].zero)} → ${f3(mis["mertens/raw"].t4)}, baseline ${f3(mis["spd_baseline/raw"].zero)} → ${f3(mis["spd_baseline/raw"].t4)}, robust ${f3(mis["spd_robust/raw"].zero)} → ${f3(mis["spd_robust/raw"].t4)}.`,
    "Robust drops furthest: it reads the shift as motion and rejects the shifted exposure.",
  ], { x: 0.6, y: 5.3, w: 6.3, h: 1.65, fontSize: 13, paraSpaceAfter: 4 });
  const W = 2.3;
  [["clean", "Aligned"], ["raw4", "Shifted 4 px"]].forEach(([tag, lab], c) => {
    text(s, lab, { x: 7.6 + c * (W + 0.3), y: 1.35, w: W, h: 0.3, fontSize: 14, bold: true, color: C.accent5, align: "center" });
    ["mertens", "spd_robust"].forEach((m, r) => {
      pic(s, P.wt(tag, m), 7.6 + c * (W + 0.3), 1.7 + r * (W + 0.4), W, W, { border: MC[m] });
      caption(s, `${ML[m]}  ${f3(SCORE.wt[tag][m])}`, 7.6 + c * (W + 0.3), 1.74 + W + r * (W + 0.4), W, { align: "center" });
    });
  });
}
{
  const s = content("Registering first gives almost everything back");
  const arms = ["raw", "ecc", "control"];
  const lab = { raw: "Fused as shot", ecc: "Registered (ECC)", control: "Both moved (resampling only)" };
  s.addChart(pres.charts.BAR, MS.map((m) => ({ name: ML[m], labels: arms.map((a) => lab[a]), values: arms.map((a) => mis[`${m}/${a}`].t4) })),
    Object.assign({}, chartBase, { x: 0.6, y: 1.4, w: 6.3, h: 3.6, barDir: "col", barGrouping: "clustered", chartColors: [HEX.mertens, HEX.baseline, HEX.robust],
      valAxisMinVal: 0.7, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showLegend: true, legendPos: "b", showTitle: true, title: "MEF-SSIM at a 4 px shift, 15 MEFB pairs" }));
  bullets(s, [
    "ECC: the affine warp that maximises correlation of the two grey images. SIFT + RANSAC: match keypoints, fit the warp robustly. Both: about 0.2 px error.",
    `At 4 px after ECC: Mertens ${f3(mis["mertens/ecc"].t4)}, baseline ${f3(mis["spd_baseline/ecc"].t4)}, robust ${f3(mis["spd_robust/ecc"].t4)}: within about 0.003 of aligned.`,
    "With people moving too (shake study), walkers can drag ECC off (once by 60 px, reported as converged); SIFT + RANSAC stayed under 0.84 px. So: register with SIFT, then fuse.",
  ], { x: 0.6, y: 5.15, w: 6.3, h: 1.8, fontSize: 13, paraSpaceAfter: 4 });
  const W = 2.3;
  [["raw4", "Shifted 4 px"], ["ecc4", "Registered (ECC)"]].forEach(([tag, labc], c) => {
    text(s, labc, { x: 7.6 + c * (W + 0.3), y: 1.35, w: W, h: 0.3, fontSize: 14, bold: true, color: C.accent5, align: "center" });
    ["mertens", "spd_robust"].forEach((m, r) => {
      pic(s, P.wt(tag, m), 7.6 + c * (W + 0.3), 1.7 + r * (W + 0.4), W, W, { border: MC[m] });
      caption(s, `${ML[m]}  ${f3(SCORE.wt[tag][m])}`, 7.6 + c * (W + 0.3), 1.74 + W + r * (W + 0.4), W, { align: "center" });
    });
  });
}
{
  const s = content("How many exposures do you need?", { optional: true });
  const sets = ["two", "three", "five"];
  s.addChart(pres.charts.LINE, MS.map((m) => ({ name: ML[m], labels: ["2", "3", "5"], values: sets.map((k) => ex.common[m][k]) })),
    Object.assign({}, chartBase, { x: 0.6, y: 1.4, w: 5.6, h: 4.0, chartColors: [HEX.mertens, HEX.baseline, HEX.robust], lineSize: 2.5, lineDataSymbolSize: 8,
      valAxisMinVal: 0.75, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showLegend: true, legendPos: "b",
      showTitle: true, title: "MEF-SSIM against all five exposures (SICE, 30 scenes)", showCatAxisTitle: true, catAxisTitle: "exposures fused", catAxisTitleFontSize: 12, catAxisTitleColor: "6B707B" }));
  P.sice.forEach((f, i) => pic(s, f, 0.6 + i * 1.14, 5.6, 1.08, 0.72));
  caption(s, "One SICE bracket: the five exposures we fuse all or part of", 0.6, 6.4, 5.6);
  text(s, "How it is scored", { x: 6.55, y: 1.35, w: 6.15, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  text(s, "Fuse 2, 3 or 5 exposures of the same 30 brackets. Score every result against all five exposures, i.e. against everything the scene contains. A 2-exposure result cannot show detail that only the missing shots had, so it loses points whichever method made it.", { x: 6.55, y: 1.8, w: 6.15, h: 1.5, fontSize: 14 });
  const c = ex.contrasts || {};
  const d = (k) => (c[k] || {}).mean_diff;
  // largest difference between the three methods' means for one exposure selection
  const gap = (sel) => { const v = Object.values(ex.common).map((m) => m[sel]); return (Math.max(...v) - Math.min(...v)).toFixed(3); };
  bullets(s, [
    { text: `2 → 3 exposures: ${sgn(d("mertens_three_two"))} (Mertens), ${sgn(d("spd_mef_baseline_three_two"))} (baseline), ${sgn(d("spd_mef_robust_three_two"))} (robust); better on 29–30 of 30 scenes.` },
    { text: `3 → 5: ${sgn(d("mertens_five_three"))} (Mertens): small but consistent.` },
    { text: `The method gaps are at most ${gap("two")} at 2 exposures and ${gap("five")} at 5: how many exposures you take matters far more than which method you use.` },
    { text: "At 2 exposures robust has the highest mean, but weakly (+0.018 over Mertens, 18 of 30 scenes). Scored against its own two inputs it is the lowest (0.923 vs 0.985), as on MEFB." },
  ], { x: 6.55, y: 3.4, w: 6.15, h: 3.5, fontSize: 14 });
}
{
  const s = content("Ablation: pyramid depth matters, the cues hardly do");
  const depth = Object.keys(ab).filter((k) => k.startsWith("mefb/depth-")).sort((a, b) => +a.split("-")[1] - +b.split("-")[1]);
  s.addChart(pres.charts.LINE, [{ name: "Δ MEF-SSIM", labels: depth.map((k) => k.split("-")[1]), values: depth.map((k) => ab[k]) }],
    Object.assign({}, chartBase, { x: 0.6, y: 1.4, w: 5.6, h: 3.9, chartColors: [HEX.mertens], lineSize: 2.5, lineDataSymbolSize: 8, showLegend: false,
      valAxisMajorUnit: 0.1, valAxisLabelFormatCode: "0.0", showTitle: true, title: "Mertens: change vs full depth, by number of levels (20 MEFB pairs)",
      showCatAxisTitle: true, catAxisTitle: "pyramid levels", catAxisTitleFontSize: 12, catAxisTitleColor: "6B707B" }));
  bullets(s, [
    { text: `1 level (no pyramid): ${sgn(ab["mefb/depth-1"])} on MEFB, −0.668 on SICE. 4 levels: ${sgn(ab["mefb/depth-4"])}; 6 levels: ${sgn(ab["mefb/depth-6"])}.` },
    { text: `Removing cues: every change on MEFB stays within about ±0.002 (e.g. well-exposedness only ${sgn(ab["mefb/cues-e"], 4)}).` },
    { text: "Exponents in {0.5, 1, 2} for each cue: all within ±0.002." },
  ], { x: 0.6, y: 5.45, w: 5.6, h: 1.5, fontSize: 14, paraSpaceAfter: 4 });
  pic(s, P.cave1, 6.55, 1.45, 3.0, 4.0, { align: "t" });
  pic(s, P.caveFull, 9.7, 1.45, 3.0, 4.0, { align: "t" });
  const [cw, ch] = imgSize(P.cave1);
  const yb = 1.45 + 3.0 * ch / cw + 0.08;
  caption(s, `1 level  ·  ${f3(SCORE.cave.depth1)}`, 6.55, yb, 3.0, { align: "center", fontSize: 13, color: C.text1 });
  caption(s, `Full depth  ·  ${f3(SCORE.cave.full)}`, 9.7, yb, 3.0, { align: "center", fontSize: 13, color: C.text1 });
  text(s, "Cave, Mertens. With one level the weights act pixel by pixel: the bright cave mouth breaks into dark blotches wherever the dark exposure's weight wins.", { x: 6.55, y: yb + 0.45, w: 6.15, h: 0.8, fontSize: 14, color: C.accent5 });
}
{
  const s = content("Against the published numbers, and runtime");
  const rows = [
    ["Setting", "Published", "Ours", "Why they differ"],
    ["SPD-MEF paper, 21 static sequences", "Mertens 0.980 · SPD-MEF 0.982", "Same scenes as MEFB pairs: Mertens 0.976 · baseline 0.982 · robust 0.950", "They fuse 3–30 exposures; MEFB has 2"],
    ["MEFB benchmark, 100 pairs", "SPD-MEF 0.938", `robust ${f3(st.means.spd_robust.mean)} · baseline ${f3(st.means.spd_baseline.mean)} · Mertens ${f3(st.means.mertens.mean)}`, "MEFB ran the robust variant"],
    ["SICE paper, indoor scenes", "Mertens 0.931 · SPD-MEF 0.934", `Mertens ${f3(ex.common.mertens.five)} · baseline ${f3(ex.common.spd_baseline.five)}`, "We fuse 5 exposures at ≤ 1024 px, they 7–18 at full size"],
  ];
  s.addTable(rows.map((r, i) => r.map((c) => ({ text: c, options: { bold: i === 0, fontSize: 13, color: i === 0 ? HEX.white : HEX.ink, fill: { color: i === 0 ? HEX.navy : (i % 2 ? "FFFFFF" : HEX.panel) } } }))),
    { x: 0.6, y: 1.45, w: 12.1, colW: [2.9, 2.8, 3.9, 2.5], border: { type: "solid", pt: 0.5, color: "E1E3E7" }, rowH: 0.7, valign: "middle", margin: 0.08 });
  text(s, "Each gap has a concrete cause (variant, exposure count, resolution); the order of Mertens and SPD-MEF on static data never flips.", { x: 0.6, y: 4.45, w: 12.1, h: 0.5, fontSize: 15 });
  const r = (m) => rt[`sice_1024_${m}`].seconds;
  [["OpenCV MergeMertens", r("merge_mertens"), HEX.muted], ["Mertens (ours)", r("mertens"), HEX.mertens], ["SPD-MEF baseline", r("spd_baseline"), HEX.baseline], ["SPD-MEF robust", r("spd_robust"), HEX.robust]]
    .forEach(([t, v, col], i) => stat(s, 0.6 + i * 3.05, 5.15, 2.9, `${v.toFixed(2)} s`, t, col));
  caption(s, "Seconds per scene, 5 exposures at 1024 px, one thread (our Python code; OpenCV is optimised C++)", 0.6, 6.6, 12.1);
}
{
  const s = content("What we learnt");
  const items = [
    ["Motion needs a consistency test", "Patches alone do not remove ghosts. The test does: robust SPD-MEF wins all 20 moving scenes."],
    ["The test cannot tell motion from difference", "On static two-exposure pairs and shifted cameras it throws away good detail (loses 80 of 100 MEFB pairs)."],
    ["Align before you fuse", "A 4 px shift costs more than the choice of method. Registration recovers it; with moving people use SIFT, not ECC."],
    ["Exposures and depth beat clever weights", "2 → 3 exposures gains 0.14–0.17; pyramid depth is Mertens' key setting; the cues barely matter."],
    ["Static and aligned: the simple method is enough", "Mertens and the baseline are within 0.002 of each other on MEFB and SICE; Mertens has no patches to match."],
    ["Check a metric before trusting it", "MEF-SSIM prefers ghosted images. MEF-SSIMd agrees with people, but ignores colour and shares SPD-MEF's design."],
  ];
  items.forEach(([t, b], i) => card(s, 0.6 + (i % 2) * 6.15, 1.4 + Math.floor(i / 2) * 1.8, 5.95, 1.6, t, b, C.text2));
  text(s, "Limits: human scores exist only for the database's own images; camera motion was simulated; settings were changed one at a time.", { x: 0.6, y: 6.85 - 0.25, w: 12.1, h: 0.35, fontSize: 12, color: C.accent5 });
}
{
  const s = pres.addSlide({ masterName: "DIVIDER", sectionTitle: currentSection });
  s.addText("Thank you", { placeholder: "title" });
  s.addText("Questions", { placeholder: "kicker" });
}

// ================================================================= optional
divider("Optional", "Optional", "Extra analyses");
{
  const s = content("Sweeps: near-optimal defaults, one real trade-off", { optional: true });
  const q = (D.sweep_full && D.sweep_full.datasets) ? D.sweep_full : (D.sweep_quick || {});
  const thr = ((q.datasets || {}).mefb || {}).spd_robust;
  const thrD = ((q.datasets || {}).deghostingiqa || {}).spd_robust;
  const mefbT = (thr && thr.structureThres) || [], dynT = (thrD && thrD.structureThres) || [];
  if (mefbT.length && dynT.length) {
    const labels = mefbT.map((r) => String(r.value));
    s.addChart(pres.charts.LINE, [
      { name: "MEFB (static pairs)", labels, values: mefbT.map((r) => r.diff) },
      { name: "DeghostingIQA (moving)", labels, values: labels.map((l) => { const x = dynT.find((r) => String(r.value) === l); return x ? x.diff : null; }) },
    ], Object.assign({}, chartBase, { x: 0.6, y: 1.4, w: 6.4, h: 4.6, chartColors: [HEX.mertens, HEX.bad], lineSize: 2.5, lineDataSymbolSize: 8,
      valAxisLabelFormatCode: "0.000", showLegend: true, legendPos: "b", showTitle: true,
      title: "Robust SPD-MEF: change vs default (0.8), by structure threshold", showCatAxisTitle: true, catAxisTitle: "structure threshold", catAxisTitleFontSize: 12, catAxisTitleColor: "6B707B" }));
  }
  bullets(s, [
    "One setting at a time around the authors' defaults, with their MATLAB code: every Mertens and SPD-MEF parameter on 30 scenes, then the interesting ones on all 150.",
    "Most changes move the mean by less than ±0.003, often with intervals that include zero.",
    "Large effects: Mertens' pyramid depth and SPD-MEF's local-brightness width, and the defaults are already right.",
    "The structure threshold is a real trade-off: 0.5 instead of 0.8 improves 94 of 100 static pairs (+0.018) and worsens 18 of 20 moving scenes (−0.018).",
    "No single value is best for both: the threshold should depend on the scene.",
  ], { x: 7.3, y: 1.5, w: 5.4, h: 5.3, fontSize: 15 });
}
{
  const s = content("Can simple image statistics pick the setting per image?", { optional: true });
  const ad = (D.adaptive || {}).results || [];
  const a = ad.find((r) => r.param === "structureThres");
  if (a) {
    stat(s, 0.6, 1.5, 3.8, sgn(a.rule.mean_gain, 4), `held-out gain of the rule (95% CI ${sgn(a.rule.ci[0], 4)} to ${sgn(a.rule.ci[1], 4)})`, HEX.robust);
    stat(s, 4.6, 1.5, 3.8, sgn(a.best_fixed.mean_gain, 4), "best single fixed value instead (0.5)", HEX.mertens);
    stat(s, 8.6, 1.5, 3.8, sgn(a.oracle.mean_gain, 4), "ceiling: best value per scene, chosen with its own score", HEX.muted);
    const r = a.rule_on_all;
    text(s, r ? `Learned rule: if ${r.feature_label} < ${(+r.cut).toFixed(2)} use ${r.below}, otherwise ${r.above}.` : "", { x: 0.6, y: 3.3, w: 12.1, h: 0.5, fontSize: 18, bold: true, color: C.text2 });
    const bd = a.by_dataset || {};
    bullets(s, [
      { text: "Features: number of exposures, darkest and brightest mean brightness, their spread, and robust SPD-MEF's rejected share. A one-cut rule is fitted with each of the 150 scenes left out in turn and tested on it." },
      { text: `The rule keeps the static gain and leaves moving scenes alone (${sgn((bd.deghostingiqa || {}).rule)} on DeghostingIQA, against ${sgn((bd.deghostingiqa || {}).best_fixed)} for the fixed 0.5). It reaches ${Math.round(100 * a.rule.mean_gain / a.oracle.mean_gain)}% of the ceiling.` },
      { text: "Check outside MEFB: on 30 two-exposure SICE pairs it helps even more (+0.043, 28 of 30); on 20 moving scenes cut to two exposures it is a coin flip (−0.003, 8 of 20 worse)." },
      { text: "So: an analysis, not a new method. Use it only when the scene is known to be static; detecting motion needs a direct measure." },
    ], { x: 0.6, y: 3.95, w: 12.1, h: 2.95, fontSize: 15 });
  }
}

// pptxgenjs cannot write theme colours, so scheme colours would fall back to Office's
// stock palette: write THEME's colours, fonts and name into ppt/theme/theme1.xml.
async function applyTheme(file, theme) {
  const JSZip = require("jszip");
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  const name = Object.keys(zip.files).find((n) => /^ppt\/theme\/theme\d+\.xml$/.test(n));
  let xml = await zip.file(name).async("string");
  for (const [slot, hex] of Object.entries(theme.colors)) {
    const re = new RegExp(`<a:${slot}>[\\s\\S]*?</a:${slot}>`);
    xml = xml.replace(re, `<a:${slot}><a:srgbClr val="${hex}"/></a:${slot}>`);
  }
  xml = xml.replace(/(<a:majorFont>\s*<a:latin typeface=")[^"]*"/, `$1${theme.headFontFace}"`)
    .replace(/(<a:minorFont>\s*<a:latin typeface=")[^"]*"/, `$1${theme.bodyFontFace}"`)
    .replace(/<a:clrScheme name="[^"]*"/, `<a:clrScheme name="${theme.name}"`);
  zip.file(name, xml);
  fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  try { require("child_process").execSync(`zip -dq "${OUT}" '*/'`); } catch (e) { /* no folder entries */ }
  console.log("wrote " + OUT);
})();
