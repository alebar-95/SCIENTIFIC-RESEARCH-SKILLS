"""Exercise continuity with synthetic records and independent local checkouts."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/research-core/scripts/research_core.py"
PROFILE = "research-context.json"
CANONICAL = "status.json"
ARTIFACT = "evidence/result.txt"
ARTIFACT_BYTES = b"synthetic evidence\n"
TASK = "T1"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def checkpoint_record(base):
    return {
        "schema_version": "1.0", "project": "fixture", "task_id": TASK, "milestone_id": "M1",
        "requirement_ids": ["R1"], "objective": "Review the evidence", "scope": "Synthetic fixture",
        "environment": "Python and Git", "owner": "producer",
        "claimed_paths": ["work", {"path": "independent", "owner": "reviewer"}],
        "git": {"head": base, "base": base, "branch": "main", "changes": []},
        "gates": [{"id": "G1", "criterion": "Reproduce a result", "outcome": "pending"}],
        "claims": [{"id": "CL1", "claim_type": "estimate", "verification_state": "unknown",
                    "criterion_outcome": "pending", "local_label": "LOCAL_ESTIMATE"}],
        "tests": [{"id": "TEST1", "outcome": "previous failure retained"}],
        "decisions": [], "assumptions": [], "errors": ["synthetic prior failure"],
        "counterexamples": [], "approvals": [], "blockers": [],
        "commands": ["EXAMPLE_COMMAND_NOT_FOR_TRANSFER"],
        "next_action": "Read the targeted test output",
        "review_state": "pending", "review_requirement": "independent",
        "artifacts": [{"id": "A1", "path": ARTIFACT, "sha256": digest(ARTIFACT_BYTES)}],
    }


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], stderr=subprocess.PIPE, timeout=30)


def commit(repo, message, *extra):
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgSign=false", "commit", "-qm", message, *extra)
    return git(repo, "rev-parse", "HEAD").decode("ascii").strip()


class CheckpointHandoffTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name).resolve()
        self.root = self.directory / "producer"
        self.root.mkdir()
        git(self.root, "init", "--quiet", "-b", "main")
        git(self.root, "config", "core.autocrlf", "false")
        git(self.root, "config", "gc.auto", "0")
        self.write(ARTIFACT, ARTIFACT_BYTES)
        self.write("work/plan.md", b"Original plan\n")
        self.write("independent/notes.md", b"Independent material\n")
        git(self.root, "add", "--all")
        self.base = commit(self.root, "Base")
        self.record = checkpoint_record(self.base)
        self.profile = {
            "schema_version": "1.0", "project": "fixture",
            "tasks": {TASK: {
                "milestone": "M1", "owner": "producer",
                "sources": [{"id": "state", "level": "L1", "path": CANONICAL, "anchor": "/records/T1", "required": True}],
                "checkpoint": {"source_id": "state"},
            }},
        }

    def write(self, path, contents):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(contents)

    def publish(self, canonical=None):
        path = self.profile["tasks"][TASK]["sources"][0]["path"]
        self.write(path, json.dumps({"records": {TASK: self.record}}).encode() if canonical is None else canonical)
        self.write(PROFILE, json.dumps(self.profile).encode())
        git(self.root, "add", "--", path, PROFILE)
        return commit(self.root, "Checkpoint for review")

    def invoke(self, revision, *command, checkout=None, data=None, code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), *command,
             "--project-root", str(checkout or self.root), "--revision", revision, "--task", TASK],
            cwd=self.directory, input=data, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, code, result.stderr.decode(errors="replace") + result.stdout.decode())
        return result

    def report(self, revision, *command, **kwargs):
        return json.loads(self.invoke(revision, *command, **kwargs).stdout)

    def build(self, revision, *args, **kwargs):
        return self.invoke(revision, "handoff", "build", "--sender", "producer", "--recipient", "reviewer",
                           *args, **kwargs).stdout

    def receive(self, revision, manifest, **kwargs):
        return self.report(revision, "handoff", "verify", "--recipient", "reviewer", data=manifest, **kwargs)

    def test_reads_pinned_checkpoint_preserving_prior_failure_and_source(self):
        revision = self.publish()
        original = (self.root / CANONICAL).read_bytes()
        self.write("unrelated.txt", b"Untouched by the validator\n")
        report = self.report(revision, "checkpoint")
        self.assertEqual(report["state"], "COMPLETE")
        self.assertEqual(report["checkpoint"]["sha256"], digest(original))
        self.assertEqual(report["artifacts"][0]["status"], "VERIFIED")
        self.assertEqual(report["worktree"], {"head": revision, "changes": []})
        self.assertEqual((self.root / CANONICAL).read_bytes(), original)
        self.assertEqual(git(self.root, "status", "--porcelain").strip(), b"?? unrelated.txt")

    def test_accepts_legacy_json_field_pointers_and_additive_fields(self):
        self.record["resume"] = {"step/first": self.record.pop("next_action")}
        self.record["future_extension"] = {"keep": "unchanged"}
        del self.record["schema_version"]
        mapping = {key: f"/{key}" for key in self.record if key != "resume"}
        mapping["next_action"] = "/resume/step~1first"
        self.profile["tasks"][TASK]["checkpoint"]["fields"] = mapping
        revision = self.publish()
        original = (self.root / CANONICAL).read_bytes()
        manifest = self.build(revision)
        self.assertEqual(json.loads(manifest)["next_action"]["pointer"], "/resume/step~1first")
        self.assertEqual(self.receive(revision, manifest)["state"], "COMPLETE")
        self.assertEqual((self.root / CANONICAL).read_bytes(), original)

    def markdown_source(self, path="CURRENT_STATE.md", anchor="T1"):
        self.profile["tasks"][TASK]["sources"][0].update(path=path, anchor=anchor)

    def test_markdown_record_is_selected_by_heading_and_marked_block(self):
        self.markdown_source()
        record = json.dumps(self.record).encode()
        revision = self.publish(b"# State\n\n## T1\n\n```json\n{}\n```\n\n"
                                b"```json research-checkpoint\n" + record +
                                b"\n```\n\n## Unrelated\n\n```json research-checkpoint\n{}\n```\n")
        report = self.report(revision, "checkpoint")
        self.assertEqual(report["checkpoint"]["anchor"], "T1")
        self.assertEqual(report["state"], "COMPLETE")

    def test_freeform_legacy_markdown_has_pinned_locator_and_manual_fallback(self):
        self.markdown_source(path="checkpoint.md", anchor=None)
        legacy = (ROOT / "tests/fixtures/lux-p/checkpoint.md").read_bytes()
        revision = self.publish(legacy)
        report = self.report(revision, "checkpoint", code=2)
        self.assertEqual(report["state"], "INCOMPLETE")
        self.assertEqual(report["checkpoint"]["sha256"], digest(legacy))
        self.assertIn("manually", report["next_action"])

    def test_reports_missing_fields_and_rejects_an_incompatible_major(self):
        del self.record["environment"]
        revision = self.publish()
        report = self.report(revision, "checkpoint", code=2)
        self.assertIn("environment", [issue["field"] for issue in report["issues"]])
        self.record["schema_version"] = "2.0"
        self.assertIn(b"schema_version", self.invoke(self.publish(), "checkpoint", code=1).stderr)

    def test_report_blocks_wrong_checkout_and_scoped_history_divergence(self):
        revision = self.publish()
        self.write("work/plan.md", b"Changed after the recorded HEAD\n")
        git(self.root, "add", "--", "work")
        advanced = commit(self.root, "Unrecorded work")
        stale = self.report(revision, "checkpoint", code=2)
        self.assertIn("git.checkout", [issue["field"] for issue in stale["issues"]])
        unrecorded = self.report(advanced, "checkpoint", code=2)
        self.assertIn("git.head", [issue["field"] for issue in unrecorded["issues"]])

    def test_report_blocks_unrelated_recorded_head(self):
        self.record["git"]["head"] = "1" * 40
        report = self.report(self.publish(), "checkpoint", code=2)
        self.assertEqual(report["state"], "BLOCKED")
        self.assertIn("git", [issue["field"] for issue in report["issues"]])

    def test_scoped_status_reports_staged_unstaged_and_other_owner_untracked(self):
        revision = self.publish()
        self.write("work/plan.md", b"Staged\n")
        git(self.root, "add", "--", "work")
        self.write("work/plan.md", b"Unstaged after staging\n")
        self.write("independent/private.md", b"Untracked by producer\n")
        before = git(self.root, "status", "--porcelain")
        report = self.report(revision, "checkpoint", code=2)
        changes = {row["path"]: row["states"] for row in report["worktree"]["changes"]}
        self.assertEqual(changes, {"work/plan.md": ["staged", "unstaged"], "independent/private.md": ["untracked"]})
        self.assertTrue(any("another owner" in row["reason"] for row in report["issues"]))
        self.assertEqual(git(self.root, "status", "--porcelain"), before)

    def test_disclosed_producer_change_with_shared_digest_can_be_resumed(self):
        data = b"Changed and approved in shared commit\n"
        self.write("work/plan.md", data)
        git(self.root, "add", "--", "work")
        self.record["git"]["changes"] = [{"path": "work/plan.md", "owner": "producer",
                                          "states": ["staged"], "sha256": digest(data)}]
        revision = self.publish()
        receipt = self.receive(revision, self.build(revision))
        self.assertEqual(receipt["producer_changes"][0]["status"], "VERIFIED")

    def test_producer_only_evidence_blocks_even_if_file_exists_locally(self):
        path = "private/local.txt"
        data = b"Exists only on the producing host\n"
        self.write(path, data)
        self.record["artifacts"][0].update(path=path, sha256=digest(data))
        revision = self.publish()
        report = self.report(revision, "checkpoint", code=2)
        self.assertEqual(report["artifacts"][0]["status"], "UNAVAILABLE")
        manifest = self.build(revision, code=2)
        self.assertNotIn(path.encode(), manifest)
        self.assertEqual(self.receive(revision, manifest, code=2)["recipient_access"], "UNVERIFIED")

    def test_changed_digest_or_unsafe_locator_refuses_handoff(self):
        self.record["artifacts"][0]["sha256"] = "0" * 64
        report = self.report(self.publish(), "checkpoint", code=2)
        self.assertEqual(report["artifacts"][0]["status"], "MISMATCH")
        self.record["artifacts"][0]["path"] = "../outside.txt"
        report = self.report(self.publish(), "checkpoint", code=2)
        self.assertEqual(report["artifacts"], [])
        self.assertIn("artifacts[0]", [issue["field"] for issue in report["issues"]])

    def test_handoff_receipt_from_a_separate_checkout_and_markdown(self):
        revision = self.publish()
        checkout = self.directory / "recipient"
        git(self.root, "clone", "--quiet", "--no-local", "-c", "core.autocrlf=false", str(self.root), str(checkout))
        manifest = self.build(revision, "--format", "markdown")
        self.assertIn(b'"recipient_access": "UNVERIFIED"', manifest)
        self.assertNotIn(b"EXAMPLE_COMMAND_NOT_FOR_TRANSFER", manifest)
        self.assertNotIn(b"synthetic prior failure", manifest)
        receipt = self.receive(revision, manifest, checkout=checkout)
        self.assertEqual(receipt["recipient_access"], "VERIFIED_IN_THIS_CHECKOUT")
        self.assertEqual(receipt["revision"], revision)
        # An editor or a shell append may leave blank lines after the closing fence.
        padded = self.receive(revision, manifest + b"\n\n  \r\n", checkout=checkout)
        self.assertEqual(padded["recipient_access"], "VERIFIED_IN_THIS_CHECKOUT")
        self.assertEqual(receipt["review_state"], "pending")
        self.assertEqual(receipt["next_action"]["pointer"], "/next_action")
        self.assertEqual(git(checkout, "status", "--porcelain"), b"")

        git(checkout, "checkout", "--detach", self.base)
        self.assertEqual(self.receive(revision, manifest, checkout=checkout, code=2)["state"], "BLOCKED")

    def test_receipt_requires_artifact_object_in_the_receiving_store(self):
        revision = self.publish()
        manifest = self.build(revision)
        checkout = self.directory / "without-object"
        git(self.root, "clone", "--quiet", "--no-hardlinks", "-c", "core.autocrlf=false", str(self.root), str(checkout))
        oid = git(checkout, "rev-parse", f"{revision}:{ARTIFACT}").decode("ascii").strip()
        (checkout / ".git" / "objects" / oid[:2] / oid[2:]).unlink()
        receipt = self.receive(revision, manifest, checkout=checkout, code=2)
        self.assertEqual(receipt["recipient_access"], "UNVERIFIED")
        self.assertTrue(any("Required artifact" in row["reason"] for row in receipt["issues"]))

    def test_manifest_digest_or_recipient_tampering_is_rejected(self):
        revision = self.publish()
        manifest = json.loads(self.build(revision))
        manifest["checkpoint"]["sha256"] = "0" * 64
        result = self.receive(revision, json.dumps(manifest).encode(), code=2)
        self.assertEqual(result["issues"][0]["field"], "checkpoint")
        manifest["recipient"] = "other"
        result = self.receive(revision, json.dumps(manifest).encode(), code=2)
        self.assertEqual(result["issues"][0]["field"], "handoff")

    def test_wrong_sender_and_checkpoint_model_id_are_rejected(self):
        revision = self.publish()
        result = self.report(revision, "handoff", "build", "--sender", "intruder", "--recipient", "reviewer", code=2)
        self.assertIn("roles", [issue["field"] for issue in result["issues"]])
        self.record["agent"] = {"observed": {"model_id": "SYNTHETIC_PROHIBITED_ID"}}
        result = self.invoke(self.publish(), "checkpoint", code=2)
        self.assertNotIn(b"SYNTHETIC_PROHIBITED_ID", result.stdout + result.stderr)
        self.assertIn("agent", [issue["field"] for issue in json.loads(result.stdout)["issues"]])
