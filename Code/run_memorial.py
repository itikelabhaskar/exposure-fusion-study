# /// script
# requires-python = "==3.12.*"
# dependencies = ["numpy==2.4.6", "opencv-python-headless==4.14.0.94", "scipy==1.17.1"]
# ///
"""Fuse the two original MEFB Memorial exposures and verify the three RGB8 outputs."""

import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

import cv2
import numpy as np
from mef.fusion import mertens, spd_mef

ROOT = Path(__file__).resolve().parents[1]


def load_exposure(entry, commit, local_root):
    path = Path(entry["path"]).relative_to("external/MEFB")
    if local_root is None:
        url = f"https://raw.githubusercontent.com/xingchenzhang/MEFB/{commit}/{path.as_posix()}"
        with urlopen(url, timeout=30) as response:
            raw = response.read()
    else:
        raw = (local_root / path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != entry["sha256"]:
        raise ValueError(f"Input checksum differs from the manifest: {path}")
    bgr = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_COLOR)
    if bgr is None:
        raise ValueError(f"Could not decode {path}")
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--mefb-root", type=Path, help="Existing MEFB checkout containing input/"
    )
    parser.add_argument("--output", type=Path, default=ROOT / "Outputs" / "Memorial")
    args = parser.parse_args()
    manifest = json.loads(
        (ROOT / "Evaluation/manifests/mefb.json").read_text(encoding="utf-8")
    )
    record = json.loads((ROOT / "Evaluation/memorial.json").read_text(encoding="utf-8"))
    scene = next(s for s in manifest["scenes"] if s["id"] == record["scene"])
    stack = np.stack(
        [
            load_exposure(entry, manifest["source"]["commit"], args.mefb_root)
            for entry in scene["exposures"]
        ]
    )
    width, height = record["resolution"]
    if stack.shape != (2, height, width, 3):
        raise ValueError(f"Unexpected Memorial bracket dimensions: {stack.shape}")
    args.output.mkdir(parents=True, exist_ok=True)
    for name, reference in record["methods"].items():
        fused = (
            mertens.fuse(stack)
            if name == "mertens"
            else spd_mef.fuse(stack, variant=name.removeprefix("spd_"))
        )
        # Match the study writer's float64 rounding before the final RGB8 cast.
        rgb = np.rint(np.clip(fused.astype(np.float64), 0, 1) * 255).astype(np.uint8)
        if hashlib.sha256(rgb.tobytes()).hexdigest() != reference["rgb8_sha256"]:
            raise ValueError(
                f"{name}: output pixels differ from study run {record['run']}"
            )
        ok, png = cv2.imencode(".png", cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR))
        if not ok:
            raise OSError(f"Could not encode the {name} output")
        path = args.output / f"{name}.png"
        path.write_bytes(png.tobytes())
        print(
            f"{name}: pixels match; recorded MATLAB MEF-SSIM {reference['matlab_mef_ssim']:.4f}"
        )
    print(f"Images: {args.output.resolve()}")


if __name__ == "__main__":
    main()
