import argparse
from pathlib import Path

from distribution import ROOT, DistributionError, run_distribution


def distribution_cli(*, allow_update, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--target", type=Path, default=ROOT, help="existing project directory (default: this repository)")
    parser.add_argument("--dry-run", action="store_true", help="verify all inputs and preview changes without writing")
    args = parser.parse_args()
    try:
        for message in run_distribution(args.target, dry_run=args.dry_run, allow_update=allow_update):
            print(message)
    except (DistributionError, OSError, ValueError) as exc:
        parser.exit(1, f"error: {exc}\n")
