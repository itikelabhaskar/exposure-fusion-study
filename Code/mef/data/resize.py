"""The resolution policy (decision D4): one function, applied identically everywhere.

Every method's input stack, the SICE reference image and every metric input pass through
`apply_policy` with the same `max_side`, and the value is recorded in provenance. Pixel
area resampling (cv2.INTER_AREA) is used because it is the standard anti-aliased choice
for downscaling. Images are never upscaled. `max_side=None` means full resolution.

The cap itself is not decided yet: it waits on the SPD-MEF runtime measurements (M3).
"""

import cv2
import numpy as np


def target_size(height: int, width: int, max_side: int | None) -> tuple[int, int]:
    """(height, width) after capping the longer side at max_side, keeping aspect."""
    if max_side is None or max(height, width) <= max_side:
        return height, width
    scale = max_side / max(height, width)
    return max(1, round(height * scale)), max(1, round(width * scale))


def apply_policy(images: np.ndarray, max_side: int | None) -> np.ndarray:
    """Resize an (H, W, 3) image or a (K, H, W, 3) stack under the D4 policy."""
    stack = images[None] if images.ndim == 3 else images
    h, w = stack.shape[1:3]
    th, tw = target_size(h, w, max_side)
    if (th, tw) == (h, w):
        return images
    out = np.stack([cv2.resize(im, (tw, th), interpolation=cv2.INTER_AREA) for im in stack]).astype(
        np.float32
    )
    # Area resampling can overshoot [0, 1] by float rounding (about 1e-7): clip it back.
    np.clip(out, 0.0, 1.0, out=out)
    return out[0] if images.ndim == 3 else out
