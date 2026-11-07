"""Build the committed dataset manifests from fetched data.

    uv run python scripts/build_manifests.py mefb deghostingiqa sice

Run after scripts/fetch_external.py. Reads pixels only to record size, mean luma
(exposure ordering) and input-only crops; never reads a fused image's content except to
hash it. Output: Evaluation/manifests/<dataset>.json.
"""

import argparse
import datetime as dt
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Code"))

from mef.data.crops import select_crops  # noqa: E402
from mef.data.io import luminance, read_image, sha256_file  # noqa: E402
from mef.data.manifest import FileEntry, Manifest, Scene, save_manifest  # noqa: E402

IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".ppm"}
TODAY = dt.date.today().isoformat()


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def ci_child(directory: Path, name: str) -> Path:
    """Case-insensitive child lookup: MEFB's names differ in case from its config."""
    matches = [p for p in directory.iterdir() if p.name.lower() == name.lower()]
    if len(matches) != 1:
        raise FileNotFoundError(f"{directory}/{name}: {len(matches)} case-insensitive matches")
    return matches[0]


def describe(paths: list[Path], labels: list[str]) -> tuple[list[FileEntry], np.ndarray, bool]:
    """Entries ordered darkest first by mean luma; also whether the given order agreed."""
    images = [read_image(p) for p in paths]
    shapes = {im.shape for im in images}
    if len(shapes) != 1:
        raise ValueError(f"exposures differ in size: {[str(p) for p in paths]}")
    lumas = [float(luminance(im).mean()) for im in images]
    order = sorted(range(len(paths)), key=lambda i: lumas[i])
    entries = [
        FileEntry(
            rel(paths[i]),
            sha256_file(paths[i]),
            {"label": labels[i], "mean_luma": round(lumas[i], 6)},
        )
        for i in order
    ]
    return entries, np.stack([images[i] for i in order]), order == list(range(len(paths)))


# --------------------------------------------------------------------------- MEFB


def parse_struct_names(path: Path) -> list[dict[str, str]]:
    """Every uncommented struct('name',...) in a MEFB config file, in file order."""
    found = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        code = line.split("%", 1)[0]
        for chunk in code.split("struct(")[1:]:
            fields = dict(re.findall(r"'(name|ext)'\s*,\s*'([^']*)'", chunk))
            if "name" in fields:
                found.append(fields)
    return found


def build_mefb() -> Manifest:
    toolkit = ROOT / "external/MEFB"
    inputs = toolkit / "input"
    images = parse_struct_names(toolkit / "util/configImgs.m")
    methods = [m["name"] for m in parse_struct_names(toolkit / "util/configMethods.m")]
    metrics = [m["name"] for m in parse_struct_names(toolkit / "util/configMetrics.m")]
    fused_dir = ROOT / "data/MEFB_fused"
    fused_files = (
        {p.name.lower(): p for p in fused_dir.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES}
        if fused_dir.exists()
        else {}
    )
    scenes, notes = [], []
    reversed_pairs, case_mismatch = [], []
    for index, spec in enumerate(images):
        name, ext = spec["name"], spec["ext"]
        folder = ci_child(inputs, name)
        a = ci_child(folder, f"{name}_A.{ext}")
        b = ci_child(folder, f"{name}_B.{ext}")
        if folder.name != name or a.name != f"{name}_A.{ext}" or b.name != f"{name}_B.{ext}":
            case_mismatch.append(name)
        entries, stack, agreed = describe([a, b], ["A", "B"])
        if not agreed:
            reversed_pairs.append(name)
        unused = sorted(p.name for p in folder.iterdir() if p not in (a, b))
        fused = {}
        for method in methods:
            hit = fused_files.get(f"{name}_{method}.{ext}".lower())
            if hit is not None:
                fused[method] = {"path": rel(hit), "sha256": sha256_file(hit)}
        extras = {
            "mefb_index": index,
            "unused_files": unused,
            "crops": select_crops(stack),
        }
        if fused_files:
            extras["fused"] = fused
        scenes.append(Scene(name, stack.shape[2], stack.shape[1], tuple(entries), extras))
        print(f"mefb {index + 1:3d}/{len(images)} {name}", flush=True)
    notes.append(
        "Exposures are ordered darkest first by mean Rec.601 luma; 'label' keeps MEFB's "
        f"A/B. A is the brighter image in {len(reversed_pairs)} of {len(images)} pairs: "
        + ", ".join(reversed_pairs)
    )
    notes.append(
        "Names resolved case-insensitively (MEFB's config and files disagree in case; the "
        "toolkit only works on case-insensitive file systems): " + ", ".join(case_mismatch)
    )
    notes.append(
        "evaluationMetrics.mat resultsMetrics is images x methods x metrics. Rows follow "
        "util/configImgs.m (extras.mefb_index) and metrics follow util/configMetrics.m "
        "(source.metrics), but the METHOD axis follows source.mat_method_order, not "
        "util/configMethods.m (source.methods): established by rescoring the distributed "
        "fused images (Evaluation/m4/MEF_SSIM_CHECK.md)."
    )
    notes.append(
        "Crops are input-only (mef.data.crops) and were fixed when this manifest was built."
    )
    if fused_files:
        missing = [(s.id, m) for s in scenes for m in methods if m not in s.extras["fused"]]
        notes.append(f"Precomputed fused images missing for {len(missing)} pairs: {missing}")
    source = {
        "url": "https://github.com/xingchenzhang/MEFB",
        "commit": "9e185bf88de280b12a2d9a2ff12d66e40bc1ff91",
        "fused_images": "https://drive.google.com/file/d/1qB3UwFDWWe1Uq5L7aJPj2Hzkdat94Mu0",
        "retrieved": TODAY,
        "methods": methods,
        "metrics": metrics,
        "mat_method_order": MEFB_MAT_METHOD_ORDER,
    }
    if sorted(MEFB_MAT_METHOD_ORDER) != sorted(methods):
        raise ValueError("MEFB_MAT_METHOD_ORDER is not a permutation of configMethods.m")
    return Manifest("MEFB", source, tuple(scenes), tuple(notes))


# Column order of evaluationMetrics.mat's method axis. Differs from configMethods.m in
# positions 6-15; found by scoring all 21 distributed fused images of Window2 (Octave,
# 2026-11-08), where every method matches one stored column to ~1e-5 under this order.
MEFB_MAT_METHOD_ORDER = [
    "DEM", "DSIFT_EF", "FMMEF", "GD", "GFF",
    "MEFOpt", "MEFAW", "MEFDSIFT", "MGFF", "MTI", "PMEF", "PWA", "SPD_MEF", "IFCNN", "MEFCNN",
    "MEFNet", "Deepfuse", "FusionDN", "MEF-GAN", "PMGI", "U2Fusion",
]  # fmt: skip


# ------------------------------------------------------------------ DeghostingIQA


def build_deghostingiqa() -> Manifest:
    import scipy.io

    base = ROOT / "data/DeghostingIQA/DeghositngIQASet"  # sic: upstream spelling
    names = scipy.io.loadmat(base / "imgName.mat")["imgName"]
    mos = scipy.io.loadmat(base / "mos.mat")["mos"]
    if names.shape != mos.shape:
        raise ValueError("imgName.mat and mos.mat disagree in shape")
    fused_dir = base / "Deghosting images"
    sequences = base / "Multi-exposure image sequences"
    seq_dirs = {p.name.lower(): p for p in sequences.iterdir() if p.is_dir()}
    # Fused-image prefixes that differ from the sequence folder name (upstream typos).
    aliases = {"cilff": "cliff"}
    scenes, notes, method_sets, typo_files, corrupt = [], [], [], [], []
    for row in range(names.shape[0]):
        fused_names = [str(names[row, c].ravel()[0]) for c in range(names.shape[1])]
        prefix = fused_names[0].split("_", 1)[0]
        folder = seq_dirs[aliases.get(prefix.lower(), prefix.lower())]
        paths = sorted(p for p in folder.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES)
        entries, stack, agreed = describe(paths, [p.name for p in paths])
        fused, methods = {}, []
        for col, name in enumerate(fused_names):
            path = ci_child(fused_dir, name)
            method = Path(name).stem.split("_", 1)[1]
            canonical = {"shotao12": "Shutao12", "shutao": "Shutao12", "pece10": "Pece10"}.get(
                method.lower(), method
            )
            if canonical != method:
                typo_files.append(name)
            methods.append(canonical)
            fused[canonical] = {
                "path": rel(path),
                "sha256": sha256_file(path),
                "mos": float(mos[row, col]),
            }
        method_sets.append(tuple(methods))
        sizes = set()
        for method, f in fused.items():
            try:
                sizes.add(read_image(ROOT / f["path"]).shape[:2])
            except OSError:
                f["corrupt"] = True
                corrupt.append(f"{folder.name}/{method} ({Path(f['path']).name})")
        if len(sizes) != 1:
            raise ValueError(f"{folder.name}: fused images differ in size {sizes}")
        (fh, fw) = sizes.pop()
        extras = {
            "row": row,
            "file_order_is_luma_order": agreed,
            "fused_size": {"width": fw, "height": fh},
            "fused": fused,
            "crops": select_crops(stack),
        }
        ev = folder / "ev.txt"
        if ev.exists():
            extras["ev_txt"] = ev.read_text(encoding="utf-8").strip().splitlines()
        scenes.append(Scene(folder.name, stack.shape[2], stack.shape[1], tuple(entries), extras))
        print(f"deghostingiqa {row + 1:2d}/{names.shape[0]} {folder.name} K={len(paths)}")
    if len(set(method_sets)) != 1:
        notes.append("WARNING: method order differs between rows of imgName.mat")
    notes += [
        "extras.fused[method].mos is mos.mat[row, col] for imgName.mat[row, col]; rows are "
        "scenes, columns methods. Values are as distributed (they look like z-scores; check "
        "Fang et al. 2020 before interpreting).",
        "Exposures ordered darkest first by mean luma; 'label' is the upstream file name. "
        "Scenes whose file-name order disagrees: "
        + ", ".join(s.id for s in scenes if not s.extras["file_order_is_luma_order"]),
        "Upstream typos normalised (file names kept): fused prefix 'Cilff' -> scene Cliff; "
        "method names " + ", ".join(typo_files) + " -> Shutao12/Pece10.",
        "The database defines no reference exposure. MEF-SSIMd does not need one: it tries "
        "every exposure as reference and keeps the best dynamic-region score.",
        "Crops are input-only (mef.data.crops) at input resolution. Moving-object-boundary "
        "crops still have to be chosen (from inputs only) before M9 scoring.",
        "All 9 fused images of a scene share one size, extras.fused_size. For "
        + ", ".join(
            s.id
            for s in scenes
            if (s.extras["fused_size"]["width"], s.extras["fused_size"]["height"])
            != (s.width, s.height)
        )
        + " it is the inputs capped at 1024 px on the long side with MATLAB imresize "
        "scale-mode rounding (ceil), so the database's own convention is a 1024 px cap. "
        "Scoring those scenes needs the inputs resized to fused_size first.",
        "Unreadable fused images, marked corrupt (truncated upstream; the archive's own "
        "CRCs pass, so they were packed this way): " + (", ".join(corrupt) or "none"),
    ]
    source = {
        "url": "https://drive.google.com/file/d/1GlOoGBVdkfCEVDt7o-RY2gH_zs9WHoo8",
        "archive_sha256": "d6eee2b2d568fb778dbd31e3ef6bc98ab477e8f2185d97c5b7a0b2e1a9d3e8fe",
        "linked_from": "https://github.com/h4nwei/MEF-SSIMd (7ee7ef69)",
        "retrieved": TODAY,
        "methods": list(method_sets[0]),
    }
    return Manifest("DeghostingIQA", source, tuple(scenes), tuple(notes))


# --------------------------------------------------------------------------- SICE

SICE_SCREEN_SCALE = 8  # alignment screen runs on images downscaled by this factor


def read_reduced(path: Path) -> np.ndarray:
    """Luma at 1/8 size via libjpeg's DCT scaling: fast, and only used for screening."""
    import cv2

    raw = cv2.imdecode(np.fromfile(str(path), np.uint8), cv2.IMREAD_REDUCED_COLOR_8)
    if raw is None:
        raise OSError(f"cannot decode {path}")
    return luminance(raw[:, :, ::-1].astype(np.float32) / 255.0)


def full_size(path: Path) -> tuple[int, int]:
    """(height, width) from the file header without decoding the pixels."""
    from PIL import Image  # scikit-image depends on Pillow

    with Image.open(path) as image:
        width, height = image.size
    return height, width


def alignment_shift(a: np.ndarray, b: np.ndarray) -> float:
    """Translation (full-resolution px) between two exposures, by phase correlation of
    their gradient magnitudes (exposure-invariant enough for a screen, not a registration).
    """
    import cv2

    def grad(y):
        gy, gx = np.gradient(y.astype(np.float64))
        g = np.hypot(gx, gy)
        return (g / (g.mean() + 1e-12)).astype(np.float32)

    window = cv2.createHanningWindow(a.shape[::-1], cv2.CV_32F)
    (dx, dy), _ = cv2.phaseCorrelate(grad(a), grad(b), window)
    return float(np.hypot(dx, dy) * SICE_SCREEN_SCALE)


def build_sice() -> Manifest:
    scenes, notes, missing_label = [], [], []
    for part in ("SICE_Part1/Dataset_Part1", "SICE_Part2/Dataset_Part2"):
        base = ROOT / "data" / part
        if not base.exists():
            notes.append(f"{part} not present when this manifest was built")
            continue
        labels = (
            {p.stem: p for p in (base / "Label").iterdir()} if (base / "Label").exists() else {}
        )
        folders = sorted(
            (p for p in base.iterdir() if p.is_dir() and p.name != "Label"),
            key=lambda p: int(p.name) if p.name.isdigit() else p.name,
        )
        tag = "P1" if part.endswith("1") else "P2"
        for folder in folders:
            paths = sorted(
                (p for p in folder.iterdir() if p.suffix.lower() in IMAGE_SUFFIXES),
                key=lambda p: int(p.stem) if p.stem.isdigit() else p.stem,
            )
            sizes = {full_size(p) for p in paths}
            small = [read_reduced(p) for p in paths]
            lumas = [float(y.mean()) for y in small]
            order = sorted(range(len(paths)), key=lambda i: lumas[i])
            shifts = [
                alignment_shift(small[order[i]], small[order[i + 1]]) for i in range(len(paths) - 1)
            ]
            entries = tuple(
                FileEntry(
                    rel(paths[i]),
                    sha256_file(paths[i]),
                    {
                        "label": paths[i].name,
                        "mean_luma": round(lumas[i], 6),
                        "pct_near_black": round(100.0 * float((small[i] <= 0.05).mean()), 3),
                        "pct_near_white": round(100.0 * float((small[i] >= 0.95).mean()), 3),
                    },
                )
                for i in order
            )
            label = labels.get(folder.name)
            if label is None:
                missing_label.append(f"{tag}/{folder.name}")
            height, width = sizes.pop() if len(sizes) == 1 else (0, 0)
            extras = {
                "part": tag,
                "k": len(paths),
                "sizes_agree": not sizes,
                "file_order_is_luma_order": order == list(range(len(paths))),
                "adjacent_shift_px": [round(s, 2) for s in shifts],
                "max_adjacent_shift_px": round(max(shifts, default=0.0), 2),
            }
            if label is not None:
                extras["reference"] = {
                    "path": rel(label),
                    "sha256": sha256_file(label),
                    "size": list(full_size(label)),
                }
            scenes.append(Scene(f"{tag}_{folder.name}", width, height, entries, extras))
            print(
                f"sice {tag} {folder.name} K={len(paths)} shift={extras['max_adjacent_shift_px']}",
                flush=True,
            )
    notes += [
        "Candidate list: every SICE sequence. The D3 subset is Evaluation/manifests/sice_subset.json.",
        "Exposures ordered darkest first by mean luma of a 1/8-scale decode; 'label' is the "
        "upstream file name; pct_near_black / pct_near_white are the shares of that decode "
        "with luma <= 0.05 / >= 0.95.",
        "adjacent_shift_px: translation between luma-adjacent exposures from phase "
        "correlation of gradient magnitude at 1/8 scale, in full-resolution pixels. A "
        "screen for gross misalignment only; precision is about one screening pixel (8 px).",
        "Crops are not computed here (full-resolution decode of ~4,400 large images); they "
        "are computed for the D3 subset only.",
        "Scenes without a reference image: " + (", ".join(missing_label) or "none"),
    ]
    source = {
        "url": "https://github.com/csjcai/SICE",
        "commit": "67608940317a3de80b34f871331cbe59f82acc06",
        "parts": {
            "Part1": "https://drive.google.com/file/d/1HiLtYiyT9R7dR9DRTLRlUUrAicC4zzWN",
            "Part2": "https://drive.google.com/file/d/16VoHNPAZ5Js19zspjFOsKiGRrfkDgHoN",
        },
        "retrieved": TODAY,
        "paper": "Cai, Gu & Zhang, IEEE TIP 2018 (Project Report/papers/Cai_Gu_Zhang_2018_SICE.pdf)",
    }
    return Manifest("SICE", source, tuple(scenes), tuple(notes))


BUILDERS = {"mefb": build_mefb, "deghostingiqa": build_deghostingiqa, "sice": build_sice}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("datasets", nargs="+", choices=sorted(BUILDERS))
    for name in parser.parse_args().datasets:
        manifest = BUILDERS[name]()
        out = ROOT / "Evaluation/manifests" / f"{name}.json"
        save_manifest(manifest, out)
        print(f"wrote {rel(out)}: {len(manifest.scenes)} scenes")


if __name__ == "__main__":
    main()
