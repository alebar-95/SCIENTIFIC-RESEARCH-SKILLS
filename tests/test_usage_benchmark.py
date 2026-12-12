"""Synthetic cases for usage accounting and the frozen paired protocol."""

import copy
import csv
from fractions import Fraction
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_checkpoint_handoff import commit, git
from test_research_verify import SCRIPT, SCRIPT_BYTES, check, command, verify_profile

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "skills/research-core/scripts/research_core.py"
sys.path.insert(0, str(ENTRY.parent))
from usage_tracker import CONFIG_FIELDS, RUBRIC, V1_COLUMNS


BASELINE = "119a77045e194cbe8e49b3b43113b4303ccdf1f7"
CANDIDATE = "b" * 40
SECRET = "SYNTHETIC_PROHIBITED_ID"


def map_usage(profile):
    profile["usage"] = {"source_ids": ["usage"], "benchmark_source_id": "protocol"}
    for ident, path in (("usage", "usage.json"), ("protocol", "protocol.json")):
        profile.setdefault("sources", []).append({"id": ident, "level": "L2", "path": path})


def fixture_spec(ident="P1", *, task_id="T1", host="codex", surface="local", case_id="fixture-case", **extra):
    return {"id": ident, "task_id": task_id, "host": host, "surface": surface, "case_id": case_id, "repeat": 1,
            "first_arm": "A", "kind": "research", **extra}


def fixture_protocol(*pairs, mode="pilot"):
    return {
        "schema_version": "1.0", "id": "benchmark-fixture", "mode": mode,
        "approval": {"by": "fixture-owner", "record_id": "synthetic-approval"} if mode == "confirmatory" else None,
        "arms": {"A": BASELINE, "B": CANDIDATE}, "pairs": list(pairs), "min_clusters": 2, "resamples": 120,
        "seed": 41, "case_weights": {row["case_id"]: "1" for row in pairs if row["kind"] == "research"},
    }


def measured(metric, value, *, unit="s", source="fixture-trace", kind="fixture", window="run", **extra):
    row = dict(metric=metric, unit=unit, value=value, source={"kind": kind, "id": source}, window=window, **extra)
    if value is None:
        row["missing_reason"] = "unexposed"
    return row


def quality(score=5, **changes):
    return dict(rubric={key: max(0, min(2, score - 2 * index)) for index, key in enumerate(RUBRIC)},
                reviewers=["reviewer1", "reviewer2"], hard_failure=False, mandatory_met=True,
                record_id="synthetic-review", **changes)


def fixture_run(revision, ident, *, task_id="T1", host="codex", surface="local", **extra):
    return {
        "run_id": ident, "task_id": task_id, "host": host, "surface": surface, "revision": revision,
        "dataset": "synthetic", "outcome": "completed", "host_build": "fixture-build",
        "measurement_profile": "fixture-boundary", "purpose": "routine", "task_class": "T2",
        "observed": {"capability_tier": "advanced", "reasoning_effort": "high"},
        "configuration": {key: "c" * 64 for key in CONFIG_FIELDS},
        "observations": [], **extra,
    }


def pair_run(revision, protocol_revision, spec, arm, *, score=5, dataset="synthetic"):
    data = fixture_run(revision, f"{spec['id']}-{arm}", task_id=spec["task_id"], host=spec["host"],
                       surface=spec["surface"], dataset=dataset, protocol_version="benchmark-fixture",
                       author=f"author-{arm}", quality=quality(score))
    data["pair"] = {
        "pair_id": spec["id"], "case_id": spec["case_id"], "repeat": spec["repeat"], "arm": arm,
        "order": 1 if arm == spec["first_arm"] else 2, "skill_commit": BASELINE if arm == "A" else CANDIDATE,
        "protocol_revision": protocol_revision, "fixture_sha256": "d" * 64,
        "fresh_session": True, "workspace_reset": True,
        "attestation": {"by": "fixture-observer", "record_id": "synthetic-same-settings"},
    }
    return data


class UsageBenchmarkTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.folder = Path(directory.name).resolve()
        self.repo = self.folder / "project"
        self.repo.mkdir()
        git(self.repo, "init", "--quiet", "-b", "main")
        git(self.repo, "config", "core.autocrlf", "false")
        self.write("fixture.txt", b"inputs for a software test\n")
        git(self.repo, "add", "--all")
        self.base = commit(self.repo, "Frozen synthetic inputs")
        self.profile = {"schema_version": "1.0", "project": "fixture", "tasks": {"T1": {}}}
        map_usage(self.profile)

    def write(self, name, data):
        file = self.repo / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def publish(self, runs=None, plan=None):
        self.write("research-context.json", json.dumps(self.profile).encode())
        if runs is not None:
            self.write("usage.json", json.dumps({"schema_version": "1.0", "runs": runs}).encode())
        if plan is not None:
            self.write("protocol.json", json.dumps(plan).encode())
        git(self.repo, "add", "--all")
        return commit(self.repo, "Record fixture inputs", "--allow-empty")

    def call(self, revision, verb, *args, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(ENTRY), verb, "--project-root", str(self.repo),
             "--revision", revision, *args],
            cwd=self.folder, capture_output=True, timeout=40,
        )
        self.assertEqual(result.returncode, exit_code,
                         result.stderr.decode(errors="replace") + result.stdout.decode())
        return result.stdout

    def test_usage_deduplication_policy_and_explicit_missingness(self):
        self.profile["model_policy"] = {"capability_key": "model_tier", "allow_model_id": False}
        a = fixture_run(self.base, "run-a", observations=[
            measured("wall_seconds", "1.50"), measured("tool_calls", 0, unit="count"),
            measured("cached_input_tokens", None, unit="tokens"),
            measured("deliverables_accepted", 1, unit="count"),
        ])
        a["observed"]["model_id"] = SECRET
        a["configuration"]["model_id"] = SECRET
        duplicate = copy.deepcopy(a)
        duplicate["observed"]["model_id"] = "ANOTHER_SYNTHETIC_ID"
        b = fixture_run(self.base, "run-b", outcome="failed", observations=[
            measured("wall_seconds", "0.5"), measured("deliverables_accepted", 0, unit="count"),
        ])
        self.profile["sources"].append({"id": "repeat", "path": "repeat.json", "level": "L2"})
        self.profile["usage"]["source_ids"].append("repeat")
        self.write("repeat.json", json.dumps({"schema_version": "1.0", "runs": [duplicate]}).encode())
        revision = self.publish([a, b])
        output = self.call(revision, "usage")
        report = json.loads(output)
        self.assertNotIn(SECRET, output.decode())
        self.assertEqual([run["run_id"] for run in report["runs"]], ["run-a", "run-b"])
        self.assertEqual(len(report["runs"][0]["observations"]), 4)
        self.assertEqual(report["runs"][0]["observed"]["model_tier"], "advanced")
        self.assertEqual(report["runs"][1]["outcome"], "failed")
        metrics = report["coverage"][0]["metrics"]
        self.assertEqual(metrics["tool_calls"]["total_observed"], 0)
        self.assertEqual(metrics["cached_input_tokens"]["observed"], 0)
        self.assertEqual(metrics["cached_input_tokens"]["missing"], {"unexposed": 1, "unobserved": 1})
        self.assertEqual(metrics["wall_seconds"]["per_accepted_deliverable"], 2)
        exported = self.call(revision, "usage", "--format", "csv-v1").decode()
        rows = csv.DictReader(io.StringIO(exported))
        self.assertEqual(tuple(rows.fieldnames), V1_COLUMNS)
        first = next(rows)
        self.assertEqual((first["model"], first["tool_calls"], first["cached_input_tokens"]), ("NA", "0", "NA"))
        self.assertNotIn(SECRET, self.call(revision, "usage", "--format", "csv").decode())
        self.assertEqual(git(self.repo, "status", "--porcelain"), b"")

    def test_snapshot_windows_and_conflicting_or_ambiguous_measurements(self):
        run = fixture_run(self.base, "run-m", purpose="independent", observations=[
            measured("quota_remaining_pct", "13", unit="%", kind="manual", window="week-50",
                     observed_at="2026-01-01T10:00:00Z"),
            measured("context_occupancy_pct", "71.2", unit="%", window="checkpoint",
                     observed_at="2026-01-01T10:00:00Z"),
            measured("wall_seconds", "1", source="wall-a"), measured("wall_seconds", "2", source="wall-b"),
            measured("input_tokens", 4, unit="tokens"), measured("input_tokens", 7, unit="tokens"),
            measured("tool_calls", 2, unit="s"),
            measured("deliverables_accepted", 0, unit="count"),
        ])
        later = fixture_run(self.base, "run-z", outcome="blocked",
                            observations=[measured("deliverables_accepted", 0, unit="count")])
        revision = self.publish([run, {"run_id": "bad-row"}, later])
        result = json.loads(self.call(revision, "usage", exit_code=2))
        self.assertEqual(result["runs"][0]["purpose"], "independent")
        self.assertEqual(result["runs"][1]["outcome"], "blocked")
        self.assertEqual({row["window"] for row in result["runs"][0]["observations"]}, {"week-50", "checkpoint", "run"})
        group = result["coverage"][0]["metrics"]
        self.assertEqual(group["input_tokens"]["missing"], {"conflict": 1, "unobserved": 1})
        self.assertEqual(group["wall_seconds"]["missing"], {"ambiguous_source": 1, "unobserved": 1})
        self.assertIsNone(group["wall_seconds"]["per_accepted_deliverable"])
        self.assertEqual(result["coverage"][0]["accepted_deliverables"], 0)
        self.assertNotIn("quota_remaining_pct", group)
        self.assertEqual({issue["code"] for issue in result["issues"]},
                         {"invalid_run", "invalid_observation", "conflicting_observation"})

    def test_legacy_csv_import_keeps_na_and_redacts_historical_fields(self):
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=V1_COLUMNS, lineterminator="\n")
        writer.writeheader()
        row = dict.fromkeys(V1_COLUMNS, "NA")
        row.update(host="codex", surface="local", revision=self.base, case_id="handoff", repeat=1, arm="A",
                   wall_seconds="1.25", input_tokens=0, hard_failure="true", model=SECRET,
                   notes=SECRET, config_hash=SECRET)
        writer.writerow(row)
        self.profile["usage"]["source_ids"] = ["historical"]
        self.profile["sources"].append({"id": "historical", "path": "historical.csv", "level": "L2"})
        self.write("historical.csv", stream.getvalue().encode())
        revision = self.publish()
        exported = self.call(revision, "usage", "--format", "csv-v1").decode()
        self.assertNotIn(SECRET, exported)
        projected = next(csv.DictReader(io.StringIO(exported)))
        self.assertEqual((projected["wall_seconds"], projected["input_tokens"], projected["hard_failure"]),
                         ("1.25", "0", "true"))
        self.assertEqual((projected["model"], projected["config_hash"], projected["cached_input_tokens"]),
                         ("NA", "NA", "NA"))

    def test_observations_from_real_verification_manifest(self):
        self.profile = verify_profile([check()], {"pass": command()})
        map_usage(self.profile)
        self.profile["tasks"]["T1"]["sources"].append({"id": "manifest", "path": "verify.json", "level": "L2"})
        self.write(SCRIPT, SCRIPT_BYTES)
        measured_at = self.publish()
        report_dir = self.folder / "verify-results"
        self.call(measured_at, "verify", "--task", "T1", "--report-dir", str(report_dir))
        raw = (report_dir / "manifest.json").read_bytes()
        self.write("verify.json", raw)
        revision = self.publish([fixture_run(measured_at, "run-v", verification_source_id="manifest")])
        usage = json.loads(self.call(revision, "usage", "--task", "T1"))
        values = {row["metric"]: row["value"] for row in usage["runs"][0]["observations"]}
        self.assertEqual((values["checks_executed"], values["checks_reused"]), (1, 0))
        self.assertEqual(Fraction(values["verification_seconds"]), Fraction(json.loads(raw)["duration_ms"], 1000))
        self.assertNotIn("wall_seconds", values)

    def arm_runs(self, specs, protocol_revision, *, dataset="synthetic"):
        return [
            pair_run(self.base, protocol_revision, spec, arm, dataset=dataset)
            for spec in specs for arm in ("A", "B")
        ]

    def test_four_surface_fixture_keeps_missing_pairs_in_accounting(self):
        specs = [
            fixture_spec(f"P{index}", host=host, surface=surface) for index, (host, surface) in enumerate(
                ((host, surface) for host in ("codex", "claude-code") for surface in ("web", "local")), start=1,
            )
        ]
        control = fixture_spec("formatting", case_id="formatting", host="codex", surface="web",
                               kind="negative_control", first_arm="B")
        frozen = self.publish(plan=fixture_protocol(*specs, control))
        runs = self.arm_runs(specs, frozen)
        runs[-2]["outcome"] = "blocked"
        runs[-2]["quality"] = None
        runs.pop()
        runs.extend(dict(run, activation="not_triggered") for run in self.arm_runs([control], frozen))
        revision = self.publish(runs)
        result = json.loads(self.call(revision, "benchmark"))
        self.assertEqual(len(result["cohorts"]), 4)
        for cohort in result["cohorts"]:
            self.assertEqual(cohort["quality"]["state"], "HOLD")
            self.assertEqual(cohort["quality"]["eligible_pairs"], 1)
            self.assertEqual(cohort["costs"]["wall_seconds"]["use"], "descriptive")
        incomplete = next(row for row in result["cohorts"] if row["host"] == "claude-code" and row["surface"] == "local")
        self.assertEqual(incomplete["run_accounting"]["A"]["outcomes"], {"blocked": 1})
        self.assertEqual((incomplete["run_accounting"]["B"]["planned"], incomplete["run_accounting"]["B"]["recorded"]), (1, 0))
        controls = [row for cohort in result["cohorts"] for row in cohort["pairs"] if row["kind"] == "negative_control"]
        self.assertEqual(len(controls), 1)
        self.assertTrue(controls[0]["control_pass"])

    def test_quality_failure_precedes_cost(self):
        spec = fixture_spec()
        frozen = self.publish(plan=fixture_protocol(spec))
        a, b = self.arm_runs([spec], frozen)
        a["observations"] = [measured("wall_seconds", 5)]
        b["observations"] = [measured("wall_seconds", 2)]
        b["quality"]["hard_failure"] = True
        b["outcome"] = "failed"
        report = json.loads(self.call(self.publish([a, b]), "benchmark"))
        cohort, = report["cohorts"]
        self.assertEqual(cohort["quality"]["state"], "BLOCKING_FAILURE")
        self.assertEqual(cohort["costs"]["wall_seconds"]["deltas"][0]["delta"], -3)
        self.assertEqual(cohort["costs"]["wall_seconds"]["use"], "descriptive")
        self.assertIsNone(report["stage_gate_decision"])

    def test_preregistered_protocol_and_configuration_identity(self):
        spec = fixture_spec()
        plan = fixture_protocol(spec)
        revision = self.publish(plan=plan)
        a, b = self.arm_runs([spec], revision)
        b["pair"]["attestation"] = None
        plan["case_weights"][spec["case_id"]] = "2"
        report = json.loads(self.call(self.publish([a, b], plan), "benchmark"))
        row = report["cohorts"][0]["pairs"][0]
        self.assertEqual(set(row["pair_issues"]), {"configuration_unconfirmed", "protocol_not_frozen"})
        self.assertFalse(row["quality_comparable"])

    def test_frozen_protocol_can_share_a_document_with_the_traces(self):
        def document(plan, runs):
            return (f"# Benchmark\n\n## Protocol\n\n```json research-benchmark\n{json.dumps(plan)}\n```\n\n"
                    f"## Runs\n\n```json research-usage\n"
                    f"{json.dumps({'schema_version': '1.0', 'runs': runs})}\n```\n").encode()

        self.profile["sources"] = [{"id": "usage", "level": "L2", "path": "BENCH.md", "anchor": "Runs"},
                                   {"id": "protocol", "level": "L2", "path": "BENCH.md", "anchor": "Protocol"}]
        spec = fixture_spec()
        plan = fixture_protocol(spec)
        self.write("BENCH.md", document(plan, []))
        frozen = self.publish()
        runs = self.arm_runs([spec], frozen)
        # Recording the traces changes the document but not the frozen protocol record.
        self.write("BENCH.md", document(plan, runs))
        row = json.loads(self.call(self.publish(), "benchmark"))["cohorts"][0]["pairs"][0]
        self.assertEqual(row["pair_issues"], [])
        self.assertTrue(row["quality_comparable"])
        plan["case_weights"][spec["case_id"]] = "2"
        self.write("BENCH.md", document(plan, runs))
        row = json.loads(self.call(self.publish(), "benchmark"))["cohorts"][0]["pairs"][0]
        self.assertEqual(row["pair_issues"], ["protocol_not_frozen"])

    def test_confirmatory_parity_stays_on_hold_and_bootstrap_preserves_clusters(self):
        specs = [
            fixture_spec(f"P{index}", task_id=task, case_id=case) for index, (task, case) in enumerate(
                ((task, case) for task in ("T1", "T2") for case in ("handoff", "verify")), start=1,
            )
        ]
        plan = fixture_protocol(*specs, mode="confirmatory")
        plan["case_weights"]["verify"] = "3"
        frozen = self.publish(plan=plan)
        # Emulate observed-run eligibility in a software fixture, without real trial measurements.
        runs = self.arm_runs(specs, frozen, dataset="observed")
        parity = json.loads(self.call(self.publish(runs), "benchmark"))["cohorts"][0]["quality"]
        self.assertEqual((parity["state"], parity["lower_bound_95"]), ("HOLD", 0))
        self.assertIn("observed_parity", parity["reasons"])
        for index, run in enumerate(runs[1::2]):
            run["quality"] = quality(6 + index % 3)
            run["observations"] = [measured("wall_seconds", 8 - index, source="timer", kind="documented_trace")]
        for run in runs[::2]:
            run["observations"] = [measured("wall_seconds", 10, source="timer", kind="documented_trace")]
        revision = self.publish(runs)
        first = self.call(revision, "benchmark")
        self.assertEqual(first, self.call(revision, "benchmark"))
        quality_result = json.loads(first)["cohorts"][0]["quality"]
        self.assertEqual(quality_result["state"], "QUALITY_GATE_MET")
        self.assertEqual(quality_result["independent_tasks_by_case"], {"handoff": 2, "verify": 2})
        self.assertGreaterEqual(Fraction(quality_result["lower_bound_95"]), 1)
        cost = json.loads(first)["cohorts"][0]["costs"]["wall_seconds"]
        self.assertEqual((cost["observed"], cost["use"]), (4, "paired_cost_review"))
        self.assertIsNotNone(cost["interval_95"])
        runs[1]["observations"].append(measured("wall_seconds", 9, source="timer", kind="documented_trace"))
        conflict = json.loads(self.call(self.publish(runs), "benchmark", exit_code=2))["cohorts"][0]
        self.assertEqual(conflict["quality"]["state"], "QUALITY_GATE_MET")
        self.assertEqual(conflict["costs"]["wall_seconds"]["use"], "descriptive")
        self.assertEqual(conflict["costs"]["wall_seconds"]["observed"], 3)
