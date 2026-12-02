/* Scene explorer: pick a dataset, scroll scenes, open one to compare outputs and see
   every intermediate step of both methods. Data: window.EXPLORER (data/explorer.js). */
(function () {
  const D = window.EXPLORER;
  const root = document.getElementById("explorer");
  const C = window.Charts;
  const METHODS = ["mertens", "spd_baseline", "spd_robust"];
  const LABEL = { mertens: "Mertens", spd_baseline: "SPD-MEF baseline", spd_robust: "SPD-MEF robust" };
  const PAGE = 20;
  const state = { ds: D.datasets[0].key, type: "all", fail: false, tag: "", sort: "name", q: "", shown: PAGE };
  const fmt = (v, d = 3) => (v == null || isNaN(v) ? "–" : (+v).toFixed(d));
  const pct = (v) => (v == null || isNaN(v) ? "–" : (100 * v).toFixed(1) + "%");
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const ds = () => D.datasets.find((d) => d.key === state.ds);
  const score = (scene, m) => (scene.out[m] && scene.out[m].score != null ? scene.out[m].score : null);

  function h(tag, attrs, html) {
    const e = document.createElement(tag);
    for (const k in attrs || {}) {
      if (k === "on") for (const ev in attrs.on) e.addEventListener(ev, attrs.on[ev]);
      else if (k === "class") e.className = attrs[k];
      else e.setAttribute(k, attrs[k]);
    }
    if (html != null) e.innerHTML = html;
    return e;
  }
  function typeBadge(t) {
    const label = { moving: "moving objects", static: "static", camera: "camera motion" }[t] || t;
    return `<span class="badge ${t}">${label}</span>`;
  }
  function tagBadges(s) { return s.tags.map((t) => `<span class="badge fail">${esc(t)}</span>`).join(" "); }

  // ------------------------------------------------------------ list view
  function filtered() {
    const d = ds();
    let list = d.scenes.filter((s) => {
      if (state.type !== "all" && s.type !== state.type) return false;
      if (state.fail && !s.tags.length) return false;
      if (state.tag && !s.tags.includes(state.tag)) return false;
      if (state.q && !s.id.toLowerCase().includes(state.q.toLowerCase())) return false;
      return true;
    });
    const key = state.sort;
    const val = (s) => {
      if (key === "name") return s.id.toLowerCase();
      if (key === "gap") return score(s, "spd_robust") - score(s, "mertens");
      if (key === "rejected") return s.rejected == null ? -1 : s.rejected;
      if (key === "k") return s.k;
      return score(s, key);
    };
    list.sort((a, b) => {
      const va = val(a), vb = val(b);
      if (key === "name") return va < vb ? -1 : va > vb ? 1 : 0;
      if (va == null || isNaN(va)) return 1;
      if (vb == null || isNaN(vb)) return -1;
      return key === "rejected" || key === "k" ? vb - va : va - vb; // scores: worst first
    });
    return list;
  }

  function toolbar() {
    const bar = h("div", { class: "toolbar" });
    const seg = h("div", { class: "seg" });
    D.datasets.forEach((d) => {
      seg.appendChild(h("button", {
        class: d.key === state.ds ? "on" : "",
        on: { click: () => { state.ds = d.key; state.shown = PAGE; state.tag = ""; go(`#/${d.key}`); } },
      }, `${d.label}<span class="n">${d.scenes.length}</span>`));
    });
    bar.appendChild(seg);
    const types = h("select", { "aria-label": "Scene type", on: { change: (e) => { state.type = e.target.value; state.shown = PAGE; list(); } } },
      ["all", "static", "moving", "camera"].map((t) => `<option value="${t}" ${state.type === t ? "selected" : ""}>${{ all: "All scene types", static: "Static scenes", moving: "Moving objects", camera: "Camera motion" }[t]}</option>`).join(""));
    bar.appendChild(types);
    const tags = [...new Set(ds().scenes.flatMap((s) => s.tags))].sort();
    bar.appendChild(h("select", { "aria-label": "Failure tag", on: { change: (e) => { state.tag = e.target.value; state.shown = PAGE; list(); } } },
      `<option value="">All failure tags</option>` + tags.map((t) => `<option ${state.tag === t ? "selected" : ""}>${esc(t)}</option>`).join("")));
    const chk = h("label", { class: "chk" }, `<input type="checkbox" ${state.fail ? "checked" : ""}> Failure cases only`);
    chk.querySelector("input").addEventListener("change", (e) => { state.fail = e.target.checked; state.shown = PAGE; list(); });
    bar.appendChild(chk);
    const metric = ds().metricLabel;
    bar.appendChild(h("select", { "aria-label": "Sort", on: { change: (e) => { state.sort = e.target.value; list(); } } },
      [["name", "Sort: name"], ["mertens", `Sort: ${metric} Mertens (worst first)`], ["spd_robust", `Sort: ${metric} SPD robust (worst first)`],
       ["spd_baseline", `Sort: ${metric} SPD baseline (worst first)`], ["gap", "Sort: SPD robust − Mertens (most negative first)"],
       ["rejected", "Sort: SPD patches replaced (most first)"], ["k", "Sort: number of exposures"]]
        .map(([v, l]) => `<option value="${v}" ${state.sort === v ? "selected" : ""}>${l}</option>`).join("")));
    const q = h("input", { type: "search", placeholder: "Search scene…", value: state.q });
    q.addEventListener("input", (e) => { state.q = e.target.value; state.shown = PAGE; renderList(); });
    bar.appendChild(q);
    bar.appendChild(h("span", { class: "count", id: "count" }));
    return bar;
  }

  function sceneCard(s) {
    const d = ds();
    const best = METHODS.filter((m) => score(s, m) != null).sort((a, b) => score(s, b) - score(s, a))[0];
    const card = h("div", { class: "scene", tabindex: 0, on: { click: () => go(`#/${d.key}/${encodeURIComponent(s.id)}`), keydown: (e) => { if (e.key === "Enter") go(`#/${d.key}/${encodeURIComponent(s.id)}`); } } });
    card.appendChild(h("div", { class: "scene-head" },
      `<b>${esc(s.id)}</b> ${typeBadge(s.type)} ${tagBadges(s)} <span class="meta">${s.k} exposures · ${s.w}×${s.h}${s.rejected != null ? ` · SPD replaced ${pct(s.rejected)} of patches` : ""}</span>`));
    const rows = h("div", { class: "rows" });
    const ins = h("div", { class: "strip small" });
    s.inputs.forEach((inp, i) => ins.appendChild(h("figure", {}, `<img loading="lazy" src="${inp.src}" alt=""><figcaption>Exposure ${i + 1} · mean ${fmt(inp.luma, 2)}</figcaption>`)));
    const outs = h("div", { class: "strip" });
    METHODS.forEach((m) => {
      const o = s.out[m]; if (!o) return;
      outs.appendChild(h("figure", { class: m === best ? "best" : "" },
        `<img loading="lazy" src="${o.img}" alt=""><figcaption><span class="badge method-${m}">${LABEL[m]}</span> <b>${fmt(o.score)}</b>${m === best ? ' <span class="muted">best</span>' : ""}</figcaption>`));
    });
    rows.append(h("div", { class: "rowlab" }, "Inputs"), ins, h("div", { class: "rowlab" }, "Outputs"), outs);
    card.appendChild(rows);
    return card;
  }

  let current = [];
  function renderList() {
    current = filtered();
    const listEl = root.querySelector(".scene-list");
    listEl.innerHTML = "";
    const n = Math.min(state.shown, current.length);
    current.slice(0, n).forEach((s) => listEl.appendChild(sceneCard(s)));
    root.querySelector("#count").textContent = `${current.length} of ${ds().scenes.length} scenes`;
    const more = root.querySelector(".more");
    more.innerHTML = "";
    if (current.length > n) {
      more.appendChild(h("button", { class: "btn", on: { click: () => { state.shown += PAGE; renderList(); } } }, `Show ${Math.min(PAGE, current.length - n)} more`));
    }
    if (!current.length) listEl.innerHTML = `<div class="empty">No scenes match these filters.</div>`;
  }

  function list() {
    root.innerHTML = "";
    const d = ds();
    root.appendChild(h("div", {}, `<div class="kicker">Scene explorer</div><h1>${esc(d.title)}</h1><p class="lede">${d.note}</p>`));
    root.appendChild(toolbar());
    root.appendChild(h("div", { class: "scene-list" }));
    root.appendChild(h("div", { class: "more" }));
    renderList();
  }

  // ------------------------------------------------------------ comparison viewer
  function viewer(scene, options) {
    const wrap = h("div");
    const bar = h("div", { class: "viewer-bar" });
    const opts = options.map((o, i) => `<option value="${i}">${esc(o.label)}</option>`).join("");
    const selA = h("select", { "aria-label": "Left image" }, opts);
    const selB = h("select", { "aria-label": "Right image" }, opts);
    selA.value = String(options.findIndex((o) => o.key === "mertens"));
    selB.value = String(options.findIndex((o) => o.key === "spd_robust"));
    const mode = h("div", { class: "seg" }, `<button class="on" data-m="slider">Slider</button><button data-m="side">Side by side</button>`);
    const pixel = h("label", { class: "chk" }, `<input type="checkbox"> Pixels (no smoothing)`);
    const reset = h("button", { class: "btn" }, "Fit");
    const one = h("button", { class: "btn" }, "1:1");
    bar.append("Left", selA, "Right", selB, mode, one, reset, pixel);
    bar.appendChild(h("span", { class: "muted small" }, "Scroll to zoom · drag to pan · drag the handle to compare"));
    wrap.appendChild(bar);
    const host = h("div");
    wrap.appendChild(host);

    const W = scene.w, H = scene.h;
    let s = 1, tx = 0, ty = 0, split = 0.5, m = "slider";
    let views = [];
    function apply() {
      views.forEach((v) => {
        v.imgs.forEach((img) => { img.style.transform = `translate(${tx}px,${ty}px) scale(${s})`; });
        if (v.top) v.top.style.clipPath = `inset(0 0 0 ${split * v.el.clientWidth}px)`;
        if (v.handle) v.handle.style.left = `${split * v.el.clientWidth - 1}px`;
        if (v.zoom) v.zoom.textContent = `${Math.round(s * 100)}%`;
      });
    }
    function fit() {
      const v = views[0]; if (!v) return;
      const cw = v.el.clientWidth, ch = v.el.clientHeight;
      s = Math.min(cw / W, ch / H); tx = (cw - W * s) / 2; ty = (ch - H * s) / 2; apply();
    }
    function oneToOne() {
      const v = views[0]; if (!v) return;
      const cw = v.el.clientWidth, ch = v.el.clientHeight;
      const cx = (cw / 2 - tx) / s, cy = (ch / 2 - ty) / s;
      s = 1; tx = cw / 2 - cx; ty = ch / 2 - cy; apply();
    }
    function img(src) {
      const i = h("img", { src, alt: "", draggable: "false" });
      i.style.width = W + "px"; i.style.height = H + "px"; i.style.transformOrigin = "0 0"; i.style.position = "absolute";
      return i;
    }
    function bind(el) {
      el.addEventListener("wheel", (e) => {
        e.preventDefault();
        const r = el.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
        const f = Math.exp(-e.deltaY * 0.0015), ns = Math.min(16, Math.max(0.05, s * f));
        tx = mx - ((mx - tx) * ns) / s; ty = my - ((my - ty) * ns) / s; s = ns; apply();
      }, { passive: false });
      let drag = null;
      el.addEventListener("pointerdown", (e) => {
        const r = el.getBoundingClientRect();
        const onHandle = m === "slider" && Math.abs(e.clientX - r.left - split * el.clientWidth) < 14;
        drag = { x: e.clientX, y: e.clientY, tx, ty, handle: onHandle, left: r.left, w: r.width };
        el.setPointerCapture(e.pointerId); el.classList.add("grabbing");
      });
      el.addEventListener("pointermove", (e) => {
        if (!drag) return;
        if (drag.handle) split = Math.min(1, Math.max(0, (e.clientX - drag.left) / drag.w));
        else { tx = drag.tx + e.clientX - drag.x; ty = drag.ty + e.clientY - drag.y; }
        apply();
      });
      el.addEventListener("pointerup", () => { drag = null; el.classList.remove("grabbing"); });
    }
    function build() {
      host.innerHTML = ""; views = [];
      const a = options[+selA.value], b = options[+selB.value];
      if (m === "slider") {
        const el = h("div", { class: "viewer" });
        const ia = img(a.full), ib = img(b.full);
        const bottom = h("div", { class: "stage" }); bottom.appendChild(ia);
        const top = h("div", { class: "stage" }); top.appendChild(ib);
        top.style.width = "100%"; top.style.height = "100%"; bottom.style.width = "100%"; bottom.style.height = "100%";
        const handle = h("div", { class: "handle" });
        const zoom = h("div", { class: "zoom" });
        el.append(bottom, top, handle, h("div", { class: "lab l" }, esc(a.label)), h("div", { class: "lab r" }, esc(b.label)), zoom);
        host.appendChild(el); bind(el);
        views.push({ el, imgs: [ia, ib], top, handle, zoom });
      } else {
        const grid = h("div", { class: "side-by-side" });
        [a, b].forEach((o, i) => {
          const el = h("div", { class: "viewer" });
          const im = img(o.full); const st = h("div", { class: "stage" }); st.appendChild(im);
          const zoom = h("div", { class: "zoom" });
          el.append(st, h("div", { class: "lab l" }, esc(o.label)), zoom);
          grid.appendChild(el); bind(el);
          views.push({ el, imgs: [im], zoom });
        });
        host.appendChild(grid);
      }
      requestAnimationFrame(fit);
    }
    selA.addEventListener("change", build); selB.addEventListener("change", build);
    mode.querySelectorAll("button").forEach((b) => b.addEventListener("click", () => {
      mode.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); m = b.dataset.m; build();
    }));
    reset.addEventListener("click", fit); one.addEventListener("click", oneToOne);
    pixel.querySelector("input").addEventListener("change", (e) => views.forEach((v) => v.el.classList.toggle("pixel", e.target.checked)));
    window.addEventListener("resize", fit);
    wrap.setB = (key) => { const i = options.findIndex((o) => o.key === key); if (i >= 0) { selB.value = String(i); build(); wrap.scrollIntoView({ behavior: "smooth", block: "start" }); } };
    build();
    return wrap;
  }

  // ------------------------------------------------------------ detail view
  function detail(id) {
    const d = ds();
    const list = current.length ? current : filtered();
    const scene = d.scenes.find((s) => s.id === id);
    if (!scene) { list(); return; }
    const idx = list.findIndex((s) => s.id === id);
    root.innerHTML = "";
    const prev = idx > 0 ? list[idx - 1] : null, next = idx >= 0 && idx < list.length - 1 ? list[idx + 1] : null;
    const head = h("div", { class: "detail-head" },
      `<button class="btn" id="back">← ${esc(d.label)} scenes</button><h1>${esc(scene.id)}</h1> ${typeBadge(scene.type)} ${tagBadges(scene)}`);
    const nav = h("div", { class: "nav" });
    nav.appendChild(h("button", { class: "btn", ...(prev ? {} : { disabled: "" }), on: { click: () => prev && go(`#/${d.key}/${encodeURIComponent(prev.id)}`) } }, "← Previous"));
    nav.appendChild(h("button", { class: "btn", ...(next ? {} : { disabled: "" }), on: { click: () => next && go(`#/${d.key}/${encodeURIComponent(next.id)}`) } }, "Next →"));
    head.appendChild(nav);
    root.appendChild(head);
    head.querySelector("#back").addEventListener("click", () => go(`#/${d.key}`));
    root.appendChild(h("p", { class: "muted small" },
      `${d.label} · ${scene.k} exposures · ${scene.w}×${scene.h} px · <span class="kbd">←</span> <span class="kbd">→</span> previous/next · <span class="kbd">Esc</span> back`));
    if (scene.note) root.appendChild(h("div", { class: "callout" }, scene.note));

    // metrics table
    const metricCols = d.metrics;
    const rows = METHODS.filter((m) => scene.out[m]).map((m) => {
      const o = scene.out[m];
      return `<tr><td><span class="badge method-${m}">${LABEL[m]}</span></td>${metricCols.map((mc) => `<td class="num">${fmt(o.scores && o.scores[mc.key])}</td>`).join("")}
        <td class="num">${fmt(o.diag && o.diag.mean_intensity, 2)}</td><td class="num">${pct(o.diag && o.diag.near_black)}</td><td class="num">${pct(o.diag && o.diag.near_white)}</td>
        <td class="num">${o.steps && o.steps.rejected_fraction ? pct(o.steps.rejected_fraction.reduce((a, b) => a + b, 0) / Math.max(1, o.steps.rejected_fraction.length - 1)) : "–"}</td>
        <td class="num">${fmt(o.seconds, 1)} s</td></tr>`;
    }).join("");
    const sec1 = h("div", { class: "section" }, `<h2>Scores</h2><p class="sub">Official MATLAB metric code on the RGB8 output. Higher is better. "Replaced" is the mean share of non-reference patches SPD swapped for synthetic ones. Times are MATLAB wall time of the authors' code on this laptop.</p>
      <div class="table-wrap"><table><tr><th>Method</th>${metricCols.map((mc) => `<th class="num">${mc.label}</th>`).join("")}<th class="num">Mean brightness</th><th class="num">Near-black</th><th class="num">Near-white</th><th class="num">Replaced</th><th class="num">Fusion time</th></tr>${rows}</table></div>`);
    root.appendChild(sec1);

    // viewer
    const options = [];
    METHODS.forEach((m) => scene.out[m] && options.push({ key: m, label: LABEL[m], full: scene.out[m].full }));
    scene.inputs.forEach((inp, i) => options.push({ key: `in${i}`, label: `Exposure ${i + 1}`, full: inp.full || inp.src }));
    (scene.published || []).forEach((p) => options.push({ key: `pub:${p.name}`, label: `${p.name} (published)`, full: p.img }));
    const sec2 = h("div", { class: "section" }, `<h2>Compare</h2><p class="sub">Any two of: our three outputs, the input exposures and the published outputs of other methods. Full-resolution images.</p>`);
    const v = viewer(scene, options);
    sec2.appendChild(v);
    root.appendChild(sec2);

    // inputs
    const sec3 = h("div", { class: "section" }, `<h2>Input exposures</h2><p class="sub">Darkest first, as both methods receive them.</p>`);
    const strip = h("div", { class: "strip big" });
    scene.inputs.forEach((inp, i) => strip.appendChild(h("figure", {}, `<img loading="lazy" src="${inp.src}" alt=""><figcaption>Exposure ${i + 1} · mean ${fmt(inp.luma, 2)}</figcaption>`)));
    sec3.appendChild(strip);
    root.appendChild(sec3);

    // steps
    const sec4 = h("div", { class: "section" }, `<h2>How each result was made</h2><p class="sub">Every intermediate map below comes from the authors' MATLAB code run on this scene (maps are downsized; patch maps cover patch positions, so they are slightly smaller than the image).</p>`);
    const tabs = h("div", { class: "tabs" });
    const pane = h("div");
    const tabDefs = [["mertens", "Mertens"], ["spd_robust", "SPD-MEF robust"], ["spd_baseline", "SPD-MEF baseline"]];
    tabDefs.forEach(([k, l], i) => {
      const b = h("button", { class: i === 0 ? "on" : "" }, l);
      b.addEventListener("click", () => { tabs.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); pane.innerHTML = ""; pane.appendChild(window.renderMethodSteps(scene, k, d.metricLabel)); });
      tabs.appendChild(b);
    });
    pane.appendChild(window.renderMethodSteps(scene, "mertens", d.metricLabel));
    sec4.append(tabs, pane);
    root.appendChild(sec4);

    // published
    if (scene.published && scene.published.length) {
      const pubs = [...scene.published].sort((a, b) => (b.score ?? -1) - (a.score ?? -1));
      const sec5 = h("div", { class: "section" }, `<h2>Other methods on this scene</h2><p class="sub">Published outputs from the ${esc(d.label)} release, scored here with the same ${esc(d.metrics[0].label)} code${pubs.some((p) => p.mos != null) ? "; MOS is the human opinion score from the database" : ""}. Click one to put it in the comparison.</p>`);
      const g = h("div", { class: "gallery" });
      pubs.forEach((p) => {
        const f = h("figure", {}, `<img loading="lazy" src="${p.img}" alt=""><figcaption><b>${esc(p.name)}</b> · ${fmt(p.score)}${p.mos != null ? ` · MOS ${fmt(p.mos, 2)}` : ""}</figcaption>`);
        f.addEventListener("click", () => v.setB(`pub:${p.name}`));
        g.appendChild(f);
      });
      sec5.appendChild(g);
      root.appendChild(sec5);
    }
    window.scrollTo(0, 0);
    document.onkeydown = (e) => {
      if (e.target.tagName === "INPUT" || e.target.tagName === "SELECT") return;
      if (e.key === "ArrowLeft" && prev) go(`#/${d.key}/${encodeURIComponent(prev.id)}`);
      if (e.key === "ArrowRight" && next) go(`#/${d.key}/${encodeURIComponent(next.id)}`);
      if (e.key === "Escape") go(`#/${d.key}`);
    };
  }

  // ------------------------------------------------------------ routing
  let lastListScroll = 0;
  function go(hash) { if (location.hash === hash) route(); else location.hash = hash; }
  function route() {
    const parts = location.hash.replace(/^#\/?/, "").split("/").map(decodeURIComponent);
    if (parts[0] && D.datasets.some((d) => d.key === parts[0])) state.ds = parts[0];
    if (parts[1]) {
      if (!root.querySelector(".detail-head")) lastListScroll = window.scrollY;
      detail(parts[1]);
    } else {
      document.onkeydown = null;
      list();
      window.scrollTo(0, lastListScroll);
    }
  }
  window.addEventListener("hashchange", route);
  const params = new URLSearchParams(location.search);
  if (params.get("fail")) state.fail = true;
  if (params.get("sort")) state.sort = params.get("sort");
  if (params.get("type")) state.type = params.get("type");
  route();
})();
