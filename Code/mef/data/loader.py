"""Load exposure stacks described by a manifest.

Returns the in-memory convention every other stage assumes: float32 RGB in [0, 1],
shape (K, H, W, 3), exposures in manifest order (darkest first). Checksums are verified
by default so a silently changed file can never produce a result.
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from .io import read_image, sha256_file
from .manifest import FileEntry, Scene, data_root
from .resize import apply_policy, target_size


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


def load_stack(
    scene: Scene,
    root: Path | None = None,
    verify: bool = True,
    indices: Sequence[int] | None = None,
    max_side: int | None = None,
) -> np.ndarray:
    """Load a scene's exposures as a (K, H, W, 3) float32 stack, darkest first.

    `indices` selects exposures (in manifest order); `max_side` applies the D4 resize
    policy to each exposure as it is read, so a 19-exposure 24 MP scene never needs its
    full-resolution stack in memory at once.
    """
    chosen = range(scene.k) if indices is None else list(indices)
    if not chosen or any(not 0 <= i < scene.k for i in chosen):
        raise ValueError(f"{scene.id}: exposure indices out of range")
    target = target_size(scene.height, scene.width, max_side)
    out = np.empty((len(chosen), *target, 3), np.float32)
    for slot, index in enumerate(chosen):
        entry = scene.exposures[index]
        image = load_file(entry, root, verify)
        if image.shape != (scene.height, scene.width, 3):
            raise ValueError(
                f"{entry.path}: shape {image.shape} != manifest {(scene.height, scene.width, 3)}"
            )
        out[slot] = apply_policy(image, max_side)
    return out
