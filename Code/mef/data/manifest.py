"""Dataset manifests: what a scene is, without the pixels.

A manifest (Evaluation/manifests/<dataset>.json, committed) records where the data came from and,
per scene, the exposure files ordered darkest to brightest with a sha256 each. Paths are
relative to `data_root()` (the repo root by default) and use forward slashes, so the
same manifest works on every machine.

Schema (version 1):

    {
      "schema": 1,
      "dataset": "MEFB",
      "source": {"url": ..., "version": ..., "retrieved": "YYYY-MM-DD", ...},
      "notes": [...],
      "scenes": [
        {
          "id": "...",
          "width": W, "height": H,
          "exposures": [{"path": "...", "sha256": "...", "mean_luma": 0.31, ...}, ...],
          "extras": {...}      # dataset-specific: reference image, fused images, MOS, crops
        }
      ]
    }

Exposure entries may carry extra keys (e.g. the upstream label); they are preserved.
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = 1
REPO = Path(__file__).resolve().parents[3]


def data_root() -> Path:
    """The directory manifest paths are relative to: $MEF_ROOT, else the repo root.

    Paths therefore start with `data/` (datasets; may be a symlink or junction to another
    drive) or `external/` (MEFB's inputs ship inside its toolkit checkout).
    """
    return Path(os.environ.get("MEF_ROOT", REPO))


def manifest_dir() -> Path:
    return REPO / "Evaluation/manifests"


@dataclass(frozen=True)
class FileEntry:
    path: str
    sha256: str
    meta: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> "FileEntry":
        rest = {k: v for k, v in raw.items() if k not in ("path", "sha256")}
        return cls(raw["path"], raw["sha256"], rest)

    def to_json(self) -> dict[str, Any]:
        return {"path": self.path, "sha256": self.sha256, **self.meta}


@dataclass(frozen=True)
class Scene:
    id: str
    width: int
    height: int
    exposures: tuple[FileEntry, ...]
    extras: dict[str, Any] = field(default_factory=dict)

    @property
    def k(self) -> int:
        return len(self.exposures)

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> "Scene":
        return cls(
            raw["id"],
            int(raw["width"]),
            int(raw["height"]),
            tuple(FileEntry.from_json(e) for e in raw["exposures"]),
            raw.get("extras", {}),
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "width": self.width,
            "height": self.height,
            "exposures": [e.to_json() for e in self.exposures],
            "extras": self.extras,
        }


@dataclass(frozen=True)
class Manifest:
    dataset: str
    source: dict[str, Any]
    scenes: tuple[Scene, ...]
    notes: tuple[str, ...] = ()

    def scene(self, scene_id: str) -> Scene:
        for scene in self.scenes:
            if scene.id == scene_id:
                return scene
        raise KeyError(f"{self.dataset} has no scene {scene_id!r}")

    @property
    def ids(self) -> list[str]:
        return [s.id for s in self.scenes]

    @classmethod
    def from_json(cls, raw: dict[str, Any]) -> "Manifest":
        if raw.get("schema") != SCHEMA:
            raise ValueError(f"unsupported manifest schema {raw.get('schema')!r}")
        scenes = tuple(Scene.from_json(s) for s in raw["scenes"])
        ids = [s.id for s in scenes]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate scene ids in manifest")
        return cls(raw["dataset"], raw["source"], scenes, tuple(raw.get("notes", ())))

    def to_json(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "dataset": self.dataset,
            "source": self.source,
            "notes": list(self.notes),
            "scenes": [s.to_json() for s in self.scenes],
        }


def load_manifest(name_or_path: str | Path) -> Manifest:
    """Load Evaluation/manifests/<name>.json, or an explicit path."""
    path = Path(name_or_path)
    if path.suffix != ".json":
        path = manifest_dir() / f"{name_or_path}.json"
    return Manifest.from_json(json.loads(path.read_text(encoding="utf-8")))


def save_manifest(manifest: Manifest, path: Path) -> None:
    text = json.dumps(manifest.to_json(), indent=1, ensure_ascii=False) + "\n"
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8")
