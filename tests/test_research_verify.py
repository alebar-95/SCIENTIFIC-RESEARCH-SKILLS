"""Verify the orchestration contract against temporary pinned projects."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

from test_checkpoint_handoff import commit, digest, git
from test_evidence_reuse import CODE, CODE_BYTES, INPUT, INPUT_BYTES, RESULT, RESULT_BYTES
from test_evidence_reuse import fixture_evidence, fixture_profile, fixture_request


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from verify_ci import select_task

ENTRY = ROOT / "skills/research-core/scripts/research_core.py"
SCRIPT = "checks/fixture.py"
SCRIPT_BYTES = b"""from pathlib import Path
import os
import sys
import time

mode = sys.argv[1]
print("fixture log", flush=True)
assert "VERIFY_FIXTURE_SECRET" not in os.environ
if mode == "fail":
    sys.exit(7)
if mode == "timeout":
    time.sleep(20)
if mode == "spool-limit":
    sys.stdout.buffer.write(b"z" * (3 * 1024 * 1024))
if mode == "mutate":
    Path("unexpected.txt").write_text("changed", encoding="utf-8")
if mode == "background":
    import subprocess
    subprocess.Popen([sys.executable, "-c", "import pathlib, time; time.sleep(1.5); pathlib.Path('late.txt').write_text('late')"],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if mode == "no-shell":
    assert sys.argv[2] == "literal && | % $"
if mode == "convergence":
    h = [1, 0.5, 0.25]
    def field(x):
        return x*x/2 + 0.04*x**4
    errors = [abs((field(dx) - 2*field(0) + field(-dx)) / dx**2 - 1) for dx in h]
    assert all(3.999 < coarse/fine < 4.001 for coarse, fine in zip(errors, errors[1:]))
    assert [error <= 0.01 for error in errors] == [False, False, True]
    print("synthetic convergence errors in K", errors)
"""


def command(mode="pass", **options):
    return {"argv": ["python", "-I", "-B", SCRIPT, mode], "inputs": [SCRIPT],
            "timeout_seconds": 10, **options}


def check(ident="C", command_id="pass", **options):
    return {"id": ident, "command_id": command_id, "applicable": True, **options}


def verify_profile(checks, commands):
    profile = fixture_profile()
    profile["commands"] = commands
    profile["tasks"]["T1"]["verification"] = {"budget_seconds": 80, "checks": checks}
    return profile


class ResearchVerifyTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name).resolve()
        self.repo = self.tmp / "project"
        self.repo.mkdir()
        git(self.repo, "init", "--quiet", "-b", "main")
        git(self.repo, "config", "core.autocrlf", "false")
        self.write(SCRIPT, SCRIPT_BYTES)
        self.profile = verify_profile([check()], {"pass": command()})
        self.plan = self.profile["tasks"]["T1"]["verification"]

    def write(self, name, data):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def publish(self):
        self.write("research-context.json", json.dumps(self.profile).encode())
        git(self.repo, "add", "--all")
        return commit(self.repo, "Synthetic verification profile", "--allow-empty")

    def run_cli(self, verb, revision, *args, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(ENTRY), verb, "--project-root", str(self.repo),
             "--revision", revision, "--task", "T1", *args],
            env=dict(os.environ, VERIFY_FIXTURE_SECRET="sentinel-token"), cwd=self.tmp,
            capture_output=True, timeout=40,
        )
        self.assertEqual(result.returncode, exit_code, result.stderr.decode(errors="replace") + result.stdout.decode())
        return result

    def assessed(self, revision, *args, exit_code=0):
        return json.loads(self.run_cli("verify", revision, *args, exit_code=exit_code).stdout)

    def with_manifest(self, revision, name="report", *args, exit_code=0):
        directory = self.tmp / name
        summary = self.assessed(revision, "--report-dir", str(directory), *args, exit_code=exit_code)
        raw = (directory / summary["manifest"]["path"]).read_bytes()
        self.assertEqual(summary["manifest"]["sha256"], digest(raw))
        return summary, json.loads(raw), directory

    def test_outcomes_exit_codes_and_bounded_log_locators(self):
        argv = command("no-shell")["argv"] + ["literal && | % $"]
        self.profile["commands"].update(
            literal=command(argv=argv), fail=command("fail"), timeout=command("timeout", timeout_seconds=1),
            absent=command(argv=["unavailable-rc205-fixture"]),
        )
        self.plan["checks"] = [
            check("C-pass", "literal"), check("C-fail", "fail"), check("C-timeout", "timeout"),
            check("C-missing", "absent"), check("C-forbidden", "outside-allowlist"),
            check("C-skip", skip_reason="Independent fixture deferred"), check("C-na", applicable=False),
            check("C-unknown", applicable=None),
        ]
        revision = self.publish()
        summary, manifest, directory = self.with_manifest(revision, "report", "--save-logs", exit_code=3)
        self.assertEqual(summary["state"], "FAIL")
        rows = {row["id"]: row for row in manifest["checks"]}
        self.assertEqual([row["outcome"] for row in rows.values()],
                         ["PASS", "FAIL", "INCOMPLETE", "BLOCKED", "BLOCKED", "SKIPPED", "NOT_APPLICABLE", "INCOMPLETE"])
        self.assertIsNone(manifest["stage_gate_decision"])
        self.assertEqual(rows["C-pass"]["tool_version"], sys.version.split()[0])
        self.assertEqual(rows["C-pass"]["inputs"], [{"path": SCRIPT, "revision": revision, "sha256": digest(SCRIPT_BYTES)}])
        self.assertEqual(rows["C-fail"]["exit_code"], 7)
        self.assertEqual(rows["C-timeout"]["interrupted"], "timeout")
        self.assertIsNone(rows["C-timeout"]["exit_code"])
        self.assertIn("allowlist", rows["C-forbidden"]["reason"])
        for ident in ("C-pass", "C-fail", "C-timeout"):
            self.assertEqual(rows[ident]["evidence_origin"], "executed_now")
            locator = rows[ident]["log"]
            data = (directory / locator["path"]).read_bytes()
            self.assertEqual(locator["sha256"], digest(data))
            self.assertEqual(locator["bytes"], len(data))
            self.assertNotIn(b"sentinel-token", data)
        for row in list(rows.values())[3:]:
            self.assertIsNone(row["evidence_origin"])
            self.assertIsNone(row["log"])
        self.assertEqual(git(self.repo, "status", "--porcelain"), b"")

    def test_empty_inapplicable_and_skipped_required_never_pass(self):
        cases = (
            ([], "INCOMPLETE"),
            ([check(applicable=False)], "NOT_APPLICABLE"),
            ([check(skip_reason="Approved deferral")], "SKIPPED"),
            ([check("C1"), check("C2", skip_reason="Required independent proof missing")], "INCOMPLETE"),
            ([check("C1"), check("C2", required=False, skip_reason="Optional diagnostic")], "PASS"),
        )
        for checks, expected in cases:
            with self.subTest(expected=expected):
                self.plan["checks"] = checks
                result = self.assessed(self.publish(), exit_code=0 if expected == "PASS" else 2)
                self.assertEqual(result["state"], expected)

    def test_checked_revision_and_workspace_are_preconditions(self):
        revision = self.publish()
        self.write(SCRIPT, b"raise RuntimeError('uncommitted source')\n")
        summary = self.assessed(revision, exit_code=2)
        self.assertIn("changes", summary["checks"][0]["reason"])
        self.assertIsNone(summary["checks"][0]["evidence_origin"])
        git(self.repo, "update-index", "--assume-unchanged", SCRIPT)
        self.assertIn("hides tracked", self.assessed(revision, exit_code=2)["checks"][0]["reason"])
        git(self.repo, "update-index", "--no-assume-unchanged", SCRIPT)
        self.write(SCRIPT, SCRIPT_BYTES)
        newer = self.publish()
        self.assertNotEqual(newer, revision)
        self.assertIn("HEAD differs", self.assessed(revision, exit_code=2)["checks"][0]["reason"])

    def test_command_output_beyond_the_limit_is_incomplete(self):
        self.profile["commands"]["pass"] = command("spool-limit")
        _, manifest, report = self.with_manifest(self.publish(), "bounded", "--save-logs", exit_code=2)
        row, = manifest["checks"]
        log = row["log"]
        self.assertEqual(row["interrupted"], "output_limit")
        self.assertEqual(row["outcome"], "INCOMPLETE")
        self.assertTrue(log["truncated"])
        self.assertEqual((report / log["path"]).stat().st_size, 64 * 1024)

    def test_a_change_during_execution_blocks_the_result_and_later_commands(self):
        self.profile["commands"]["mutate"] = command("mutate")
        self.plan["checks"] = [check("C-mutate", "mutate"), check("C-later")]
        revision = self.publish()
        summary = self.assessed(revision, exit_code=2)
        self.assertIn("after execution", summary["checks"][0]["reason"])
        self.assertIsNone(summary["checks"][1]["evidence_origin"])

    @unittest.skipUnless(os.name == "posix", "process groups are a POSIX mechanism")
    def test_background_processes_do_not_outlive_a_passing_check(self):
        self.profile["commands"]["background"] = command("background")
        self.plan["checks"] = [check("C-background", "background")]
        revision = self.publish()
        self.assertEqual(self.assessed(revision)["state"], "PASS")
        time.sleep(2.5)
        # A leftover child would write into the checkout after the post-execution check.
        self.assertFalse((self.repo / "late.txt").exists())

    def test_heavy_execution_requires_an_explicit_budget(self):
        self.profile["commands"]["pass"]["heavy"] = True
        revision = self.publish()
        self.assertEqual(self.assessed(revision, exit_code=2)["state"], "SKIPPED")
        result = self.run_cli("verify", revision, "--allow-heavy", exit_code=1)
        self.assertIn(b"--budget-seconds", result.stderr)
        _, manifest, _ = self.with_manifest(revision, "heavy", "--allow-heavy", "--budget-seconds", "20")
        self.assertEqual(manifest["budget_seconds"], 20)
        self.assertTrue(manifest["heavy_authorized"])

    def test_invalid_plans_are_rejected_before_launch(self):
        self.profile["commands"]["mutate"] = command("mutate")
        self.plan["checks"] = [check("C1", "mutate"), check("C2", "bad-cwd")]
        self.profile["commands"]["bad-cwd"] = command(cwd="../outside")
        result = self.run_cli("verify", self.publish(), exit_code=1)
        self.assertIn(b"unsafe repository-relative locator", result.stderr)
        self.assertFalse((self.repo / "unexpected.txt").exists())

    def prepare_evidence(self):
        for path, data in ((CODE, CODE_BYTES), (INPUT, INPUT_BYTES), (RESULT, RESULT_BYTES)):
            self.write(path, data)
        request = fixture_request()
        self.write("run-request.json", json.dumps(request).encode())
        self.write("evidence.json", b'{"schema_version":"1.0","records":[]}\n')
        original_revision = self.publish()
        execution = json.loads(self.run_cli("fingerprint", original_revision).stdout)
        record = fixture_evidence(request, execution, original_revision)
        self.write("evidence.json", json.dumps({"schema_version": "1.0", "records": [record]}).encode())
        return request, record

    def test_reuse_is_bound_to_requirement_and_criterion_and_keeps_origin(self):
        self.profile["commands"]["pass"] = command("convergence")
        selected = check("C-reuse", fresh_required=False, evidence_id="E1", criterion_id="G1", requirement_id="R1")
        self.plan["checks"] = [selected, check("C-fresh"),
                               dict(selected, id="C-uncovered", requirement_id="R-other")]
        _, record = self.prepare_evidence()
        revision = self.publish()
        summary, manifest, _ = self.with_manifest(revision)
        self.assertEqual([row["evidence_origin"] for row in summary["checks"]], ["reused", "executed_now", "executed_now"])
        reused, fresh, uncovered = manifest["checks"]
        self.assertEqual(reused["original_run"], record["run"])
        self.assertIsNone(reused["exit_code"])
        self.assertIsNone(reused["log"])
        self.assertEqual(fresh["exit_code"], 0)
        self.assertIsNone(fresh["log"]["path"])
        self.assertEqual(uncovered["reuse_assessment"], "criterion_or_requirement_uncovered")
        self.assertTrue(all(row["evidence_origin"] == "executed_now"
                            for row in self.assessed(revision, "--no-cache")["checks"]))

    def test_all_reused_suite_cannot_pass_and_pinned_freshness_executes(self):
        self.plan["checks"] = [check("C-reuse", fresh_required=False, evidence_id="E1", criterion_id="G1", requirement_id="R1")]
        request, _ = self.prepare_evidence()
        summary = self.assessed(self.publish(), exit_code=2)
        self.assertEqual(summary["state"], "INCOMPLETE")
        self.assertEqual(summary["checks"][0]["evidence_origin"], "reused")
        request["reuse"]["fresh_required"] = True
        self.write("run-request.json", json.dumps(request).encode())
        _, manifest, _ = self.with_manifest(self.publish())
        self.assertEqual(manifest["checks"][0]["reuse_assessment"], "fresh_required")
        self.assertEqual(manifest["checks"][0]["evidence_origin"], "executed_now")

    def test_ci_selects_a_quick_check_only_for_documentation(self):
        base = self.publish()
        for path, expected in (
            ("README.md", "ci-quick"),
            ("docs/notes.md", "ci-quick"),
            ("skills/research-core/schemas/contract.json", "ci-full"),
            ("scripts/shared.py", "ci-full"),
            (".github/research-context.json", "ci-full"),
            ("models/fixture.py", "ci-full"),
        ):
            with self.subTest(path=path):
                self.write(path, b"fixture")
                head = self.publish()
                self.assertEqual(select_task(self.repo, base, head), expected)
                base = head
        self.assertEqual(select_task(self.repo, "0" * 40, base), "ci-full")
        self.assertEqual(select_task(self.repo, "", base), "ci-full")
