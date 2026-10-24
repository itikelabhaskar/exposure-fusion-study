"""Verify every file a manifest lists (inputs, references, published outputs) by sha256.

Usage: uv run python scripts/verify_data.py [manifest ...]   (default: all study manifests)
Prints one summary line per manifest and every mismatch or missing file; exits 1 if any.
"""

import argparse
import sys
from concurrent.futures import ThreadPoolExecutor

from mef.data.io import sha256_file
from mef.data.manifest import data_root, load_manifest

DEFAULT = ("mefb", "deghostingiqa", "sice_subset")


def entries(manifest):
    """Yield (path, sha256) for every file the manifest references."""
    for scene in manifest.scenes:
        for exposure in scene.exposures:
            yield exposure.path, exposure.sha256
        reference = scene.extras.get("reference")
        if reference:
            yield reference["path"], reference["sha256"]
        for output in scene.extras.get("fused", {}).values():
            yield output["path"], output["sha256"]


def check(item):
    path, expected = item
    full = data_root() / path
    if not full.is_file():
        return path, "missing"
    return path, None if sha256_file(full) == expected else "hash mismatch"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifests", nargs="*", default=list(DEFAULT))
    args = parser.parse_args()
    failed = 0
    for name in args.manifests:
        items = sorted(set(entries(load_manifest(name))))
        with ThreadPoolExecutor(max_workers=8) as pool:
            problems = [(p, e) for p, e in pool.map(check, items) if e]
        print(f"{name}: {len(items) - len(problems)}/{len(items)} files verified")
        for path, error in problems:
            print(f"  {error}: {path}")
        failed += len(problems)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
