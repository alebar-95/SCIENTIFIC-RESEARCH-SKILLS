"""Portable, read-only RESEARCH-CORE entry point."""

import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True

from context_builder import InvalidProfile, build  # noqa: E402


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    context = commands.add_parser("context", help="index a task at a pinned Git revision")
    context.add_argument("--project-root", type=Path)
    context.add_argument("--revision")
    context.add_argument("--task")
    context.add_argument("--profile", default="research-context.json")
    context.add_argument("--milestone")
    context.add_argument("--schema", action="store_true", help="print the packaged profile schema")
    args = parser.parse_args()
    if args.schema:
        with (Path(__file__).resolve().parents[1] / "schemas" / "context-profile.json").open(encoding="utf-8") as file:
            print(file.read(), end="")
        return 0
    if not (args.project_root and args.revision and args.task):
        context.error("--project-root, --revision and --task are required")
    try:
        index = build(args.project_root, args.revision, args.profile, args.task, args.milestone)
    except InvalidProfile as exc:
        context.exit(1, f"invalid input: {exc}\n")
    print(json.dumps(index, ensure_ascii=True, indent=2, sort_keys=True))
    return 0 if index["state"] == "COMPLETE" else 2


if __name__ == "__main__":
    sys.exit(main())
