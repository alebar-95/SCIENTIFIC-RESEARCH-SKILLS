"""Portable, read-only RESEARCH-CORE entry point."""

import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
SKILL_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SKILL_SCRIPTS))

import checkpoint
import context_builder
import handoff
from context_builder import InvalidProfile


def project_arguments(command):
    command.add_argument("--project-root", type=Path)
    command.add_argument("--revision")
    command.add_argument("--task")
    command.add_argument("--profile", default="research-context.json")
    command.add_argument("--milestone")


def schema_argument(command, name):
    command.add_argument("--schema", action="store_true", help="print the packaged schema")
    command.set_defaults(schema_name=name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    context = commands.add_parser("context", help="index a task at a pinned Git revision")
    project_arguments(context)
    schema_argument(context, "context-profile.json")
    check = commands.add_parser("checkpoint", help="check the task checkpoint and scoped Git state")
    project_arguments(check)
    schema_argument(check, "checkpoint-record.json")

    transfer = commands.add_parser("handoff", help="build or verify a reference-only handoff")
    actions = transfer.add_subparsers(dest="action", required=True)
    export = actions.add_parser("build", help="build a handoff for an agreed recipient")
    project_arguments(export)
    schema_argument(export, "handoff-manifest.json")
    export.add_argument("--sender")
    export.add_argument("--recipient")
    export.add_argument("--format", choices=("json", "markdown"), default="json")
    receive = actions.add_parser("verify", help="verify a handoff from stdin in the receiving checkout")
    project_arguments(receive)
    receive.add_argument("--recipient", required=True)
    args = parser.parse_args()
    if getattr(args, "schema", False):
        try:
            print((SKILL_SCRIPTS.parent / "schemas" / args.schema_name).read_text(encoding="utf-8"), end="")
        except OSError:
            parser.exit(1, "packaged schema is unavailable\n")
        return 0
    if not (args.project_root and args.revision and args.task):
        parser.error("--project-root, --revision and --task are required")
    if args.command == "handoff" and args.action == "build" and not (args.sender and args.recipient):
        export.error("--sender and --recipient are required")

    scope = (args.project_root, args.revision, args.profile, args.task, args.milestone)
    try:
        if args.command == "context":
            result = context_builder.build(*scope)
        elif args.command == "checkpoint":
            result = checkpoint.build(*scope)
        elif args.action == "build":
            result = handoff.make_manifest(checkpoint.build(*scope), args.sender, args.recipient)
            if args.format == "markdown":
                print(handoff.markdown(result))
                return 0 if result["state"] == "COMPLETE" else 2
        else:
            manifest = handoff.read_manifest(sys.stdin.buffer)
            result = handoff.receive(checkpoint.build(*scope), manifest, args.recipient)
    except InvalidProfile as exc:
        parser.exit(1, f"invalid input: {exc}\n")
    print(json.dumps(result, ensure_ascii=True, indent=2, sort_keys=True))
    return 0 if result["state"] == "COMPLETE" else 2


if __name__ == "__main__":
    sys.exit(main())
