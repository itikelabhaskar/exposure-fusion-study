/* Scene-specific method walkthroughs shared by the research dashboard and Exposure Atlas. */
(function () {
  const LABEL = { mertens: "Mertens", spd_baseline: "SPD-MEF baseline", spd_robust: "SPD-MEF robust" };
  const fmt = (v, d = 3) => (v == null || isNaN(v) ? "–" : (+v).toFixed(d));
  const pct = (v) => (v == null || isNaN(v) ? "–" : (100 * v).toFixed(1) + "%");
  function h(tag, attrs, html) {
    const el = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) el.setAttribute(key, value);
    if (html != null) el.innerHTML = html;
    return el;
  }
  const pad = (i) => String(i).padStart(2, "0");
  function mapTable(rows, cols) {
    const t = h("table", { class: "maps" });
    t.innerHTML = `<tr><th scope="col">Exposure</th>${cols.map((c) => `<th scope="col">${c.label}</th>`).join("")}</tr>` +
      rows.map((r) => `<tr><th scope="row" class="rowlab">${r.label}</th>${cols.map((c) => {
        const src = c.src(r.i);
        return `<td>${src ? `<img loading="lazy" src="${src}" alt="${c.label}" title="${c.label} · ${r.title}">` : `<span class="muted small">${c.empty || ""}</span>`}</td>`;
      }).join("")}</tr>`).join("");
    const w = h("div", { class: "grid-scroll", tabindex: "0", role: "region", "aria-label": "Exposure maps" }); w.appendChild(t); return w;
  }
  function step(title, why, formula, body) {
    const s = h("section", { class: "step" }, `<h3>${title}</h3><p class="why">${why}</p>`);
    if (formula) {
      const f = typeof formula === "string" ? { tex: formula } : formula;
      const box = h("div", { class: "math-block" });
      const eq = h("div"); window.tex(eq, f.tex, true); box.appendChild(eq);
      if (f.where) box.appendChild(h("div", { class: "where" }, f.where));
      s.appendChild(box);
    }
    if (body) s.appendChild(body);
    return s;
  }
  function exposureRows(scene) { return scene.inputs.map((x, i) => ({ i, title: `Exposure ${i + 1}`, label: `Exposure ${i + 1}<br><span class="muted">mean ${fmt(x.luma, 2)}</span>` })); }

  function mertensSteps(scene, metricLabel) {
    const o = scene.out.mertens; if (!o || !o.maps) return h("div", { class: "empty" }, "No intermediates for this scene.");
    const M = o.maps, rows = exposureRows(scene), st = o.steps || {};
    const box = h("div", { class: "steps" });
    const inp = { label: "Input", src: (i) => scene.inputs[i].src };
    box.appendChild(step("1 · Three quality cues per pixel",
      "Each exposure is scored at every pixel. <b>Contrast</b> is the absolute Laplacian of the grey image (edges and texture are bright). <b>Saturation</b> is the spread of R, G, B (vivid colour is bright). <b>Well-exposedness</b> is high where every channel is near mid-grey 0.5 and dark where pixels are clipped or crushed. White = high.",
      { tex: String.raw`C_k = \left|\nabla^2 Y_k\right|, \qquad S_k = \operatorname{std}\!\left(R_k, G_k, B_k\right), \qquad E_k = \prod_{c \,\in\, \{R,G,B\}} \exp\!\left(-\frac{\left(I_{k,c} - 0.5\right)^2}{2\sigma^2}\right), \;\; \sigma = 0.2`,
        where: "k = exposure, Y<sub>k</sub> = its grey image, I<sub>k,c</sub> = its colour channel c in [0, 1]; all per pixel." },
      mapTable(rows, [inp,
        { label: "Contrast", src: (i) => `${M}contrast_${pad(i)}.png` },
        { label: "Saturation", src: (i) => `${M}saturation_${pad(i)}.png` },
        { label: "Well-exposedness", src: (i) => `${M}exposedness_${pad(i)}.png` }])));
    const share = st.dominant_share ? st.dominant_share.map((v, i) => `exposure ${i + 1}: ${pct(v)}`).join(", ") : "";
    box.appendChild(step("2 · Multiply and normalise into weights",
      `The three cues are multiplied (exponents 1, 1, 1) and normalised so that, at every pixel, the weights of all exposures sum to one. A brighter weight gives that exposure more influence before the weights are filtered at each pyramid scale. Share of pixels where each exposure has the largest weight: ${share}.`,
      { tex: String.raw`W_k = C_k^{\,\omega_C}\, S_k^{\,\omega_S}\, E_k^{\,\omega_E} + 10^{-12}, \qquad \hat W_k = \frac{W_k}{\sum_{j=1}^{K} W_j}, \qquad \omega_C = \omega_S = \omega_E = 1`,
        where: "K = number of exposures; the tiny constant avoids 0/0 where every cue is zero." },
      mapTable(rows, [inp, { label: "Normalised weight", src: (i) => `${M}weight_${pad(i)}.png` }])));
    const levels = Array.from({ length: st.laplacian_levels_shown || 0 }, (_, l) => l);
    const lap = h("div", { class: "strip big" });
    levels.forEach((l) => lap.appendChild(h("figure", {}, `<img loading="lazy" src="${M}laplacian_${pad(l)}.png" alt=""><figcaption>Detail level ${l + 1}${l === 0 ? " (finest)" : ""}</figcaption>`)));
    lap.appendChild(h("figure", {}, `<img loading="lazy" src="${M}residual.png" alt=""><figcaption>Coarsest level (brightness, colour)</figcaption>`));
    box.appendChild(step("3 · Blend level by level in a pyramid",
      `Blending the photos directly with these sharp weights would leave seams and halos. Instead every exposure is split into a Laplacian pyramid (detail at ${st.nlev || "?"} scales) and each level is blended with a blurred copy of the weights at the same scale. Shown: the blended pyramid of the result (grey = no detail, light/dark = positive/negative detail).`,
      { tex: String.raw`\mathbf{L}\{F\}_l \;=\; \sum_{k=1}^{K} \mathbf{G}\{\hat W_k\}_l \cdot \mathbf{L}\{I_k\}_l, \qquad l = 1, \dots, N`,
        where: "L{·}<sub>l</sub> = level l of the Laplacian pyramid (detail), G{·}<sub>l</sub> = level l of the Gaussian pyramid (blurred weights), N = ⌊log<sub>2</sub> min(height, width)⌋ levels." }, lap));
    box.appendChild(step("4 · Collapse the pyramid",
      `The blended levels are enlarged and added back from coarse to fine, then clipped to [0, 1]. ${metricLabel} = <b>${fmt(o.score)}</b>. Mean brightness ${fmt(o.diag && o.diag.mean_intensity, 2)}, near-black ${pct(o.diag && o.diag.near_black)}, near-white ${pct(o.diag && o.diag.near_white)}.`,
      { tex: String.raw`F_N = \mathbf{L}\{F\}_N, \qquad F_l = \mathbf{L}\{F\}_l + \operatorname{up}\!\left(F_{l+1}\right), \qquad F = \operatorname{clip}_{[0,1]}\!\left(F_1\right)` },
      h("div", { class: "strip big" }, `<figure><img loading="lazy" src="${o.large || o.img}" alt=""><figcaption>Mertens result</figcaption></figure>`)));
    return box;
  }

  function spdSteps(scene, method, metricLabel) {
    const o = scene.out[method]; if (!o || !o.maps) return h("div", { class: "empty" }, "No intermediates for this scene.");
    const M = o.maps, rows = exposureRows(scene), st = o.steps || {};
    const ref = st.reference_index;
    const box = h("div", { class: "steps" });
    const inp = { label: "Input", src: (i) => scene.inputs[i].src };
    box.appendChild(step("1 · Cut every exposure into overlapping patches",
      `Each 21×21×3 patch (moved 2 pixels at a time) is split into three parts: its <b>mean</b> (how bright), its <b>strength</b> (how much contrast, the length of the patch minus its mean) and its <b>structure</b> (the unit-length pattern). Patches are fused part by part and the overlapping patches are averaged. Grid: ${st.grid ? st.grid.join("×") : "?"} patch positions.`,
      { tex: String.raw`\mathbf{x}_k \;=\; \underbrace{\left\lVert \mathbf{x}_k - \mu_{x_k} \right\rVert}_{c_k \;\text{strength}} \cdot \underbrace{\frac{\mathbf{x}_k - \mu_{x_k}}{\left\lVert \mathbf{x}_k - \mu_{x_k} \right\rVert}}_{\mathbf{s}_k \;\text{structure}} \;+\; \underbrace{\mu_{x_k}}_{l_k \;\text{mean}}`,
        where: "x<sub>k</sub> = one 21 × 21 × 3 patch of exposure k, flattened to a vector; μ = its mean; ‖·‖ = its length." },
      mapTable(rows, [inp,
        { label: "Patch mean", src: (i) => `${M}mean_${pad(i)}.png` },
        { label: "Patch strength", src: (i) => `${M}strength_${pad(i)}.png` }])));
    if (method === "spd_robust") {
      const bars = h("div", { class: "bars" });
      (st.rejected_fraction || []).forEach((v, i) => bars.appendChild(h("div", { class: "bar" },
        `<span>Exposure ${i + 1}${i === ref ? " (reference)" : ""}</span><span class="track"><span class="fill" style="width:${(100 * v).toFixed(1)}%"></span></span><span>${pct(v)}</span>`)));
      const s = step("2 · Check every patch against the reference exposure",
        `Exposure ${ref + 1} is the reference (the middle one for three, otherwise the one with fewest clipped patches). A patch of another exposure is kept only if (a) its <b>structure</b> agrees with the reference patch (structure similarity above 0.8, cleaned with a morphological opening) and (b) its <b>brightness</b> is what the reference predicts after histogram matching (within 0.1). Rejected patches (black) are replaced by the same patch of a <b>synthetic exposure</b>: the reference re-toned to look like this exposure. Replacement reduces ghosting by sourcing inconsistent patches from the same reference. Share of patches replaced:`,
        { tex: String.raw`\text{keep } \mathbf{x}_k \iff \underbrace{\frac{\sigma_{rk} + C}{\sigma_r\,\sigma_k + C} > T_s}_{\text{structure agrees}} \;\;\text{and}\;\; \underbrace{\left| h_r\!\left(l_k\right) - l_r \right| \le T_b}_{\text{brightness agrees}}, \qquad T_s = 0.8,\; T_b = 0.1,\; C = \tfrac{0.03^2}{2}`,
          where: "r = reference exposure; σ<sub>r</sub>, σ<sub>k</sub> = patch standard deviations, σ<sub>rk</sub> = their covariance (the structure term of SSIM); h<sub>r</sub> = histogram matching of exposure k's patch means to the reference's; the structure mask is then cleaned by a morphological opening (disk of radius 21). Patches where the reference itself is under- or over-exposed are always kept." }, null);
      s.appendChild(bars);
      s.appendChild(mapTable(rows, [inp,
        { label: "Structure agrees", src: (i) => (i === ref ? null : `${M}structure_ok_${pad(i)}.png`), empty: "reference" },
        { label: "Brightness agrees", src: (i) => (i === ref ? null : `${M}intensity_ok_${pad(i)}.png`), empty: "reference" },
        { label: "Kept (white)", src: (i) => (i === ref ? null : `${M}consistent_${pad(i)}.png`), empty: "reference" },
        { label: "Synthetic replacement", src: (i) => (i === ref ? null : `${M}latent_${pad(i)}.jpg`), empty: "reference" }]));
      box.appendChild(s);
    } else {
      box.appendChild(step("2 · No consistency check (baseline)",
        "The baseline is the static SPD-MEF: every patch of every exposure is used, so moving objects can ghost. It is the authors' code with patch replacement switched off.", null, null));
    }
    box.appendChild(step("3 · Weights for each part",
      "The fused <b>strength</b> is the largest strength among the patches (most contrast wins). The fused <b>structure</b> is a weighted average with weights strength^4, so high-contrast patches dominate. The fused <b>mean</b> is a weighted average with Gaussian weights that favour exposures whose global and local brightness are near 0.5. White = high weight.",
      { tex: String.raw`\hat c = \max_k c_k, \qquad \hat{\mathbf{s}} = \frac{\bar{\mathbf{s}}}{\lVert \bar{\mathbf{s}} \rVert},\;\; \bar{\mathbf{s}} = \frac{\sum_k c_k^{\,p}\, \mathbf{s}_k}{\sum_k c_k^{\,p}}, \qquad \hat l = \frac{\sum_k L_k\, l_k}{\sum_k L_k},\;\; L_k = \exp\!\left(-\frac{(\mu_k - 0.5)^2}{2\sigma_g^2} - \frac{(l_k - 0.5)^2}{2\sigma_l^2}\right)`,
        where: "p = 4, σ<sub>g</sub> = 0.2, σ<sub>l</sub> = 0.5; μ<sub>k</sub> = mean brightness of the whole exposure k, l<sub>k</sub> = mean of this patch. In the robust variant the sums run over the kept patches and their synthetic replacements." },
      mapTable(rows, [inp,
        { label: "Mean weight", src: (i) => `${M}mean_weight_${pad(i)}.png` },
        { label: "Structure weight", src: (i) => `${M}structure_weight_${pad(i)}.png` }])));
    box.appendChild(step("4 · Rebuild every patch and average the overlaps",
      `Each fused patch = fused strength × fused structure + fused mean; the overlapping patches are averaged and clipped to [0, 1]. ${metricLabel} = <b>${fmt(o.score)}</b>. Mean brightness ${fmt(o.diag && o.diag.mean_intensity, 2)}, near-black ${pct(o.diag && o.diag.near_black)}, near-white ${pct(o.diag && o.diag.near_white)}.`,
      { tex: String.raw`\hat{\mathbf{x}} = \hat c \cdot \hat{\mathbf{s}} + \hat l, \qquad F(\mathbf{p}) = \operatorname{clip}_{[0,1]}\!\left(\frac{1}{|\mathcal{P}(\mathbf{p})|} \sum_{\hat{\mathbf{x}} \,\ni\, \mathbf{p}} \hat{\mathbf{x}}(\mathbf{p})\right)`,
        where: "Every pixel p is the average of all fused patches 𝒫(p) that cover it (patches move 2 pixels at a time, so they overlap)." },
      h("div", { class: "strip big" }, `<figure><img loading="lazy" src="${o.large || o.img}" alt=""><figcaption>${LABEL[method]} result</figcaption></figure>`)));
    return box;
  }

  window.renderMethodSteps = function (scene, method, metricLabel) {
    return method === "mertens" ? mertensSteps(scene, metricLabel) : spdSteps(scene, method, metricLabel);
  };
})();
