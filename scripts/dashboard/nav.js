/* Global scene search (every page) and the sortable scene index (index page).
   Data: window.SCENES = [{id, ds, dsLabel, type, k, tags, s:{mertens, spd_baseline, spd_robust}, metric}]. */
(function () {
  const S = window.SCENES || [];
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const fmt = (v) => (v == null ? "–" : v.toFixed(3));
  const href = (r) => `explorer.html#/${r.ds}/${encodeURIComponent(r.id)}`;

  // ---- sidebar search with suggestions
  const side = document.querySelector(".sidebar");
  if (side && S.length) {
    const box = document.createElement("div");
    box.className = "gsearch";
    box.innerHTML = `<input type="search" placeholder="Find a scene…  ( / )" aria-label="Find a scene"><div class="sugg"></div>`;
    side.insertBefore(box, side.children[1]);
    const input = box.querySelector("input"), sugg = box.querySelector(".sugg");
    let sel = 0, hits = [];
    const render = () => {
      const q = input.value.trim().toLowerCase();
      if (!q) { sugg.innerHTML = ""; hits = []; return; }
      hits = S.filter((r) => r.id.toLowerCase().includes(q))
        .sort((a, b) => (a.id.toLowerCase().startsWith(q) ? 0 : 1) - (b.id.toLowerCase().startsWith(q) ? 0 : 1) || a.id.localeCompare(b.id))
        .slice(0, 12);
      sel = Math.min(sel, Math.max(0, hits.length - 1));
      sugg.innerHTML = hits.length
        ? hits.map((r, i) => `<a href="${href(r)}" class="${i === sel ? "on" : ""}"><b>${esc(r.id)}</b><span>${esc(r.dsLabel)}</span></a>`).join("")
        : `<div class="none">No scene matches</div>`;
    };
    input.addEventListener("input", () => { sel = 0; render(); });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { sel = Math.min(sel + 1, hits.length - 1); render(); e.preventDefault(); }
      if (e.key === "ArrowUp") { sel = Math.max(sel - 1, 0); render(); e.preventDefault(); }
      if (e.key === "Enter" && hits[sel]) { location.href = href(hits[sel]); input.value = ""; render(); }
      if (e.key === "Escape") { input.value = ""; render(); input.blur(); }
    });
    sugg.addEventListener("click", () => setTimeout(() => { input.value = ""; render(); }, 0));
    document.addEventListener("keydown", (e) => {
      if (e.key === "/" && !/INPUT|SELECT|TEXTAREA/.test(document.activeElement.tagName)) { e.preventDefault(); input.focus(); }
    });
  }

  // ---- scene index table
  const host = document.getElementById("scene-index");
  if (!host) return;
  const state = { q: "", ds: "", type: "", sort: "id", dir: 1 };
  const types = { static: "static", moving: "moving objects", camera: "camera motion" };
  host.innerHTML = `<div class="toolbar idx">
      <input type="search" placeholder="Filter by name…" aria-label="Filter by name">
      <select aria-label="Dataset"><option value="">All datasets</option>${[...new Set(S.map((r) => r.ds))].map((d) => `<option value="${d}">${esc(S.find((r) => r.ds === d).dsLabel)}</option>`).join("")}</select>
      <select aria-label="Scene type"><option value="">All types</option>${Object.entries(types).map(([k, v]) => `<option value="${k}">${v}</option>`).join("")}</select>
      <span class="count"></span></div>
    <div class="letters"></div>
    <div class="table-wrap"><table class="idx-table"><thead><tr>
      <th data-k="id">Scene</th><th data-k="ds">Dataset</th><th data-k="type">Type</th><th data-k="k" class="num">Exposures</th>
      <th data-k="mertens" class="num">Mertens</th><th data-k="spd_baseline" class="num">SPD baseline</th><th data-k="spd_robust" class="num">SPD robust</th>
      <th data-k="gap" class="num">Robust − Mertens</th><th>Flags</th></tr></thead><tbody></tbody></table></div>`;
  const [q, dsSel, typeSel] = host.querySelectorAll("input, select");
  const body = host.querySelector("tbody");
  const val = (r, k) => (k === "id" ? r.id.toLowerCase() : k === "ds" ? r.dsLabel : k === "type" ? r.type : k === "k" ? r.k
    : k === "gap" ? (r.s.spd_robust != null && r.s.mertens != null ? r.s.spd_robust - r.s.mertens : null) : r.s[k]);
  function draw() {
    let rows = S.filter((r) => (!state.q || r.id.toLowerCase().includes(state.q)) && (!state.ds || r.ds === state.ds) && (!state.type || r.type === state.type));
    rows.sort((a, b) => {
      const x = val(a, state.sort), y = val(b, state.sort);
      if (x == null) return 1; if (y == null) return -1;
      return (x < y ? -1 : x > y ? 1 : 0) * state.dir;
    });
    host.querySelector(".count").textContent = `${rows.length} of ${S.length} scenes · click a column to sort · scores use each dataset's main metric`;
    let letter = "";
    body.innerHTML = rows.map((r) => {
      const first = r.id[0].toUpperCase();
      const anchor = state.sort === "id" && first !== letter ? ` id="L-${(letter = first)}"` : "";
      const gap = val(r, "gap");
      return `<tr${anchor}><td><a href="${href(r)}"><b>${esc(r.id)}</b></a></td><td>${esc(r.dsLabel)} <span class="muted small">${esc(r.metric)}</span></td>
        <td><span class="badge ${r.type}">${types[r.type] || r.type}</span></td><td class="num">${r.k}</td>
        <td class="num">${fmt(r.s.mertens)}</td><td class="num">${fmt(r.s.spd_baseline)}</td><td class="num">${fmt(r.s.spd_robust)}</td>
        <td class="num" style="color:${gap == null ? "" : gap < -0.02 ? "var(--bad)" : gap > 0.02 ? "var(--good)" : ""}">${gap == null ? "–" : (gap >= 0 ? "+" : "") + gap.toFixed(3)}</td>
        <td>${r.tags.map((t) => `<span class="badge fail">${esc(t)}</span>`).join(" ")}</td></tr>`;
    }).join("");
    const letters = [...new Set(rows.map((r) => r.id[0].toUpperCase()))].sort();
    host.querySelector(".letters").innerHTML = state.sort === "id"
      ? letters.map((l) => `<a href="#L-${l}">${l}</a>`).join("") : "";
    host.querySelectorAll("th[data-k]").forEach((th) => th.classList.toggle("sorted", th.dataset.k === state.sort));
  }
  q.addEventListener("input", (e) => { state.q = e.target.value.trim().toLowerCase(); draw(); });
  dsSel.addEventListener("change", (e) => { state.ds = e.target.value; draw(); });
  typeSel.addEventListener("change", (e) => { state.type = e.target.value; draw(); });
  host.querySelectorAll("th[data-k]").forEach((th) => th.addEventListener("click", () => {
    const k = th.dataset.k;
    state.dir = state.sort === k ? -state.dir : 1; state.sort = k; draw();
  }));
  draw();
})();
