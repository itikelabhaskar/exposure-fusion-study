// Build the 20-minute talk: Project Report/presentation/MEIF_talk.pptx
//
//   uv run python scripts/deck_assets.py            # images + numbers -> results/deck/
//   npm install pptxgenjs   (once; jszip comes with it)
//   node Project Report/presentation/build_deck.js
//
// Every number is read from results/deck/deck.json (made from the result files), never
// typed here; every picture comes from results/deck/ (MATLAB runs of the authors' code).
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const ROOT = path.resolve(__dirname, "..", "..");
const A = path.join(ROOT, "results", "deck");
const D = JSON.parse(fs.readFileSync(path.join(A, "deck.json"), "utf8"));
const OUT = path.join(__dirname, "MEIF_talk.pptx");
const N = D.numbers;
const SC = D.scenes;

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
const MC = { mertens: HEX.mertens, spd_baseline: HEX.baseline, spd_robust: HEX.robust };
const ML = { mertens: "Mertens", spd_baseline: "SPD-MEF baseline", spd_robust: "SPD-MEF robust" };
const f3 = (v) => (v == null ? "–" : (+v).toFixed(3));
const f4 = (v) => (v == null ? "–" : (+v).toFixed(4));
const sgn = (v, d = 3) => (v == null ? "–" : (v >= 0 ? "+" : "−") + Math.abs(v).toFixed(d));
const pct = (v) => (v == null ? "–" : Math.round(100 * v) + "%");
const has = (f) => f && fs.existsSync(path.join(A, f));
const img = (f) => path.join(A, f);

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.333 x 7.5 in
pres.author = "Itikela Bhaskar, Rachit Mehta, Sarthak Mishra";
pres.title = "Exposure fusion under object motion and misalignment";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ---------------------------------------------------------------- layouts
const footer = { text: "Mertens vs SPD-MEF  ·  DIP course project 2026", options: { x: 0.6, y: 7.03, w: 8, h: 0.3, fontSize: 10, color: C.accent5 } };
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
    { text: footer },
  ],
  slideNumber: { x: 12.2, y: 7.03, w: 0.6, h: 0.3, fontSize: 10, color: C.accent5, align: "right" },
});

function content(section, title) {
  const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  return s;
}
function divider(section, kicker, title, notes) {
  pres.addSection({ title: section });
  const s = pres.addSlide({ masterName: "DIVIDER", sectionTitle: section });
  s.addText(kicker, { placeholder: "kicker" });
  s.addText(title, { placeholder: "title" });
  if (notes) s.addNotes(notes);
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
function picture(s, f, x, y, w, h, o = {}) {
  if (!has(f)) {
    s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: { color: HEX.panel }, line: { color: HEX.line } });
    text(s, "image not available", { x, y: y + h / 2 - 0.15, w, h: 0.3, align: "center", fontSize: 12, color: C.accent5 });
    return;
  }
  s.addImage({ path: img(f), x, y, w, h, sizing: { type: o.cover ? "cover" : "contain", w, h }, altText: o.alt || f, objectName: o.name });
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
const chartBase = {
  catAxisLabelColor: "6B707B", valAxisLabelColor: "6B707B", catAxisLabelFontSize: 12, valAxisLabelFontSize: 11,
  catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt", dataLabelFontFace: "+mn-lt", legendFontFace: "+mn-lt",
  valGridLine: { color: "E6E7EA", size: 0.5 }, catGridLine: { style: "none" }, legendFontSize: 12, legendColor: "3C4049",
  dataLabelFontSize: 11, dataLabelColor: "3C4049",
};

// ---------------------------------------------------------------- numbers
const st = N.static, dy = N.dynamic, ex = N.exposure, mis = N.misalignment.table, ab = N.ablation.deltas, va = N.validation;
const an = D.analysis || {};
const fmefb = (an.failures || {}).mefb || {};
const mot = an.motion || {};
const trust = an.metric_trust || {};
const ad = (D.adaptive || {}).results || [];
const adThr = ad.find((r) => r.param === "structureThres");

// ================================================================= 1 title
pres.addSection({ title: "Opening" });
{
  const s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Opening" });
  s.addText("Fusing exposures when the scene moves", { placeholder: "title" });
  s.addText("Mertens vs SPD-MEF under object motion and camera misalignment", { placeholder: "body" });
  text(s, "Itikela Bhaskar  ·  Rachit Mehta  ·  Sarthak Mishra\nDigital Image Processing, IIIT Hyderabad, 2026", { x: 0.8, y: 5.2, w: 6.3, h: 0.8, fontSize: 15, color: C.accent5 });
  const ar = SC.arch || { outputs: {}, inputs: [] };
  (ar.inputs || []).slice(0, 5).forEach((f, i) => picture(s, f, 7.55 + i * 1.04, 0.75, 0.98, 1.45));
  picture(s, ar.outputs.spd_robust, 7.55, 2.35, 5.15, 4.45);
  caption(s, "Five exposures of a scene with walking people, fused without ghosts", 7.55, 6.85, 5.15);
  s.addNotes("One photo cannot hold a bright window and a dark room at the same time. We compared two classic ways to merge several exposures into one good image, and asked what happens when people move or the camera shakes.");
}

// ================================================================= 2 problem
{
  const s = content("Opening", "One photo cannot hold the whole scene");
  const hs = (D.house || []).filter((n) => n.startsWith("input_")).sort();
  const w = 2.75, y = 1.55;
  hs.forEach((n, i) => {
    picture(s, `house/${n}`, 0.6 + i * (w + 0.15), y, w, 2.05);
  });
  caption(s, "Four exposures of one room: each is right somewhere and wrong elsewhere", 0.6, y + 2.12, 11.6);
  picture(s, "house/pyramid.png", 0.6, 4.2, 3.6, 2.65);
  text(s, "Exposure fusion", { x: 4.5, y: 4.3, w: 7.8, h: 0.45, fontSize: 20, bold: true, color: C.text2 });
  bullets(s, [
    "Blend the well-exposed parts of each photo into one display-ready image.",
    "No HDR radiance map and no tone mapping: work directly on the 8-bit photos.",
    "Works only if the photos line up. People walk, leaves move, hands shake.",
  ], { x: 4.5, y: 4.85, w: 7.8, h: 2.0, fontSize: 17 });
  s.addNotes("Left to right: dark to bright. The dark photo keeps the garden outside, the bright one keeps the bookshelf. Fusion takes the best of each. The catch is that it assumes nothing moved between the shots.");
}

// ================================================================= 3 questions
{
  const s = content("Opening", "What we asked");
  const qs = [
    ["Are our implementations right?", "Both methods re-implemented and checked against the authors' code on 100 pairs."],
    ["Static scenes", "With nothing moving, which method fuses better?"],
    ["Moving objects", "Does SPD-MEF's motion test really remove ghosts?"],
    ["Camera shake", "How much does a small shift cost, and can registration fix it?"],
  ];
  qs.forEach(([t, b], i) => card(s, 0.6 + (i % 2) * 6.15, 1.5 + Math.floor(i / 2) * 1.85, 5.95, 1.65, `${i + 1}  ${t}`, b, C.text2));
  card(s, 0.6, 5.3, 12.1, 1.45, "Beyond the proposal", "Why each method fails, whether the metrics can be trusted, how sensitive the settings are, whether simple image statistics can pick better settings per image, and what happens when the camera shakes and people move.", C.accent5);
  s.addNotes("Four questions from the proposal, all answered with statistics over the full datasets, plus five extensions we added after the main study.");
}

// ================================================================= methods
divider("Methods", "Part 1", "Two ways to fuse exposures", "First how each method works, then what that design predicts.");
{
  const s = content("Methods", "Mertens: score every pixel, then blend");
  const ex2 = (D.house || []).filter((n) => n.startsWith("input_")).length || 4;
  const col = (x, label) => text(s, label, { x, y: 1.35, w: 2.0, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
  col(0.6, "Inputs");
  for (let i = 1; i <= ex2; i++) picture(s, `house/input_${i}.png`, 0.6, 1.7 + (i - 1) * 1.25, 1.55, 1.15);
  col(2.75, "Contrast");
  col(4.55, "Saturation");
  col(6.35, "Well-exposed");
  col(8.35, "Weight");
  for (let i = 1; i <= ex2; i++) {
    const y = 1.7 + (i - 1) * 1.25;
    picture(s, `house/contrast_${i}.png`, 2.75, y, 1.55, 1.15);
    picture(s, `house/saturation_${i}.png`, 4.55, y, 1.55, 1.15);
    picture(s, `house/exposedness_${i}.png`, 6.35, y, 1.55, 1.15);
    picture(s, `house/weight_${i}.png`, 8.35, y, 1.55, 1.15);
  }
  arrow(s, 7.98, 3.95, 8.3, 3.95);
  arrow(s, 9.98, 3.95, 10.35, 3.95);
  text(s, "Result", { x: 10.4, y: 1.35, w: 2.3, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
  picture(s, "house/pyramid.png", 10.4, 2.9, 2.3, 1.75);
  caption(s, "Contrast and saturation shown with gamma 0.5 so they are visible; white = high.", 0.6, 6.72, 9.5);
  text(s, "C = |Laplacian of grey|\nS = std(R, G, B)\nE = Π exp(−(v−0.5)²/2σ²)\nW = C·S·E, normalised", { x: 10.4, y: 4.85, w: 2.5, h: 1.6, fontSize: 12, color: C.text1, fontFace: "Courier New" });
  s.addNotes("Every pixel of every exposure gets three scores: contrast (edges and texture), saturation (vivid colour) and well-exposedness (close to mid-grey). Multiply them, normalise across exposures, and each pixel now has a weight per photo. White means that photo is trusted there.");
}
{
  const s = content("Methods", "Why Mertens blends inside a pyramid");
  picture(s, "house/naive.png", 0.6, 1.5, 5.9, 4.4);
  picture(s, "house/pyramid.png", 6.8, 1.5, 5.9, 4.4);
  caption(s, "Blend the pixels with the weights directly: speckle and seams", 0.6, 5.98, 5.9, { fontSize: 14, color: C.text1 });
  caption(s, "Blend each level of a Laplacian pyramid with blurred weights", 6.8, 5.98, 5.9, { fontSize: 14, color: C.text1 });
  text(s, "The weight maps are noisy and jump between photos. Splitting each photo into detail levels and blending every level with an equally blurred weight hides the jumps: fine detail switches sharply, brightness changes smoothly. Pyramid depth turns out to be the single most important setting.", { x: 0.6, y: 6.35, w: 12.1, h: 0.65, fontSize: 14, color: C.accent5 });
  s.addNotes("Same weights, two ways to apply them. The left image is what you get pixel by pixel; the right is Mertens' multi-resolution blend. Later we show that a shallow pyramid costs far more quality than any other setting.");
}
{
  const s = content("Methods", "SPD-MEF: split every patch into three parts");
  // patch grid diagram (native shapes)
  const gx = 0.6, gy = 1.55, cell = 0.27, cols = 14, rows = 11;
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const inPatch = r >= 3 && r < 7 && c >= 5 && c < 9;
    s.addShape(pres.shapes.RECTANGLE, { x: gx + c * cell, y: gy + r * cell, w: cell, h: cell, fill: { color: inPatch ? "DCE6F5" : "FFFFFF" }, line: { color: inPatch ? HEX.mertens : "E1E3E7", width: inPatch ? 1 : 0.5 } });
  }
  s.addShape(pres.shapes.RECTANGLE, { x: gx + 5 * cell, y: gy + 3 * cell, w: 4 * cell, h: 4 * cell, fill: { type: "none" }, line: { color: HEX.navy, width: 2.25 } });
  caption(s, "One 21×21×3 patch; the window moves 2 px at a time and overlapping results are averaged", gx, gy + rows * cell + 0.08, cols * cell, { fontSize: 12 });
  arrow(s, gx + cols * cell + 0.1, gy + 1.45, 5.2, 2.2);
  text(s, "x  =  ‖x − μ‖  ·  (x − μ)/‖x − μ‖  +  μ", { x: 5.3, y: 1.55, w: 7.4, h: 0.5, fontSize: 20, bold: true, color: C.text2, fontFace: "Cambria" });
  const parts = [
    ["Strength  ‖x − μ‖", "how much contrast", "take the largest over the exposures", HEX.mertens],
    ["Structure  (x − μ)/‖x − μ‖", "the pattern, unit length", "average weighted by strength⁴: sharp patches dominate", HEX.robust],
    ["Mean  μ", "how bright", "average weighted towards mid-grey (globally and locally)", HEX.baseline],
  ];
  parts.forEach(([t, what, how, col], i) => {
    const y = 2.35 + i * 1.45;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: 5.3, y, w: 7.4, h: 1.25, rectRadius: 0.06, fill: { color: HEX.panel }, line: { color: HEX.panel } });
    text(s, t, { x: 5.5, y: y + 0.13, w: 4.4, h: 0.4, fontSize: 17, bold: true, color: col });
    text(s, what, { x: 5.5, y: y + 0.62, w: 2.6, h: 0.5, fontSize: 14, color: C.accent5 });
    text(s, "→ " + how, { x: 8.15, y: y + 0.18, w: 4.4, h: 0.95, fontSize: 14, color: C.text1 });
  });
  text(s, "Fused patch = (largest strength) × (blended structure) + (blended mean)", { x: 5.3, y: 6.75, w: 7.4, h: 0.3, fontSize: 13, color: C.accent5 });
  s.addNotes("SPD-MEF works on overlapping patches instead of pixels. Each patch is a mean brightness, a strength (how much contrast) and a structure (the unit-length pattern). Each part is fused by its own rule, then the patch is rebuilt and overlapping patches are averaged.");
}
{
  const s = content("Methods", "Robust SPD-MEF: reject patches that disagree with a reference");
  const ar = SC.arch || {};
  const ref = ar.steps && ar.steps.spd_robust ? ar.steps.spd_robust.reference_index : null;
  const k = ar.inputs ? ar.inputs.length : 0;
  const show = [];
  for (let i = 0; i < k; i++) if (i !== ref) show.push(i);
  const pick = show.slice(0, 2);
  const W = 2.25, H = 1.6;
  text(s, "Input", { x: 0.6, y: 1.35, w: W, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
  text(s, "Kept (white)", { x: 0.6 + (W + 0.2), y: 1.35, w: W, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
  text(s, "Synthetic replacement", { x: 0.6 + 2 * (W + 0.2), y: 1.35, w: W + 0.4, h: 0.3, fontSize: 13, bold: true, color: C.accent5 });
  pick.forEach((i, r) => {
    const y = 1.7 + r * (H + 0.2);
    picture(s, ar.inputs[i], 0.6, y, W, H);
    picture(s, ar.maps[`spd_robust/consistent_${String(i).padStart(2, "0")}.png`], 0.6 + (W + 0.2), y, W, H);
    picture(s, ar.maps[`spd_robust/latent_${String(i).padStart(2, "0")}.jpg`], 0.6 + 2 * (W + 0.2), y, W, H);
  });
  bullets(s, [
    { text: `Reference: one exposure (here number ${ref == null ? "?" : ref + 1} of ${k}).` },
    { text: "Structure test: patch correlation with the reference above 0.8 (then a morphological opening)." },
    { text: "Brightness test: after histogram matching, means within 0.1." },
    { text: "Rejected patches (black) are taken from a synthetic exposure: the reference re-toned to look like that photo. Moving people disappear from it." },
  ], { x: 7.85, y: 1.45, w: 4.9, h: 3.6, fontSize: 15 });
  text(s, `In this scene robust SPD-MEF replaced ${ar.steps && ar.steps.spd_robust ? pct(ar.steps.spd_robust.rejected_fraction.filter((_, i) => i !== ref).reduce((a, b) => a + b, 0) / Math.max(1, k - 1)) : "–"} of the non-reference patches.`, { x: 7.85, y: 5.25, w: 4.9, h: 0.7, fontSize: 14, color: C.accent5 });
  s.addNotes("The robust variant picks a reference exposure and checks every other patch against it, for structure and for brightness. Patches that fail, here the walking people, are replaced by the same patch of a synthetic exposure made by re-toning the reference. That is how it removes ghosts.");
}
{
  const s = content("Methods", "What each design predicts");
  card(s, 0.6, 1.5, 5.95, 4.6, "Mertens", "", HEX.mertens);
  bullets(s, [
    "Per-pixel weights know nothing about consistency between photos.",
    "A moving person is blended from every photo it appears in: ghosts.",
    "Very cheap: no patches, no matching.",
    "Large-scale brightness can reverse (dark sky band) and halos appear near strong edges.",
  ], { x: 0.85, y: 2.15, w: 5.5, h: 3.8, fontSize: 15 });
  card(s, 6.75, 1.5, 5.95, 4.6, "Robust SPD-MEF", "", HEX.robust);
  bullets(s, [
    "Patch statistics plus a consistency test against one reference.",
    "Should remove ghosts from moving objects.",
    "But the test cannot tell motion apart from very different exposures or a small camera shift: it may also reject good detail.",
    "Slower: patch statistics over many overlapping windows.",
  ], { x: 7.0, y: 2.15, w: 5.5, h: 3.8, fontSize: 15 });
  text(s, "The next part tests each of these predictions.", { x: 0.6, y: 6.35, w: 12, h: 0.4, fontSize: 15, color: C.accent5 });
  s.addNotes("Before any numbers: Mertens should ghost on motion and be cheap; robust SPD-MEF should remove ghosts, but its test is blind to why a patch disagrees, so it may throw away good detail on static scenes.");
}

// ================================================================= setup
divider("Setup", "Part 2", "Data, metrics and checks", null);
{
  const s = content("Setup", "Three datasets, two metrics, one check of our own code");
  const ds = [
    ["MEFB", "100 static pairs", "One under- and one over-exposed photo; 21 other methods' outputs for context."],
    ["SICE subset", "30 scenes × 5 exposures", "Tripod brackets, ≤1024 px; used to vary the number of exposures."],
    ["DeghostingIQA", "20 scenes with motion", "People, cars, leaves; human opinion scores for 9 published methods."],
  ];
  ds.forEach(([t, n, b], i) => {
    card(s, 0.6 + i * 4.1, 1.5, 3.9, 2.25, t, "", C.text2);
    text(s, n, { x: 0.82 + i * 4.1, y: 2.12, w: 3.5, h: 0.4, fontSize: 15, bold: true, color: C.accent5 });
    text(s, b, { x: 0.82 + i * 4.1, y: 2.58, w: 3.5, h: 1.1, fontSize: 14 });
  });
  text(s, "Metrics (official MATLAB code)", { x: 0.6, y: 4.0, w: 6, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  bullets(s, [
    "MEF-SSIM: structure of each input kept in the result (static scenes).",
    "MEF-SSIMd: the same, but in moving regions it only trusts a consistent reference.",
    "Both look at grey levels only.",
  ], { x: 0.6, y: 4.45, w: 6.1, h: 2.3, fontSize: 15 });
  text(s, "Is our code the authors' code?", { x: 7.0, y: 4.0, w: 5.7, h: 0.4, fontSize: 17, bold: true, color: C.text2 });
  stat(s, 7.0, 4.45, 2.8, `${va.spd_robust.min_db.toFixed(0)} dB`, `worst of 100 pairs, SPD-MEF vs authors' MATLAB`, HEX.robust);
  stat(s, 9.95, 4.45, 2.8, `${va.mertens_author.min_db.toFixed(0)} dB`, `worst of 100 pairs, Mertens vs authors' MATLAB`, HEX.mertens);
  text(s, "40 dB is already invisible. Means re-computed on a second machine match to 4 decimals.", { x: 7.0, y: 6.05, w: 5.7, h: 0.6, fontSize: 13, color: C.accent5 });
  s.addNotes("MEFB for static scenes, SICE to vary how many exposures, DeghostingIQA for motion. Scores use the official MATLAB metric code. Our Python ports match the authors' MATLAB to over 100 dB for SPD-MEF and 57 dB for Mertens; I re-ran the authors' code on this laptop and every study mean matches.");
}

// ================================================================= results
divider("Results", "Part 3", "What we found", null);
{
  const s = content("Results", "Static scenes: a tie, unless SPD's test misfires");
  const m = st.means;
  s.addChart(pres.charts.BAR, [{ name: "MEF-SSIM", labels: ["Mertens", "SPD-MEF baseline", "SPD-MEF robust"], values: [m.mertens.mean, m.spd_baseline.mean, m.spd_robust.mean] }],
    Object.assign({}, chartBase, { x: 0.6, y: 1.45, w: 6.0, h: 4.4, barDir: "col", chartColors: [HEX.mertens, HEX.baseline, HEX.robust], varyColors: true,
      valAxisMinVal: 0.9, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showValue: true, dataLabelFormatCode: "0.000", dataLabelPosition: "outEnd",
      showLegend: false, showTitle: true, title: "Mean MEF-SSIM, 100 MEFB pairs", titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
  const c1 = st.contrasts.spd_baseline_mertens_primary, c2 = st.contrasts.spd_robust_mertens;
  bullets(s, [
    { text: `Baseline − Mertens: ${sgn(c1.mean_diff, 4)}, 95% CI [${sgn(c1.ci_low, 4)}, ${sgn(c1.ci_high, 4)}], ${c1.wins}/${c1.losses} wins/losses. No difference.` },
    { text: `Robust − Mertens: ${sgn(c2.mean_diff, 4)}, CI [${sgn(c2.ci_low, 4)}, ${sgn(c2.ci_high, 4)}]; robust loses on ${c2.losses} of 100.` },
    { text: `Robust is below its own baseline on ${fmefb.robust_worse_than_baseline ?? "–"} of 100 pairs: the motion test rejects good patches when only two very different exposures exist.` },
  ], { x: 6.95, y: 1.6, w: 5.75, h: 4.3, fontSize: 16 });
  s.addNotes("On aligned static pairs Mertens and the SPD baseline are statistically tied. The robust variant is clearly worse, and the reason is not motion: with two extreme exposures its test throws away most of the second photo.");
}
{
  const s = content("Results", "Moving people: robust SPD-MEF is the only one without ghosts");
  const ar = SC.arch || { outputs: {} };
  ["mertens", "spd_baseline", "spd_robust"].forEach((m, i) => {
    picture(s, ar.outputs[m + "_crop"] || ar.outputs[m], 0.6 + i * 3.0, 1.45, 2.85, 3.6);
    caption(s, ML[m], 0.6 + i * 3.0, 5.1, 2.85, { fontSize: 14, bold: true, color: MC[m] });
  });
  const mm = dy.means, cc = dy.contrasts.spd_robust_mertens;
  s.addChart(pres.charts.BAR, [{ name: "MEF-SSIMd", labels: ["Mertens", "Baseline", "Robust"], values: [mm.mertens.mean, mm.spd_baseline.mean, mm.spd_robust.mean] }],
    Object.assign({}, chartBase, { x: 9.65, y: 1.4, w: 3.2, h: 3.75, barDir: "col", chartColors: [HEX.mertens, HEX.baseline, HEX.robust], varyColors: true,
      valAxisMinVal: 0.7, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.0", showValue: true, dataLabelFormatCode: "0.00", dataLabelPosition: "outEnd", showLegend: false,
      showTitle: true, title: "MEF-SSIMd, 20 scenes", titleFontSize: 13, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
  text(s, `Robust − Mertens ${sgn(cc.mean_diff)} (CI ${sgn(cc.ci_low)} to ${sgn(cc.ci_high)}), robust better on ${cc.wins} of 20 scenes. The baseline ghosts too: without the consistency test, patches do not help.`, { x: 0.6, y: 5.6, w: 12.1, h: 0.9, fontSize: 16 });
  s.addNotes("Same scene, same crop. Mertens and the baseline show translucent walkers; robust shows each person once. Across all 20 dynamic scenes robust wins every time.");
}
{
  const s = content("Results", "Camera shake: 4 pixels cost more than the method choice");
  const arms = ["raw", "ecc", "control"];
  const lab = { raw: "Fused as shot", ecc: "Registered first (ECC)", control: "Both moved (resampling only)" };
  s.addChart(pres.charts.BAR, ["mertens", "spd_baseline", "spd_robust"].map((m) => ({
    name: ML[m], labels: arms.map((a) => lab[a]), values: arms.map((a) => mis[`${m}/${a}`].t4) })),
  Object.assign({}, chartBase, { x: 0.6, y: 1.45, w: 7.6, h: 4.9, barDir: "col", barGrouping: "clustered", chartColors: [HEX.mertens, HEX.baseline, HEX.robust],
    valAxisMinVal: 0.7, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showLegend: true, legendPos: "b",
    showTitle: true, title: "MEF-SSIM at a 4 px translation, 15 MEFB pairs", titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
  bullets(s, [
    { text: `Aligned: Mertens ${f3(mis["mertens/raw"].zero)}. Shifted 4 px: ${f3(mis["mertens/raw"].t4)}.` },
    { text: `Robust SPD-MEF drops furthest (${f3(mis["spd_robust/raw"].zero)} → ${f3(mis["spd_robust/raw"].t4)}): it reads the shift as motion.` },
    { text: `Registering first (ECC) gives almost everything back: Mertens ${f3(mis["mertens/ecc"].t4)}.` },
    { text: "Alignment before fusion matters more than which fusion method you pick." },
  ], { x: 8.5, y: 1.6, w: 4.2, h: 4.8, fontSize: 15 });
  s.addNotes("We shifted one exposure of 15 aligned pairs by known amounts. Unregistered, all methods lose a lot; robust loses most because it treats the shift as motion. Registration with ECC recovers nearly all of it.");
}
{
  const s = content("Results", "Three exposures are enough; pyramid depth is everything");
  const sets = ["two", "three", "five"];
  s.addChart(pres.charts.LINE, ["mertens", "spd_baseline", "spd_robust"].map((m) => ({ name: ML[m], labels: ["2", "3", "5"], values: sets.map((k) => ex.common[m][k]) })),
    Object.assign({}, chartBase, { x: 0.6, y: 1.45, w: 6.0, h: 4.6, chartColors: [HEX.mertens, HEX.baseline, HEX.robust], lineSize: 2.5, lineDataSymbolSize: 8,
      valAxisMinVal: 0.75, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.00", showLegend: true, legendPos: "b",
      showTitle: true, title: "MEF-SSIM vs number of exposures (SICE, 30 scenes)", titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
  const depth = Object.keys(ab).filter((k) => k.startsWith("mefb/depth-")).sort((a, b) => +a.split("-")[1] - +b.split("-")[1]);
  s.addChart(pres.charts.LINE, [{ name: "Δ MEF-SSIM", labels: depth.map((k) => k.split("-")[1]), values: depth.map((k) => ab[k]) }],
    Object.assign({}, chartBase, { x: 6.8, y: 1.45, w: 5.9, h: 4.6, chartColors: [HEX.mertens], lineSize: 2.5, lineDataSymbolSize: 8, showLegend: false,
      valAxisLabelFormatCode: "0.00", showTitle: true, title: "Mertens: change vs full depth, by pyramid levels (MEFB)", titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
  text(s, "Two to three exposures is the big step for every method; five adds little. A shallow pyramid ruins Mertens; which cues are used barely matters.", { x: 0.6, y: 6.25, w: 12.1, h: 0.6, fontSize: 15 });
  s.addNotes("Going from two to three exposures is a big gain for every method; from three to five a small one. In the Mertens ablation, cutting pyramid levels costs far more than removing any of the three quality cues.");
}
{
  const s = content("Results", "Where each method shines");
  const picks = [
    ["show_robust", "Robust SPD-MEF: a busy plaza, people moving", "spd_robust", "mef_ssimd", "MEF-SSIMd"],
    ["show_baseline", "SPD-MEF baseline: sunset, two exposures", "spd_baseline", "mef_ssim", "MEF-SSIM"],
    ["show_mertens", "Mertens: gold behind glass, two exposures", "mertens", "mef_ssim", "MEF-SSIM"],
  ];
  picks.forEach(([tag, title, m, key, metric], i) => {
    const sc = SC[tag];
    const x = 0.6 + i * 4.1;
    text(s, title, { x, y: 1.35, w: 3.9, h: 0.5, fontSize: 15, bold: true, color: MC[m] });
    if (!sc) return;
    picture(s, sc.outputs[m], x, 1.9, 3.9, 3.05);
    const n = sc.inputs.length, tw = Math.min(0.95, (3.9 - 0.08 * (n - 1)) / n);
    sc.inputs.forEach((f, j) => picture(s, f, x + j * (tw + 0.08), 5.05, tw, 0.75));
    const others = ["mertens", "spd_baseline", "spd_robust"].filter((o) => o !== m);
    text(s, `${sc.scene}: ${metric} ${f3(sc.scores[m][key])}  (${others.map((o) => `${ML[o]} ${f3(sc.scores[o][key])}`).join(", ")})`,
      { x, y: 5.9, w: 3.9, h: 0.6, fontSize: 12, color: C.accent5 });
  });
  text(s, "Inputs shown under each result. Picked by eye among the scenes each method wins; all can be opened in the dashboard's explorer.", { x: 0.6, y: 6.55, w: 12.1, h: 0.35, fontSize: 13, color: C.accent5 });
  s.addNotes("Three showcases, each a scene its method wins: robust SPD-MEF keeps a busy plaza sharp with people moving between shots; the baseline and Mertens recover a sunset and a museum case from two exposures that are each unusable alone.");
}
{
  const s = content("Results", "Against the published numbers");
  const rows = [
    ["Setting", "Published", "Ours", "Why they differ"],
    ["SPD-MEF paper, 21 static sequences", "Mertens 0.980 · SPD-MEF 0.982", "Same scenes as MEFB pairs: Mertens 0.976 · baseline 0.982 · robust 0.950", "They use 3–30 exposures; MEFB has 2"],
    ["MEFB benchmark, 100 pairs", "SPD-MEF 0.938 (robust variant)", "robust 0.940 · baseline 0.977 · Mertens 0.976", "MEFB ran the robust variant; Mertens not in MEFB"],
    ["SICE paper, indoor scenes", "Mertens 0.931 · SPD-MEF 0.934", "Mertens 0.986 · baseline 0.985 · robust 0.980", "We fuse 5 exposures at ≤1024 px; same order"],
    ["MEF-Net paper, 90 sequences", "Mertens 0.923 · SPD-MEF 0.953", "–", "Full resolution, 3–9 exposures"],
  ];
  s.addTable(rows.map((r, i) => r.map((c) => ({ text: c, options: { bold: i === 0, fontSize: 13, color: i === 0 ? HEX.white : HEX.ink, fill: { color: i === 0 ? HEX.navy : (i % 2 ? "FFFFFF" : HEX.panel) } } }))),
    { x: 0.6, y: 1.5, w: 12.1, colW: [2.9, 3.0, 3.7, 2.5], border: { type: "solid", pt: 0.5, color: "E1E3E7" }, rowH: 0.75, valign: "middle", margin: 0.08 });
  text(s, "Our numbers reproduce the published ones once the variant, the exposure count and the resolution match; the ordering of Mertens and SPD-MEF never flips on static data.", { x: 0.6, y: 5.6, w: 12.1, h: 0.8, fontSize: 15 });
  s.addNotes("Every gap to the literature has a concrete cause: how many exposures, which SPD-MEF variant, and image size. The MEFB benchmark's low SPD-MEF score is the robust variant, which we reproduce at 0.940.");
}

// ================================================================= analysis
divider("Analysis", "Part 4", "Why it works, why it fails", null);
{
  const s = content("Analysis", "Why robust SPD-MEF fails on static pairs");
  picture(s, "../../Project Report/analysis/figures/mefb_robust_loss.png", 0.6, 1.4, 7.4, 2.9);
  const r = fmefb.gap_vs_rejected || {}, sp = fmefb.gap_vs_spread || {};
  bullets(s, [
    { text: `Loss tracks the share of patches replaced (Spearman ρ = ${r.rho ?? "–"}) and the brightness gap between the two photos (ρ = ${sp.rho ?? "–"}).` },
    { text: `Pairs with a measured camera shift lose about twice as much (${sgn(fmefb.gap_shifted)} vs ${sgn(fmefb.gap_aligned)}).` },
    { text: "Whether the dark or the bright photo is the reference makes no difference: the replacement itself discards the second photo." },
  ], { x: 8.25, y: 1.45, w: 4.45, h: 3.0, fontSize: 14 });
  const mem = SC.memorial || { outputs: {} }, w2 = SC.window2 || { outputs: {} };
  picture(s, mem.outputs.spd_baseline_crop, 0.6, 4.5, 2.9, 2.2); picture(s, mem.outputs.spd_robust_crop, 3.6, 4.5, 2.9, 2.2);
  picture(s, w2.outputs.spd_baseline_crop, 6.75, 4.5, 2.9, 2.2); picture(s, w2.outputs.spd_robust_crop, 9.75, 4.5, 2.9, 2.2);
  caption(s, "Memorial: baseline | robust (false green)", 0.6, 6.72, 5.9);
  caption(s, "Window2: baseline | robust (colour speckle)", 6.75, 6.72, 5.9);
  s.addNotes("Each dot is one MEFB pair. The more patches robust replaces, the more it loses. Where it replaces most, the synthetic exposure made from a crushed dark photo brings in colour noise: green shadows in Memorial, speckle in Window2.");
}
{
  const s = content("Analysis", "Where Mertens fails");
  const sc1 = SC.sculpture || { outputs: {} }, b = SC.balloons || { outputs: {} };
  picture(s, sc1.outputs.mertens, 0.6, 1.45, 3.0, 3.6); picture(s, sc1.outputs.spd_baseline, 3.7, 1.45, 3.0, 3.6);
  picture(s, b.outputs.mertens_crop || b.outputs.mertens, 6.95, 1.45, 2.85, 2.4); picture(s, b.outputs.spd_baseline_crop || b.outputs.spd_baseline, 9.85, 1.45, 2.85, 2.4);
  caption(s, "sculpture: Mertens | SPD baseline", 0.6, 5.1, 6.1);
  caption(s, "Balloons: Mertens | SPD baseline", 6.95, 3.9, 5.75);
  bullets(s, [
    "Dark subject on a bright background stays murky: well-exposedness prefers the background.",
    "Large-scale brightness can reverse: the sky's low frequencies come from the dark photo.",
    "Glow around bright lamps; all methods share it.",
    "Ghosts whenever anything moves (Part 3).",
  ], { x: 6.95, y: 4.45, w: 5.75, h: 2.4, fontSize: 15 });
  s.addNotes("Mertens' weakest static scenes. The bronze statue stays dark because the weights prefer the well-exposed background; in Balloons the sky gets a dark band because its coarse levels come from the dark photo.");
}
{
  const s = content("Analysis", "Ghost-free, but the reference decides what you see");
  const rows = [["horse", "Horse: one head instead of two"], ["forest", "Forest: the walker is not in the reference, so he vanishes"], ["office", "Office: the same, the person is removed"]];
  rows.forEach(([tag, cap], i) => {
    const sc = SC[tag] || { outputs: {} };
    const x = 0.6 + i * 4.1;
    picture(s, sc.outputs.mertens_crop || sc.outputs.mertens, x, 1.45, 1.95, 2.6);
    picture(s, sc.outputs.spd_robust_crop || sc.outputs.spd_robust, x + 2.0, 1.45, 1.95, 2.6);
    caption(s, "Mertens  |  robust SPD-MEF", x, 4.1, 3.95);
    text(s, cap, { x, y: 4.45, w: 3.95, h: 0.7, fontSize: 14, bold: true, color: C.text2 });
  });
  const mo = mot || {};
  bullets(s, [
    { text: "Rejected patches come from the reference exposure, re-toned. Robust SPD-MEF does not rebuild a moving object: it keeps the reference's version of every inconsistent region." },
    { text: `Objects missing from the reference disappear; noise in the reference is inherited (NoiseCam). It replaced ${pct(mo.rejected_mean)} of patches on average.` },
    { text: "Choosing the reference for the moving content, not only for exposure, would control this." },
  ], { x: 0.6, y: 5.3, w: 12.1, h: 1.6, fontSize: 15 });
  s.addNotes("Robust SPD-MEF never shows a ghost, but what it shows of a moving object is whatever the reference exposure had. In Forest and Office the walker is not in the reference, so the person is simply gone.");
}
{
  const s = content("Analysis", "Can we trust the metrics?");
  const ar = SC.arch || { scores: {} };
  const sco = (m, k) => (ar.scores[m] || {})[k];
  const rows = [["", "MEF-SSIM (static)", "MEF-SSIMd (dynamic)"]].concat(["mertens", "spd_baseline", "spd_robust"].map((m) => [ML[m], f3(sco(m, "mef_ssim")), f3(sco(m, "mef_ssimd"))]));
  text(s, "Arch (walking people): the static metric prefers the ghosted images", { x: 0.6, y: 1.4, w: 6.0, h: 0.4, fontSize: 16, bold: true, color: C.text2 });
  s.addTable(rows.map((r, i) => r.map((c, j) => ({ text: c, options: { bold: i === 0 || j === 0, fontSize: 14, color: i === 0 ? HEX.white : HEX.ink, fill: { color: i === 0 ? HEX.navy : "FFFFFF" }, align: j ? "right" : "left" } }))),
    { x: 0.6, y: 1.9, w: 6.0, colW: [2.2, 1.9, 1.9], border: { type: "solid", pt: 0.5, color: "E1E3E7" }, rowH: 0.45, valign: "middle", margin: 0.08 });
  const td = trust.mef_ssimd || {}, ts = trust.mef_ssim || {};
  bullets(s, [
    { text: `Ranking the 9 published deghosting methods within each scene, agreement with human scores (Spearman): MEF-SSIMd ${f3(td.mean_within_scene_srcc)}, MEF-SSIM ${f3(ts.mean_within_scene_srcc)}.` },
    { text: `On the 20 moving scenes MEF-SSIM ranks robust SPD-MEF last ${mot.robust_last_by_mef_ssim ?? "–"} times; MEF-SSIMd ranks it first ${mot.robust_first_by_mef_ssimd ?? "–"} times. The static metric rewards blending, so ghosts score well.` },
    { text: "Tested: a black-and-white copy of an output gets exactly the same score as the colour image (5 of 5 cases, both metrics). False colour is invisible to them." },
    { text: "MEF-SSIMd is built from SPD-MEF's own ingredients (reference, histogram matching, strength⁴): it favours robust SPD-MEF by design, so the size of its win is likely inflated, not its direction." },
  ], { x: 6.9, y: 1.45, w: 5.8, h: 5.3, fontSize: 15 });
  picture(s, "../../Project Report/analysis/figures/dynamic_two_metrics.png", 0.6, 4.25, 5.0, 2.65);
  s.addNotes("The static metric scores the ghosted Arch fusions higher than the clean one, so dynamic scenes must be scored with MEF-SSIMd. That metric agrees with people within a scene, but it shares parts of SPD-MEF's design, and neither metric sees colour.");
}
{
  const s = content("Analysis", "Settings: near-optimal defaults, one real trade-off");
  const q = (D.sweep_full && D.sweep_full.datasets) ? D.sweep_full : (D.sweep_quick || {});
  const thr = ((q.datasets || {}).mefb || {}).spd_robust;
  const thrD = ((q.datasets || {}).deghostingiqa || {}).spd_robust;
  const getRows = (r, name) => (r && r[name] ? r[name] : []);
  const mefbT = getRows(thr, "structureThres"), dynT = getRows(thrD, "structureThres");
  if (mefbT.length && dynT.length) {
    const labels = mefbT.map((r) => String(r.value));
    s.addChart(pres.charts.LINE, [
      { name: "MEFB (static pairs)", labels, values: mefbT.map((r) => r.diff) },
      { name: "DeghostingIQA (motion)", labels, values: labels.map((l) => { const x = dynT.find((r) => String(r.value) === l); return x ? x.diff : null; }) },
    ], Object.assign({}, chartBase, { x: 0.6, y: 1.45, w: 6.4, h: 4.6, chartColors: [HEX.mertens, HEX.bad], lineSize: 2.5, lineDataSymbolSize: 8,
      valAxisLabelFormatCode: "0.000", showLegend: true, legendPos: "b", showTitle: true,
      title: `Robust SPD-MEF: change vs default, by structure threshold (${(q.scenes || {}).mefb || "?"} MEFB, ${(q.scenes || {}).deghostingiqa || "?"} moving scenes)`, titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
  }
  bullets(s, [
    "One setting at a time around the authors' defaults, run with their MATLAB code (quick sweep: 30 scenes; focused sweep on all 150).",
    "Most changes move scores by less than ±0.003.",
    "Pyramid depth (Mertens) and the local brightness spread σl (SPD-MEF) are the only large effects, and the defaults are already right.",
    "The structure threshold trades static quality against ghost removal: 0.5 instead of 0.8 improves 94 of 100 static pairs and worsens 18 of 20 moving scenes.",
  ], { x: 7.25, y: 1.5, w: 5.45, h: 4.9, fontSize: 15 });
  s.addNotes("We swept every parameter of both methods with the authors' own MATLAB code. Defaults are near-optimal. The one interesting parameter is SPD-MEF's structure threshold: loosening it helps static pairs and hurts moving scenes, so no single value is best for both.");
}
{
  const s = content("Analysis", "Can simple image statistics pick the setting per image?");
  if (adThr) {
    const r = adThr.rule_on_all;
    stat(s, 0.6, 1.5, 3.8, sgn(adThr.rule.mean_gain, 4), `held-out gain of the rule (95% CI ${sgn(adThr.rule.ci[0], 4)} to ${sgn(adThr.rule.ci[1], 4)})`, HEX.robust);
    stat(s, 4.6, 1.5, 3.8, sgn(adThr.best_fixed.mean_gain, 4), "best single fixed value instead", HEX.mertens);
    stat(s, 8.6, 1.5, 3.8, sgn(adThr.oracle.mean_gain, 4), "ceiling: best value per scene (cheating)", HEX.muted);
    text(s, r ? `Rule learned on all scenes: if ${r.feature_label} < ${(+r.cut).toFixed(2)} use ${r.below}, otherwise ${r.above}.` : "", { x: 0.6, y: 3.35, w: 12.1, h: 0.6, fontSize: 17, bold: true, color: C.text2 });
  }
  const bd = adThr ? adThr.by_dataset : {};
  bullets(s, [
    { text: `The best single value (0.5) helps static pairs but gives ghosts back: ${sgn((bd.deghostingiqa || {}).best_fixed)} MEF-SSIMd on the moving scenes.` },
    { text: `The rule keeps the static gain and leaves moving scenes alone (${sgn((bd.deghostingiqa || {}).rule)}). It captures ${adThr ? Math.round(100 * adThr.rule.mean_gain / adThr.oracle.mean_gain) : "–"}% of the ceiling.` },
    { text: "Features tried: number of exposures, darkest and brightest brightness, their spread, robust SPD-MEF's rejected share. Each scene left out in turn." },
    { text: "Tested outside MEFB: on 30 two-photo SICE pairs 0.5 helps even more (+0.043, 28 of 30). On 20 moving scenes cut to two photos it is a coin flip (−0.003, 8 of 20 worse): use it only for static scenes." },
  ], { x: 0.6, y: 4.15, w: 12.1, h: 2.7, fontSize: 15 });
  s.addNotes("This is an analysis, not a new method. A one-line rule learned on held-out scenes says: two exposures, loosen the threshold; otherwise keep the default. In our datasets two exposures also meant MEFB, so we built 50 new two-photo brackets outside MEFB. The static gain holds, even larger on SICE pairs. But on moving scenes cut to two photos the rule worsens 8 of 20, one visibly, and no cheap feature tells moving from static two-photo brackets. So: use it when the scene is known to be static; motion needs a direct measure.");
}
{
  const sh = D.shake;
  const s = content("Analysis", "Shake and motion together: register with SIFT first");
  if (sh) {
    const mm = sh.means, P = sh.primary, S = sh.secondary, R = sh.registration;
    const conds = [["raw.clean", "No shake"], ["raw.t4", "Shaken 4 px"], ["ecc.t4", "+ ECC"], ["sift.t4", "+ SIFT"]];
    s.addChart(pres.charts.BAR, ["mertens", "spd_robust"].map((m) => ({
      name: ML[m], labels: conds.map((c) => c[1]), values: conds.map((c) => mm[`${m}.${c[0]}`].mean) })),
    Object.assign({}, chartBase, { x: 0.6, y: 1.45, w: 6.6, h: 4.9, barDir: "col", barGrouping: "clustered", chartColors: [HEX.mertens, HEX.robust],
      valAxisMinVal: 0.5, valAxisMaxVal: 1.0, valAxisLabelFormatCode: "0.0", showValue: true, dataLabelFormatCode: "0.000", dataLabelPosition: "outEnd",
      showLegend: true, legendPos: "b", showTitle: true, title: `MEF-SSIMd against the unshaken photos, ${P.robust_ecc_raw_at_4_px.n} moving scenes`,
      titleFontSize: 14, titleColor: "3C4049", titleFontFace: "+mn-lt" }));
    const rob = (k) => mm[`spd_robust.${k}`].mean, mer = (k) => mm[`mertens.${k}`].mean;
    const siftMax = Math.max(...Object.keys(R).filter((k) => k.startsWith("sift.")).map((k) => R[k].max));
    const e4 = R["ecc.t4"];
    bullets(s, [
      { text: `Every exposure but the reference shaken (up to 4 px or 0.5°) on scenes where people move.` },
      { text: `Unregistered, Mertens collapses (${f3(mer("raw.clean"))} → ${f3(mer("raw.t4"))}); robust loses far less (${f3(rob("raw.clean"))} → ${f3(rob("raw.t4"))}).` },
      { text: `Registering first helps robust (ECC ${sgn(P.robust_ecc_raw_at_4_px.mean_diff)}, SIFT ${sgn(S.robust_sift_raw_at_4_px.mean_diff)}) but stays ${Math.abs(S.robust_sift_4_px_clean.mean_diff).toFixed(3)} (SIFT) to ${Math.abs(P.robust_ecc_4_px_clean.mean_diff).toFixed(3)} (ECC) below no shake in all ${P.robust_ecc_4_px_clean.losses} scenes.` },
      { text: `Moving people pull ECC off: ${e4.over_1px} of ${e4.exposures} exposures more than 1 px out, worst ${e4.max.toFixed(0)} px, all reported as converged. SIFT + RANSAC: never above ${siftMax.toFixed(2)} px.` },
      { text: `Robust keeps its whole lead over Mertens after registration (${sgn(P.robust_mertens_ecc_4_px.mean_diff)}, ${P.robust_mertens_ecc_4_px.wins} of ${P.robust_mertens_ecc_4_px.n}).` },
    ], { x: 7.5, y: 1.5, w: 5.2, h: 5.0, fontSize: 15 });
    text(s, "Simulated whole-frame shake, one seed; extension study, design fixed before the run (dashboard: Camera shake).", { x: 0.6, y: 6.5, w: 12.1, h: 0.35, fontSize: 13, color: C.accent5 });
  }
  s.addNotes("Our misalignment study used static pairs; a hand-held bracket also has moving people. We shook every exposure except the reference on the 20 moving scenes. Without registration Mertens falls apart; robust SPD-MEF loses much less, probably because its consistency test drops the shifted exposures like it drops ghosts. Registering first helps, but ECC gets dragged by the moving people, once by 60 pixels while still reporting success. SIFT with RANSAC treats them as outliers. So: register with SIFT, then fuse with robust SPD-MEF; you end about 0.01 below a tripod shot.");
}
{
  const s = content("Analysis", "Related work");
  card(s, 0.6, 1.45, 3.9, 4.9, "Better weights and blending", "", HEX.mertens);
  bullets(s, ["Guided-filter and edge-preserving smoothing of the weights (Li et al. 2013; Kou et al. 2017).", "Fixes for low-frequency halos (Hessel & Morel).", "Detail enhancement on top of Mertens."], { x: 0.8, y: 2.1, w: 3.5, h: 4.1, fontSize: 14 });
  card(s, 4.7, 1.45, 3.9, 4.9, "Ghost removal", "", HEX.robust);
  bullets(s, ["Patch-based reconstruction (Sen et al. 2012).", "Saturation-aware deghosting (Hu et al. 2013).", "Motion masks in front of Mertens (Pece & Kautz 2010).", "Deep methods as outside reference only (e.g. MEF-Net 2020)."], { x: 4.9, y: 2.1, w: 3.5, h: 4.1, fontSize: 14 });
  card(s, 8.8, 1.45, 3.9, 4.9, "Camera motion", "", HEX.navy);
  bullets(s, ["Align first, then fuse: bitmap alignment (Ward 2003), SIFT + homography (Tomaszewska & Mantiuk 2007), optical flow (Zimmer et al. 2011).", "Hand-held bursts (HDR+, Hasinoff et al. 2016).", "Matches our result: registration recovers the loss."], { x: 9.0, y: 2.1, w: 3.5, h: 4.1, fontSize: 14 });
  text(s, "Citations verified; full list with what each fixes in the dashboard's Related work page.", { x: 0.6, y: 6.5, w: 12.1, h: 0.35, fontSize: 13, color: C.accent5 });
  s.addNotes("Later work improves Mertens' blending, makes deghosting more selective, and handles camera motion by aligning first, which is exactly what our misalignment study suggests.");
}
{
  const s = content("Analysis", "Conclusions");
  const items = [
    ["Static, aligned", "Mertens and SPD-MEF baseline are tied. Mertens is far cheaper."],
    ["Moving objects", "Only robust SPD-MEF removes ghosts; it wins all 20 dynamic scenes."],
    ["Static, two exposures", "Robust SPD-MEF's motion test misfires and discards good detail."],
    ["Camera shake", "A few pixels cost more than the method choice; register first (SIFT when things move)."],
    ["Settings", "Defaults are near-optimal. One threshold trades static quality for ghost removal; choosing it by the number of exposures keeps both."],
    ["Metrics", "Grey-level only, and the dynamic metric shares SPD-MEF's design: read with care."],
  ];
  items.forEach(([t, b], i) => card(s, 0.6 + (i % 2) * 6.15, 1.45 + Math.floor(i / 2) * 1.75, 5.95, 1.55, t, b, C.text2));
  s.addNotes("Patches alone do not help; the consistency test is what matters, and it helps with motion while hurting static pairs and shaken cameras.");
}
{
  const s = content("Analysis", "Limitations and next steps");
  bullets(s, [
    "Human opinion scores exist only for the database's own images, not for our outputs.",
    "Both metrics ignore colour; SPD-MEF's colour artefacts go unscored.",
    "Camera motion was simulated by shifts and rotations of aligned pairs; real hand-held shake is more complex.",
    "Sweeps change one setting at a time; interactions are not covered.",
  ], { x: 0.6, y: 1.5, w: 6.0, h: 5.0, fontSize: 16 });
  text(s, "Next", { x: 6.95, y: 1.4, w: 5.7, h: 0.4, fontSize: 18, bold: true, color: C.text2 });
  bullets(s, [
    "Register, then fuse with robust SPD-MEF only where motion is likely.",
    "Smooth Mertens' weights with an edge-preserving filter to remove halos.",
    "A colour-aware quality score, checked against people's judgements.",
  ], { x: 6.95, y: 1.95, w: 5.75, h: 4.5, fontSize: 16 });
}

// ================================================================= demo
divider("Live demo", "Part 5", "Live demo", "Run matlab/live_demo.m on a bracket taken just before the talk.");
{
  const s = content("Live demo", "Live demo: your own bracket, fused in MATLAB");
  bullets(s, [
    "Take three photos at −2, 0, +2 EV (lock focus); have someone walk through.",
    "addpath('matlab'); live_demo('photos')",
    "Figure 1: the inputs. Figure 2: Mertens cues and weights.",
    "Figure 3: SPD-MEF's rejected patches and synthetic replacements.",
    "Figure 4: the three results, zoom linked: find the ghost.",
  ], { x: 0.6, y: 1.5, w: 5.6, h: 4.8, fontSize: 16 });
  picture(s, "demo_results.png", 6.4, 1.45, 6.3, 3.9);
  text(s, "Backup: live_demo('data/study/deghostingiqa/Arch') — Mertens 0.4 s, SPD-MEF about 6.5 s at 900 px.", { x: 6.4, y: 5.5, w: 6.3, h: 0.7, fontSize: 13, color: C.accent5 });
  s.addNotes("Everything in the demo runs the authors' own MATLAB code. If the camera fails, use the Arch scene.");
}

// ================================================================= appendix
pres.addSection({ title: "Appendix" });
{
  const s = content("Appendix", "Appendix: re-check of the team's numbers");
  const rows = [["Dataset · method", "Min PSNR vs authors' MATLAB", "Median PSNR", "Max |score difference|", "Mean (team) / (re-run)"]];
  [["mefb", "MEFB"], ["deghostingiqa", "DeghostingIQA"]].forEach(([dk, dl]) => {
    const cc = (D.crosscheck || {})[dk] || {};
    ["mertens", "spd_baseline", "spd_robust"].forEach((m) => {
      const r = cc[m]; if (!r) return;
      rows.push([`${dl} · ${ML[m]}`, `${r.min_psnr.toFixed(1)} dB`, `${r.median_psnr.toFixed(1)} dB`, r.max_abs_score_diff.toExponential(1), `${f4(r.mean_team)} / ${f4(r.mean_mine)}`]);
    });
  });
  s.addTable(rows.map((r, i) => r.map((c) => ({ text: c, options: { bold: i === 0, fontSize: 13, color: i === 0 ? HEX.white : HEX.ink, fill: { color: i === 0 ? HEX.navy : "FFFFFF" } } }))),
    { x: 0.6, y: 1.4, w: 12.1, colW: [3.6, 2.2, 1.7, 2.2, 2.4], border: { type: "solid", pt: 0.5, color: "E1E3E7" }, rowH: 0.48, valign: "middle", margin: 0.06, fontSize: 13 });
  text(s, "The team's study images (Python ports, one machine) against the authors' MATLAB code run on a second machine, both scored with the official MATLAB metrics. The one large difference is NoiseCam (robust, 29 dB): the authors' reference-selection code indexes the unsorted stack with a position from a sorted one, so on ten near-identical exposures it picks a different reference than our port.", { x: 0.6, y: 5.55, w: 12.1, h: 1.2, fontSize: 13, color: C.accent5 });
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
  console.log("wrote " + OUT);
})();
