"""Load exposure stacks described by a manifest.

Returns the in-memory convention every other stage assumes: float32 RGB in [0, 1],
shape (K, H, W, 3), exposures in manifest order (darkest first). Checksums are verified
by default so a silently changed file can never produce a result.
"""

from pathlib import Path

import numpy as np

from .io import read_image, sha256_file
from .manifest import FileEntry, Scene, data_root


class ChecksumError(RuntimeError):
    pass


def resolve(entry: FileEntry, root: Path | None = None) -> Path:
    return (root or data_root()) / entry.path


def load_file(entry: FileEntry, root: Path | None = None, verify: bool = True) -> np.ndarray:
    """Read one manifest file as float32 RGB (H, W, 3)."""
    path = resolve(entry, root)
    if verify and sha256_file(path) != entry.sha256:
        raise ChecksumError(f"sha256 mismatch for {entry.path}")
    return read_image(path)


def load_stack(scene: Scene, root: Path | None = None, verify: bool = True) -> np.ndarray:
    """Load a scene's exposures as a (K, H, W, 3) float32 stack, darkest first."""
    images = [load_file(e, root, verify) for e in scene.exposures]
    for entry, image in zip(scene.exposures, images, strict=True):
        if image.shape != (scene.height, scene.width, 3):
            raise ValueError(
                f"{entry.path}: shape {image.shape} != manifest {(scene.height, scene.width, 3)}"
            )
    return np.stack(images)
