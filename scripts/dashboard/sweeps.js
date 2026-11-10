/* Hyperparameter sweeps: one chart per parameter. Data: window.SWEEPS (explore.py summarise). */
(function () {
  const C = window.Charts;
  const root = document.getElementById("sweeps");
  if (!root) return;
  [[window.SWEEPS, "Quick sweep: every setting, 30 scenes"], [window.SWEEPS_FULL, "Focused full sweep: all 150 scenes"]].forEach(([S, heading]) => {
  if (!S) return;
  const top = document.createElement("h2"); top.textContent = heading; top.style.marginTop = "34px"; root.appendChild(top);
  const LABEL = { mertens: "Mertens", spd_baseline: "SPD-MEF baseline", spd_robust: "SPD-MEF robust" };
  Object.entries(S.datasets).forEach(([ds, methods]) => {
    const h = document.createElement("h2");
    h.textContent = `${S.labels[ds] || ds} · mean ${S.metric[ds]} over ${S.scenes[ds]} scenes`; h.style.fontSize = "16px";
    root.appendChild(h);
    const grid = document.createElement("div"); grid.className = "chart-grid"; root.appendChild(grid);
    Object.entries(methods).forEach(([m, params]) => {
      Object.entries(params).forEach(([p, rows]) => {
        const c = document.createElement("div"); c.className = "chart";
        const best = rows.reduce((a, b) => (b.mean > a.mean ? b : a), rows[0]);
        c.innerHTML = `<h4>${LABEL[m]} · ${p}</h4><div class="sub">default ${rows.find((r) => r.default) ? rows.find((r) => r.default).value : "?"}; best ${best.value} (${C.fmt(best.mean, 4)}); mean score per value (paired intervals in the tables above)</div>`;
        grid.appendChild(c);
        C.lines(c, { xs: rows.map((r) => r.value), series: [{ key: m, label: LABEL[m], values: rows.map((r) => r.mean) }], digits: 3, xLabel: p });
      });
    });
  });
  });
})();
