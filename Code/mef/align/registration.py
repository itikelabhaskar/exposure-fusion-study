"""Cross-exposure registration with explicit failures and moving-to-reference maps."""

import cv2
import numpy as np

GRAY = np.array([0.298936, 0.587043, 0.114021])
METHODS = ("ecc_euclidean", "ecc_affine", "sift")
PREPROCESSINGS = ("gradient", "equalized")


def preprocess(image, kind):
    """Fixed grayscale then equalisation or max-normalised Sobel magnitude."""
    image = np.asarray(image)
    if image.ndim != 3 or image.shape[-1] != 3 or image.dtype != np.float32:
        raise ValueError("expected float32 RGB image")
    if not np.isfinite(image).all() or np.any(image < 0) or np.any(image > 1):
        raise ValueError("expected finite image in [0,1]")
    gray = np.sum(image.astype(np.float64) * GRAY, axis=-1).astype(np.float32)
    if kind == "equalized":
        return cv2.equalizeHist(np.round(gray * 255).astype(np.uint8)).astype(np.float32) / 255
    if kind == "gradient":
        dx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3, borderType=cv2.BORDER_REFLECT_101)
        dy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3, borderType=cv2.BORDER_REFLECT_101)
        magnitude = cv2.magnitude(dx, dy)
        return magnitude / max(float(magnitude.max()), 1e-12)
    raise ValueError("unknown preprocessing")


def endpoint_error(estimated, expected, shape, *, margin=24, points=5):
    """Mean endpoint distance in pixels on a fixed evenly spaced interior grid."""
    h, w = shape[:2]
    if margin < 0 or 2 * margin >= min(h, w) or points < 2:
        raise ValueError("invalid endpoint grid")
    x, y = np.meshgrid(
        np.linspace(margin, w - 1 - margin, points), np.linspace(margin, h - 1 - margin, points)
    )
    grid = np.stack([x.ravel(), y.ravel(), np.ones(x.size)])
    a, b = np.asarray(estimated), np.asarray(expected)
    if a.shape != (2, 3) or b.shape != (2, 3) or not np.isfinite([a, b]).all():
        raise ValueError("finite 2x3 matrices required")
    return float(np.linalg.norm((a - b) @ grid, axis=0).mean())


def estimate(
    reference,
    moving,
    *,
    method="ecc_euclidean",
    preprocessing="gradient",
    seed=0,
    max_iterations=80,
    epsilon=1e-5,
):
    """Return correction, convergence, correlation/inliers and failure reason.

    ECC's actual iteration count is unavailable from OpenCV and remains None.
    RNG is set explicitly for RANSAC; callers running concurrently need isolation.
    """
    if method not in METHODS or reference.shape != moving.shape:
        raise ValueError("unknown method or unequal image shapes")
    fixed = preprocess(reference, preprocessing)
    source = preprocess(moving, preprocessing)
    result = {
        "matrix": np.eye(2, 3),
        "converged": False,
        "reason": "",
        "correlation": None,
        "inliers": None,
        "matches": None,
        "iterations": None,
        "max_iterations": max_iterations,
        "method": method,
        "preprocessing": preprocessing,
        "seed": seed,
    }
    if fixed.std() < 1e-6 or source.std() < 1e-6:
        result["reason"] = "insufficient texture"
        return result
    try:
        if method.startswith("ecc"):
            model = cv2.MOTION_EUCLIDEAN if method == "ecc_euclidean" else cv2.MOTION_AFFINE
            correlation, forward = cv2.findTransformECC(
                fixed,
                source,
                np.eye(2, 3, dtype=np.float32),
                model,
                (cv2.TERM_CRITERIA_COUNT | cv2.TERM_CRITERIA_EPS, max_iterations, epsilon),
                None,
                5,
            )
            matrix = cv2.invertAffineTransform(forward.astype(np.float64))
            result["correlation"] = float(correlation)
        else:
            sift = cv2.SIFT_create()
            kp_m, des_m = sift.detectAndCompute(np.round(source * 255).astype(np.uint8), None)
            kp_r, des_r = sift.detectAndCompute(np.round(fixed * 255).astype(np.uint8), None)
            if des_m is None or des_r is None or len(des_r) < 2:
                result["reason"] = "insufficient descriptors"
                return result
            pairs = cv2.BFMatcher().knnMatch(des_m, des_r, k=2)
            matches = [p[0] for p in pairs if len(p) == 2 and p[0].distance < 0.75 * p[1].distance]
            result["matches"] = len(matches)
            if len(matches) < 6:
                result["reason"] = "fewer than six ratio-test matches"
                return result
            src = np.float32([kp_m[m.queryIdx].pt for m in matches])
            dst = np.float32([kp_r[m.trainIdx].pt for m in matches])
            cv2.setRNGSeed(int(seed))
            matrix, mask = cv2.estimateAffinePartial2D(
                src,
                dst,
                method=cv2.RANSAC,
                ransacReprojThreshold=2,
                maxIters=2000,
                confidence=0.99,
                refineIters=10,
            )
            result["inliers"] = 0 if mask is None else int(mask.sum())
            if matrix is None or result["inliers"] < 4:
                result["reason"] = "fewer than four RANSAC inliers"
                return result
        if not np.isfinite(matrix).all() or abs(np.linalg.det(matrix[:, :2])) < 1e-8:
            result["reason"] = "nonfinite or singular estimate"
            return result
        result.update(matrix=matrix, converged=True, reason="converged")
    except cv2.error as error:
        result["reason"] = "OpenCV registration failure: " + str(error).split("\n")[0]
    return result
