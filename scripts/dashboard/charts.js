/* Tiny dependency-free SVG charts for the MEIF dashboard (offline). */
(function () {
  const NS = "http://www.w3.org/2000/svg";
  const COLORS = {
    mertens: "#2f62b0", spd_baseline: "#c27a1e", spd_robust: "#23855f",
    merge_mertens: "#7b61b4", published: "#9aa0aa", ours: "#1f3a5f",
  };
  const LABELS = {
    mertens: "Mertens", spd_baseline: "SPD-MEF baseline", spd_robust: "SPD-MEF robust",
    merge_mertens: "OpenCV MergeMertens",
  };
  let tip;
  function tooltip(evt, html) {
    if (!tip) { tip = document.createElement("div"); tip.className = "tip"; document.body.appendChild(tip); }
    if (!html) { tip.style.display = "none"; return; }
    tip.innerHTML = html; tip.style.display = "block";
    tip.style.left = evt.clientX + 12 + "px"; tip.style.top = evt.clientY + 12 + "px";
  }
  function el(name, attrs, parent) {
    const e = document.createElementNS(NS, name);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(e);
    return e;
  }
  function text(parent, x, y, s, attrs) {
    const t = el("text", Object.assign({ x, y }, attrs || {}), parent);
    t.textContent = s; return t;
  }
  function scale(d0, d1, r0, r1) {
    const f = (v) => r0 + ((v - d0) / (d1 - d0 || 1)) * (r1 - r0);
    f.domain = [d0, d1]; return f;
  }
  function nice(lo, hi, n) {
    const span = hi - lo || 1, step0 = span / (n || 5);
    const mag = Math.pow(10, Math.floor(Math.log10(step0)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0);
    const ticks = [];
    for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-12; v += step) ticks.push(+v.toFixed(10));
    return ticks;
  }
  function fmt(v, d) { return v == null || isNaN(v) ? "–" : (+v).toFixed(d == null ? 3 : d); }
  function frame(container, w, h, m) {
    const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, role: "img" });
    container.appendChild(svg);
    return { svg, w, h, m, iw: w - m.l - m.r, ih: h - m.t - m.b };
  }
  function yAxis(f, y, ticks, digits) {
    const g = el("g", { class: "grid" }, f.svg);
    const a = el("g", { class: "axis" }, f.svg);
    ticks.forEach((t) => {
      el("line", { x1: f.m.l, x2: f.w - f.m.r, y1: y(t), y2: y(t) }, g);
      text(a, f.m.l - 6, y(t) + 4, fmt(t, digits), { "text-anchor": "end" });
    });
  }
  function legend(container, keys, labels) {
    const d = document.createElement("div"); d.className = "legend";
    keys.forEach((k) => {
      const s = document.createElement("span");
      s.innerHTML = `<i style="background:${COLORS[k] || k}"></i>${(labels && labels[k]) || LABELS[k] || k}`;
      d.appendChild(s);
    });
    container.appendChild(d);
  }

  /* grouped bars: groups=[{label, values:{key:v}}], keys=[...] */
  function bars(container, { groups, keys, labels, yLabel, domain, digits, height, ci }) {
    legend(container, keys, labels);
    const f = frame(container, 760, height || 280, { l: 52, r: 10, t: 10, b: 46 });
    const all = groups.flatMap((g) => keys.map((k) => g.values[k])).filter((v) => v != null && !isNaN(v));
    let lo = domain ? domain[0] : Math.min(...all), hi = domain ? domain[1] : Math.max(...all);
    if (!domain) { const pad = (hi - lo) * 0.15 || 0.01; lo -= pad; hi += pad; }
    const y = scale(lo, hi, f.m.t + f.ih, f.m.t);
    yAxis(f, y, nice(lo, hi, 5), digits);
    const gw = f.iw / groups.length, bw = Math.min(26, (gw * 0.75) / keys.length);
    groups.forEach((g, i) => {
      const x0 = f.m.l + i * gw + (gw - bw * keys.length) / 2;
      keys.forEach((k, j) => {
        const v = g.values[k]; if (v == null || isNaN(v)) return;
        const r = el("rect", {
          x: x0 + j * bw + 1, width: bw - 2, y: Math.min(y(v), y(lo)), height: Math.abs(y(lo) - y(v)),
          fill: COLORS[k] || "#888", rx: 2,
        }, f.svg);
        r.addEventListener("mousemove", (e) => tooltip(e, `${g.label} · ${(labels && labels[k]) || LABELS[k] || k}: <b>${fmt(v, digits)}</b>`));
        r.addEventListener("mouseleave", (e) => tooltip(e));
        if (ci && g.ci && g.ci[k]) {
          const [a, b] = g.ci[k], cx = x0 + j * bw + bw / 2;
          el("line", { x1: cx, x2: cx, y1: y(a), y2: y(b), stroke: "#333", "stroke-width": 1 }, f.svg);
        }
      });
      const t = text(f.svg, f.m.l + i * gw + gw / 2, f.h - f.m.b + 16, g.label, { "text-anchor": "middle" });
      t.style.fill = "#3c4049";
    });
    if (yLabel) text(f.svg, 12, f.m.t + f.ih / 2, yLabel, { transform: `rotate(-90 12 ${f.m.t + f.ih / 2})`, "text-anchor": "middle" });
  }

  /* scatter: points=[{x,y,label,href,color}], diagonal */
  function scatter(container, { points, xLabel, yLabel, diagonal, digits, onClick }) {
    const f = frame(container, 520, 400, { l: 54, r: 14, t: 10, b: 44 });
    const xs = points.map((p) => p.x), ys = points.map((p) => p.y);
    let lo = Math.min(...xs, ...ys), hi = Math.max(...xs, ...ys);
    const pad = (hi - lo) * 0.05 || 0.01; lo -= pad; hi += pad;
    const x = scale(lo, hi, f.m.l, f.m.l + f.iw), y = scale(lo, hi, f.m.t + f.ih, f.m.t);
    const ticks = nice(lo, hi, 5);
    yAxis(f, y, ticks, digits);
    const a = el("g", { class: "axis" }, f.svg);
    ticks.forEach((t) => text(a, x(t), f.h - f.m.b + 16, fmt(t, digits), { "text-anchor": "middle" }));
    if (diagonal) el("line", { x1: x(lo), y1: y(lo), x2: x(hi), y2: y(hi), stroke: "#bbb", "stroke-dasharray": "4 4" }, f.svg);
    points.forEach((p) => {
      const c = el("circle", { cx: x(p.x), cy: y(p.y), r: 4.2, fill: p.color || COLORS.ours, "fill-opacity": 0.75, stroke: "#fff", "stroke-width": 1 }, f.svg);
      c.style.cursor = onClick ? "pointer" : "default";
      c.addEventListener("mousemove", (e) => tooltip(e, `${p.label}<br>${fmt(p.x, digits)} → ${fmt(p.y, digits)}`));
      c.addEventListener("mouseleave", (e) => tooltip(e));
      if (onClick) c.addEventListener("click", () => onClick(p));
    });
    text(f.svg, f.m.l + f.iw / 2, f.h - 6, xLabel || "", { "text-anchor": "middle" });
    text(f.svg, 12, f.m.t + f.ih / 2, yLabel || "", { transform: `rotate(-90 12 ${f.m.t + f.ih / 2})`, "text-anchor": "middle" });
  }

  /* strip plot: series=[{key,label,values:[{v,label}]}] with mean tick */
  function strip(container, { series, yLabel, digits, domain, onClick }) {
    legend(container, series.map((s) => s.key), Object.fromEntries(series.map((s) => [s.key, s.label])));
    const f = frame(container, 760, 300, { l: 52, r: 10, t: 10, b: 36 });
    const all = series.flatMap((s) => s.values.map((p) => p.v));
    let lo = domain ? domain[0] : Math.min(...all), hi = domain ? domain[1] : Math.max(...all);
    if (!domain) { const pad = (hi - lo) * 0.06 || 0.01; lo -= pad; hi += pad; }
    const y = scale(lo, hi, f.m.t + f.ih, f.m.t);
    yAxis(f, y, nice(lo, hi, 5), digits);
    const gw = f.iw / series.length;
    series.forEach((s, i) => {
      const cx = f.m.l + gw * i + gw / 2;
      s.values.forEach((p, j) => {
        const jitter = (((j * 2654435761) % 1000) / 1000 - 0.5) * gw * 0.45;
        const c = el("circle", { cx: cx + jitter, cy: y(p.v), r: 3.3, fill: COLORS[s.key] || s.color || "#777", "fill-opacity": 0.55 }, f.svg);
        c.addEventListener("mousemove", (e) => tooltip(e, `${p.label}: <b>${fmt(p.v, digits)}</b>`));
        c.addEventListener("mouseleave", (e) => tooltip(e));
        if (onClick) { c.style.cursor = "pointer"; c.addEventListener("click", () => onClick(p)); }
      });
      const mean = s.values.reduce((a, p) => a + p.v, 0) / (s.values.length || 1);
      el("line", { x1: cx - gw * 0.3, x2: cx + gw * 0.3, y1: y(mean), y2: y(mean), stroke: "#17191e", "stroke-width": 2 }, f.svg);
      text(f.svg, cx, f.h - f.m.b + 16, `${s.label} (mean ${fmt(mean, digits)})`, { "text-anchor": "middle" }).style.fill = "#3c4049";
    });
    if (yLabel) text(f.svg, 12, f.m.t + f.ih / 2, yLabel, { transform: `rotate(-90 12 ${f.m.t + f.ih / 2})`, "text-anchor": "middle" });
  }

  /* lines: xs=[...labels], series=[{key,label,values:[...]}] */
  function lines(container, { xs, series, yLabel, digits, domain, xLabel }) {
    legend(container, series.map((s) => s.key), Object.fromEntries(series.map((s) => [s.key, s.label])));
    const f = frame(container, 760, 280, { l: 52, r: 16, t: 10, b: 44 });
    const all = series.flatMap((s) => s.values).filter((v) => v != null && !isNaN(v));
    let lo = domain ? domain[0] : Math.min(...all), hi = domain ? domain[1] : Math.max(...all);
    if (!domain) { const pad = (hi - lo) * 0.1 || 0.01; lo -= pad; hi += pad; }
    const y = scale(lo, hi, f.m.t + f.ih, f.m.t);
    const x = (i) => f.m.l + (xs.length === 1 ? f.iw / 2 : (i * f.iw) / (xs.length - 1));
    yAxis(f, y, nice(lo, hi, 5), digits);
    xs.forEach((l, i) => text(f.svg, x(i), f.h - f.m.b + 16, String(l), { "text-anchor": "middle" }));
    series.forEach((s) => {
      const pts = s.values.map((v, i) => (v == null || isNaN(v) ? null : [x(i), y(v)])).filter(Boolean);
      el("polyline", { points: pts.map((p) => p.join(",")).join(" "), fill: "none", stroke: COLORS[s.key] || s.color || "#666", "stroke-width": 2 }, f.svg);
      s.values.forEach((v, i) => {
        if (v == null || isNaN(v)) return;
        const c = el("circle", { cx: x(i), cy: y(v), r: 3.5, fill: COLORS[s.key] || s.color || "#666" }, f.svg);
        c.addEventListener("mousemove", (e) => tooltip(e, `${s.label} · ${xs[i]}: <b>${fmt(v, digits)}</b>`));
        c.addEventListener("mouseleave", (e) => tooltip(e));
      });
    });
    if (xLabel) text(f.svg, f.m.l + f.iw / 2, f.h - 6, xLabel, { "text-anchor": "middle" });
    if (yLabel) text(f.svg, 12, f.m.t + f.ih / 2, yLabel, { transform: `rotate(-90 12 ${f.m.t + f.ih / 2})`, "text-anchor": "middle" });
  }

  /* horizontal ranking: rows=[{label,v,key}] sorted desc */
  function ranking(container, { rows, digits, domain, highlight }) {
    const h = 22 * rows.length + 30;
    const f = frame(container, 760, h, { l: 150, r: 60, t: 6, b: 24 });
    const vs = rows.map((r) => r.v);
    const lo = domain ? domain[0] : Math.min(...vs) - (Math.max(...vs) - Math.min(...vs)) * 0.1;
    const hi = domain ? domain[1] : Math.max(...vs);
    const x = scale(lo, hi, f.m.l, f.m.l + f.iw);
    rows.forEach((r, i) => {
      const yy = f.m.t + i * 22;
      const col = COLORS[r.key] || (highlight && highlight(r) ? COLORS.ours : COLORS.published);
      el("rect", { x: f.m.l, y: yy + 3, width: Math.max(1, x(r.v) - f.m.l), height: 15, fill: col, rx: 2, "fill-opacity": 0.85 }, f.svg);
      const t = text(f.svg, f.m.l - 8, yy + 15, r.label, { "text-anchor": "end" });
      if (COLORS[r.key] || (highlight && highlight(r))) { t.style.fill = "#17191e"; t.style.fontWeight = 600; }
      text(f.svg, x(r.v) + 6, yy + 15, fmt(r.v, digits));
    });
  }

  window.Charts = { bars, scatter, strip, lines, ranking, COLORS, LABELS, fmt };
})();
