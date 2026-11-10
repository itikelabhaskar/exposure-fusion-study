/* Benchmarks page: every study as tables and charts. Data: window.RESULTS. */
(function () {
  const R = window.RESULTS, C = window.Charts, N = R.numbers || {};
  const root = document.getElementById("results");
  const M3 = ["mertens", "spd_baseline", "spd_robust"];
  const L = C.LABELS;
  const fmt = C.fmt;
  function sec(title, sub) {
    const s = document.createElement("section");
    s.innerHTML = `<h2>${title}</h2>${sub ? `<p class="muted" style="max-width:1300px">${sub}</p>` : ""}`;
    root.appendChild(s); return s;
  }
  function chart(parent, title, sub) {
    const c = document.createElement("div"); c.className = "chart";
    c.innerHTML = `<h4>${title}</h4>${sub ? `<div class="sub">${sub}</div>` : ""}`;
    parent.appendChild(c); return c;
  }
  function table(parent, head, rows) {
    const w = document.createElement("div"); w.className = "table-wrap";
    w.innerHTML = `<table><tr>${head.map((h, i) => `<th class="${i ? "num" : ""}">${h}</th>`).join("")}</tr>${rows.map((r) => `<tr>${r.map((c, i) => `<td class="${i ? "num" : ""}">${c}</td>`).join("")}</tr>`).join("")}</table>`;
    parent.appendChild(w);
  }
  const ci = (c) => (c ? `${c.mean_diff >= 0 ? "+" : ""}${fmt(c.mean_diff, 4)} [${fmt(c.ci_low, 4)}, ${fmt(c.ci_high, 4)}]` : "–");
  const wtl = (c) => (c ? `${c.wins}/${c.ties}/${c.losses}` : "–");
  const open = (ds) => (p) => { location.href = `explorer.html#/${ds}/${encodeURIComponent(p.label || p.scene)}`; };
  const grid = (parent) => { const g = document.createElement("div"); g.className = "chart-grid"; parent.appendChild(g); return g; };

  // ---- headline table
  const head = sec("At a glance", "Mean score per dataset and method (higher is better). MEFB and DeghostingIQA from the team runs; SICE is the five-exposure set of the exposure study.");
  const st = N.static || {}, dy = N.dynamic || {}, ex = N.exposure || {};
  table(head, ["Dataset (metric)", "Mertens", "SPD-MEF baseline", "SPD-MEF robust"], [
    ["MEFB, 100 static pairs (MEF-SSIM)", ...M3.map((m) => fmt(st.means && st.means[m] && st.means[m].mean, 4))],
    ["SICE, 30 scenes × 5 exposures (MEF-SSIM)", ...M3.map((m) => fmt(ex.common && ex.common[m] && ex.common[m].five, 4))],
    ["DeghostingIQA, 20 moving scenes (MEF-SSIMd)", ...M3.map((m) => fmt(dy.means && dy.means[m] && dy.means[m].mean, 4))],
  ]);

  // ---- static
  const s1 = sec("Static scenes (MEFB, 100 two-exposure pairs)", "Paired differences with 95% bootstrap intervals; wins/ties/losses count scenes. Baseline and Mertens are tied; robust loses because its motion test rejects patches on very different (and sometimes slightly misaligned) pairs.");
  const sc = st.contrasts || {};
  table(s1, ["Contrast", "Mean difference [95% CI]", "Wilcoxon p", "Wins/ties/losses"],
    Object.values(sc).map((c) => [c.label, ci(c), fmt(c.wilcoxon_p, 4), wtl(c)]));
  const ps = R.per_scene && R.per_scene.mefb;
  if (ps && ps.mertens.length) {
    const g = grid(s1);
    const byScene = (m) => Object.fromEntries(ps[m].map((p) => [p.scene, p.v]));
    const a = byScene("mertens"), b = byScene("spd_robust"), c = byScene("spd_baseline");
    C.scatter(chart(g, "Per scene: Mertens vs SPD-MEF robust (MATLAB explorer)", "Below the diagonal: robust worse. Click a dot to open the scene."),
      { points: Object.keys(a).filter((k) => b[k] != null).map((k) => ({ x: a[k], y: b[k], label: k, color: C.COLORS.spd_robust })), xLabel: "Mertens MEF-SSIM", yLabel: "SPD robust MEF-SSIM", diagonal: true, onClick: open("mefb") });
    C.scatter(chart(g, "Per scene: Mertens vs SPD-MEF baseline (MATLAB explorer)", "Close to the diagonal: the two are statistically tied."),
      { points: Object.keys(a).filter((k) => c[k] != null).map((k) => ({ x: a[k], y: c[k], label: k, color: C.COLORS.spd_baseline })), xLabel: "Mertens MEF-SSIM", yLabel: "SPD baseline MEF-SSIM", diagonal: true, onClick: open("mefb") });
  }
  const pub = R.published && R.published.mefb;
  if (pub && Object.keys(pub).length > 1 && ps) {
    const rows = Object.entries(pub).filter(([k]) => k !== "_metric").map(([k, v]) => ({ label: k, v: v.mean }));
    M3.forEach((m) => { if (ps[m].length) rows.push({ label: L[m] + " (ours)", v: ps[m].reduce((s, p) => s + p.v, 0) / ps[m].length, key: m }); });
    rows.sort((x, y) => y.v - x.v);
    C.ranking(chart(s1, "MEFB: our methods among the 21 published outputs (MEF-SSIM, MATLAB explorer)", "Published images are the benchmark's own files (53 of them JPEG), scored with the same code. Not a controlled comparison: different authors, formats and settings."), { rows, digits: 4 });
  }

  // ---- misalignment
  const mis = N.misalignment && N.misalignment.table;
  if (mis) {
    const s2 = sec("Camera misalignment (15 MEFB pairs, 5,220 cases)", "Each pair is aligned; then one exposure is shifted or rotated by a known amount. Raw = fuse the misaligned pair; ECC/SIFT = register first; control = move both exposures together (pure resampling loss).");
    const arms = ["raw", "ecc", "sift", "control"];
    const g = grid(s2);
    ["zero", "t4", "r1"].forEach((lvl) => {
      const title = { zero: "No perturbation", t4: "4 px translation", r1: "1° rotation" }[lvl];
      C.bars(chart(g, title, "Mean MEF-SSIM"), {
        groups: arms.map((a) => ({ label: a, values: Object.fromEntries(M3.map((m) => [m, mis[`${m}/${a}`] && mis[`${m}/${a}`][lvl]])) })),
        keys: M3, digits: 3, height: 240,
      });
    });
  }

  // ---- dynamic
  if (dy.means) {
    const s3 = sec("Moving objects (DeghostingIQA, 20 scenes)", "MEF-SSIMd rewards structure taken from a consistent reference in moving regions. Robust SPD-MEF wins every scene; the metric shares parts of its design with SPD-MEF, so the size of the gap is likely inflated (see Can we trust the metrics?).");
    table(s3, ["Contrast", "Mean difference [95% CI]", "Wilcoxon p", "Wins/ties/losses"], Object.values(dy.contrasts || {}).map((c) => [c.label, ci(c), fmt(c.wilcoxon_p, 4), wtl(c)]));
    const pd = R.per_scene && R.per_scene.deghostingiqa;
    if (pd && pd.mertens.length) {
      C.strip(chart(s3, "Per scene (MATLAB explorer, MEF-SSIMd)", "Each dot is one scene; the black tick is the mean. Click to open."),
        { series: M3.map((m) => ({ key: m, label: L[m], values: pd[m].map((p) => ({ v: p.v, label: p.scene })) })), digits: 3, onClick: (p) => open("deghostingiqa")({ label: p.label }) });
    }
    const pubd = R.published && R.published.deghostingiqa;
    if (pubd && pd) {
      const rows = Object.entries(pubd).filter(([k]) => k !== "_metric").map(([k, v]) => ({ label: k, v: v.mean }));
      M3.forEach((m) => { if (pd[m].length) rows.push({ label: L[m] + " (ours)", v: pd[m].reduce((s, p) => s + p.v, 0) / pd[m].length, key: m }); });
      rows.sort((x, y) => y.v - x.v);
      C.ranking(chart(s3, "Our outputs among the database's 9 deghosting methods (mean MEF-SSIMd)", "Database images scored with the same code. Human opinion scores exist only for the database's images."), { rows, digits: 4 });
      // MOS vs metric
      const pts = [];
      Object.entries(pubd).forEach(([k, v]) => { if (k === "_metric") return; v.scores.forEach((s) => { if (s.mos != null) pts.push({ x: s.mos, y: s.v, label: `${s.scene} · ${k}` }); }); });
      if (pts.length) C.scatter(chart(s3, "Metric vs human opinion (database images)", "Each dot: one scene and method. Within a scene the metric ranks methods much like people do; across scenes the agreement is weaker."), { points: pts, xLabel: "MOS (z-score)", yLabel: "MEF-SSIMd", digits: 2 });
    }
  }

  // ---- exposure
  if (ex.common) {
    const s4 = sec("How many exposures? (SICE, 30 scenes)", "Same scenes fused from two, three or five exposures, and from three close, dark-biased or bright-biased exposures. Going from two to three helps a lot; three to five a little.");
    C.lines(chart(s4, "Exposure count", "Mean MEF-SSIM (each set scored against the five-exposure stack)"), {
      xs: ["two", "three", "five"], series: M3.map((m) => ({ key: m, label: L[m], values: ["two", "three", "five"].map((k) => ex.common[m][k]) })), digits: 3,
    });
    C.bars(chart(s4, "Which three?", "Mean MEF-SSIM"), {
      groups: ["close", "dark", "bright"].map((k) => ({ label: k, values: Object.fromEntries(M3.map((m) => [m, ex.common[m][k]])) })), keys: M3, digits: 3, height: 240,
    });
    const psi = R.per_scene && R.per_scene.sice;
    if (psi && psi.mertens.length) {
      C.strip(chart(s4, "Per scene, five exposures (MATLAB explorer, MEF-SSIM)", "Each dot is one SICE scene; click to open it."),
        { series: M3.map((m) => ({ key: m, label: L[m], values: psi[m].map((p) => ({ v: p.v, label: p.scene })) })), digits: 3, onClick: (p) => open("sice")({ label: p.label }) });
    }
    if (ex.psnr) C.lines(chart(s4, "Against SICE's reference image (PSNR, supplementary)", "dB; the reference is one curated photo, so PSNR is only a rough check"), {
      xs: ["two", "three", "five", "close", "dark", "bright"], series: M3.map((m) => ({ key: m, label: L[m], values: ["two", "three", "five", "close", "dark", "bright"].map((k) => ex.psnr[m][k]) })), digits: 1,
    });
  }

  // ---- ablation
  const ab = N.ablation && N.ablation.deltas;
  if (ab) {
    const s5 = sec("Mertens ablations", "Change in mean MEF-SSIM against the default (all cues, exponents 1, full pyramid). Pyramid depth matters far more than which cues are used.");
    const depth = Object.keys(ab).filter((k) => k.startsWith("mefb/depth-")).sort((a, b) => +a.split("-")[1] - +b.split("-")[1]);
    if (depth.length) C.lines(chart(s5, "Pyramid depth (MEFB)", "Δ MEF-SSIM vs full depth"), { xs: depth.map((k) => k.split("-")[1]), series: [{ key: "mertens", label: "Mertens", values: depth.map((k) => ab[k]) }], digits: 3, xLabel: "levels" });
    const cues = Object.keys(ab).filter((k) => k.startsWith("mefb/cues-"));
    if (cues.length) C.bars(chart(s5, "Which cues (MEFB)", "c = contrast, s = saturation, e = well-exposedness; Δ vs all three"), { groups: cues.map((k) => ({ label: k.split("-")[1], values: { mertens: ab[k] } })), keys: ["mertens"], digits: 4, height: 220 });
  }

  // ---- runtime
  const rt = N.runtime && N.runtime.table;
  if (rt) {
    const s6 = sec("Runtime", "Seconds per fusion, one thread, warm, inputs in memory (team's Python ports; the explorer's MATLAB times are on each scene page). SICE scenes at four sizes.");
    const sizes = [...new Set(Object.values(rt).filter((r) => r.dataset === "sice").map((r) => r.long_side))].sort((a, b) => a - b);
    const keys = ["merge_mertens", ...M3];
    C.bars(chart(s6, "SICE, seconds per fusion", "lower is faster"), {
      groups: sizes.map((s) => ({ label: `${s} px`, values: Object.fromEntries(keys.map((m) => [m, (rt[`sice_${s}_${m}`] || {}).seconds])) })), keys, digits: 2, height: 260,
    });
  }

  // ---- diagnostics (proposal §5: clipping and brightness statistics)
  const dg = R.diagnostics;
  if (dg) {
    const s8 = sec("Output diagnostics", "Means over each dataset's scenes, from the MATLAB explorer outputs: brightness, contrast spread, clipped shares (near-black ≤ 0.02, near-white ≥ 0.98 grey level) and sharpness (variance of the Laplacian). Audit values, not quality rankings.");
    const rows = [];
    Object.entries(dg).forEach(([ds, ms]) => M3.forEach((m) => {
      const v = ms[m]; if (!v) return;
      rows.push([`${{ mefb: "MEFB", sice: "SICE", deghostingiqa: "DeghostingIQA" }[ds] || ds} · ${L[m]}`, fmt(v.mean_intensity, 3), fmt(v.std_intensity, 3),
        (100 * v.near_black).toFixed(2) + "%", (100 * v.near_white).toFixed(2) + "%", fmt(v.laplacian_variance, 4), String(v.n)]);
    }));
    table(s8, ["Dataset · method", "Mean brightness", "Brightness SD", "Near-black", "Near-white", "Laplacian variance", "Scenes"], rows);
  }

  // ---- validation
  const v = N.validation;
  if (v) {
    const s7 = sec("Validation: are our implementations faithful?", "PSNR between our output and the reference implementation on all 100 MEFB pairs. Parity target: 40 dB.");
    table(s7, ["Comparison", "Pairs ≥ target", "Minimum dB", "Median dB"], [
      ["Mertens vs authors' MATLAB", `${v.mertens_author.pass}/${v.mertens_author.pairs}`, fmt(v.mertens_author.min_db, 1), fmt(v.mertens_author.median_db, 1)],
      ["Mertens vs OpenCV MergeMertens (1,1,1)", `${v.mertens_opencv.pass}/${v.mertens_opencv.pairs}`, fmt(v.mertens_opencv.min_db, 1), fmt(v.mertens_opencv.median_db, 1)],
      ["SPD-MEF baseline vs authors' MATLAB", `${v.spd_baseline.pass}/${v.spd_baseline.pairs}`, fmt(v.spd_baseline.min_db, 1), fmt(v.spd_baseline.median_db, 1)],
      ["SPD-MEF robust vs authors' MATLAB", `${v.spd_robust.pass}/${v.spd_robust.pairs}`, fmt(v.spd_robust.min_db, 1), fmt(v.spd_robust.median_db, 1)],
    ]);
  }
})();
