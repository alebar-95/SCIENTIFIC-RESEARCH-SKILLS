"""Build a reference-only handoff and verify it on a receiving checkout."""

import json
import re

from checkpoint import VERSION, finish, issue
from context_builder import InvalidProfile, identifier, mapping, read_json


MAX_MANIFEST_BYTES = 256 * 1024


def make_manifest(report, sender, recipient):
    sender = identifier(sender, "sender")
    recipient = identifier(recipient, "recipient")
    if sender == recipient or ("owner" in report and sender != report["owner"]):
        issue(report, "roles", "Sender must be the recorded owner and the recipient must be distinct.", blocked=True)
        finish(report)

    state = report["state"]
    manifest = {
        "kind": "research-handoff", "schema_version": VERSION, "state": state,
        "revision": report["revision"], "task_id": report["requested_task"],
        "sender": sender, "recipient": recipient, "recipient_access": "UNVERIFIED",
    }
    if state != "COMPLETE":
        manifest["issues"] = report["issues"]
        manifest["next_action"] = report["next_action"]
        return manifest

    for key in ("project", "milestone_id", "profile", "checkpoint", "requirement_ids", "gate_ids",
                "review_requirement", "review_state"):
        manifest[key] = report[key]
    manifest.update(
        artifacts=sorted((row for row in report["artifacts"] if row["required"]), key=lambda row: row["id"]),
        producer_changes=sorted((row for row in report["producer_changes"] if row["required"]),
                                key=lambda row: row["path"]),
        next_action={"source": "checkpoint", "pointer": report["next_action_pointer"]},
    )
    return manifest


def markdown(manifest):
    document = json.dumps(manifest, ensure_ascii=True, indent=2, sort_keys=True)
    return (
        "# Research handoff\n\n"
        "Verify this manifest in the receiving checkout. Use the recorded next action from the pinned checkpoint "
        "after resolving the reported issues and confirming authorization.\n\n"
        f"```json research-handoff\n{document}\n```"
    )


def read_manifest(stream):
    contents = stream.read(MAX_MANIFEST_BYTES + 1)
    if len(contents) > MAX_MANIFEST_BYTES:
        raise InvalidProfile("handoff exceeds the manifest byte limit")
    if contents.lstrip().startswith(b"# Research handoff"):
        match = re.search(rb"(?m)^```json research-handoff\r?\n([\s\S]*?)^```[ \t\r\n]*\Z", contents)
        if not match:
            raise InvalidProfile("expected a research-handoff JSON block")
        contents = match[1]
    manifest = mapping(read_json(contents), "handoff manifest")
    version = manifest.get("schema_version")
    if manifest.get("kind") != "research-handoff" or not isinstance(version, str) or not re.fullmatch(r"1\.[0-9]+", version):
        raise InvalidProfile("unsupported handoff manifest kind or schema_version")
    return manifest


def receive(report, manifest, recipient):
    recipient = identifier(recipient, "recipient")
    result = {
        "kind": "handoff-receipt", "schema_version": VERSION, "state": "BLOCKED",
        "revision": report["revision"], "task_id": report["requested_task"],
        "recipient": recipient, "recipient_access": "UNVERIFIED",
    }
    if (manifest.get("revision") != result["revision"] or manifest.get("task_id") != result["task_id"]
            or manifest.get("recipient") != recipient):
        result["issues"] = [{"field": "handoff", "status": "BLOCKED",
                             "reason": "Manifest disagrees with the agreed revision, task, or recipient."}]
        return result
    if manifest.get("state") != "COMPLETE":
        result["issues"] = [{"field": "handoff.state", "status": "BLOCKED",
                             "reason": "The producer has not prepared a complete handoff."}]
        return result
    expected = make_manifest(report, manifest.get("sender"), recipient)
    if expected["state"] != "COMPLETE":
        result["issues"] = expected["issues"]
        return result
    fields = sorted(
        field for field in expected
        if field != "schema_version"
        and json.dumps(manifest.get(field), sort_keys=True) != json.dumps(expected[field], sort_keys=True)
    )
    if fields:
        result["issues"] = [{"field": field, "status": "BLOCKED",
                             "reason": "Manifest does not match the pinned records verified in this checkout."}
                            for field in fields]
        return result
    result.update(state="COMPLETE", recipient_access="VERIFIED_IN_THIS_CHECKOUT", issues=[],
                  project=expected["project"], sender=expected["sender"],
                  checkpoint=expected["checkpoint"], next_action=expected["next_action"],
                  review_requirement=expected["review_requirement"], review_state=expected["review_state"],
                  artifacts=expected["artifacts"],
                  producer_changes=expected["producer_changes"])
    return result
