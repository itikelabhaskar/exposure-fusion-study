"""uv run python -m mef.experiments <config.toml> [--plan] [--limit N] [--allow-dirty]"""

import argparse
from pathlib import Path

from .engine import run


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    parser.add_argument("--plan", action="store_true", help="count scenes and cases only")
    parser.add_argument("--limit", type=int, help="audit run on the first N scenes")
    parser.add_argument("--allow-dirty", action="store_true")
    parser.add_argument("--no-score", action="store_true", help="fuse only")
    parser.add_argument("--fusion-workers", type=int, default=6)
    parser.add_argument("--metric-workers", type=int, default=6)
    parser.add_argument(
        "--run-dir", type=Path, help="continue this run (same config, manifests and code)"
    )
    parser.add_argument(
        "--summarise-only",
        action="store_true",
        help="recount --run-dir against the task graph; computes nothing",
    )
    args = parser.parse_args()
    run(
        args.config,
        allow_dirty=args.allow_dirty,
        limit=args.limit,
        plan=args.plan,
        score=not args.no_score,
        fusion_workers=args.fusion_workers,
        metric_workers=args.metric_workers,
        run_dir=args.run_dir,
        summarise_only=args.summarise_only,
    )


if __name__ == "__main__":
    main()
