"use strict";
const $ = (id) => document.getElementById(id);
const scenes = window.SCENES;
const datasets = { mefb: "MEFB", deghostingiqa: "DeghostingIQA", sice: "SICE" };
const keyOf = (scene) => scene.dataset + "/" + scene.id;
const byKey = new Map(scenes.map((s) => [keyOf(s), s]));
const featured = new Map([
  [
    "deghostingiqa/Campus",
    [
      "Moving people",
      "Follow the walkers",
      "Compare the walkers on the ramp. The talk crop isolates the trails left around their bodies.",
    ],
  ],
  [
    "mefb/Memorial",
    [
      "Shadow colour",
      "Inspect the shadows",
      "Switch between the baseline and robust SPD-MEF outputs to see the green cast in the darker stonework.",
    ],
  ],
  [
    "mefb/WindowTrim",
    [
      "Registration",
      "Trace the window frame",
      "Open Registration to compare the aligned crop, a four-pixel shift and the ECC correction.",
    ],
  ],
  [
    "deghostingiqa/Arch",
    [
      "Object boundaries",
      "Look under the arch",
      "The talk crop isolates the people beneath the arch across all three fusion outputs.",
    ],
  ],
  [
    "deghostingiqa/Readingman",
    [
      "Camera shake",
      "Inspect the registration",
      "Compare ECC and SIFT in Camera shake. Look at the stationary background as well as the moving subject.",
    ],
  ],
  [
    "sice/P1_115",
    [
      "Exposure count",
      "Explore a wider bracket",
      "Open Exposure count to see this scene fused from 2, 3 or all 5 exposures. Select each exposure to compare the detail available in the shadows and highlights with the fused result.",
    ],
  ],
]);
let scene = byKey.get("deghostingiqa/Campus"),
  view,
  zoom = null,
  cx = 0.5,
  cy = 0.5;
let wiping = false,
  region = "",
  pointer = null;
const savedViews = new Map();
let previousFusion = [0, 2];
let libraryReturn = null;
let sceneText = ["", ""];
const viewLinks = { ablation: "Mertens ablations", exposures: "Exposure count" };
const panes = [$("paneA"), $("paneB")],
  images = [$("imgA"), $("imgB")];
const selectors = [$("a"), $("b")];
const stage = $("stage");
const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function pressed(node, value) {
  node.setAttribute("aria-pressed", String(value));
}
function thumb(s) {
  const img = el("img");
  img.alt = "";
  img.loading = "lazy";
  img.src = s.thumb;
  return img;
}
function sceneLink(s, className) {
  const link = el("a", undefined, className);
  link.href = "#" + encodeURI(keyOf(s));
  if (className === "card")
    link.addEventListener("click", () => {
      libraryReturn = { hash: link.hash, scrollY: window.scrollY };
    });
  const info = el("div");
  info.append(
    el("b", s.id),
    el(
      "small",
      className === "pick"
        ? featured.get(keyOf(s))[0]
        : datasets[s.dataset] + " · " + s.k + " exposures",
    ),
  );
  link.append(thumb(s), info);
  return link;
}
for (const key of featured.keys())
  $("picks").append(sceneLink(byKey.get(key), "pick"));
$("total").textContent = scenes.length;

function library() {
  const term = $("search").value.trim().toLowerCase(),
    ds = $("dataset").value;
  const matches = scenes
    .filter(
      (s) => (!ds || ds === s.dataset) && s.id.toLowerCase().includes(term),
    )
    .sort((a, b) => a.id.localeCompare(b.id, undefined, { numeric: true }));
  $("count").textContent =
    matches.length + (matches.length === 1 ? " scene" : " scenes");
  $("clearFilters").hidden = !term && !ds && !$("search").value;
  $("cards").replaceChildren(...matches.map((s) => sceneLink(s, "card")));
  if (!matches.length)
    $("cards").append(
      el("p", "No matching scenes. Try another name or dataset."),
    );
}

function loadLayers() {
  selectors.forEach((select, i) => {
    const layer = view.layers[Number(select.value)];
    images[i].src = layer.src;
    images[i].alt = scene.id + ", " + layer.label;
    $(i ? "scoreB" : "scoreA").textContent =
      layer.score == null ? "" : scene.metric + "  " + layer.score.toFixed(3);
    $(i ? "openB" : "openA").href = layer.src;
  });
  if (view === scene.views[0]) {
    selectors.forEach((select, i) => {
      if (Number(select.value) < 3) previousFusion[i] = Number(select.value);
    });
    const target = Number($("inputTarget").value);
    Array.from($("bracket").children).forEach((button, i) => {
      const active = Number(selectors[target].value) === i + 3;
      pressed(button, active);
      const label = active
        ? "Restore " + view.layers[previousFusion[target]].label
        : "Show exposure " + (i + 1);
      button.title = label + " in image " + (target ? "B" : "A");
      button.setAttribute("aria-label", button.title);
    });
  }
}
function fitScale() {
  return Math.min(
    panes[0].clientWidth / view.size[0],
    stage.clientHeight / view.size[1],
  );
}
function draw() {
  if (!view || !stage.clientWidth) return;
  if (region) {
    const box = scene.crops[region];
    cx = (box.x + box.size / 2) / view.size[0];
    cy = (box.y + box.size / 2) / view.size[1];
    zoom = Math.min(
      8,
      Math.min(panes[0].clientWidth, stage.clientHeight) / box.size,
    );
  }
  const fit = fitScale(),
    scale = zoom ?? fit;
  const w = view.size[0] * scale,
    h = view.size[1] * scale;
  const halfW = Math.min(0.5, panes[0].clientWidth / (2 * w));
  const halfH = Math.min(0.5, stage.clientHeight / (2 * h));
  cx = clamp(cx, halfW, 1 - halfW);
  cy = clamp(cy, halfH, 1 - halfH);
  panes.forEach((pane, i) => {
    Object.assign(images[i].style, {
      width: w + "px",
      height: h + "px",
      left: pane.clientWidth / 2 - cx * w + "px",
      top: stage.clientHeight / 2 - cy * h + "px",
      imageRendering: scale > 1 ? "pixelated" : "auto",
    });
  });
  $("scale").textContent = Math.round(scale * 100) + "%";
  $("minus").disabled = scale <= fit + 0.0001;
  $("plus").disabled = scale >= Math.max(8, fit);
  stage.classList.toggle("enlarged", scale > fit + 0.0001);
  pressed($("pixels"), zoom === 1 && !region);
  pressed($("fit"), zoom === null);
  for (const btn of $("regions").children)
    pressed(btn, btn.dataset.region === region);
  const initial = initialLayers(scene.views[0]);
  $("resetScene").disabled =
    view === scene.views[0] &&
    zoom === null &&
    !wiping &&
    selectors.every((select, i) => Number(select.value) === initial[i]) &&
    savedViews.size === 0 &&
    $("inputTarget").value === "0";
}
function reset() {
  zoom = null;
  cx = cy = 0.5;
  region = "";
  draw();
}
function resize(factor) {
  zoom = clamp(
    (zoom ?? fitScale()) * factor,
    fitScale(),
    Math.max(8, fitScale()),
  );
  if (zoom <= fitScale()) zoom = null;
  region = "";
  draw();
}
function setWipe(on) {
  wiping = on;
  stage.classList.toggle("wipe", on);
  $("wipeRow").hidden = !on;
  $("divider").hidden = !on;
  pressed($("pair"), !on);
  pressed($("wipe"), on);
  const pct = $("mix").value + "%";
  panes[1].style.clipPath = on ? "inset(0 0 0 " + pct + ")" : "";
  $("divider").style.left = pct;
  $("mix").setAttribute(
    "aria-valuetext",
    pct + " image A, " + (100 - Number($("mix").value)) + "% image B",
  );
  draw();
}
function initialLayers(v) {
  if (v.name === "Registration" || v.name === "Mertens ablations") return [0, 1];
  if (v.name === "Exposure count") return [0, 2];
  if (scene.id === "Readingman" && v.name === "Camera shake") return [1, 2];
  if (scene.id === "Memorial" && v.layers[1]?.label === "SPD-MEF baseline")
    return [1, 2];
  return [0, Math.min(2, v.layers.length - 1)];
}
function showView(index, fresh = false) {
  const next = scene.views[index];
  if (!fresh && view === next) return;
  if (fresh) {
    savedViews.clear();
    previousFusion = initialLayers(scene.views[0]);
    $("inputTarget").value = "0";
  } else if (view) {
    savedViews.set(view, {
      layers: selectors.map((s) => s.selectedIndex),
      cx,
      cy,
      region,
      zoom,
      wiping,
      mix: $("mix").value,
    });
  }
  const saved = savedViews.get(next);
  const layers = saved?.layers ?? initialLayers(next);
  view = scene.views[index];
  selectors.forEach((select, i) => {
    select.replaceChildren(
      ...view.layers.map((layer, k) => new Option(layer.label, k)),
    );
    select.selectedIndex = layers[i];
  });
  $("detailTitle").textContent = view.title ?? sceneText[0];
  $("observation").textContent = view.note ?? sceneText[1];
  $("provenance").textContent =
    view.caption +
    (index === 0 ? " · " + scene.metric : "") +
    " · " +
    view.size.join(" × ") +
    " px";
  $("views").replaceChildren(
    ...scene.views.map((v, n) => {
      const btn = el("button", v.name);
      pressed(btn, n === index);
      btn.onclick = () => {
        showView(n);
        $("views").children[n].focus({ preventScroll: true });
      };
      return btn;
    }),
  );
  $("views").hidden = scene.views.length === 1;
  $("regions").replaceChildren();
  $("regions").parentElement.hidden = index !== 0;
  $("inputPanel").hidden = index !== 0;
  if (!index)
    for (const [name, box] of Object.entries(scene.crops)) {
      if (box.informative === false) continue;
      const btn = el(
        "button",
        name === "motion"
          ? "Motion boundary"
          : name[0].toUpperCase() + name.slice(1),
      );
      btn.dataset.region = name;
      btn.title =
        "Inspect " +
        btn.textContent.toLowerCase() +
        ". Select again to return to the whole image.";
      btn.onclick = () => {
        if (region === name) return reset();
        region = name;
        draw();
      };
      $("regions").append(btn);
    }
  loadLayers();
  zoom = saved?.zoom ?? null;
  cx = saved?.cx ?? 0.5;
  cy = saved?.cy ?? 0.5;
  region = saved?.region ?? "";
  $("mix").value = saved?.mix ?? 50;
  setWipe(saved?.wiping ?? false);
}
function ablationTable(labels, rows, caption) {
  const table = el("table");
  table.append(el("caption", caption, "sr"));
  const head = table.createTHead().insertRow();
  labels.forEach((label) => {
    const cell = el("th", label);
    cell.scope = "col";
    head.append(cell);
  });
  const body = table.createTBody();
  rows.forEach(([label, ...values]) => {
    const row = body.insertRow();
    const cell = el("th", label);
    cell.scope = "row";
    row.append(cell, ...values.map((value) => el("td", String(value))));
  });
  const scroll = el("div", undefined, "ablation-table");
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", caption);
  scroll.append(table);
  return scroll;
}

function showAblationStudy() {
  if ($("ablationScenes").childElementCount) return;
  const study = window.ABLATION;
  const count = Object.values(study.scenes).reduce((sum, ids) => sum + ids.length, 0);
  $("ablationCount").textContent =
    count + " scenes · " + study.summary.jobs_valid.toLocaleString("en") + " scored runs";
  const signed = (x, places = 4) => (x > 0 ? "+" : "") + x.toFixed(places);
  const interval = (row, places) =>
    "[" + signed(row.ci_low, places) + ", " + signed(row.ci_high, places) + "]";
  for (const [dataset, ids] of Object.entries(study.scenes)) {
    const name = datasets[dataset];
    const links = el("div", undefined, "ablation-scene-links");
    ids.forEach((id) => {
      const link = el("a", id);
      link.href = "#" + encodeURI(dataset + "/" + id + "/ablation");
      links.append(link);
    });
    $("ablationScenes").append(el("h3", name + " · " + ids.length + " scenes"), links);
    const highlight = study.highlight_default_minus_depth2[dataset];
    const shallower = study.shallower_beats_default[dataset];
    const note = el(
      "p",
      name + " · Full depth increased the mean near-white share by " +
        highlight.mean_diff.toFixed(2) + " percentage points versus depth 2. " +
        "95% interval " + interval(highlight, 2) + ". A shallower setting scored higher " +
        "than full depth in " + shallower.scenes + " of " + shallower.of + " scenes.",
    );
    const depthRows = Object.entries(study.highlight_by_depth)
      .filter(([key]) => key.startsWith(dataset + "_"))
      .map(([key, share]) => [key.split("_")[1], share.toFixed(2)]);
    depthRows.push(["Full depth", study.highlight_default[dataset].toFixed(2)]);
    const depth = el("details");
    depth.append(
      el("summary", name + " · Near-white share by depth"),
      ablationTable(["Pyramid levels", "Mean near-white %"], depthRows, name + " highlight diagnostic"),
    );
    $("ablationHighlights").append(note, depth);
    const rows = Object.values(study.contrasts[dataset]).map((row) => [
      row.label,
      row.n + " / " + row.expected,
      row.mean_a.toFixed(4),
      row.mean_b.toFixed(4),
      signed(row.mean_diff),
      row.sd_diff.toFixed(4),
      interval(row),
      row.wilcoxon_p < 0.001 ? "< 0.001" : row.wilcoxon_p.toFixed(3),
      [row.wins, row.ties, row.losses].join(" / "),
    ]);
    const paired = el("details");
    paired.append(
      el("summary", name + " · " + rows.length + " paired comparisons"),
      ablationTable(
        ["Setting", "Scenes", "Mean setting", "Mean default", "Mean change", "SD of change", "95% interval", "p-value", "Wins / ties / losses"],
        rows,
        name + " paired comparisons",
      ),
    );
    $("ablationResults").append(paired);
  }
}

function route() {
  let key;
  try {
    key = decodeURIComponent(location.hash.slice(1));
  } catch {
    key = "";
  }
  const inLibrary = key === "library";
  const inAblation = key === "ablation";
  $("library").hidden = !inLibrary;
  $("ablation").hidden = !inAblation;
  $("compare").hidden = inLibrary || inAblation;
  $("libraryNav").setAttribute("aria-current", inLibrary ? "page" : "false");
  $("ablationNav").setAttribute("aria-current", inAblation ? "page" : "false");
  $("compareNav").setAttribute("aria-current", inLibrary || inAblation ? "false" : "page");
  if (inAblation) {
    showAblationStudy();
    document.title = "Ablation study · Exposure Atlas";
    $("ablationTitle").focus({ preventScroll: true });
    window.scrollTo(0, 0);
    return;
  }
  if (inLibrary) {
    document.title = "Scene library · Exposure Atlas";
    library();
    const lastCard =
      libraryReturn &&
      Array.from($("cards").children).find(
        (card) => card.hash === libraryReturn.hash,
      );
    (lastCard || $("search")).focus({ preventScroll: true });
    window.scrollTo(0, lastCard ? libraryReturn.scrollY : 0);
    libraryReturn = null;
    return;
  } else {
    const link = key.match(/^(.+)\/(ablation|exposures)$/);
    const next = byKey.get(link ? link[1] : key) || byKey.get("deghostingiqa/Campus");
    const linkedView = link
      ? next.views.findIndex((v) => v.name === viewLinks[link[2]])
      : -1;
    if (view && scene === next) {
      document.title = scene.id + " · Exposure Atlas";
      if (linkedView >= 0) showView(linkedView);
      draw();
      window.scrollTo(0, 0);
      return;
    }
    scene = next;
    const note = featured.get(keyOf(scene));
    document.title = scene.id + " · Exposure Atlas";
    $("compareNav").href = "#" + encodeURI(keyOf(scene));
    $("name").textContent = scene.id;
    $("collection").textContent =
      datasets[scene.dataset] +
      " / " +
      {
        deghostingiqa: "Object motion",
        mefb: "Static benchmark",
        sice: "Exposure bracket",
      }[scene.dataset];
    $("metadata").textContent =
      scene.k + " exposures  ·  " + scene.views[0].size.join(" × ") + " px";
    sceneText = note
      ? [note[1], note[2]]
      : [
          "Compare the exposure bracket",
          "Select an input exposure in either image menu to compare it with a fusion result. The inspection buttons use the study’s fixed crop locations.",
        ];
    Array.from($("picks").children).forEach((a) =>
      a.classList.toggle("active", a.hash === $("compareNav").hash),
    );
    $("bracket").replaceChildren(
      ...scene.views[0].layers.slice(3).map((layer, i) => {
        const button = el("button"),
          img = el("img");
        img.src = layer.src;
        img.alt = "";
        img.loading = "lazy";
        button.title = "Compare " + layer.label.toLowerCase() + " in image A";
        button.setAttribute("aria-label", button.title);
        button.append(img, el("span", String(i + 1)));
        button.onclick = () => {
          const target = Number($("inputTarget").value);
          const select = selectors[target];
          select.selectedIndex =
            select.selectedIndex === i + 3 ? previousFusion[target] : i + 3;
          loadLayers();
          draw();
        };
        return button;
      }),
    );
    renderExposures();
    showView(linkedView >= 0 ? linkedView : 0, true);
    if (walkthrough.open) showMethod();
  }
  window.scrollTo(0, 0);
}
// Large view of the whole bracket, darkest first, with an enlarged view.
const lightbox = $("lightbox");
let shownExposure = 0;
function exposureCaption(i) {
  return (
    "Exposure " + (i + 1) + " of " + scene.inputs.length +
    " · mean " + scene.inputs[i].luma.toFixed(2)
  );
}
function renderExposures() {
  const [w, h] = scene.views[0].size;
  const k = scene.inputs.length;
  const columns = h > w ? Math.min(k, 5) : k <= 4 ? k : Math.ceil(k / 2);
  $("exposureGrid").style.setProperty("--columns", columns);
  $("exposureGrid").replaceChildren(
    ...scene.inputs.map((input, i) => {
      const figure = el("figure"),
        button = el("button"),
        img = el("img"),
        caption = el("figcaption");
      img.src = input.src;
      img.alt = scene.id + ", exposure " + (i + 1);
      img.loading = "lazy";
      button.type = "button";
      button.title = "Enlarge exposure " + (i + 1);
      button.append(img);
      button.onclick = () => showExposure(i);
      caption.append(
        el("b", "Exposure " + (i + 1)),
        " · mean " + input.luma.toFixed(2),
      );
      figure.append(button, caption);
      return figure;
    }),
  );
}
function showExposure(i) {
  const k = scene.inputs.length;
  shownExposure = (i + k) % k;
  $("lightboxImage").src = scene.inputs[shownExposure].src;
  $("lightboxImage").alt = scene.id + ", exposure " + (shownExposure + 1);
  $("lightboxCaption").textContent = exposureCaption(shownExposure);
  if (!lightbox.open) lightbox.showModal();
}
$("lightboxPrev").onclick = () => showExposure(shownExposure - 1);
$("lightboxNext").onclick = () => showExposure(shownExposure + 1);
$("lightboxClose").onclick = () => lightbox.close();
lightbox.addEventListener("keydown", (e) => {
  if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
  e.preventDefault();
  showExposure(shownExposure + (e.key === "ArrowLeft" ? -1 : 1));
});
lightbox.addEventListener("click", (e) => {
  if (e.target === lightbox) lightbox.close();
});

const walkthrough = $("walkthrough");
const methodButtons = [...$("methodChoices").querySelectorAll("button")];
let walkthroughMethod = "mertens";
let displayedWalkthrough;

function showMethod() {
  if (
    displayedWalkthrough?.scene === scene &&
    displayedWalkthrough.method === walkthroughMethod
  ) return;
  methodButtons.forEach((button) =>
    pressed(button, button.dataset.method === walkthroughMethod),
  );
  $("methodSteps").replaceChildren(
    window.renderMethodSteps(scene, walkthroughMethod, scene.metric),
  );
  displayedWalkthrough = { scene, method: walkthroughMethod };
}

walkthrough.addEventListener("toggle", () => {
  if (walkthrough.open) showMethod();
});
methodButtons.forEach((button) => {
  button.onclick = () => {
    walkthroughMethod = button.dataset.method;
    showMethod();
  };
});
$("explainScene").onclick = () => {
  walkthrough.open = true;
  showMethod();
  walkthrough.querySelector("summary").focus();
  walkthrough.scrollIntoView({ block: "start" });
};

$("pair").onclick = () => setWipe(false);
$("wipe").onclick = () => {
  if (!wiping) $("mix").value = 50;
  setWipe(true);
};
$("mix").oninput = () => setWipe(true);
$("fit").onclick = reset;
$("pixels").onclick = () => {
  if (zoom === 1 && !region) return reset();
  zoom = 1;
  region = "";
  draw();
};
$("minus").onclick = () => resize(1 / 1.5);
$("plus").onclick = () => resize(1.5);
$("search").oninput = library;
$("dataset").onchange = library;
$("clearFilters").onclick = () => {
  $("search").value = $("dataset").value = "";
  library();
  $("search").focus();
};
$("inputTarget").onchange = () => {
  loadLayers();
  draw();
};
$("resetScene").onclick = () => {
  showView(0, true);
  stage.focus({ preventScroll: true });
};
selectors.forEach(
  (select) =>
    (select.onchange = () => {
      loadLayers();
      draw();
    }),
);
function updateFullscreen() {
  const expanded =
    Boolean(document.fullscreenElement) ||
    $("bench").classList.contains("expanded");
  const label = expanded ? "Exit full screen" : "Enter full screen";
  $("expand").setAttribute("aria-label", label);
  $("expand").title = label;
  $("expand").textContent = expanded ? "Exit full screen" : "Full screen";
  document.body.classList.toggle("viewer-expanded", expanded);
  draw();
}
$("expand").onclick = async () => {
  if (document.fullscreenElement) return document.exitFullscreen();
  if (
    !$("bench").classList.contains("expanded") &&
    document.fullscreenEnabled
  ) {
    try {
      await $("bench").requestFullscreen();
      return;
    } catch {
      /* Use the viewport on embedded browsers. */
    }
  }
  $("bench").classList.toggle("expanded");
  updateFullscreen();
};
document.addEventListener("fullscreenchange", updateFullscreen);
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape" || $("compare").hidden || document.fullscreenElement)
    return;
  if ($("bench").classList.contains("expanded")) {
    $("expand").click();
    return;
  }
  if (
    $("bench").contains(e.target) &&
    e.target.tagName !== "SELECT" &&
    zoom !== null
  )
    reset();
});
stage.onpointerdown = (e) => {
  if (!e.isPrimary || e.button !== 0) return;
  stage.setPointerCapture(e.pointerId);
  const bounds = stage.getBoundingClientRect();
  pointer = {
    x: e.clientX,
    y: e.clientY,
    cx,
    cy,
    moved: false,
    divider:
      wiping &&
      Math.abs(
        e.clientX - bounds.left - (bounds.width * Number($("mix").value)) / 100,
      ) < 18,
  };
};
stage.onpointermove = (e) => {
  if (!pointer || !e.isPrimary) return;
  const dx = e.clientX - pointer.x,
    dy = e.clientY - pointer.y;
  if (Math.hypot(dx, dy) > 3) pointer.moved = true;
  if (pointer.divider) {
    $("mix").value =
      (100 * (e.clientX - stage.getBoundingClientRect().left)) /
      stage.clientWidth;
    setWipe(true);
  } else if (pointer.moved) {
    const scale = zoom ?? fitScale();
    cx = pointer.cx - dx / (view.size[0] * scale);
    cy = pointer.cy - dy / (view.size[1] * scale);
    region = "";
    draw();
  }
};
stage.onpointerup = (e) => {
  if (!pointer || !e.isPrimary) return;
  if (!pointer.moved && !pointer.divider) {
    if (zoom !== null) {
      reset();
      pointer = null;
      return;
    }
    const pane =
      wiping || e.clientX < panes[1].getBoundingClientRect().left
        ? panes[0]
        : panes[1];
    const rect = pane.getBoundingClientRect(),
      scale = zoom ?? fitScale();
    cx += (e.clientX - rect.left - rect.width / 2) / (view.size[0] * scale);
    cy += (e.clientY - rect.top - rect.height / 2) / (view.size[1] * scale);
    zoom = Math.min(8, Math.max(1, scale * 2));
    region = "";
    draw();
  }
  pointer = null;
};
stage.onpointercancel = () => {
  pointer = null;
};
stage.onkeydown = (e) => {
  const scale = zoom ?? fitScale();
  switch (e.key) {
    case "ArrowLeft":
      cx -= 50 / (view.size[0] * scale);
      break;
    case "ArrowRight":
      cx += 50 / (view.size[0] * scale);
      break;
    case "ArrowUp":
      cy -= 50 / (view.size[1] * scale);
      break;
    case "ArrowDown":
      cy += 50 / (view.size[1] * scale);
      break;
    case "+":
    case "=":
      resize(1.5);
      break;
    case "-":
      resize(1 / 1.5);
      break;
    case "0":
      reset();
      break;
    default:
      return;
  }
  e.preventDefault();
  region = "";
  draw();
};
new ResizeObserver(draw).observe(stage);
window.addEventListener("hashchange", route);
route();
