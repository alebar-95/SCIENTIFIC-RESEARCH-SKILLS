"""Check a pinned project checkpoint, its evidence, and scoped Git state."""

import hashlib
from pathlib import PurePosixPath
import re
import unicodedata

from context_builder import (
    SHA, InvalidProfile, Revision, Unavailable, identifier, locator_path, mapping,
    pointer_value, projected_agent, read_json, read_profile, selected_sources, selection,
)

VERSION = "1.0"
VERSION_1 = re.compile(r"1\.[0-9]+")
MAX_ITEMS = 64
MAX_ARTIFACT_BYTES = 8 * 1024 * 1024
DIGEST = re.compile(r"[a-f0-9]{64}")
CLAIM_TYPES = {
    "hypothesis", "assumption", "estimate", "fact_from_source",
    "theoretical_result", "numerical_result", "measurement",
}
REVIEW_STATES = {"pending", "in_review", "changes_requested", "accepted", "rejected", "unknown"}
CHANGE_STATES = {"staged", "unstaged", "untracked"}
TEXT_FIELDS = ("objective", "scope", "environment", "review_state", "next_action")
LIST_FIELDS = ("decisions", "assumptions", "commands", "errors", "counterexamples", "approvals", "blockers")
FIELDS = {
    "schema_version", "project", "task_id", "milestone_id", "requirement_ids",
    "owner", "claimed_paths", "review_requirement", "git", "gates", "claims",
    "tests", "artifacts", "agent", *TEXT_FIELDS, *LIST_FIELDS,
}


def text_value(value):
    return isinstance(value, str) and bool(value.strip())


def matches(value, pattern):
    return isinstance(value, str) and bool(pattern.fullmatch(value))


def issue(report, field, reason, *, blocked=False):
    report["issues"].append({
        "field": field, "status": "BLOCKED" if blocked else "INCOMPLETE", "reason": reason,
    })


def finish(report):
    statuses = {row["status"] for row in report["issues"]}
    if "BLOCKED" in statuses:
        report["state"] = "BLOCKED"
        report["next_action"] = "Resolve access, integrity, or ownership at the agreed checkout before resuming."
    elif "INCOMPLETE" in statuses:
        report["state"] = "INCOMPLETE"
        report["next_action"] = "Reconcile the listed fields with the canonical checkpoint or review them manually."
    else:
        report["state"] = "COMPLETE"
        report["next_action"] = "Read the checkpoint's next action and confirm authorization before resuming."
    return report


def list_field(report, record, field, *, required_items=False):
    value = record.get(field)
    if not isinstance(value, list) or len(value) > MAX_ITEMS or (required_items and not value):
        issue(report, field, "Expected a bounded list" + (" with at least one entry." if required_items else "."))
        return []
    return value


def checkpoint_record(contents, path, anchor):
    selected = selection(contents, path, anchor)
    if PurePosixPath(path).suffix.lower() == ".json":
        return mapping(read_json(selected), "checkpoint record")
    if PurePosixPath(path).suffix.lower() not in {".md", ".markdown"}:
        raise InvalidProfile("checkpoint source must be Markdown or JSON")
    marker = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")
    blocks = []
    fence = None
    for line in selected.decode("utf-8").splitlines(keepends=True):
        match = marker.match(line)
        if fence is None:
            if match:
                fence, info = match.groups()
                data = [] if info.strip() == "json research-checkpoint" else None
        elif match and match[1][0] == fence[0] and len(match[1]) >= len(fence) and not match[2].strip():
            if data is not None:
                blocks.append("".join(data).encode("utf-8"))
            fence = None
        elif data is not None:
            data.append(line)
    if len(blocks) != 1 or (fence and data is not None):
        raise InvalidProfile("expected a single complete research-checkpoint JSON block; review Markdown manually")
    return mapping(read_json(blocks[0]), "checkpoint record")


def project_record(record, fields):
    if fields is None:
        return record
    projected = {}
    for name in sorted(FIELDS & fields.keys()):
        pointer = fields[name]
        if not isinstance(pointer, str) or len(pointer) > 256 or re.search(r"[\x00-\x1f\x7f]", pointer):
            raise InvalidProfile("checkpoint field selectors must be JSON Pointers")
        try:
            projected[name] = pointer_value(record, pointer)
        except Unavailable:
            # Missing or ambiguous fields are reported by the normal required-field checks.
            continue
    return projected


def inspect_fields(report, record, task, profile):
    for field in TEXT_FIELDS:
        if not text_value(record.get(field)):
            issue(report, field, "Expected nonempty text. Record unknowns explicitly.")
    if text_value(record.get("review_state")):
        state = record["review_state"]
        report["review_state"] = state if state in REVIEW_STATES else "local"
    for field in LIST_FIELDS:
        rows = list_field(report, record, field)
        if any(not text_value(row) for row in rows):
            issue(report, field, "Expected nonempty text entries.")
        if field == "blockers" and rows:
            issue(report, field, "The canonical checkpoint records unresolved blockers.", blocked=True)

    for field in ("project", "task_id", "milestone_id", "owner"):
        try:
            report[field] = identifier(record.get(field), field)
        except InvalidProfile as exc:
            issue(report, field, str(exc))

    for field, expected in (("project", profile["project"]), ("task_id", report["requested_task"]),
                            ("milestone_id", task.get("milestone")), ("owner", task.get("owner"))):
        if expected is not None and field in report and report[field] != expected:
            issue(report, field, "Checkpoint disagrees with the selected task mapping.", blocked=True)

    requirements = list_field(report, record, "requirement_ids")
    try:
        requirements = [identifier(item, "requirement_id") for item in requirements]
        if len(set(requirements)) != len(requirements):
            raise InvalidProfile("duplicate requirement ID")
        report["requirement_ids"] = sorted(requirements)
    except InvalidProfile as exc:
        issue(report, "requirement_ids", str(exc))

    if record.get("review_requirement") in ("independent", "standard", "none"):
        report["review_requirement"] = record["review_requirement"]
    else:
        issue(report, "review_requirement", "Use independent, standard or none according to project policy.")

    for group, fields in (
        ("gates", ("criterion", "outcome")),
        ("claims", ("claim_type", "verification_state", "criterion_outcome")),
        ("tests", ("outcome",)),
    ):
        seen = set()
        for index, row in enumerate(list_field(report, record, group, required_items=group == "gates")):
            prefix = f"{group}[{index}]"
            try:
                row = mapping(row, group)
                item_id = identifier(row.get("id"), "id")
            except InvalidProfile as exc:
                issue(report, prefix, str(exc))
                continue
            if item_id in seen:
                issue(report, f"{prefix}.id", "Duplicate ID.")
            seen.add(item_id)
            for field in fields:
                if not text_value(row.get(field)):
                    issue(report, f"{prefix}.{field}", "Expected an explicit value.")
            if group == "claims" and text_value(row.get("claim_type")) and row["claim_type"] not in CLAIM_TYPES:
                issue(report, f"{prefix}.claim_type", "Map the local claim type without changing its local label.")
        if group == "gates":
            report["gate_ids"] = sorted(seen)

    if "agent" in record:
        try:
            projected_agent(profile, agent=mapping(record["agent"], "checkpoint agent"))
        except InvalidProfile as exc:
            issue(report, "agent", str(exc), blocked=True)


def path_in_scope(path, scope):
    return path == scope or path.startswith(scope + "/")


def portable_path(path):
    return unicodedata.normalize("NFC", path).casefold()


def owners(report, record):
    claims = {}
    for index, raw in enumerate(list_field(report, record, "claimed_paths")):
        field = f"claimed_paths[{index}]"
        try:
            if isinstance(raw, str):
                path, owner = locator_path(raw), report["owner"]
            else:
                claim = mapping(raw, field)
                path, owner = locator_path(claim.get("path")), identifier(claim.get("owner"), "owner")
        except (InvalidProfile, KeyError) as exc:
            issue(report, field, str(exc))
            continue
        folded = portable_path(path)
        for previous, previous_owner in claims.items():
            previous_folded = portable_path(previous)
            if folded == previous_folded or (
                owner != previous_owner
                and (path_in_scope(folded, previous_folded) or path_in_scope(previous_folded, folded))
            ):
                issue(report, field, "Overlapping claims or ambiguous path aliases.", blocked=True)
                break
        claims[path] = owner
    return claims


def check_blob(revision, path, sha, digest):
    try:
        if sha != revision.sha:
            revision.git("merge-base", "--is-ancestor", sha, revision.sha)
        contents = revision.read_blob(path, revision=sha, max_bytes=MAX_ARTIFACT_BYTES)
    except Unavailable:
        return "UNAVAILABLE"
    return "VERIFIED" if hashlib.sha256(contents).hexdigest() == digest else "MISMATCH"


def inspect_artifacts(report, record, revision):
    seen = set()
    for index, raw in enumerate(list_field(report, record, "artifacts")):
        field = f"artifacts[{index}]"
        try:
            artifact = mapping(raw, field)
            ident = identifier(artifact.get("id"), "artifact id")
            path = locator_path(artifact.get("path"))
            sha = artifact.get("revision", revision.sha)
            digest = artifact.get("sha256")
            required = artifact.get("required", True)
            if not matches(sha, SHA) or not matches(digest, DIGEST) or type(required) is not bool:
                raise InvalidProfile("Expected a complete commit ID, SHA-256, and boolean required flag.")
        except InvalidProfile as exc:
            issue(report, field, str(exc))
            continue
        if ident in seen:
            issue(report, field, "Duplicate artifact ID.")
            continue
        seen.add(ident)
        status = check_blob(revision, path, sha, digest)
        if status == "MISMATCH":
            issue(report, field, "Artifact digest does not match the recorded SHA-256.", blocked=True)
        if status == "UNAVAILABLE" and required:
            issue(report, field, "Required artifact is unavailable at the agreed revision.", blocked=True)
        report["artifacts"].append(dict(id=ident, path=path, revision=sha, sha256=digest, required=required,
                                        status=status))


def inspect_changes(report, checkpoint_git, claims, revision):
    covered = set()
    pending = set()
    seen = set()
    for index, raw in enumerate(list_field(report, checkpoint_git, "changes")):
        field = f"git.changes[{index}]"
        try:
            change = mapping(raw, field)
            path = locator_path(change.get("path"))
            owner = identifier(change.get("owner"), "owner")
            required = change.get("required", True)
            states = change.get("states")
            digest = change.get("sha256")
            if (not isinstance(states, list) or not states
                    or any(not isinstance(state, str) or state not in CHANGE_STATES for state in states)
                    or len(set(states)) != len(states) or type(required) is not bool):
                raise InvalidProfile("Expected distinct Git change states and a boolean required flag.")
            if digest is not None and not matches(digest, DIGEST):
                raise InvalidProfile("Expected a SHA-256 digest or null.")
        except InvalidProfile as exc:
            issue(report, field, str(exc))
            continue
        if path in seen:
            issue(report, field, "Describe each changed path once.")
            continue
        seen.add(path)
        owns_path = (owner == report.get("owner")
                     and {claim_owner for claim, claim_owner in claims.items() if path_in_scope(path, claim)} == {owner})
        if not owns_path:
            issue(report, field, "Producer change lies outside its recorded ownership.", blocked=True)
            continue
        pending.add(path)
        status = check_blob(revision, path, revision.sha, digest) if digest else "UNAVAILABLE"
        if status == "VERIFIED":
            covered.add(path)
        elif status == "MISMATCH" or required:
            issue(report, field, "Producer change is not verified in the shared revision.", blocked=True)
        report["producer_changes"].append(dict(path=path, states=sorted(states), owner=owner, required=required,
                                               status=status, sha256=digest))
    return pending, covered


def inspect_git(report, record, revision):
    claims = owners(report, record)
    checkpoint_git = record.get("git")
    if not isinstance(checkpoint_git, dict):
        issue(report, "git", "Expected recorded Git state and producer changes.")
        return

    recorded_head = checkpoint_git.get("head")
    base = checkpoint_git.get("base")
    branch = checkpoint_git.get("branch")
    for field, value in (("head", recorded_head), ("base", base)):
        if not matches(value, SHA):
            issue(report, f"git.{field}", "Expected a complete commit ID.")
    if not text_value(branch) or len(branch) > 255 or any(char.isspace() for char in branch):
        issue(report, "git.branch", "Record the producer's branch or detached state.")

    metadata_paths = {report["checkpoint"]["path"], report["profile"]["path"]}
    pending, covered = inspect_changes(report, checkpoint_git, claims, revision)
    artifact_paths = {row["path"] for row in report["artifacts"] if row["required"] and row["revision"] == revision.sha}
    scope = sorted(set(claims) | pending | artifact_paths | metadata_paths)
    try:
        before = revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip()
        if before != revision.sha:
            issue(report, "git.checkout", "Checkout HEAD differs from the agreed revision.", blocked=True)
        if matches(recorded_head, SHA):
            revision.git("merge-base", "--is-ancestor", recorded_head, revision.sha)
            if matches(base, SHA):
                revision.git("merge-base", "--is-ancestor", base, recorded_head)
            changes = revision.git("diff", "--name-only", "-z", "--no-renames", "--no-ext-diff",
                                   "--no-textconv", recorded_head, revision.sha, "--", *scope)
            changed_paths = set(changes.decode("utf-8").split("\0")) - {"", *metadata_paths, *covered}
            if changed_paths:
                issue(report, "git.head", "Scoped paths changed after the recorded HEAD without matching producer changes.",
                      blocked=True)
        changes = revision.git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames",
                               "--ignore-submodules=dirty", "--", *scope)
        report["worktree"] = {"head": before, "changes": []}
        for entry in changes.decode("utf-8").split("\0"):
            if not entry:
                continue
            left, right, _, path = entry[0], entry[1], entry[2], entry[3:]
            states = ["untracked"] if left == right == "?" else [
                state for symbol, state in ((left, "staged"), (right, "unstaged")) if symbol != " "
            ]
            if any(path_in_scope(path, claim) and owner != report.get("owner") for claim, owner in claims.items()):
                issue(report, "git.checkout", "A scoped local change belongs to another owner.", blocked=True)
            report["worktree"]["changes"].append(dict(path=path, states=states))
        if report["worktree"]["changes"]:
            issue(report, "git.checkout", "Scoped local changes must be reconciled in an authorized checkout.", blocked=True)
        if revision.git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != before:
            issue(report, "git.checkout", "Checkout HEAD changed during verification.", blocked=True)
    except (Unavailable, UnicodeError):
        issue(report, "git", "Cannot verify the recorded ancestry or scoped checkout state.", blocked=True)


def build(root, sha, profile_path, task_id, milestone=None):
    task_id = identifier(task_id, "task")
    if milestone is not None:
        milestone = identifier(milestone, "milestone")
    report = {"kind": "checkpoint-report", "schema_version": VERSION, "revision": sha, "requested_task": task_id,
              "issues": [], "artifacts": [], "producer_changes": []}
    try:
        revision = Revision(root, sha)
        profile = read_profile(revision, profile_path)
    except Unavailable as exc:
        issue(report, "profile", str(exc), blocked=True)
        return finish(report)
    projected_agent(profile)
    report["profile"] = {"path": profile_path, "sha256": hashlib.sha256(revision.blob(profile_path)).hexdigest()}
    task = mapping(profile["tasks"].get(task_id, {}), "task")
    adapter = task.get("checkpoint")
    if adapter is None:
        issue(report, "checkpoint", "Map the task's checkpoint to an existing L1 source.")
        return finish(report)
    adapter = mapping(adapter, "checkpoint mapping")
    source_id = identifier(adapter.get("source_id"), "checkpoint source_id")
    source = next((row for row in selected_sources(profile, task) if row["id"] == source_id), None)
    if source is None or source["level"] != "L1":
        raise InvalidProfile("checkpoint source_id must refer to a selected L1 source")
    fields = mapping(adapter["fields"], "checkpoint field mapping") if "fields" in adapter else None
    path, anchor = source["path"], source["anchor"]
    try:
        contents = revision.blob(path)
        report["checkpoint"] = {"path": path, "revision": sha, "anchor": anchor,
                                "sha256": hashlib.sha256(contents).hexdigest()}
        record = project_record(checkpoint_record(contents, path, anchor), fields)
    except Unavailable as exc:
        issue(report, "checkpoint", str(exc), blocked=True)
        return finish(report)
    except (InvalidProfile, UnicodeError, ValueError, RecursionError):
        issue(report, "checkpoint", "Review the canonical source or supply a readable checkpoint projection.")
        return finish(report)

    if not matches(record.get("schema_version", VERSION), VERSION_1):
        raise InvalidProfile("unsupported checkpoint schema_version, expected major version 1")
    if milestone is not None and record.get("milestone_id") != milestone:
        issue(report, "milestone_id", "Checkpoint differs from the requested milestone.", blocked=True)
    if fields is None or "next_action" in fields:
        report["next_action_pointer"] = fields["next_action"] if fields else "/next_action"
    inspect_fields(report, record, task, profile)
    inspect_artifacts(report, record, revision)
    inspect_git(report, record, revision)
    return finish(report)
