"""Pinned WBS, evidence, dashboard and assignment fixtures for RC2-06."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_checkpoint_handoff import checkpoint_record, commit, digest, git
from test_evidence_reuse import RESULT, RESULT_BYTES, fixture_evidence, fixture_request


ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "skills/research-core/scripts/research_core.py"
CRITERION = {"maximum": {"value": "0.01", "unit": "K"}}
SOURCE = "src/model.txt"
SOURCE_BYTES = b"synthetic component\n"
GOAL = {
    "objective": "Evaluate a synthetic interface.", "scope": "A virtual demonstrator.",
    "baseline": "Synthetic baseline at revision zero.", "assumptions": "Declared fixed boundary.",
    "limits": "Laboratory qualification remains pending.", "resources": "Local synthetic fixtures.",
    "kpis": [{"metric": "Residual", "unit": "K", "target": "0.01"}],
}


def fixture_milestone(title, phase="M5", deliverable_kind="software", **extra):
    return {
        "title": title, "phase": phase, "deliverable_kind": deliverable_kind,
        "deliverable": "Pinned fixture.", "definition_of_done": "Recorded check and signed decision.",
        "budget": "One bounded fixture run.", "stop_rule": "Suspend on unavailable inputs.",
        "requirement_ids": ["R1"], **extra,
    }


def fixture_roadmap():
    return {
        "schema_version": "1.0", "vision": copy.deepcopy(GOAL), "demonstrator": copy.deepcopy(GOAL),
        "requirements": {"R1": {"statement": "Verify the interface residual.", "level": "interface"}},
        "milestones": {"M-component": fixture_milestone("Component verification")},
        "work_packages": {"WP-component": {"title": "Synthetic component", "milestone_id": "M-component",
                                           "deliverable": "Versioned component fixture."}},
        "gates": {"G-component": {"milestone_id": "M-component", "criteria": [
            {"id": "G1", "definition": copy.deepcopy(CRITERION), "requirement_ids": ["R1"]},
        ]}},
    }


def fixture_task(base, *, milestone="M-component", package="WP-component", **options):
    return {
        "owner": "codex", "state": "approved", "milestone": milestone,
        "planning": {
            "work_package_id": package, "deliverable": "Scoped interface notes.",
            "definition_of_done": "Review the pinned notes.", "requirement_ids": ["R1"],
            "class": "T2", "reviewer": "reviewer", "claimed_paths": [SOURCE],
            "git": {"branch": "codex/synthetic", "head": base, "base": base},
            **options,
        },
    }


def map_roadmap(profile):
    profile["roadmap"] = {"source_id": "roadmap"}
    profile.setdefault("sources", []).append({"id": "roadmap", "level": "L0", "path": "roadmap.json"})


class RoadmapRouterTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name).resolve()
        self.root = self.folder / "project"
        self.root.mkdir()
        git(self.root, "init", "--quiet", "-b", "main")
        git(self.root, "config", "core.autocrlf", "false")
        self.write(SOURCE, SOURCE_BYTES)
        self.write(RESULT, RESULT_BYTES)
        git(self.root, "add", "--all")
        self.base = commit(self.root, "Synthetic scoped inputs")
        self.doc = fixture_roadmap()
        self.doc["milestones"]["M-integrate"] = fixture_milestone(
            "Virtual integration", "M6", "virtual", dependencies=[{"kind": "milestone", "id": "M-component"}],
        )
        self.doc["work_packages"]["WP-integrate"] = {
            "title": "Integrate synthetic fixtures", "milestone_id": "M-integrate", "deliverable": "Integrated fixture.",
        }
        self.doc["gates"]["G-integrate"] = {"milestone_id": "M-integrate", "criteria": [
            {"id": "G2", "definition": {"method": "synthetic integration"}, "requirement_ids": ["R1"]},
        ]}
        service = fixture_task(self.base, requirement_ids=[], contribution={
            "kind": "service", "statement": "Make the interface trace available to the reviewer.",
        })
        self.profile = {
            "schema_version": "1.0", "project": "fixture",
            "tasks": {"T-service": service,
                      "T-integrate": fixture_task(self.base, milestone="M-integrate", package="WP-integrate")},
        }
        map_roadmap(self.profile)

    def write(self, name, data):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def publish(self, document=None):
        self.write("roadmap.json", json.dumps(self.doc if document is None else document).encode("utf-8"))
        self.write("research-context.json", json.dumps(self.profile).encode("utf-8"))
        git(self.root, "add", "--all")
        return commit(self.root, "Synthetic roadmap state", "--allow-empty")

    def cli(self, revision, verb, *args, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(ENTRY), verb, "--project-root", str(self.root),
             "--revision", revision, *args], cwd=self.folder, capture_output=True, timeout=60,
        )
        self.assertEqual(result.returncode, exit_code,
                         result.stderr.decode(errors="replace") + result.stdout.decode())
        return result

    def roadmap(self, revision=None, *args, exit_code=2):
        return json.loads(self.cli(revision or self.publish(), "roadmap", *args, exit_code=exit_code).stdout)

    def route(self, revision, *args, exit_code=0):
        return json.loads(self.cli(revision, "route", "--task", "T-service", *args, exit_code=exit_code).stdout)

    def with_evidence(self):
        proof_task = fixture_task(self.base)
        proof_task.update(
            state="closed",
            sources=[{"id": "records", "level": "L2", "path": "evidence.json"},
                     {"id": "report", "level": "L2", "path": "verify.json"}],
            evidence={"source_id": "records"},
            verification={"budget_seconds": 30, "checks": [
                {"id": "V1", "command_id": "check", "applicable": True, "criterion_id": "G1", "requirement_id": "R1"},
            ]},
        )
        self.profile["tasks"]["T-proof"] = proof_task
        self.profile["commands"] = {"check": {"argv": ["python", "-B", "fixture.py"], "timeout_seconds": 10}}
        claim = fixture_evidence(fixture_request(), {"target": "fixture", "execution_sha256": "a" * 64}, self.base)
        claim.update(task_id="T-proof", run=None)
        negative = copy.deepcopy(claim)
        negative.update(id="negative", local_label="REFUTED", claim_type="hypothesis")
        negative["checks"][0]["outcome"] = "fail"
        self.write("evidence.json", json.dumps({"schema_version": "1.0", "records": [claim, negative]}).encode())
        self.write("verify.json", json.dumps({
            "schema_version": "1.0", "kind": "research-verification", "state": "PASS",
            "task_id": "T-proof", "revision": self.base, "checks": [
                {"id": "V1", "criterion_id": "G1", "outcome": "PASS", "evidence_origin": "executed_now"},
            ],
        }).encode())
        criterion = self.doc["gates"]["G-component"]["criteria"][0]
        criterion["tests"] = [{"task_id": "T-proof", "check_id": "V1", "report_source_id": "report"}]
        criterion["evidence"] = [{"task_id": "T-proof", "id": "E1"},
                                 {"task_id": "T-proof", "id": "negative", "role": "counterexample"}]

    def test_trace_keeps_pass_counterexample_and_human_decision_independent(self):
        self.with_evidence()
        report = self.roadmap()
        gate = report["gates"][0]
        self.assertEqual(gate["proof_state"], "CURRENT")
        self.assertIsNone(gate["decision"])
        criterion, = gate["criteria"]
        self.assertEqual(criterion["tests"][0]["outcome"], "PASS")
        self.assertEqual(criterion["tests"][0]["revision"], self.base)
        self.assertEqual([row["state"] for row in criterion["evidence"]], ["CURRENT", "COUNTEREXAMPLE"])
        self.assertEqual(criterion["evidence"][1]["outcome"], "fail")
        self.assertEqual(report["trace"]["R1"]["criteria"],
                         [{"gate_id": "G-component", "criterion_id": "G1"}, {"gate_id": "G-integrate", "criterion_id": "G2"}])
        self.assertEqual(report["next_candidates"], ["T-service"])
        self.assertIn({"kind": "gate", "id": "G-component"}, report["priority_chain"])
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")

    def test_criterion_change_preserves_go_and_reopens_dependent_work(self):
        self.with_evidence()
        signature = self.roadmap()["gates"][0]["criteria_sha256"]
        gate = self.doc["gates"]["G-component"]
        gate["decision"] = {"state": "GO", "by": "lead", "reason": "Synthetic review recorded.", "criteria_sha256": signature}
        self.assertIn("T-integrate", self.roadmap()["next_candidates"])
        gate["criteria"][0]["definition"]["maximum"]["value"] = "0.001"
        report = self.roadmap()
        self.assertEqual(report["gates"][0]["decision"], gate["decision"])
        self.assertEqual(report["gates"][0]["criteria"][0]["evidence"][0]["state"], "STALE_CRITERION")
        self.assertNotIn("T-integrate", report["next_candidates"])
        self.assertIn("decision_stale", {issue["code"] for issue in report["issues"]})

    def test_conditional_go_has_a_bounded_scope(self):
        signature = self.roadmap()["gates"][0]["criteria_sha256"]
        self.doc["gates"]["G-component"]["decision"] = {
            "state": "CONDITIONAL_GO", "by": "lead", "reason": "Permit the synthetic integration trial.",
            "criteria_sha256": signature, "allowed_tasks": ["T-integrate"],
            "conditions": "Keep the work virtual.", "risk": "Scope of residual unknown.",
            "owner": "codex", "review_event": "Independent replay.",
        }
        self.profile["tasks"]["T-other"] = copy.deepcopy(self.profile["tasks"]["T-integrate"])
        report = self.roadmap()
        self.assertEqual(report["gates"][0]["proof_state"], "PENDING")
        self.assertIn("T-integrate", report["next_candidates"])
        self.assertNotIn("T-other", report["next_candidates"])

    def test_missing_dependency_cycle_duplicate_and_backlog(self):
        task = self.profile["tasks"]["T-service"]
        self.profile["tasks"]["T-unknown"] = dict(copy.deepcopy(task), dependencies=["T-missing"])
        self.profile["tasks"]["T-peer"] = dict(copy.deepcopy(task), dependencies=["T-service"])
        task["dependencies"] = ["T-peer"]
        idea = copy.deepcopy(task)
        idea.update(state="proposed", dependencies=[])
        idea["planning"].update(hypothesis="Compare a rival interface.", risk="Distraction from integration.",
                                activation_condition="The owner opens a new gate.", deferral_reason="Current WBS is fixed.")
        self.profile["tasks"]["T-idea"] = idea
        orphan = copy.deepcopy(task)
        orphan["planning"].pop("contribution")
        self.profile["tasks"]["T-orphan"] = orphan
        report = self.roadmap()
        self.assertTrue({"dependency_cycle", "unknown_dependency", "missing_contribution"}
                        <= {entry["code"] for entry in report["issues"]})
        self.assertEqual(report["next_candidates"], [])
        backlog = next(row for row in report["tasks"] if row["id"] == "T-idea")
        self.assertEqual(backlog["readiness"], "BACKLOG")
        self.assertEqual(backlog["backlog"]["activation_condition"], idea["planning"]["activation_condition"])
        self.doc["requirements"] = [{"id": "R1", **self.doc["requirements"]["R1"]}] * 2
        result = self.cli(self.publish(), "roadmap", exit_code=1)
        self.assertIn(b"duplicate or inconsistent requirement", result.stderr)

    def test_maturity_and_stop_rule_block_work_as_recorded(self):
        milestone = self.doc["milestones"]["M-component"]
        milestone.update(phase="M9", deliverable_kind="physical")
        self.assertNotIn("T-service", self.roadmap()["next_candidates"])
        milestone["physical_authorization"] = {"by": "lead", "record": "Synthetic authorization fixture."}
        self.assertIn("T-service", self.roadmap()["next_candidates"])
        milestone["stop_reached"] = True
        self.assertNotIn("T-service", self.roadmap()["next_candidates"])

    def test_mapped_legacy_dashboard_preserves_keys_types_and_blob(self):
        status = {
            "project": "SOLARIS", "revision": "S-example", "as_of": "2026-01-01", "phase": "feasibility",
            "areas": {"CORE": "in_progress"}, "next_milestone": "fixture", "physical_prototype": False,
            "model_id": "SYNTHETIC_PROHIBITED_ID",
        }
        raw = (json.dumps(status, indent=4) + "\n").encode()
        self.write("status.json", raw)
        self.profile["sources"].append({"id": "status", "level": "L0", "path": "status.json"})
        self.profile["roadmap"]["dashboard"] = {"source_id": "status", "fields": list(status)}
        self.profile["roadmap"]["fields"] = {name: f"/local/{name}" for name in self.doc}
        revision = self.publish({"local": self.doc})
        report = self.roadmap(revision, "--dashboard")
        dashboard = report["dashboard"]["status"]
        self.assertEqual(dashboard, {key: value for key, value in status.items() if key != "model_id"})
        self.assertIs(dashboard["physical_prototype"], False)
        self.assertIsInstance(dashboard["areas"]["CORE"], str)
        self.assertEqual((self.root / "status.json").read_bytes(), raw)
        self.assertNotIn("SYNTHETIC_PROHIBITED_ID", json.dumps(report))

    def test_markdown_uses_the_canonical_tasks_without_a_second_plan(self):
        canonical = self.profile["tasks"]["T-service"]
        self.doc["tasks"] = {"T-service": copy.deepcopy(canonical)}
        canonical["planning"] = {"reviewer": "reviewer", "class": "T2"}
        self.profile["sources"][0].update(path="ROADMAP.md", anchor="Approved plan")
        payload = json.dumps(self.doc)
        document = f"# Approved plan\n\n```json research-roadmap\n{payload}\n```\n\n# Other notes\n"
        self.write("ROADMAP.md", document.encode())
        report = self.roadmap()
        self.assertIn("T-service", report["next_candidates"])
        self.assertEqual(report["source"]["anchor"], "Approved plan")
        self.assertFalse(any(issue["code"] == "ambiguous_task" for issue in report["issues"]))
        canonical["planning"]["deliverable"] = "Conflicting independent plan."
        conflicting = self.roadmap()
        self.assertNotIn("T-service", conflicting["next_candidates"])
        self.assertTrue(any(issue["code"] == "ambiguous_task" for issue in conflicting["issues"]))

    def test_selective_route_respects_quota_and_preserves_independent_review(self):
        self.with_evidence()
        (self.root / "verify.json").unlink()
        task = self.profile["tasks"]["T-service"]
        plan = task["planning"]
        plan.update({"class": "T3", "owner_candidates": ["claude"]})
        stored = checkpoint_record(self.base)
        stored.update(task_id="T-service", milestone_id="M-component", project="fixture",
                      owner="codex", claimed_paths=plan["claimed_paths"], git=plan["git"])
        task["checkpoint"] = {"source_id": "checkpoint"}
        task["sources"] = [{"id": "checkpoint", "level": "L1", "path": "checkpoint.json"}]
        self.write("checkpoint.json", json.dumps(stored).encode())
        self.profile["model_policy"] = {"capability_key": "model_tier", "allow_model_id": False}
        self.profile["routing"] = {"agents": {
            agent: {"model_id": "SYNTHETIC_PROHIBITED_ID", "model_tier": "advanced", "reasoning_effort": "extra_high",
                    "quota": {"state": state, "observed_at": "2026-01-01T00:00:00Z", "window": "weekly"}}
            for agent, state in (("codex", "exhausted"), ("claude", "available"))
        }}
        revision = self.publish()
        report = self.route(revision)
        self.assertEqual((report["owner"], report["proposed_owner"], report["reviewer"]), ("codex", "claude", "reviewer"))
        self.assertTrue(report["ownership_change"])
        self.assertTrue(report["independent_review"])
        self.assertEqual(report["recommended"], {"model_tier": "advanced", "reasoning_effort": "extra_high"})
        self.assertEqual(report["observed"]["current"]["quota"]["state"], "exhausted")
        self.assertNotIn("SYNTHETIC_PROHIBITED_ID", json.dumps(report))
        self.assertEqual(report["checkpoint"]["path"], "checkpoint.json")
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")

    def test_route_accepts_the_checkpoint_commit_and_verified_producer_changes(self):
        task = self.profile["tasks"]["T-service"]
        plan = task["planning"]
        plan["claimed_paths"] = [SOURCE, "tasks/T-service.json"]
        # The producer commits its change together with the checkpoint, after the recorded HEAD.
        self.write(SOURCE, b"producer change\n")
        stored = checkpoint_record(self.base)
        stored.update(task_id="T-service", milestone_id="M-component", project="fixture", owner="codex",
                      claimed_paths=plan["claimed_paths"], git=dict(plan["git"], changes=[{
                          "path": SOURCE, "owner": "codex", "states": ["unstaged"],
                          "sha256": digest(b"producer change\n")}]))
        task["checkpoint"] = {"source_id": "checkpoint"}
        task["sources"] = [{"id": "checkpoint", "level": "L1", "path": "tasks/T-service.json"}]
        self.write("tasks/T-service.json", json.dumps(stored).encode())
        report = self.route(self.publish())
        self.assertEqual(report["state"], "COMPLETE", report["issues"])
        # Without the declared producer change, the same scoped change still blocks the assignment.
        stored["git"]["changes"] = []
        self.write("tasks/T-service.json", json.dumps(stored).encode())
        report = self.route(self.publish(), exit_code=2)
        self.assertIn("A claimed path changed after the recorded task HEAD.", report["issues"])

    def test_scope_review_and_advanced_branch_block_assignment(self):
        task = self.profile["tasks"]["T-service"]
        task["planning"].update({"class": "T4", "reviewer": "codex", "claimed_paths": ["src"]})
        peer = self.profile["tasks"]["T-peer"] = fixture_task(self.base, claimed_paths=["SRC/other.txt"])
        peer.update(state="in_progress", owner="claude")
        revision = self.publish()
        advanced = commit(self.root, "Concurrent branch change", "--allow-empty")
        git(self.root, "branch", "codex/synthetic", advanced)
        git(self.root, "switch", "--detach", revision)
        self.write(SOURCE, b"local modification\n")
        report = self.route(revision, exit_code=2)
        self.assertEqual(report["conflicts"][0]["owner"], "claude")
        self.assertTrue(any("independent reviewer" in reason for reason in report["issues"]))
        self.assertTrue(any("branch tip differs" in reason for reason in report["issues"]))
        self.assertTrue(any("staged, unstaged or untracked" in reason for reason in report["issues"]))
        self.assertEqual(report["recommended"]["reasoning_effort"], "max")

    def test_scope_and_risk_class_recommendations(self):
        plan = self.profile["tasks"]["T-service"]["planning"]
        for task_class, effort in (("T0", None), ("T1", "medium"), ("T2", "high"),
                                   ("T3", "extra_high"), ("T4", "max")):
            with self.subTest(task_class=task_class):
                plan["class"] = task_class
                revision = self.publish()
                self.write("local-notes.txt", b"unrelated scope\n")
                report = self.route(revision)
                self.assertEqual(report["recommended"]["reasoning_effort"], effort)
                (self.root / "local-notes.txt").unlink()
