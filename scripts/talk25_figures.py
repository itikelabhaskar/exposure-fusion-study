# ruff: noqa: E501  (LaTeX strings and figure coordinates read better on one line)
"""Equations and explanatory figures for the 25-minute talk -> Project Report/presentation/assets/.

  uv run python scripts/talk25_figures.py

- eq/*.png      every equation, typeset with LaTeX (dvipng, 1800 dpi at 10 pt, transparent)
- shake_*.png   what camera shake does to the Campus inputs (same transform as the shake study)
- patch_*.png   one 21x21 house patch per exposure, split into strength, structure, mean
- ref_*.png     Campus: which pixels each exposure has under- or over-exposed (reference choice)
- psnr_*.png    a house crop with added noise at fixed PSNR values (illustration only)
- figures.json  the numbers printed on those slides
"""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from check_provenance import cited_run
from PIL import Image

from mef.align import perturb
from mef.fusion.spd_mef import select_reference

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "Project Report/presentation/assets"
DPI = 1800  # at 10 pt; the deck scales each image to the point size it needs

EQ = {
    # Mertens
    "m_contrast": r"C_k = \bigl|\,\nabla^2 \mathrm{gray}(I_k)\,\bigr|",
    "m_sat": r"S_k = \mathrm{std}(R_k,\, G_k,\, B_k)",
    "m_expo": r"E_k = \prod_{c} \exp\!\Bigl(-\frac{(I_{k,c}-0.5)^2}{2\sigma^2}\Bigr)",
    "m_weight": r"W_k = C_k\, S_k\, E_k, \qquad \hat W_k = \frac{W_k}{\sum_j W_j}",
    "m_naive": r"R = \sum_k \hat W_k\, I_k",
    "p_gauss": r"G^{0} = I, \qquad G^{l+1} = {\downarrow_2}\bigl(g * G^{l}\bigr), \qquad g = \tfrac{1}{16}[1\;4\;6\;4\;1]",
    "p_lap": r"L^{l} = G^{l} - {\uparrow_2}\bigl(G^{l+1}\bigr), \qquad L^{N} = G^{N}",
    "p_fuse": r"L^{l}\{R\} = \sum_k G^{l}\{\hat W_k\}\; L^{l}\{I_k\}",
    "p_collapse": r"R = L^{0} + {\uparrow_2}\Bigl(L^{1} + {\uparrow_2}\bigl(L^{2} + \cdots\bigr)\Bigr)",
    # SPD-MEF
    "s_decomp": r"\underbrace{\mathbf{x}_k}_{\text{patch of exposure } k} \;=\; \underbrace{\|\mathbf{x}_k-\mu_k\|}_{\text{strength}} \cdot \underbrace{\frac{\mathbf{x}_k-\mu_k}{\|\mathbf{x}_k-\mu_k\|}}_{\text{structure}} \;+\; \underbrace{\mu_k}_{\text{mean}}",
    "s_c": r"\hat c = \max_k\, c_k",
    "s_s": r"\bar{\mathbf{s}} = \frac{\sum_k c_k^{\,p}\, \mathbf{s}_k}{\sum_k c_k^{\,p}}, \qquad \hat{\mathbf{s}} = \frac{\bar{\mathbf{s}}}{\|\bar{\mathbf{s}}\|}, \qquad p = 4",
    "s_l": r"\hat l = \frac{\sum_k L_k\, l_k}{\sum_k L_k}",
    "s_L": r"L_k = \exp\!\Bigl(-\frac{(g_k-0.5)^2}{2\sigma_g^2} - \frac{(l_k-0.5)^2}{2\sigma_l^2}\Bigr)",
    "s_fused": r"\hat{\mathbf{x}} = \hat c\; \hat{\mathbf{s}} + \hat l",
    "s_par": r"\sigma_g = 0.2, \qquad \sigma_l = 0.5",
    # robust SPD-MEF
    "r_ref": r"r = \arg\min_k \;\#\bigl\{\,3{\times}3 \text{ patches of } I_k \text{ with mean} < 0.01 \text{ or} > 0.99 \,\bigr\}",
    "r_struct": r"\rho_k = \frac{\sigma_{x_k r} + C}{\sigma_{x_k}\, \sigma_{r} + C} \;>\; 0.8",
    "r_int": r"\bigl|\, h_{k\to r}(l_k) - l_r \,\bigr| \;\le\; 0.1",
    "r_latent": r"\tilde I_k = h_{r\to k}(I_r)",
    "r_replace": r"\mathbf{x}_k \;\leftarrow\; \tilde{\mathbf{x}}_k \quad \text{for every rejected patch}",
    # choosing a method
    "d_rho": r"\rho = \frac{\sigma_{\tilde a b} + C}{\sigma_{\tilde a}\, \sigma_{b} + C}",
    "d_score": r"D = \frac{\#\{\text{compared pixels with } \rho < 0.5\}}{\#\{\text{compared pixels}\}}",
    "d_rule": r"D > 0.054 \;\Rightarrow\; \text{moving: robust SPD-MEF}, \qquad \text{else Mertens}",
    # metrics
    "q_desired": r"\hat{\mathbf{y}} = \hat c\; \hat{\mathbf{s}}",
    "q_ssim": r"S(\hat{\mathbf{y}}, \mathbf{y}) = \frac{2\sigma_{\hat y y} + C}{\sigma_{\hat y}^2 + \sigma_{y}^2 + C}",
    "q_d": r"Q_d = \tfrac12\bigl(Q_{\text{static}} + Q_{\text{moving}}\bigr)",
    "q_psnr": r"\mathrm{PSNR} = 10 \log_{10} \frac{\mathrm{MAX}^2}{\mathrm{MSE}} \ \text{dB}, \qquad \mathrm{MSE} = \frac{1}{N}\sum_i (a_i - b_i)^2",
}

TEX = r"""\documentclass[10pt,border=1.5pt]{standalone}
\usepackage{amsmath,amssymb,bm,xcolor}
\definecolor{ink}{HTML}{1B1F24}
\begin{document}\color{ink}$\displaystyle %s$\end{document}
"""


def render_equations() -> dict:
    out = OUT / "eq"
    out.mkdir(parents=True, exist_ok=True)
    sizes = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name, body in EQ.items():
            tex = Path(tmp) / f"{name}.tex"
            tex.write_text(TEX % body)
            subprocess.run(
                ["latex", "-interaction=nonstopmode", tex.name],
                cwd=tmp,
                check=True,
                capture_output=True,
            )
            png = out / ("s_mean_weight.png" if name == "s_L" else f"{name}.png")
            subprocess.run(
                [
                    "dvipng",
                    "-D",
                    str(DPI),
                    "-bg",
                    "Transparent",
                    "-T",
                    "tight",
                    "-o",
                    str(png),
                    f"{name}.dvi",
                ],
                cwd=tmp,
                check=True,
                capture_output=True,
            )
            sizes[name] = Image.open(png).size
    return {"dpi": DPI, "sizes": sizes}


def read(path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32) / 255


def save(array, name) -> None:
    Image.fromarray(np.clip(np.round(array * 255), 0, 255).astype(np.uint8)).save(OUT / name)


def gray(image):
    return image @ np.array([0.2989, 0.5870, 0.1140], dtype=np.float32)


def shake() -> dict:
    """Campus as the shake study builds it: every exposure but the reference moved by 4 px."""
    stack = np.stack([read(ROOT / f"data/study/deghostingiqa/Campus/{i}.png") for i in range(6)])
    ref = int(select_reference(stack))
    mats = perturb.transforms(
        stack.shape, magnitude=4.0, kind="translation", seed=1701, reference=ref
    )
    shaken = perturb.crop(perturb.apply(stack, mats), 24)
    clean = perturb.crop(stack, 24)
    k = 2  # the next exposure: close in brightness to the reference, so edges compare well
    box = (0, 60, 420, 330)  # building, no people (x0, y0, x1, y1 on the 963x600 crop)

    def norm(g):  # histogram-equalised grey, so two exposures look alike before overlaying
        u8 = np.clip(np.round(g * 255), 0, 255).astype(np.uint8)
        return cv2.equalizeHist(u8).astype(np.float32) / 255

    def overlay(a, b):
        return np.stack([norm(gray(a)), norm(gray(b)), norm(gray(b))], axis=-1)

    x0, y0, x1, y1 = box
    save(overlay(clean[ref], clean[k])[y0:y1, x0:x1], "shake_overlay_clean.png")
    save(overlay(clean[ref], shaken[k])[y0:y1, x0:x1], "shake_overlay_shaken.png")
    fused = cited_run(ROOT, "shake") / "fused"
    for tag, case in (("clean", "raw-none-0-sx"), ("shaken", "raw-translation-4-s1701")):
        Image.open(fused / f"Campus--{case}--mertens.png").crop(box).save(
            OUT / f"shake_mertens_{tag}.png"
        )
    # people: two exposures overlaid, where the walkers are
    pbox = (300, 340, 760, 560)
    a, b = clean[ref], clean[2]
    px0, py0, px1, py1 = pbox
    save(overlay(a, b)[py0:py1, px0:px1], "motion_overlay.png")
    return {
        "reference": ref + 1,
        "shown": k + 1,
        "shift_px": [round(float(v), 2) for v in mats[k, :, 2]],
    }


def patch_example() -> dict:
    """One 21x21x3 house patch per exposure, decomposed as SPD-MEF does."""
    stack = np.stack([read(ROOT / f"external/exposure-fusion/house/{k}.jpg") for k in "ABCD"])
    y, x, n = 60, 570, 21  # trees seen through the window: detail moves between exposures
    patches = stack[:, y : y + n, x : x + n, :]
    info = []
    for i, p in enumerate(patches):
        mu = float(p.mean())
        c = float(np.linalg.norm(p - mu))
        s = (p - mu) / max(c, 1e-6)
        info.append({"mean": round(mu, 3), "strength": round(c, 2)})
        big = cv2.resize(p, (n * 12, n * 12), interpolation=cv2.INTER_NEAREST)
        save(big, f"patch_{i + 1}.png")
        disp = np.clip(
            0.5 + s * 0.2 * np.sqrt(s.size), 0, 1
        )  # grey = 0, same gain for every exposure
        save(
            cv2.resize(disp, (n * 12, n * 12), interpolation=cv2.INTER_NEAREST),
            f"patch_struct_{i + 1}.png",
        )
    # where the patch is
    marked = stack[2].copy()
    cv2.rectangle(marked, (x - 3, y - 3), (x + n + 2, y + n + 2), (1.0, 0.85, 0.0), 3)
    save(marked, "patch_where.png")
    # fused patch from the four (the SPD-MEF rules, for the slide)
    c = np.array([d["strength"] for d in info])
    mus = np.array([float(p.mean()) for p in patches])
    g = stack.reshape(4, -1).mean(1)
    s = np.stack([(p - p.mean()) / max(np.linalg.norm(p - p.mean()), 1e-6) for p in patches])
    w = c**4
    sbar = (w[:, None, None, None] * s).sum(0) / w.sum()
    shat = sbar / np.linalg.norm(sbar)
    L = np.exp(-((g - 0.5) ** 2) / (2 * 0.2**2) - ((mus - 0.5) ** 2) / (2 * 0.5**2))
    lhat = float((L * mus).sum() / L.sum())
    fused = np.clip(c.max() * shat + lhat, 0, 1)
    save(cv2.resize(fused, (n * 12, n * 12), interpolation=cv2.INTER_NEAREST), "patch_fused.png")
    disp = np.clip(0.5 + shat * 0.2 * np.sqrt(shat.size), 0, 1)
    save(
        cv2.resize(disp, (n * 12, n * 12), interpolation=cv2.INTER_NEAREST),
        "patch_struct_fused.png",
    )
    return {
        "where": [x, y, n],
        "patches": info,
        "structure_weight": [round(float(v), 3) for v in w / w.sum()],
        "mean_weight": [round(float(v), 3) for v in L / L.sum()],
        "fused": {"strength": round(float(c.max()), 2), "mean": round(lhat, 3)},
    }


def reference_choice() -> dict:
    """Campus: share of 3x3 patches each exposure has too dark (<0.01) or too bright (>0.99)."""
    stack = np.stack([read(ROOT / f"data/study/deghostingiqa/Campus/{i}.png") for i in range(6)])
    shares = []
    for i, im in enumerate(stack):
        m = cv2.blur(im.mean(-1), (3, 3), borderType=cv2.BORDER_REFLECT)
        dark, bright = m < 0.01, m > 0.99
        shares.append(
            {"dark": round(float(dark.mean()), 4), "bright": round(float(bright.mean()), 4)}
        )
        vis = im * 0.55
        vis[dark] = (0.15, 0.45, 1.0)
        vis[bright] = (1.0, 0.25, 0.2)
        save(vis, f"ref_bad_{i + 1}.png")
    picked = int(select_reference(stack))
    return {"shares": shares, "picked": picked + 1}


def psnr_demo() -> dict:
    """Same house crop with Gaussian noise scaled to an exact PSNR (illustration of the dB scale)."""
    img = read(ROOT / "results/deck/house/pyramid.png")[110:410, 330:630]
    save(img, "psnr_inf.png")
    rng = np.random.default_rng(0)
    noise = rng.standard_normal(img.shape).astype(np.float32)
    out = {}
    for db in (40, 30, 20):
        rmse = 10 ** (-db / 20)
        noisy = img + noise * rmse
        noisy = np.clip(noisy, 0, 1)
        q = np.round(noisy * 255) / 255
        real = 10 * np.log10(1 / np.mean((q - img) ** 2))
        save(q, f"psnr_{db}.png")
        out[db] = round(float(real), 1)
    return out


def spd_maps() -> None:
    """House SPD-MEF maps (Project Report/presentation/assets/house_spd, authors' MATLAB): strength shown with gamma 0.5."""
    maps = OUT / "house_spd" / "maps"
    for k in range(4):
        m = np.asarray(Image.open(maps / f"strength_{k:02d}.png"), dtype=np.float32) / 255
        save(np.repeat(np.sqrt(m)[..., None], 3, axis=-1), f"spd_strength_{k + 1}.png")


def imf_curve(ref: int = 1, k: int = 3) -> list:
    """Grey-level mapping that makes the reference look like exposure k (histogram matching)."""
    a = np.round(gray(read(ROOT / f"data/study/deghostingiqa/Campus/{ref}.png")) * 255).astype(int)
    b = np.round(gray(read(ROOT / f"data/study/deghostingiqa/Campus/{k}.png")) * 255).astype(int)
    ca = np.cumsum(np.bincount(a.ravel(), minlength=256)) / a.size
    cb = np.cumsum(np.bincount(b.ravel(), minlength=256)) / b.size
    mapping = np.searchsorted(cb, ca).clip(0, 255)
    return [[int(v), int(mapping[v])] for v in range(0, 256, 8)] + [[255, int(mapping[255])]]


def mertens_fig3() -> dict:
    """Mertens et al. Figure 3 for the house bracket: each input's Laplacian pyramid, its
    weight map's Gaussian pyramid, the fused pyramid, packed as mosaics (level 0 left,
    smaller levels to the right). Detail levels shown as 0.5 + 3 x value (grey = 0)."""
    from mef.fusion import mertens, pyramid

    stack = np.stack([read(ROOT / f"external/exposure-fusion/house/{k}.jpg") for k in "ABCD"])
    w = mertens.normalized_weights(stack)
    laps = [pyramid.laplacian_pyramid(im) for im in stack]
    gws = [pyramid.gaussian_pyramid(wk) for wk in w]
    fused = [sum(gws[k][lv][..., None] * laps[k][lv] for k in range(len(stack))) for lv in range(len(laps[0]))]

    def show(level, last, colour):
        if colour:
            v = level if last else 0.5 + 3.0 * level
        else:
            v = np.repeat(level[..., None], 3, axis=-1)
        return np.clip(v, 0, 1)

    def mosaic(levels, colour=True):
        h, wd = levels[0].shape[:2]
        canvas = np.ones((h, wd + wd // 2 + 2, 3), np.float32)
        x, y = wd + 2, 0
        canvas[:h, :wd] = show(levels[0], False, colour)
        for i, lv in enumerate(levels[1:], start=1):
            img = show(lv, i == len(levels) - 1, colour)
            lh, lw = img.shape[:2]
            if x + lw > canvas.shape[1] or y + lh > h:
                break
            canvas[y:y + lh, x:x + lw] = img
            if i % 2:
                y += lh + 2
            else:
                x += lw + 2
        return canvas

    for k in range(len(stack)):
        save(mosaic(laps[k]), f"fig3_lap_{k + 1}.png")
        save(mosaic(gws[k], colour=False), f"fig3_weight_{k + 1}.png")
    save(mosaic(fused), "fig3_fused.png")
    save(np.clip(pyramid.reconstruct(fused), 0, 1), "fig3_final.png")
    return {"levels": len(laps[0])}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    info = {
        "equations": render_equations(),
        "shake": shake(),
        "patch": patch_example(),
        "reference": reference_choice(),
        "psnr": psnr_demo(),
        "imf_2_to_4": imf_curve(),
    }
    spd_maps()
    (OUT / "figures.json").write_text(json.dumps(info, indent=1))
    print(json.dumps({k: v for k, v in info.items() if k != "equations"}, indent=1))


if __name__ == "__main__":
    if not shutil.which("latex"):
        raise SystemExit("latex not found")
    main()
