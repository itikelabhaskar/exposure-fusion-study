"""Build the offline project dashboard: results/dashboard/index.html.

    uv run python scripts/build_dashboard.py

One site, plain HTML + CSS + a little JavaScript, no network access (open index.html
directly or serve results/ over HTTP). Assets live in scripts/dashboard/; data are
written as JavaScript files under results/dashboard/data/ so the pages also work from
file:// URLs. The site lives under the git-ignored results/ because it shows dataset
images. The build fails if any link or image it writes points to a missing file.

Pages
- Overview: the question, the headline numbers, where to look next.
- Scene explorer: every scene of MEFB, the SICE subset and DeghostingIQA; inputs, both
  methods' outputs, scores, a comparison viewer and every intermediate step. Built from
  scripts/explore.py runs (results/explore/explorer/), which use the authors' MATLAB code.
- Benchmarks: all study results (Evaluation/analysis/numbers.json) as tables and charts,
  plus the per-scene MATLAB scores and the published methods.
- Analysis and background pages rendered from Project Report/analysis/*.md.
- The team's study reports, project status, runs and visual QA pages (unchanged logic):
  a state of "pass" or "met" is shown only if every evidence file it names passes its
  own check (evidence_problems), otherwise it is downgraded to "evidence missing".
"""

import functools
import html
import json
import math
import re
import shutil
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import check_provenance  # noqa: E402
import visual_qa_sample  # noqa: E402

OUT = ROOT / "results" / "dashboard"
ASSETS = ROOT / "scripts" / "dashboard"
STATUS = ROOT / "Evaluation" / "project" / "status.json"
EXPLORE = ROOT / "results" / "explore"
ANALYSIS = ROOT / "Project Report" / "analysis"
STUDIES = ("validation", "static", "misalignment", "dynamic", "exposure", "ablation", "runtime")
METHODS = ("mertens", "spd_baseline", "spd_robust")
COLOURS = {
    "met": "#23855f",
    "pass": "#23855f",
    "partial": "#b7791f",
    "in-progress": "#2f62b0",
    "not-started": "#8a8984",
    "blocked": "#b8433a",
    "fail": "#b8433a",
    "evidence missing": "#b8433a",
}
# what each study's contact sheet shows (Evaluation/analysis/analyze.py writes them)
SHEET_LAYOUT = {
    "static": "Darkest input, brightest input, Mertens, SPD-MEF baseline, SPD-MEF robust.",
    "misalignment": "Columns: Mertens, SPD-MEF baseline, SPD-MEF robust. Rows: clean, raw "
    "4 px shift, ECC-registered, common-motion control (seed 1701).",
    "dynamic": "Mertens, SPD-MEF baseline, SPD-MEF robust.",
    "exposure": "Rows: Mertens, SPD-MEF baseline, SPD-MEF robust. Columns: two, three, five, "
    "close, dark, bright exposure sets.",
    "ablation": "Mertens: depth 1, 2, 4, 6; contrast only, saturation only, exposedness "
    "only; default (all cues, full depth).",
    "qa": "Retrospective QA sample (Evaluation/project/VISUAL_QA_SAMPLE.md): one labelled "
    "contact sheet per row.",
}
# sidebar: (group, [(page, title, indent)])
NAV = [
    (
        "Start",
        [
            ("index", "Overview", 0),
            ("guide", "Guide: how to read this site", 0),
            ("explorer", "Scene explorer", 0),
            ("scenes", "Scene index (A–Z)", 0),
        ],
    ),
    ("Documents", [("presentation", "Presentation (PDF)", 0), ("proposal", "Proposal (PDF)", 0), ("report", "Report (PDF)", 0)]),
    (
        "Results",
        [("results", "Benchmarks", 0), ("benchmark", "Datasets and metrics", 0), ("comparison", "Against the papers", 0), ("crosscheck", "Re-check of the numbers", 0)]
        + [(s, s.title(), 1) for s in STUDIES],
    ),
    (
        "Analysis",
        [
            ("failures", "Failure cases", 0),
            ("motion", "Moving objects", 0),
            ("metrics", "Can we trust the metrics?", 0),
            ("sweeps", "Hyperparameters", 0),
            ("adaptive", "Choosing settings per image", 0),
            ("shake", "Camera shake", 0),
        ],
    ),
    (
        "Background",
        [
            ("literature", "Related work", 0),
            ("audit", "Proposal and code audit", 0),
            ("demo", "Live demo", 0),
            ("status", "Project status", 0),
            ("runs", "Runs", 0),
            ("visual", "Visual QA", 0),
        ],
    ),
]
DATASETS = {
    "mefb": {
        "label": "MEFB",
        "title": "MEFB · 100 static two-exposure pairs",
        "manifest": "mefb",
        "subset": None,
        "metrics": [{"key": "mef_ssim", "label": "MEF-SSIM"}],
        "note": "One under- and one over-exposed photo per scene, native size. Scenes where the "
        "team's alignment screen measured a real camera shift between the two photos are "
        "labelled <b>camera motion</b>. Published outputs of 21 other methods come with the "
        "benchmark.",
    },
    "sice": {
        "label": "SICE",
        "title": "SICE subset · 30 scenes, five exposures",
        "manifest": "sice_study",
        "subset": "five",
        "metrics": [{"key": "mef_ssim", "label": "MEF-SSIM"}],
        "note": "Five exposures per scene from a tripod-captured bracket, long side capped at "
        "1024 px. Static scenes; the dataset also ships a reference image.",
    },
    "deghostingiqa": {
        "label": "DeghostingIQA",
        "title": "DeghostingIQA · 20 scenes with moving objects",
        "manifest": "deghostingiqa_study",
        "subset": None,
        "metrics": [
            {"key": "mef_ssimd", "label": "MEF-SSIMd"},
            {"key": "mef_ssim", "label": "MEF-SSIM"},
        ],
        "note": "Hand-held brackets of dynamic scenes (people, cars, leaves). MEF-SSIMd is the "
        "dynamic-scene metric; the database also ships 9 published deghosting results with "
        "human opinion scores (MOS).",
    },
}


def esc(s) -> str:
    return html.escape(str(s))


def badge(state: str) -> str:
    return f'<span class="badge state" style="background:{COLOURS.get(state, "#8a8984")}">{state}</span>'


# ------------------------------------------------------------------ markdown
def markdown(text: str, link_base: str = "") -> str:
    """The Markdown subset our reports and analysis notes use."""
    out, table, para, items = [], [], [], []
    list_kind = [None]
    code = [None]

    def inline(s: str) -> str:
        s = html.escape(s, quote=False)
        s = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", lambda m: f'<img src="{m[2]}" alt="{m[1]}" loading="lazy">', s)
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: link(m[1], m[2]), s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
        s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<i>\1</i>", s)
        return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)

    def flush_list():
        if items:
            tag = list_kind[0]
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
            items.clear()

    def flush():
        flush_list()
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
        if table:
            rows = [r for r in table if not re.fullmatch(r"\|[-:| ]+\|", r.strip())]
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            body = "".join(
                "<tr>"
                + "".join(
                    f"<{'th' if i == 0 else 'td'}>{inline(c)}</{'th' if i == 0 else 'td'}>"
                    for c in row
                )
                + "</tr>"
                for i, row in enumerate(cells)
            )
            out.append(f'<div class="table-wrap"><table>{body}</table></div>')
            table.clear()

    for line in text.splitlines():
        if code[0] is not None:
            if line.startswith("```"):
                out.append("<pre><code>" + html.escape("\n".join(code[0])) + "</code></pre>")
                code[0] = None
            else:
                code[0].append(line)
            continue
        if line.startswith("```"):
            flush()
            code[0] = []
            continue
        if line.lstrip().startswith("|"):
            if para or items:
                flush()
            table.append(line)
            continue
        if table:
            flush()
        stripped = line.strip()
        bullet = re.match(r"^\s*[-*] (.*)", line)
        number = re.match(r"^\s*\d+[.)] (.*)", line)
        if not stripped:
            flush()
        elif line.startswith("#"):
            flush()
            level = min(len(line) - len(line.lstrip("#")), 4)
            title = line.lstrip("# ").strip()
            anchor = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
            out.append(f'<h{level} id="{anchor}">{inline(title)}</h{level}>')
        elif bullet or number:
            kind = "ul" if bullet else "ol"
            if para:
                out.append("<p>" + inline(" ".join(para)) + "</p>")
                para.clear()
            if items and list_kind[0] != kind:
                flush_list()
            list_kind[0] = kind
            items.append((bullet or number)[1])
        elif items and line.startswith("  "):
            items[-1] += " " + stripped
        elif stripped.startswith(">"):
            flush()
            out.append(f"<blockquote>{inline(stripped.lstrip('> '))}</blockquote>")
        else:
            flush_list()
            para.append(stripped)
    flush()
    return "\n".join(out)


def link(text: str, target: str) -> str:
    """Web and in-page links stay links; repo paths become plain labels (the site may be
    served from another checkout, so repo files are not reachable as URLs)."""
    if re.match(r"^(https?:|#|mailto:)", target):
        return f'<a href="{target}">{text}</a>'
    if re.match(r"^[a-z_]+\.html", target):
        return f'<a href="{target}">{text}</a>'
    return f'{text} (<code>{target}</code>)' if text != target else f"<code>{target}</code>"


# ------------------------------------------------------------------ page shell
FOOTER = (
    '<footer class="foot"><span>MEIF · DIP course project · Itikela Bhaskar, Rachit Mehta, Sarthak Mishra</span>'
    '<a href="guide.html">How to read this site</a></footer>'
)
def page(name: str, title: str, body: str, *, wide: bool = False, scripts: tuple = ()) -> None:
    groups = []
    for group, items in NAV:
        links = "".join(
            f'<a href="{p}.html" class="{"active " if p == name else ""}{"sub" if indent else ""}">{t}</a>'
            for p, t, indent in items
        )
        groups.append(f'<div class="nav-group"><span>{group}</span>{links}</div>')
    math = ("assets/vendor/katex/katex.min.js", "assets/vendor/katex/auto-render.min.js", "assets/math.js")
    tags = "".join(f'<script src="{s}?v={BUILD}"></script>' for s in (*math, "data/scenes.js", *scripts, "assets/nav.js"))
    (OUT / f"{name}.html").write_text(
        "<!doctype html><html lang=en><head><meta charset=utf-8>"
        '<meta name=viewport content="width=device-width,initial-scale=1">'
        f"<title>{esc(title)} · MEIF</title>"
        f'<link rel="stylesheet" href="assets/vendor/katex/katex.min.css?v={BUILD}">'
        f'<link rel="stylesheet" href="assets/style.css?v={BUILD}"></head><body>'
        '<div class="layout"><aside class="sidebar"><a class="brand" href="index.html" style="text-decoration:none">'
        '<span class="mark" aria-hidden="true"><i></i><i></i><i></i></span>'
        '<span class="txt">Exposure fusion study<small>Mertens vs SPD-MEF</small></span></a>'
        f'{"".join(groups)}</aside><main class="content {"wide" if wide else "narrow"}">'
        f'<div class="inner">{body}{FOOTER}</div></main></div>{tags}</body></html>',
        encoding="utf-8",
    )


# ------------------------------------------------------------------ evidence gates (team logic)
@functools.cache
def evidence_problems(path: str) -> tuple[str, ...]:
    """Why an evidence file does not support a met or pass state (empty: it does).

    Study reports must pass scripts/check_provenance.py's audit of the run they cite
    (against the task graph: every case, image, owed score and failure); the validation
    and runtime reports its validation and runtime checks; the regeneration record must
    end in a reproduced verdict and cover the runs the reports cite now; the visual-QA
    files must hold the current retrospective sample with every item described. Anything
    else must exist. Missing or malformed evidence is a problem, never a crash."""
    try:
        return tuple(_evidence_problems(path))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as error:
        return (f"unreadable evidence ({error!r})"[:200],)


def _evidence_problems(path: str) -> list[str]:
    target = ROOT / path
    if not target.exists():
        return ["missing"]
    if path == "Evaluation/validation/REPORT.md":
        return check_provenance.check_validation()
    if path == "Evaluation/runtime/REPORT.md":
        return check_provenance.check_runtime()
    if path == "Evaluation/project/REGENERATION.md":
        text = target.read_text(encoding="utf-8")
        problems = []
        if not text.strip().splitlines()[-1].startswith("Verdict: **every expected"):
            problems.append("not reproduced")
        for study in check_provenance.STUDIES:
            run = check_provenance.cited_run(ROOT, study).relative_to(ROOT).as_posix()
            if f"`{run}`" not in text:
                problems.append(f"does not cover the {study} run the report cites now")
        for name, digest in check_provenance.evidence_digests(ROOT).items():
            if digest is None or f"{name} `{digest}`" not in text:
                problems.append(f"{name}: the evidence changed since the record was made")
        return problems
    if path in ("Evaluation/project/VISUAL_QA.md", "Evaluation/project/VISUAL_QA_SAMPLE.md"):
        return visual_qa_sample.check()
    if target.name == "REPORT.md" and target.parent.parent.name == "Evaluation":
        return check_provenance.check_study(target)
    return []


def evidence_state(item: dict) -> str:
    state = item["state"]
    if state in ("met", "pass") and any(evidence_problems(e) for e in item.get("evidence", [])):
        return "evidence missing"
    return state


# ------------------------------------------------------------------ team pages
def status_page(status: dict) -> None:
    cards = "".join(
        f'<div class="card"><h3>{co["id"]} {badge(evidence_state(co))}</h3>'
        f"<div>{esc(co['promise'])}</div>"
        f'<p class="small muted">{esc(co.get("note", ""))}</p></div>'
        for co in status["outcomes"]
    )
    phases = "".join(
        f"<tr><td>{p['id']}</td><td>{esc(p['name'])}</td><td>{badge(evidence_state(p))}</td>"
        f"<td>{esc(p.get('note', ''))}</td></tr>"
        for p in status["phases"]
    )
    missing = any(evidence_state(c) == "evidence missing" for c in status["outcomes"])
    note = (
        '<div class="callout warn">Some states show <b>evidence missing</b>. This build cannot '
        "find the exact raw runs the reports cite (results/ is not in git, and the run "
        "folder names contain the commit that produced them). The numbers in the reports "
        "are unchanged; see the Runs page for the runs present on this machine.</div>"
        if missing
        else ""
    )
    body = (
        f'<div class="kicker">Background</div><h1>Project status</h1>'
        f'<p class="lede">Committed Outcomes from the frozen proposal. Updated {status["updated"]}; '
        "states come from <code>Evaluation/project/status.json</code>, and a pass or met state is "
        "shown only if every evidence file passes its own check.</p>"
        f'{note}<div class="cards">{cards}</div><h2>Phases</h2><div class="table-wrap"><table>'
        f"<tr><th>Phase</th><th>Work</th><th>State</th><th>Note</th></tr>{phases}</table></div>"
    )
    page("status", "Project status", body)


def studies() -> None:
    for study in STUDIES:
        report = ROOT / "Evaluation" / study / "REPORT.md"
        if not report.exists():
            page(study, study, f"<h1>{study}</h1><p>{badge('not-started')} No report yet.</p>")
            continue
        figures = report.parent / "figures"
        if figures.exists():
            shutil.copytree(figures, OUT / study / "figures", dirs_exist_ok=True)
        text = report.read_text(encoding="utf-8").replace("](figures/", f"]({study}/figures/")
        body = f'<div class="kicker">Study report</div><div class="md">{markdown(text)}</div>'
        page(study, study.title(), body)


def runs() -> None:
    """Study runs on this machine. The run each study report cites is marked; small
    pre-study implementation audits (an audit limit in provenance.json, usually unscored)
    are listed apart, since "in progress" would misdescribe them; a run whose only failures
    are unreadable published database images (disclosed in its report) counts as passed."""
    cited = {}
    for study in STUDIES:
        try:
            cited[study] = check_provenance.cited_run(ROOT, study).name
        except (OSError, AttributeError):
            pass
    rows, audits = [], []
    for summary in sorted((ROOT / "results").glob("*/*/summary.json")):
        run = summary.parent
        try:
            s = json.loads(summary.read_text())
            prov = json.loads((run / "provenance.json").read_text())
        except (OSError, ValueError):
            continue
        commit = f"{prov['git']['commit'][:8]}{' (dirty)' if prov['git']['dirty'] else ''}"
        counts = (
            f"<td class=num>{s['cases_ok']}/{s['cases_expected']}</td>"
            f"<td class=num>{s['jobs_valid']}/{s['jobs_expected']}</td>"
        )
        if prov.get("audit_limit") is not None:
            scored = "scored" if s["jobs_valid"] else "fusion only, not scored"
            audits.append(
                f"<tr><td>{run.parent.name}</td><td><code>{run.name}</code></td><td>{commit}</td>{counts}"
                f"<td>{prov['audit_limit']} scene{'s' if prov['audit_limit'] != 1 else ''}, {scored}</td></tr>"
            )
            continue
        failed = []
        for case in (run / "cases").glob("*.json"):
            try:
                c = json.loads(case.read_text())
            except (OSError, ValueError):
                continue
            if c.get("status") == "error":
                failed.append(c)
        note = ""
        if not s["complete"]:
            state = "in-progress"
        elif not (s["cases_failed"] or s["jobs_failed"]):
            state = "pass"
        elif failed and all(str(c.get("method", "")).startswith("published:") for c in failed):
            state = "pass"
            names = ", ".join(f"{c['scene']} / {c['method'].split(':', 1)[1]}" for c in failed)
            note = f"{len(failed)} published database image unreadable ({names}); disclosed in the report"
        else:
            state = "partial"
            note = f"{s['cases_failed']} cases, {s['jobs_failed']} scores failed"
        if cited.get(run.parent.name) == run.name:
            note = ("<b>cited by the report</b>" + (f"; {note}" if note else ""))
        rows.append(
            f"<tr><td>{run.parent.name}</td><td><code>{run.name}</code></td><td>{commit}</td>{counts}"
            f"<td>{badge(state)}</td><td class=small>{note}</td></tr>"
        )
    explore_rows = []
    for summary in sorted(EXPLORE.glob("*/summary.json")):
        s = json.loads(summary.read_text())
        explore_rows.append(
            f"<tr><td><code>{summary.parent.name}</code></td><td class=num>{s['ok']}/{s['jobs']}</td>"
            f"<td class=num>{s['failed']}</td></tr>"
        )
    body = (
        '<div class="kicker">Background</div><h1>Runs on this machine</h1>'
        '<p class="lede">Every result folder under <code>results/</code>. A run folder is named '
        "study-config-commit; Cases ok counts fused images, Scores valid counts metric scores.</p>"
        "<h2>Study runs (team pipeline)</h2>"
        + (
            '<div class="table-wrap"><table><tr><th>Study</th><th>Run</th><th>Commit</th>'
            "<th class=num>Cases ok</th><th class=num>Scores valid</th><th>State</th><th>Note</th></tr>"
            + "".join(rows)
            + "</table></div>"
            if rows
            else '<p class="muted">No study runs under results/ on this machine.</p>'
        )
        + (
            "<h2>Implementation audits (before each study)</h2>"
            '<p class="muted">Small trial runs on one scene, made to check the code before the '
            "real run (protocol notes in the study reports). Most checked fusion only and were never "
            "scored, so their score count is 0; they are finished trials, not unfinished runs, "
            "and no reported number comes from them.</p>"
            '<div class="table-wrap"><table><tr><th>Study</th><th>Run</th><th>Commit</th>'
            "<th class=num>Cases ok</th><th class=num>Scores valid</th><th>What it was</th></tr>"
            + "".join(audits)
            + "</table></div>"
            if audits
            else ""
        )
        + "<h2>MATLAB explorer and sweep runs</h2>"
        + (
            '<div class="table-wrap"><table><tr><th>Set</th><th class=num>Jobs done</th>'
            "<th class=num>Failed</th></tr>" + "".join(explore_rows) + "</table></div>"
            if explore_rows
            else '<p class="muted">None yet.</p>'
        )
    )
    page("runs", "Runs", body)


def visual() -> None:
    parts = [
        '<div class="kicker">Background</div><h1>Visual QA</h1><p class="lede">Input-only crop '
        "sheets (middle exposure with boxes, then each crop across every exposure). Colours: "
        "red highlights, blue shadows, green texture, yellow edges, magenta moving boundary.</p>"
    ]
    found = False
    for dataset in ("deghostingiqa", "mefb", "sice"):
        sheets = sorted((ROOT / "results" / "crops" / dataset).glob("*.png"))[:40]
        if not sheets:
            continue
        found = True
        target = OUT / "crops" / dataset
        target.mkdir(parents=True, exist_ok=True)
        parts.append(f"<h2>{dataset} ({len(sheets)} shown)</h2>")
        for sheet in sheets:
            shutil.copy2(sheet, target / sheet.name)
            parts.append(
                f'<p>{sheet.stem}<br><img src="crops/{dataset}/{sheet.name}" '
                f'alt="{sheet.stem}" loading="lazy"></p>'
            )
    for study_dir in sorted((ROOT / "results" / "visual").glob("*")):
        sheets = sorted(study_dir.glob("*.jpg"))
        found = found or bool(sheets)
        target = OUT / "visual" / study_dir.name
        target.mkdir(parents=True, exist_ok=True)
        parts.append(
            f"<h2>{study_dir.name}: contact sheets ({len(sheets)})</h2>"
            f"<p>{SHEET_LAYOUT.get(study_dir.name, '')}</p>"
        )
        for sheet in sheets:
            shutil.copy2(sheet, target / sheet.name)
            parts.append(
                f'<p>{sheet.stem}<br><img src="visual/{study_dir.name}/{sheet.name}" '
                f'alt="{sheet.stem}" loading="lazy"></p>'
            )
    if not found:
        parts.append('<p class="muted">No crop or contact sheets under results/ on this machine.</p>')
    page("visual", "Visual QA", "".join(parts))


# ------------------------------------------------------------------ explorer data
RESULTS = ROOT / "results"
BUILD = str(int(__import__("time").time()))
MEDIA = OUT / "media"


def rel(path: Path) -> str:
    """URL of a file under results/, relative to results/dashboard/. Everything the site
    shows lives under results/, so it works from file:// and from a server rooted there."""
    return "../" + path.relative_to(RESULTS).as_posix()


def media(source: Path, name: str, longest: int) -> str | None:
    """A cached JPEG copy of an image (thumbnails, previews of published outputs)."""
    target = MEDIA / name
    if not target.exists():
        import cv2  # only the build needs it

        image = cv2.imread(str(source), cv2.IMREAD_COLOR)
        if image is None:
            return None
        scale = min(1.0, longest / max(image.shape[:2]))
        if scale < 1:
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        target.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(target), image, [cv2.IMWRITE_JPEG_QUALITY, 88])
    return "media/" + name


def read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def alignment_labels() -> dict[str, dict]:
    """MEFB pairs whose clean exposures are measurably misaligned (team's screen)."""
    screen = read_json(ROOT / "Evaluation/manifests" / "misalignment_scenes.json") or {}
    out = {}
    for e in screen.get("evidence", []):
        both = e.get("ecc_converged") and e.get("sift_converged")
        agree = e.get("ecc_sift_agreement_px")
        shift = e.get("intrinsic_px")
        if both and agree is not None and agree <= 1.0 and shift is not None and shift > 0.5:
            out[e["id"]] = {"type": "camera", "shift": shift}
        elif not (both and agree is not None and agree <= 1.0):
            out[e["id"]] = {"type": None, "uncertain": True}
    return out


def scene_notes() -> dict:
    return read_json(ANALYSIS / "scene_notes.json") or {}


def mefb_stored_scores() -> dict:
    """MEFB's own stored MEF-SSIM for its 21 published outputs, {(scene, method): value}.
    The .mat method axis is the manifest's source.mat_method_order (not configMethods.m);
    every value was reproduced with the official code to 5e-6 (Evaluation/m4/MEF_SSIM_CHECK.md)."""
    path = ROOT / "external/MEFB/output/evaluation_metrics/evaluationMetrics.mat"
    manifest = read_json(ROOT / "Evaluation/manifests" / "mefb.json")
    if not path.exists() or not manifest:
        return {}
    import scipy.io

    stored = scipy.io.loadmat(path)["resultsMetrics"]
    methods = manifest["source"]["mat_method_order"]
    axis = manifest["source"]["metrics"].index("MEF_SSIM")
    return {
        (sc["id"], m): float(stored[sc["extras"]["mefb_index"], j, axis])
        for sc in manifest["scenes"]
        for j, m in enumerate(methods)
    }


def explorer_data() -> dict:
    run = EXPLORE / "explorer"
    stored = mefb_stored_scores()
    notes = scene_notes()
    align = alignment_labels()
    datasets = []
    for key, spec in DATASETS.items():
        manifest = read_json(ROOT / "Evaluation/manifests" / f"{spec['manifest']}.json")
        if not manifest:
            continue
        scenes = []
        for sc in manifest["scenes"]:
            folder = run / key / sc["id"]
            info = read_json(folder / "inputs" / "result.json")
            if not info:
                continue
            lumas = info["mean_luma"] if isinstance(info["mean_luma"], list) else [info["mean_luma"]]
            previews = info["previews"] if isinstance(info["previews"], list) else [info["previews"]]
            tag = f"{key}/{sc['id']}"
            inputs = [
                {
                    "src": media(folder / "inputs" / name, f"thumbs/{tag}/in{i}.jpg", 360),
                    "full": rel(folder / "inputs" / name),
                    "luma": lumas[i],
                }
                for i, name in enumerate(previews)
            ]
            out = {}
            for m in METHODS:
                r = read_json(folder / m / "result.json")
                if not r or "scores" not in r:
                    continue
                scores = r["scores"] or {}
                maps = folder / m / "maps"
                out[m] = {
                    "img": media(folder / m / "fused.jpg", f"thumbs/{tag}/{m}.jpg", 420),
                    "large": rel(folder / m / "fused.jpg"),
                    "full": rel(folder / m / "fused.png"),
                    "scores": scores,
                    "score": scores.get(spec["metrics"][0]["key"]),
                    "diag": r.get("diagnostics"),
                    "steps": r.get("steps"),
                    "seconds": r.get("fusion_seconds"),
                    "maps": rel(maps) + "/" if maps.exists() else None,
                }
            if not out:
                continue
            published = []
            for name, entry in sc.get("extras", {}).get("fused", {}).items():
                r = read_json(folder / "published" / name / "result.json")
                value = (r or {}).get("scores", {}).get(spec["metrics"][0]["key"])
                if key == "mefb":
                    value = stored.get((sc["id"], name))
                published.append(
                    {
                        "name": name,
                        "img": media(ROOT / entry["path"], f"published/{tag}/{name}.jpg", 1600),
                        "score": value,
                        "mos": entry.get("mos"),
                    }
                )
            robust = out.get("spd_robust", {}).get("steps") or {}
            rejected = None
            if robust.get("rejected_fraction"):
                fr = robust["rejected_fraction"]
                others = [v for i, v in enumerate(fr) if i != robust.get("reference_index")]
                rejected = sum(others) / len(others) if others else 0.0
            kind = "moving" if key == "deghostingiqa" else "static"
            note = ""
            a = align.get(sc["id"]) if key == "mefb" else None
            if a and a.get("type") == "camera":
                kind = "camera"
                note = (
                    f"The team's alignment screen measured a {a['shift']:.1f} px camera shift "
                    "between the two exposures (ECC and SIFT agree)."
                )
            manual = notes.get(f"{key}/{sc['id']}", {})
            kind = manual.get("type", kind)
            note = " ".join(x for x in (note, manual.get("note", "")) if x)
            h, w = (info["size"][0], info["size"][1])
            scenes.append(
                {
                    "id": sc["id"],
                    "k": len(inputs),
                    "w": w,
                    "h": h,
                    "type": kind,
                    "inputs": inputs,
                    "out": out,
                    "published": published,
                    "rejected": rejected,
                    "note": note,
                    "manual_tags": manual.get("tags", []),
                }
            )
        tag_failures(scenes, key)
        datasets.append(
            {
                "key": key,
                "label": spec["label"],
                "title": spec["title"],
                "note": spec["note"],
                "metrics": spec["metrics"],
                "metricLabel": spec["metrics"][0]["label"],
                "scenes": scenes,
            }
        )
    return {"datasets": datasets}


def tag_failures(scenes: list[dict], dataset: str) -> None:
    """Automatic failure tags, so the explorer can filter to the cases worth a look."""
    for s in scenes:
        s["tags"] = list(s.pop("manual_tags", []))
    for m, label in (("mertens", "low score: Mertens"), ("spd_robust", "low score: SPD robust")):
        vals = sorted(s["out"][m]["score"] for s in scenes if m in s["out"] and s["out"][m]["score"] is not None)
        if len(vals) < 5:
            continue
        cut = vals[max(0, math.ceil(0.1 * len(vals)) - 1)]
        for s in scenes:
            v = s["out"].get(m, {}).get("score")
            if v is not None and v <= cut:
                s["tags"].append(label)
    for s in scenes:
        a = s["out"].get("mertens", {}).get("score")
        b = s["out"].get("spd_robust", {}).get("score")
        if a is not None and b is not None:
            if b - a <= -0.05:
                s["tags"].append("SPD robust far below Mertens")
            if b - a >= 0.05:
                s["tags"].append("Mertens far below SPD robust")
        diags = [o.get("diag") or {} for o in s["out"].values()]
        if any(d.get("near_black", 0) > 0.25 for d in diags):
            s["tags"].append("dark output")
        if any(d.get("near_white", 0) > 0.05 for d in diags):
            s["tags"].append("clipped highlights")
        if dataset != "deghostingiqa" and (s["rejected"] or 0) > 0.5:
            s["tags"].append("SPD replaced most patches")
        s["tags"] = sorted(set(s["tags"]))


def write_js(name: str, variable: str, value) -> None:
    data = OUT / "data"
    data.mkdir(parents=True, exist_ok=True)
    text = json.dumps(value, separators=(",", ":"), allow_nan=False, default=str)
    (data / f"{name}.js").write_text(f"window.{variable}={text};\n", encoding="utf-8")


def clean(value):
    """Replace NaN/inf by None so the JSON is valid."""
    if isinstance(value, float):
        return None if not math.isfinite(value) else value
    if isinstance(value, dict):
        return {k: clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [clean(v) for v in value]
    return value


# ------------------------------------------------------------------ results data
def results_data(explorer: dict) -> dict:
    numbers = read_json(ROOT / "Evaluation" / "analysis" / "numbers.json") or {}
    per_scene = {}
    published = {}
    for d in explorer["datasets"]:
        metric = d["metrics"][0]["key"]
        per_scene[d["key"]] = {
            m: [
                {"scene": s["id"], "v": s["out"][m]["score"]}
                for s in d["scenes"]
                if m in s["out"] and s["out"][m]["score"] is not None
            ]
            for m in METHODS
        }
        table = {}
        for s in d["scenes"]:
            for p in s["published"]:
                if p["score"] is not None:
                    table.setdefault(p["name"], []).append((p["score"], p["mos"], s["id"]))
        published[d["key"]] = {
            name: {
                "mean": statistics.fmean(v for v, _, _ in rows),
                "n": len(rows),
                "scores": [{"scene": sc, "v": v, "mos": mos} for v, mos, sc in rows],
            }
            for name, rows in table.items()
        }
        published[d["key"]]["_metric"] = metric
    diagnostics = {}
    for d in explorer["datasets"]:
        diagnostics[d["key"]] = {}
        for m in METHODS:
            rows = [s["out"][m]["diag"] for s in d["scenes"] if m in s["out"] and s["out"][m].get("diag")]
            if rows:
                diagnostics[d["key"]][m] = {
                    k: statistics.fmean(r[k] for r in rows)
                    for k in ("mean_intensity", "std_intensity", "near_black", "near_white", "laplacian_variance")
                } | {"n": len(rows)}
    return clean({"numbers": numbers, "per_scene": per_scene, "published": published, "diagnostics": diagnostics})


# ------------------------------------------------------------------ pages
def overview(status: dict, explorer: dict) -> None:
    n = read_json(ROOT / "Evaluation" / "analysis" / "numbers.json") or {}

    def g(*path, d=3):
        v = n
        for p in path:
            v = v.get(p, {}) if isinstance(v, dict) else {}
        return f"{v:.{d}f}" if isinstance(v, (int, float)) else "–"

    scenes = sum(len(d["scenes"]) for d in explorer["datasets"])
    tiles = [
        (g("static", "means", "mertens", "mean"), "Mertens, MEF-SSIM", f"MEFB 100 static pairs · SPD baseline {g('static', 'means', 'spd_baseline', 'mean')}, robust {g('static', 'means', 'spd_robust', 'mean')}"),
        (g("dynamic", "means", "spd_robust", "mean"), "SPD-MEF robust, MEF-SSIMd", f"20 moving scenes · Mertens {g('dynamic', 'means', 'mertens', 'mean')}; robust wins 20/20"),
        (g("misalignment", "table", "mertens/raw", "t4"), "Mertens at a 4 px shift", f"from {g('misalignment', 'table', 'mertens/raw', 'zero')} aligned; ECC registration gives back {g('misalignment', 'table', 'mertens/ecc', 't4')}"),
        (g("validation", "spd_robust", "min_db", d=1) + " dB", "SPD port vs authors' code", "worst of 100 MEFB pairs (parity)"),
    ]
    tiles_html = "".join(f'<div class="tile"><div class="v">{v}</div><div class="l">{l}</div><div class="d">{d}</div></div>' for v, l, d in tiles)
    cards = [
        ("explorer", "Scene explorer", f"{scenes} scenes across three datasets. Both methods side by side, every intermediate step, filters for moving scenes and failure cases."),
        ("results", "Benchmarks", "Every study as tables and charts: static, misalignment, dynamic, exposure count, ablations, runtime."),
        ("comparison", "Against the papers", "Our numbers next to the SPD-MEF, MEFB, SICE and DeghostingIQA papers, and why they differ."),
        ("failures", "Failure cases", "Where each method breaks, grouped by cause, with links into the explorer."),
        ("motion", "Moving objects", "Does robust SPD-MEF really remove ghosts, and where does it not?"),
        ("metrics", "Can we trust the metrics?", "What MEF-SSIM and MEF-SSIMd see and miss; agreement with human scores."),
        ("sweeps", "Hyperparameters", "One-at-a-time sweeps of both methods around the authors' defaults (MATLAB)."),
        ("adaptive", "Choosing settings per image", "Can simple image statistics predict better settings?"),
        ("shake", "Camera shake", "A shaking camera and moving objects together: does registration plus robust SPD-MEF cope?"),
        ("literature", "Related work", "What later work fixes in Mertens and SPD-MEF, and work on camera motion."),
    ]
    cards_html = "".join(f'<a class="card" href="{p}.html"><h3>{t}</h3><div class="small muted">{d}</div></a>' for p, t, d in cards)
    body = f"""<div class="kicker">DIP course project · team MEIF</div>
<h1>Multi-exposure image fusion under object motion and misalignment</h1>
<p class="lede">One photo cannot hold both the bright sky and the dark room. Exposure fusion
takes a bracket of differently exposed photos and blends the best-exposed parts of each into
one image, with no HDR radiance step. This study compares the classic per-pixel method of
<b>Mertens et al.</b> with the patch-based <b>SPD-MEF</b> of Ma et al., on static scenes,
scenes with moving objects, and scenes where the camera itself moved slightly.</p>
<div class="tiles">{tiles_html}</div>
<div class="callout">New here? The <a href="guide.html">Guide</a> explains the project, every
page and every number on this site. The talk, proposal and report are under
<b>Documents</b> in the sidebar.</div>
<div class="callout"><b>In one sentence.</b> On static, aligned scenes the two methods are
statistically tied; SPD-MEF's robust variant removes ghosts from moving objects (it wins all
20 dynamic scenes), but its motion test also rejects good patches when the exposures are very
different or slightly misaligned, so it loses on two-photo static pairs. Registration before
fusion recovers most of the loss from camera shake for both methods.</div>
<h2>What we found, in more detail</h2>
<ul>
<li><b>Robust SPD-MEF on static pairs</b> is below its own baseline on 97 of 100 MEFB pairs; the loss tracks how many patches it replaces, not which photo is the reference (<a href="failures.html">Failure cases</a>).</li>
<li><b>Ghost-free, but the reference decides</b>: rejected regions come from the reference exposure, so a person absent from it simply vanishes (<a href="motion.html">Moving objects</a>).</li>
<li><b>The static metric rewards ghosts</b>: MEF-SSIM ranks robust SPD-MEF last on 19 of 20 moving scenes; MEF-SSIMd agrees with people (0.74 within-scene) and MEF-SSIM barely (0.21). Both give a black-and-white copy the same score as the colour image (<a href="metrics.html">Can we trust the metrics?</a>).</li>
<li><b>Settings</b>: the authors' defaults are near-optimal; the one real trade-off is robust SPD-MEF's structure threshold (<a href="sweeps.html">Hyperparameters</a>, <a href="adaptive.html">Choosing settings per image</a>).</li>
<li><b>Numbers re-checked</b> with the authors' MATLAB code on a second machine: all study means reproduce; the single scene that differs (NoiseCam) traces to a bug in the authors' reference selection (<a href="crosscheck.html">Re-check of the numbers</a>).</li>
</ul>
<h2>Explore</h2><div class="cards">{cards_html}</div>
<h2>How the numbers were made</h2>
<p>All quality scores use the official MATLAB metric code (MEF-SSIM from MEFB, MEF-SSIMd
from its authors). The team's study runs use our Python ports, which match the authors'
MATLAB code to at least 105 dB on all 100 MEFB pairs; the explorer, sweeps and demo on this
site run the authors' MATLAB code directly. Every result is regenerable from a committed
config (see Study reports and Runs).</p>"""
    page("index", "Overview", body)


def scene_index(explorer: dict) -> list[dict]:
    rows = []
    for d in explorer["datasets"]:
        for s in d["scenes"]:
            rows.append({
                "id": s["id"], "ds": d["key"], "dsLabel": d["label"], "metric": d["metricLabel"],
                "type": s["type"], "k": s["k"], "tags": s["tags"],
                "s": {m: (s["out"].get(m) or {}).get("score") for m in METHODS},
            })
    return sorted(rows, key=lambda r: r["id"].lower())


def scenes_page(count: int) -> None:
    body = (
        '<div class="kicker">Start</div><h1>Scene index</h1>'
        f'<p class="lede">All {count} scenes of the three datasets on one sortable page. Click a name '
        "to open the scene; use the search box at the top left (or press <span class=\"kbd\">/</span>) "
        "from any page.</p><div id=\"scene-index\"></div>"
    )
    page("scenes", "Scene index", body, wide=True)


def explorer_page() -> None:
    body = '<div id="explorer"></div>'
    page("explorer", "Scene explorer", body, wide=True, scripts=(
        "data/explorer.js", "assets/charts.js", "assets/method-steps.js", "assets/explorer.js",
    ))


def results_page() -> None:
    body = """<div class="kicker">Results</div><h1>Benchmarks</h1>
<p class="lede">All studies at a glance. Numbers come from the team's study runs
(<code>Evaluation/analysis/numbers.json</code>) unless marked "MATLAB explorer", which are the
authors' MATLAB code scored per scene on this machine. Click a dot to open that scene.</p>
<div id="results"></div>"""
    page("results", "Benchmarks", body, wide=True, scripts=("data/results.js", "assets/charts.js", "assets/results.js"))


def analysis_page(name: str, title: str, files: list[str], intro: str = "", scripts: tuple = (), extra: str = "") -> None:
    kicker = "Analysis" if name in ("failures", "motion", "metrics", "sweeps", "adaptive", "shake") else "Background"
    parts = [f'<div class="kicker">{kicker}</div>']
    found = False
    for f in files:
        if f.startswith("Evaluation/"):  # a generated study report, with its own figures folder
            path = ROOT / f
            if path.exists():
                found = True
                folder = f"{name}-figures"
                if (path.parent / "figures").exists():
                    shutil.copytree(path.parent / "figures", OUT / folder, dirs_exist_ok=True)
                text = path.read_text(encoding="utf-8").replace("](figures/", f"]({folder}/")
                parts.append(f'<div class="md">{markdown(text, link_base="../../" + str(Path(f).parent) + "/")}</div>')
            continue
        path = ANALYSIS / f
        if path.exists():
            found = True
            text = path.read_text(encoding="utf-8")
            figures = ANALYSIS / "figures"
            if figures.exists():
                shutil.copytree(figures, OUT / "analysis-figures", dirs_exist_ok=True)
            text = text.replace("](figures/", "](analysis-figures/")
            parts.append(f'<div class="md">{markdown(text, link_base="../../Project Report/analysis/")}</div>')
    if not found:
        parts.append(f"<h1>{esc(title)}</h1>{intro}<div class='empty'>This analysis is not written yet.</div>")
    parts.append(extra)
    page(name, title, "".join(parts), wide=bool(scripts), scripts=scripts)


DOCUMENTS = [
    ("presentation", "Presentation", "Project Report/presentation/MEIF_talk.pdf",
     "The 20-minute talk (32 slides). The editable PowerPoint with speaker notes is "
     "<code>Project Report/presentation/MEIF_talk.pptx</code>."),
    ("proposal", "Proposal", "Project Report/Proposal/Multi_Exposure_Image_fusion_revised_proposal.pdf",
     "The revised project proposal: aims, datasets, methods, studies and course outcomes. "
     "What was done against each promise is on <a href=\"audit.html\">Proposal and code audit</a>."),
    ("report", "Report", "Project Report/report/report.pdf", "The team's final report."),
]


def document_page(name: str, title: str, source: str, blurb: str) -> None:
    """A sidebar tab that shows one of the project's PDFs in the browser's PDF viewer."""
    src = ROOT / source
    if not src.exists():
        page(name, title, f'<div class="kicker">Documents</div><h1>{esc(title)}</h1><div class="empty">{esc(source)} is missing.</div>')
        return
    (OUT / "documents").mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, OUT / "documents" / src.name)
    url = f"documents/{src.name}?v={BUILD}"
    body = (
        f'<div class="kicker">Documents</div><div class="doc-head"><h1>{esc(title)}</h1>'
        f'<a class="btn" href="{url}" target="_blank" rel="noopener">Open in a new tab</a>'
        f'<a class="btn" href="{url}" download="{src.name}">Download</a></div>'
        f'<p class="muted">{blurb}</p>'
        f'<iframe class="pdf-frame" src="{url}#view=FitH" title="{esc(title)}"></iframe>'
    )
    page(name, title, body, wide=True)


def check_links() -> list[str]:
    missing = []
    for page_file in OUT.glob("*.html"):
        for ref in re.findall(r'(?:src|href)="([^"#]+)"', page_file.read_text(encoding="utf-8")):
            if ref.startswith(("http:", "https:", "mailto:")):
                continue
            target = ref.split("?")[0]
            if target.startswith("../../Project Report/") or target.startswith("../../"):
                if not (OUT / target).exists():
                    missing.append(f"{page_file.name}: {ref}")
            elif not (OUT / target).exists():
                missing.append(f"{page_file.name}: {ref}")
    return missing


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ASSETS, OUT / "assets", dirs_exist_ok=True, ignore=shutil.ignore_patterns("guide.html"))
    status = json.loads(STATUS.read_text(encoding="utf-8"))
    explorer = explorer_data()
    write_js("explorer", "EXPLORER", clean(explorer))
    write_js("results", "RESULTS", results_data(explorer))
    index = scene_index(explorer)
    write_js("scenes", "SCENES", clean(index))
    sweeps = read_json(EXPLORE / "sweeps.json")
    write_js("sweeps", "SWEEPS", clean(sweeps) if sweeps else None)
    full = read_json(EXPLORE / "sweep_full.json")
    write_js("sweeps_full", "SWEEPS_FULL", clean(full) if full else None)
    overview(status, explorer)
    explorer_page()
    scenes_page(len(index))
    results_page()
    page("guide", "Guide: how to read this site", (ASSETS / "guide.html").read_text(encoding="utf-8"))
    for doc in DOCUMENTS:
        document_page(*doc)
    analysis_page("comparison", "Against the papers", ["paper_numbers.md"])
    analysis_page("benchmark", "Datasets and metrics", ["benchmark.md"])
    analysis_page("crosscheck", "Re-check of the numbers", ["crosscheck.md"])
    analysis_page("failures", "Failure cases", ["failures.md"])
    analysis_page("motion", "Moving objects", ["motion.md"])
    analysis_page("metrics", "Can we trust the metrics?", ["metric_trust.md"])
    analysis_page(
        "sweeps",
        "Hyperparameters",
        ["sweeps.md"],
        scripts=("data/sweeps.js", "data/sweeps_full.js", "assets/charts.js", "assets/sweeps.js"),
        extra='<div id="sweeps"></div>',
    )
    analysis_page("adaptive", "Choosing settings per image", ["adaptive.md"])
    analysis_page("shake", "Camera shake", ["shake.md", "Evaluation/shake/REPORT.md"])
    analysis_page("literature", "Related work", ["related_work.md"])
    analysis_page("audit", "Proposal and code audit", ["proposal_audit.md", "code_audit_fusion.md", "code_audit_pipeline.md"])
    analysis_page("demo", "Live demo", ["demo.md"])
    status_page(status)
    studies()
    runs()
    visual()
    missing = check_links()
    if missing:
        raise SystemExit("broken links:\n" + "\n".join(missing[:50]))
    scenes = sum(len(d["scenes"]) for d in explorer["datasets"])
    print(f"dashboard: {OUT / 'index.html'} ({len(list(OUT.glob('*.html')))} pages, {scenes} scenes, links ok)")


if __name__ == "__main__":
    main()
