"""Image I/O at the boundary: files on disk <-> float32 RGB in [0, 1].

This is the only module that touches OpenCV's BGR channel order (AGENTS.md section 6).
"""

import hashlib
from pathlib import Path

import cv2
import numpy as np

_SCALE = {np.dtype(np.uint8): 255.0, np.dtype(np.uint16): 65535.0}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def read_image(path: Path) -> np.ndarray:
    """Read an 8- or 16-bit image as float32 RGB (H, W, 3) in [0, 1].

    Grayscale is replicated to three channels and an alpha channel is dropped, which is
    what MATLAB's `imread` + the MEFB/MEF-SSIMd loaders effectively do for these files.
    """
    # np.fromfile + imdecode: cv2.imread cannot open non-ASCII paths on Windows, and
    # MEFB ships one ("Lighthouse_under - 副本.png").
    raw = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_UNCHANGED)
    if raw is None:
        raise OSError(f"cannot decode image: {path}")
    if raw.dtype not in _SCALE:
        raise ValueError(f"unsupported sample type {raw.dtype} in {path}")
    image = raw.astype(np.float32) / np.float32(_SCALE[raw.dtype])
    if image.ndim == 2:
        return np.repeat(image[:, :, None], 3, axis=2)
    if image.shape[2] == 4:
        image = image[:, :, :3]
    return np.ascontiguousarray(image[:, :, ::-1])  # BGR -> RGB


def write_image(path: Path, image: np.ndarray) -> None:
    """Write float RGB (H, W, 3) in [0, 1] as 8-bit, rounding to nearest.

    Values outside [0, 1] are clipped. PNG is lossless; never write fused images for
    scoring as JPEG.
    """
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("expected an (H, W, 3) RGB image")
    eight = np.clip(np.rint(np.asarray(image, np.float64) * 255.0), 0, 255).astype(np.uint8)
    path = Path(path)
    ok, encoded = cv2.imencode(path.suffix, np.ascontiguousarray(eight[:, :, ::-1]))
    if not ok:
        raise OSError(f"cannot encode image: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded.tofile(str(path))


def luminance(image: np.ndarray) -> np.ndarray:
    """Rec. 601 luma of an RGB image, the weighting MATLAB's rgb2gray uses."""
    return image @ np.array([0.2989, 0.5870, 0.1140], dtype=image.dtype)
