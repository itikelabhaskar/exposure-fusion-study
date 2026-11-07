"""Independent vectorised patch fusion with executable-reference conventions.

RGB float32 (K,H,W,3), darkest first. The robust path deliberately retains the
reference's original-index statistics when substituting latent image patches.
See Evaluation/m3/NOTES.md. No image-patch Python loop or cross-method import is used.
"""

import cv2
import numpy as np


def decompose(patch):
    """Joint RGB mean, Euclidean strength and unit structure (zero if flat)."""
    image = np.asarray(patch, dtype=np.float64)
    mean = float(image.mean())
    centred = image - mean
    strength = float(np.linalg.norm(centred))
    return strength, centred / strength if strength else np.zeros_like(image), mean


def histogram_match(source, target, bins=256):
    """Uniform native-style histogram specification, independently expressed.

    Source histogram has 256 centred bins; target has bins centres. Select the
    first target CDF not below the source CDF minus half its occupied-bin mass.
    End source bins use zero tolerance. Return quantised target bin centres.
    """
    a, b = np.asarray(source), np.asarray(target)
    if (
        bins < 2
        or not isinstance(bins, int)
        or not np.isfinite(a).all()
        or not np.isfinite(b).all()
    ):
        raise ValueError("finite nonempty arrays and at least two bins required")
    if a.size == 0 or b.size == 0 or a.ndim not in (2, 3) or b.ndim != a.ndim:
        raise ValueError("matching grayscale or RGB layouts required")
    if a.ndim == 3:
        return np.stack(
            [histogram_match(a[..., c], b[..., c], bins) for c in range(a.shape[-1])], axis=-1
        ).astype(a.dtype)
    index = np.floor(np.clip(a, 0, 1) * 255 + 0.5).astype(np.int64)
    target_index = np.floor(np.clip(b, 0, 1) * (bins - 1) + 0.5).astype(np.int64)
    counts = np.bincount(index.ravel(), minlength=256).astype(np.float64)
    desired = np.cumsum(np.bincount(target_index.ravel(), minlength=bins), dtype=np.float64)
    desired *= a.size / b.size
    tolerance = counts / 2
    tolerance[[0, -1]] = 0
    threshold = np.cumsum(counts) - tolerance - a.size * np.sqrt(np.finfo(float).eps)
    mapping = np.searchsorted(desired, threshold, side="left").clip(0, bins - 1) / (bins - 1)
    return mapping[index].astype(a.dtype)


def disk_footprint(radius):
    """Four-direction radial disk approximation, including axis compensation.

    Independent closed-form octagon derived from native disk decomposition;
    radius 21 gives the measured 41x41 footprint, not a Euclidean 43x43 disk.
    """
    if not isinstance(radius, int) or radius < 0:
        raise ValueError("nonnegative integer radius required")
    if radius < 3:
        y, x = np.mgrid[-radius : radius + 1, -radius : radius + 1]
        return x * x + y * y <= radius * radius
    theta = np.pi / 8
    extent = 2 * radius / (1 / np.tan(theta) + 1 / np.sin(theta))
    axis = int(np.floor(extent))
    diagonal = int(np.floor(extent / np.sqrt(2)))
    axis += max(0, radius - axis - 2 * diagonal - 1)
    bound = axis + 2 * diagonal
    y, x = np.mgrid[-bound : bound + 1, -bound : bound + 1]
    return (np.abs(x) + np.abs(y)) <= 2 * (axis + diagonal)


def structure_acceptance(ratio, reference_mean, threshold=0.8, exposure_threshold=0.01):
    return (
        (np.asarray(ratio) > threshold)
        | (np.asarray(reference_mean) < exposure_threshold)
        | (np.asarray(reference_mean) > 1 - exposure_threshold)
    )


def intensity_acceptance(mapped_mean, reference_mean, threshold=0.1):
    return np.abs(np.asarray(mapped_mean) - reference_mean) <= threshold


def _box(image, size, *, mean=True):
    """Valid spatial box sum/mean, accumulated as double."""
    radius = size // 2
    filtered = cv2.boxFilter(
        np.asarray(image, dtype=np.float64),
        -1,
        (size, size),
        normalize=mean,
        borderType=cv2.BORDER_CONSTANT,
    )
    return filtered[radius : filtered.shape[0] - radius, radius : filtered.shape[1] - radius]


def _scatter(field, size):
    """Sum a sparse patch coefficient field over every covered output pixel."""
    return _box(np.pad(field, size - 1), size, mean=False)


def select_reference(stack, *, window=3, exposure_threshold=0.01):
    if len(stack) == 3:
        return 1
    counts = []
    for image in stack:
        means = _box(np.mean(image.astype(np.float64), axis=-1), window)
        counts.append(
            np.count_nonzero((means < exposure_threshold) | (means > 1 - exposure_threshold))
        )
    return int(np.argmin(counts))


def fuse(
    stack,
    *,
    variant="robust",
    p=4.0,
    sigma_global=0.2,
    sigma_local=0.5,
    patch_size=21,
    stride=2,
    exposure_threshold=0.01,
    consistency_threshold=0.1,
    structure_threshold=0.8,
    C=0.03**2 / 2,
    global_center=0.5,
    local_center=0.5,
    strength_epsilon=0.001,
    structure_epsilon=0.001,
    histogram_bins=256,
    reference_index=None,
    reference_window=3,
    morphology_footprint=None,
    return_intermediates=False,
):
    """Fuse using valid patch statistics and vectorised coefficient overlap-add.

    Defaults follow executable reference details; source/paper differences are
    documented. Baseline disables replacement. Optional intermediates are double
    work arrays; only the final RGB image crosses the float32 output boundary.
    """
    image = np.asarray(stack)
    if image.ndim != 4 or image.shape[-1] != 3 or image.shape[0] < 2:
        raise ValueError("expected at least two RGB exposures")
    if image.dtype != np.float32:
        raise TypeError("stack must be float32")
    if not np.isfinite(image).all() or np.any(image < 0) or np.any(image > 1):
        raise ValueError("stack must be finite in [0,1]")
    if (
        variant not in ("baseline", "robust")
        or not isinstance(patch_size, int)
        or patch_size < 3
        or patch_size % 2 != 1
        or patch_size > min(image.shape[1:3])
        or not isinstance(stride, int)
        or not 1 <= stride <= patch_size
    ):
        raise ValueError("invalid variant, odd patch size or stride")
    if any(not np.isfinite(v) or v <= 0 for v in (sigma_global, sigma_local)):
        raise ValueError("Gaussian sigmas must be finite and positive")
    if any(not np.isfinite(v) or v < 0 for v in (p, C, strength_epsilon, structure_epsilon)):
        raise ValueError("exponent, constant and epsilons must be finite and nonnegative")
    if not all(
        0 <= v <= 1
        for v in (
            exposure_threshold,
            consistency_threshold,
            structure_threshold,
            global_center,
            local_center,
        )
    ):
        raise ValueError("thresholds and centres must be in [0,1]")
    original = image.astype(np.float64)
    k = len(original)
    ref = (
        select_reference(original, window=reference_window, exposure_threshold=exposure_threshold)
        if reference_index is None
        else reference_index
    )
    if not isinstance(ref, (int, np.integer)) or not 0 <= ref < k:
        raise ValueError("invalid reference index")
    extended = list(original)
    latent_index = {}
    if variant == "robust":
        for index in range(k):
            if index != ref:
                latent_index[index] = len(extended)
                extended.append(histogram_match(original[ref], original[index], histogram_bins))
    extended = np.stack(extended)
    count = len(extended)
    mu = np.stack([_box(np.mean(a, axis=-1), patch_size) for a in extended])
    global_mu = np.mean(extended, axis=(1, 2, 3), dtype=np.float64)
    covariance = {}
    for i in range(count):
        for j in range(i, count):
            covariance[i, j] = (
                _box(np.mean(extended[i] * extended[j], axis=-1), patch_size) - mu[i] * mu[j]
            )
    variance = np.stack([np.maximum(covariance[i, i], 0) for i in range(count)])
    sigma = np.sqrt(variance)
    strength = sigma * np.sqrt(3 * patch_size**2) + strength_epsilon
    h, w = mu.shape[1:]
    structural = np.ones((k, h, w), dtype=bool)
    intensity = np.ones_like(structural)
    mask = np.ones((count, h, w), dtype=np.float64)
    if variant == "robust":
        footprint = (
            disk_footprint(patch_size)
            if morphology_footprint is None
            else np.asarray(morphology_footprint, dtype=bool)
        )
        for i in range(k):
            if i == ref:
                continue
            cov = covariance[min(i, ref), max(i, ref)]
            ratio = (cov + C) / (sigma[i] * sigma[ref] + C)
            accepted = structure_acceptance(
                np.maximum(ratio, 0), mu[ref], structure_threshold, exposure_threshold
            ).astype(np.uint8)
            eroded = cv2.erode(
                accepted, footprint.astype(np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=1
            )
            structural[i] = cv2.dilate(
                eroded, footprint.astype(np.uint8), borderType=cv2.BORDER_CONSTANT, borderValue=0
            ).astype(bool)
            mapped = histogram_match(mu[i], mu[ref], histogram_bins)
            intensity[i] = intensity_acceptance(mapped, mu[ref], consistency_threshold)
            mask[i] = structural[i] & intensity[i]
            mask[latent_index[i]] = 1 - mask[i]
    mean_weights = (
        np.exp(
            -0.5
            * (
                ((global_mu[:, None, None] - global_center) / sigma_global) ** 2
                + ((mu - local_center) / sigma_local) ** 2
            )
        )
        * mask
    )
    denominator = mean_weights.sum(axis=0, dtype=np.float64)
    if np.any(denominator == 0):
        raise ValueError("mean weights underflowed; no unrecorded fallback")
    mean_weights /= denominator
    structure_weights = strength**p * mask + structure_epsilon
    denominator = structure_weights.sum(axis=0, dtype=np.float64)
    structure_weights = np.divide(
        structure_weights, denominator, out=np.zeros_like(structure_weights), where=denominator > 0
    )
    desired_strength = np.max(strength * mask, axis=0)
    desired_mean = np.sum(mean_weights * mu, axis=0, dtype=np.float64)
    # The reference substitutes blocks, but uses ORIGINAL means/strengths/weights.
    a = np.divide(
        structure_weights[:k], strength[:k], out=np.zeros_like(mu[:k]), where=strength[:k] > 0
    )
    alpha = np.zeros_like(mu)
    for i in range(k):
        alpha[i] = a[i] * mask[i] if variant == "robust" else a[i]
        if variant == "robust" and i != ref:
            alpha[latent_index[i]] = a[i] * (1 - mask[i])
    beta = -np.sum(a * mu[:k], axis=0, dtype=np.float64)
    offset = np.sum(alpha * mu, axis=0, dtype=np.float64) + beta
    norm_sq = offset**2
    for i in range(count):
        for j in range(i, count):
            norm_sq += (1 if i == j else 2) * alpha[i] * alpha[j] * covariance[i, j]
    norm = np.sqrt(np.maximum(norm_sq * (3 * patch_size**2), 0))
    gain = np.divide(desired_strength, norm, out=np.zeros_like(norm), where=norm > 0)
    # Terminal starts are dense, exactly as in the author's nested loop.
    grid_axes = []
    for length in (h, w):
        indices = list(range(0, length, stride))
        indices += list(range(indices[-1] + 1, length))
        axis = np.zeros(length)
        axis[indices] = 1
        grid_axes.append(axis)
    grid = grid_axes[0][:, None] * grid_axes[1][None, :]
    counts = _scatter(grid, patch_size)
    output = np.repeat(
        _scatter((gain * beta + desired_mean) * grid, patch_size)[..., None], 3, axis=-1
    )
    for i in range(count):
        output += extended[i] * _scatter(gain * alpha[i] * grid, patch_size)[..., None]
    output /= counts[..., None]
    output = np.clip(output, 0, 1).astype(np.float32)
    if not return_intermediates:
        return output
    info = {
        "extended": extended,
        "global_mean": global_mu,
        "local_mean": mu,
        "sigma": sigma,
        "strength": strength,
        "structural": structural,
        "intensity": intensity,
        "consistency": mask,
        "mean_weights": mean_weights,
        "structure_weights": structure_weights,
        "reference_index": int(ref),
        "count_map": counts,
    }
    return output, info
