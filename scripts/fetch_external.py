"""Fetch explicitly pinned third-party resources into ignored directories.

Run from any directory: uv run python scripts/fetch_external.py [resource ...].
Code goes to external/, datasets to data/ (both git-ignored). No third-party code or
pixels are ever added to our index.

Google Drive archives are downloaded through Drive's confirm form (gdown is blocked by
the virus-scan interstitial for these files) and resume after a dropped connection. An
archive whose sha256 is not pinned yet is downloaded and hashed but never extracted: pin
the printed hash in RESOURCES first, then rerun.
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Resource:
    """A reproducible git checkout; extend RESOURCES for future milestones."""

    url: str
    commit: str
    directory: str


@dataclass(frozen=True)
class ArchiveResource:
    """Immutable archive, extracted only into a newly created directory."""

    url: str
    sha256: str
    directory: str
    filename: str


@dataclass(frozen=True)
class DriveArchiveResource:
    """Archive hosted on Google Drive; `sha256=None` means not pinned yet."""

    file_id: str
    sha256: str | None
    directory: str
    filename: str
    root: str = "data"


RESOURCES = {
    "exposure-fusion": Resource(
        "https://github.com/Mericam/exposure-fusion.git",
        "03e24695607550dce146ed58e2354a12c843eb99",
        "exposure-fusion",
    ),
}
RESOURCES.update(
    {
        "spd-mef": ArchiveResource(
            "https://kedema.org/code/SPD-MEF.rar",
            "ccb57f824e649bc2f3bb985a5a28aab24c3efc5efb92435c267b4d5dda670359",
            "spd-mef",
            "spd-mef.rar",
        ),
        "mef-ssimd": Resource(
            "https://github.com/h4nwei/MEF-SSIMd.git",
            "7ee7ef699f89b3500fac6fd1d0553e01436d0a86",
            "MEF-SSIMd",
        ),
        "mefb": Resource(
            "https://github.com/xingchenzhang/MEFB.git",
            "9e185bf88de280b12a2d9a2ff12d66e40bc1ff91",
            "MEFB",
        ),
    }
)
# Datasets. Drive ids come from the upstream READMEs at the pinned commits: MEFB README
# ("Fused images"), MEF-SSIMd Readme ("Dataset"), SICE README (goo.gl links, which
# redirected to these ids on 2026-11-08).
RESOURCES.update(
    {
        "mefb-fused": DriveArchiveResource(
            "1qB3UwFDWWe1Uq5L7aJPj2Hzkdat94Mu0",
            "c5f2f9e13a5806ec9b5f29aaeb92614b359deeb51c5e41c12094b1a2d3c2abc5",
            "MEFB_fused",
            "mefb_fused_images.zip",
        ),
        "deghostingiqa": DriveArchiveResource(
            "1GlOoGBVdkfCEVDt7o-RY2gH_zs9WHoo8",
            "d6eee2b2d568fb778dbd31e3ef6bc98ab477e8f2185d97c5b7a0b2e1a9d3e8fe",
            "DeghostingIQA",
            "DeghostingIQADatabase.rar",
        ),
        "sice-part1": DriveArchiveResource(
            "1HiLtYiyT9R7dR9DRTLRlUUrAicC4zzWN",
            "244e2ef40a18955aa13290d8b76b6ded46cbdbca7c2b070477cbae19712f4a4d",
            "SICE_Part1",
            "SICE_Dataset_Part1.rar",
        ),
        "sice-part2": DriveArchiveResource(
            "16VoHNPAZ5Js19zspjFOsKiGRrfkDgHoN",
            "107bc7a8e321d1647439d8f271c4464763e4a1ab76939280854f19fbfe51e729",
            "SICE_Part2",
            "SICE_Dataset_Part2.rar",
        ),
    }
)
ROOT = Path(__file__).resolve().parents[1]
DRIVE = "https://drive.usercontent.google.com/download"


def git(*args: str) -> str:
    """Capture output (including errors) so credentials can never leak to logs."""
    result = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError("git operation failed; inspect local repository access")
    return result.stdout.strip()


def fetch(name: str) -> str:
    """Clone a new checkout or validate an existing one without discarding edits."""
    entry = RESOURCES[name]
    if isinstance(entry, DriveArchiveResource):
        return fetch_drive_archive(entry)
    if isinstance(entry, ArchiveResource):
        return fetch_archive(entry)
    destination = ROOT / "external" / entry.directory
    if destination.exists():
        if not (destination / ".git").is_dir():
            raise RuntimeError("existing destination is not a git checkout")
        if git("-C", str(destination), "status", "--porcelain"):
            raise RuntimeError("existing external checkout has local edits; refusing to overwrite")
        if git("-C", str(destination), "remote", "get-url", "origin") != entry.url:
            raise RuntimeError("existing checkout has an unexpected origin")
        if git("-C", str(destination), "rev-parse", "HEAD") != entry.commit:
            raise RuntimeError("existing checkout is not at the pin; refusing to move it")
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        git("clone", "--no-checkout", entry.url, str(destination))
        git("-C", str(destination), "checkout", "--detach", entry.commit)
    actual = git("-C", str(destination), "rev-parse", "HEAD")
    if actual != entry.commit:
        raise RuntimeError("external commit verification failed")
    return actual


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_archive(path: Path, expected: str) -> str:
    actual = sha256_file(path)
    if actual != expected:
        raise RuntimeError("archive hash verification failed; existing bytes preserved")
    return actual


def drive_url(file_id: str) -> str:
    """Resolve the direct download URL, passing Drive's virus-scan confirm form."""
    first = f"{DRIVE}?id={file_id}&export=download"
    with urllib.request.urlopen(first, timeout=60) as response:
        if "text/html" not in response.headers.get("Content-Type", ""):
            return first
        page = response.read().decode("utf-8", "replace")
    fields = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', page))
    if "confirm" not in fields:
        raise RuntimeError("Drive returned a page without a download form (quota or access)")
    return f"{DRIVE}?{urllib.parse.urlencode(fields)}"


def download_resumable(url: str, target: Path, attempts: int = 30) -> None:
    """Download into `target`, resuming with HTTP Range after each dropped connection."""
    for attempt in range(attempts):
        have = target.stat().st_size if target.exists() else 0
        headers = {"Range": f"bytes={have}-"} if have else {}
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=120) as response:
                if "text/html" in response.headers.get("Content-Type", ""):
                    raise RuntimeError("Drive served HTML instead of the archive")
                mode = "ab" if response.status == 206 else "wb"
                with target.open(mode) as handle:
                    shutil.copyfileobj(response, handle, 1 << 20)
                expected = response.headers.get("Content-Range", "").rpartition("/")[2]
                if expected.isdigit() and target.stat().st_size != int(expected):
                    raise OSError("short read")
            return
        except urllib.error.HTTPError as error:
            if error.code == 416:  # the range starts at end of file: already complete
                return
            if attempt == attempts - 1:
                raise
        except OSError:
            if attempt == attempts - 1:
                raise
        time.sleep(min(60, 2**attempt))


def extract_with_inventory(archive: Path, actual: str, destination: Path, source: str) -> str:
    """Extract into a new directory and record a sha256 for every extracted file."""
    marker = destination / ".source.json"
    if destination.exists():
        if not marker.exists():
            raise RuntimeError("existing archive extraction lacks its integrity inventory")
        inventory = json.loads(marker.read_text(encoding="utf-8"))
        if inventory["archive_sha256"] != actual:
            raise RuntimeError("extraction belongs to a different archive")
        for relative, expected in inventory["files"].items():
            if sha256_file(destination / relative) != expected:
                raise RuntimeError(f"extracted file changed: {relative}")
        return actual
    # 7z (Windows, p7zip) or 7zz (Homebrew's sevenzip on macOS), else the Windows default
    executable = (
        shutil.which("7z")
        or shutil.which("7zz")
        or str(Path(os.environ.get("ProgramFiles", "")) / "7-Zip/7z.exe")
    )
    listing = subprocess.run(
        [executable, "l", "-slt", str(archive)], capture_output=True, text=True, check=True
    ).stdout
    members = [line[7:] for line in listing.splitlines() if line.startswith("Path = ")][1:]
    if any(Path(n).is_absolute() or ".." in Path(n).parts or ":" in n for n in members):
        raise RuntimeError("unsafe archive member path")
    destination.mkdir(parents=True)
    subprocess.run(
        [executable, "x", str(archive), "-o" + str(destination), "-y"],
        capture_output=True,
        check=True,
    )
    inventory = {
        "url": source,
        "archive_sha256": actual,
        "files": {
            p.relative_to(destination).as_posix(): sha256_file(p)
            for p in sorted(destination.rglob("*"))
            if p.is_file()
        },
    }
    marker.write_text(json.dumps(inventory, indent=2) + "\n", encoding="utf-8")
    return actual


def fetch_archive(entry: ArchiveResource) -> str:
    archives = ROOT / "external/archives"
    archives.mkdir(parents=True, exist_ok=True)
    archive = archives / entry.filename
    if not archive.exists():
        temporary = archives / (entry.filename + ".partial")
        if temporary.exists():
            raise RuntimeError("partial archive already exists; refusing to overwrite")
        urllib.request.urlretrieve(entry.url, temporary)
        verify_archive(temporary, entry.sha256)
        temporary.rename(archive)
    actual = verify_archive(archive, entry.sha256)
    return extract_with_inventory(archive, actual, ROOT / "external" / entry.directory, entry.url)


def fetch_drive_archive(entry: DriveArchiveResource) -> str:
    archives = ROOT / entry.root / "archives"
    archives.mkdir(parents=True, exist_ok=True)
    archive = archives / entry.filename
    if not archive.exists():
        partial = archives / (entry.filename + ".partial")
        download_resumable(drive_url(entry.file_id), partial)
        partial.rename(archive)
    actual = sha256_file(archive)
    if entry.sha256 is None:
        print(f"  NOT PINNED: sha256 {actual}; pin it in RESOURCES, then rerun to extract")
        return actual
    if actual != entry.sha256:
        raise RuntimeError("archive hash verification failed; existing bytes preserved")
    source = f"https://drive.google.com/file/d/{entry.file_id}"
    return extract_with_inventory(archive, actual, ROOT / entry.root / entry.directory, source)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resources", nargs="*", help="resource names; default: all registered")
    args = parser.parse_args()
    names = args.resources or list(RESOURCES)
    if any(name not in RESOURCES for name in names):
        parser.error("unknown resource name")
    for name in names:
        print(f"{name}: {fetch(name)}", flush=True)


if __name__ == "__main__":
    main()
