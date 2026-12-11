"""Portable RESEARCH-CORE entry point for pinned records and approved checks."""

import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
SKILL_SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SKILL_SCRIPTS))

import benchmark
import checkpoint
import context_builder
import evidence
import handoff
import research_verify
import roadmap
import run_fingerprint
import task_router
import usage_tracker
from context_builder import InvalidProfile


def project_arguments(command, *, task=True, milestone=True):
    command.add_argument("--project-root", type=Path)
    command.add_argument("--revision")
    if task:
        command.add_argument("--task")
    command.add_argument("--profile", default="research-context.json")
    if milestone:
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

    registry = commands.add_parser("evidence", help="index existing evidence through the task profile")
    project_arguments(registry)
    schema_argument(registry, "evidence-records.json")
    registry.add_argument("--claim")
    fingerprint = commands.add_parser("fingerprint", help="compute a pinned execution identity")
    project_arguments(fingerprint)
    schema_argument(fingerprint, "run-request.json")
    reuse = commands.add_parser("reuse", help="assess whether an original run may be reused")
    project_arguments(reuse)
    reuse.add_argument("--evidence-id", required=True)
    reuse.add_argument("--no-cache", action="store_true")
    reuse.add_argument("--purpose", choices=evidence.PURPOSES, default="routine")
    verify = commands.add_parser("verify", help="run verification checks allowed by the pinned task profile")
    project_arguments(verify)
    schema_argument(verify, "context-profile.json")
    verify.add_argument("--report-dir", type=Path, help="write the detailed manifest to a new directory")
    verify.add_argument("--save-logs", action="store_true", help="include bounded command logs in the report directory")
    verify.add_argument("--no-cache", action="store_true", help="run fresh checks even when prior evidence is eligible")
    verify.add_argument("--allow-heavy", action="store_true", help="execute heavy checks with an explicit time budget")
    verify.add_argument("--budget-seconds", type=int, help="cap the suite budget in the pinned profile")
    plan = commands.add_parser("roadmap", help="trace the pinned roadmap, dependencies and gate decisions")
    project_arguments(plan, task=False)
    schema_argument(plan, "roadmap.json")
    plan.add_argument("--dashboard", action="store_true", help="include the approved legacy status projection")
    route = commands.add_parser("route", help="propose an assignment for a pinned task")
    project_arguments(route)
    schema_argument(route, "context-profile.json")
    route.add_argument("--propose-owner", help="assess a particular recorded assignment option")
    usage = commands.add_parser("usage", help="index recorded usage observations")
    project_arguments(usage, task=False, milestone=False)
    usage.add_argument("--task", help="project observations for one task")
    usage.add_argument("--format", choices=("json", "csv", "csv-v1"), default="json")
    schema_argument(usage, "usage-trace.json")
    paired = commands.add_parser("benchmark", help="compare runs against a frozen paired protocol")
    project_arguments(paired, task=False, milestone=False)
    schema_argument(paired, "benchmark-protocol.json")
    args = parser.parse_args()
    if getattr(args, "schema", False):
        try:
            print((SKILL_SCRIPTS.parent / "schemas" / args.schema_name).read_text(encoding="utf-8"), end="")
        except OSError:
            parser.exit(1, "packaged schema is unavailable\n")
        return 0
    if not (args.project_root and args.revision):
        parser.error("--project-root and --revision are required")
    if args.command not in ("roadmap", "usage", "benchmark") and not args.task:
        parser.error("--project-root, --revision and --task are required")
    if args.command == "handoff" and args.action == "build" and not (args.sender and args.recipient):
        export.error("--sender and --recipient are required")

    scope = (args.project_root, args.revision, args.profile, getattr(args, "task", None), getattr(args, "milestone", None))
    try:
        if args.command == "context":
            result = context_builder.build(*scope)
        elif args.command == "checkpoint":
            result = checkpoint.build(*scope)
        elif args.command == "evidence":
            result = evidence.index(*scope, claim=args.claim)
        elif args.command == "fingerprint":
            result = run_fingerprint.build(*scope)
        elif args.command == "reuse":
            result = evidence.reuse(*scope, evidence_id=args.evidence_id, no_cache=args.no_cache,
                                    purpose=args.purpose)
        elif args.command == "verify":
            result = research_verify.verify(*scope, report_dir=args.report_dir, save_logs=args.save_logs,
                                            no_cache=args.no_cache, allow_heavy=args.allow_heavy,
                                            budget=args.budget_seconds)
        elif args.command == "roadmap":
            result = roadmap.build(args.project_root, args.revision, args.profile, args.milestone,
                                   dashboard=args.dashboard)
        elif args.command == "route":
            result = task_router.route(*scope, propose_owner=args.propose_owner)
        elif args.command == "usage":
            result = usage_tracker.build(args.project_root, args.revision, args.profile, args.task)
            if args.format != "json" and result["state"] != "BLOCKED":
                print(usage_tracker.export_csv(result, legacy=args.format == "csv-v1"), end="")
                if result["state"] != "COMPLETE":
                    print("usage export is incomplete; read the JSON report for trace issues", file=sys.stderr)
                return 0 if result["state"] == "COMPLETE" else 2
        elif args.command == "benchmark":
            result = benchmark.build(args.project_root, args.revision, args.profile)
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
    if args.command == "verify":
        return research_verify.EXIT_CODES[result["state"]]
    return 0 if result["state"] == "COMPLETE" else 2


if __name__ == "__main__":
    sys.exit(main())
