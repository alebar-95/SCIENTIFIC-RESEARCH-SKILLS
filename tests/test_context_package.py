"""Exercise the runtime delivered under both host paths."""

from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from distribution import DESTINATIONS, run_distribution
from mirror import TOOLKIT, apply_mirror, plan_mirror, verify_mirror_index
from rollout import git, verify_git_payload
from validate import validate
from test_checkpoint_handoff import ARTIFACT, ARTIFACT_BYTES, checkpoint_record
from test_evidence_reuse import CODE, CODE_BYTES, INPUT, INPUT_BYTES, RESULT, RESULT_BYTES
from test_evidence_reuse import fixture_evidence, fixture_profile, fixture_request
from test_research_verify import SCRIPT as VERIFY_SCRIPT, SCRIPT_BYTES as VERIFY_SCRIPT_BYTES
from test_research_verify import check as verify_check, command as verify_command
from test_roadmap_router import fixture_roadmap, fixture_task, map_roadmap
from test_usage_benchmark import fixture_protocol, fixture_spec, map_usage, pair_run

PUBLISHED = "7814b38d104f9025868e05490a70ed1fdb4ca436"
PUBLISHED_REF = "refs/tags/research-core-v1.1.0^{commit}"
RC2_06 = "4c4c76f88cef1a5e308ab175c3d3923993dbf264"
ENTRY_POINT = "scripts/research_core.py"


def git_with_published_ref(repo, *args, raw=False):
    # CI and worktrees can lack release refs. Resolve the published tag to its pinned
    # commit locally without changing refs in the checkout under test.
    if repo == ROOT and args == ("rev-parse", "--verify", PUBLISHED_REF):
        args = ("rev-parse", "--verify", f"{PUBLISHED}^{{commit}}")
    return git(repo, *args, raw=raw)


def commit(repo, message):
    git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "-c", "commit.gpgSign=false", "commit", "--quiet", "-m", message)
    return git(repo, "rev-parse", "HEAD")


class ContextPackageTests(unittest.TestCase):
    def test_runs_from_both_host_copies_with_or_without_a_mirror(self):
        with tempfile.TemporaryDirectory() as directory:
            external = Path(directory).resolve()
            seed = external / "source-project"
            seed.mkdir()
            git(seed, "init", "--quiet", "-b", "main")
            git(seed, "config", "core.autocrlf", "false")
            for path, data in ((ARTIFACT, ARTIFACT_BYTES), (CODE, CODE_BYTES),
                               (INPUT, INPUT_BYTES), (RESULT, RESULT_BYTES), (VERIFY_SCRIPT, VERIFY_SCRIPT_BYTES)):
                artifact = seed / path
                artifact.parent.mkdir(parents=True, exist_ok=True)
                artifact.write_bytes(data)
            git(seed, "add", "--all")
            research_head = commit(seed, "Synthetic evidence")
            record = checkpoint_record(research_head)
            profile = fixture_profile()
            record.update(project=profile["project"], milestone_id="M-component", claimed_paths=[ARTIFACT])
            task = profile["tasks"]["T1"]
            task.update(fixture_task(research_head, claimed_paths=[ARTIFACT],
                                     git={key: record["git"][key] for key in ("head", "base", "branch")}))
            task["owner"] = record["owner"]
            map_roadmap(profile)
            roadmap = fixture_roadmap()
            criterion = roadmap["gates"]["G-component"]["criteria"][0]
            criterion["evidence"] = [{"task_id": "T1", "id": "E1"}]
            criterion["tests"] = [{"task_id": "T1", "check_id": "C"}]
            (seed / "roadmap.json").write_bytes(json.dumps(roadmap).encode("utf-8"))
            profile["commands"] = {"pass": verify_command()}
            task["verification"] = {"budget_seconds": 30, "checks": [verify_check(criterion_id="G1", requirement_id="R1")]}
            task["checkpoint"] = {"source_id": "state"}
            task["sources"].append({"id": "state", "level": "L1", "path": "CURRENT_STATE.md",
                                    "anchor": "T1", "required": True})
            profile["budget"] = {"limit": 24 * 1024, "unit": "bytes"}
            map_usage(profile)
            surfaces = [(host, surface) for host in ("codex", "claude-code") for surface in ("web", "local")]
            specs = [fixture_spec(f"{host}-{surface}", host=host, surface=surface) for host, surface in surfaces]
            protocol = fixture_protocol(*specs)
            lock = json.loads((ROOT / "skills-lock.json").read_bytes())
            core = lock["skills"]["research-core"]
            published = json.loads(git(ROOT, "show", f"{PUBLISHED}:skills-lock.json"))
            self.assertEqual(protocol["arms"]["A"], published["skills"]["research-core"]["current"]["commit"])
            protocol["arms"]["B"] = core["current"]["commit"]
            (seed / "protocol.json").write_bytes(json.dumps(protocol).encode("utf-8"))
            (seed / "research-context.json").write_bytes(json.dumps(profile).encode("utf-8"))
            (seed / "CURRENT_STATE.md").write_bytes(
                b"# State\n\n## T1\n\n```json research-checkpoint\n"
                + json.dumps(record).encode() + b"\n```\n"
            )
            request = fixture_request()
            (seed / "run-request.json").write_bytes(json.dumps(request).encode())
            git(seed, "add", "--all")
            run_revision = commit(seed, "Synthetic project context and run request")
            fingerprint = self.python(external, ROOT / "skills/research-core" / ENTRY_POINT,
                                      "fingerprint", "--project-root", str(seed),
                                      "--revision", run_revision, "--task", "T1", isolated=True)
            registry = {"schema_version": "1.0", "records": [
                fixture_evidence(request, json.loads(fingerprint), run_revision),
            ]}
            (seed / "evidence.json").write_bytes(json.dumps(registry).encode())
            usage_runs = []
            for spec in specs:
                for arm in ("A", "B"):
                    run = pair_run(research_head, run_revision, spec, arm)
                    run["pair"]["skill_commit"] = protocol["arms"][arm]
                    usage_runs.append(run)
            (seed / "usage.json").write_bytes(json.dumps({"schema_version": "1.0", "runs": usage_runs}).encode())
            git(seed, "add", "--all")
            revision = commit(seed, "Record synthetic run")
            receiver = external / "receipt-project"
            git(external, "clone", "--quiet", "--no-local", "-c", "core.autocrlf=false", str(seed), str(receiver))
            (external / "context_builder.py").write_text("raise RuntimeError('wrong import')\n", encoding="utf-8")
            candidate = git(ROOT, "rev-parse", "HEAD")

            paths = tuple(path.as_posix() for path in DESTINATIONS)
            reports = []
            for base, layouts in ((PUBLISHED, ("host-only", "mirror")), (RC2_06, ("prior-candidate",))):
                archived = git(ROOT, "archive", "--format=zip", base, "--", *paths, "skills", *TOOLKIT, raw=True)
                with ZipFile(BytesIO(archived)) as baseline:
                    for name in layouts:
                        reports.extend(self.check_layout(
                            external, name, seed, receiver, revision, candidate, paths, baseline,
                        ))
            self.assertEqual(len(reports), 6)
            for report in reports[1:]:
                self.assertEqual(report, reports[0])

    def check_layout(self, external, name, seed, receiver, revision, candidate, paths, baseline):
        target = external / name
        git(external, "clone", "--quiet", "--no-tags", "-c", "core.autocrlf=false", str(seed), str(target))
        for item in baseline.infolist():
            path = item.filename
            host_file = path.startswith(tuple(f"{root}/" for root in paths))
            if not item.is_dir() and (name == "mirror" or host_file):
                file = target / path
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(baseline.read(item))
        git(target, "add", "--all")
        commit(target, f"Installed {name} baseline")
        return self.verify_installation(
            external, target, revision, candidate, seed, receiver,
            mirrored=name == "mirror", has_runtime=name == "prior-candidate",
        )

    def verify_installation(self, external, target, revision, candidate, producer, receiver, *, mirrored, has_runtime):
        _, mirror = plan_mirror(git_with_published_ref, ROOT, target, candidate)
        self.assertEqual(mirror is not None, mirrored)
        preview = run_distribution(target, dry_run=True, allow_update=True)
        self.assertEqual(sum(line.startswith("update:") for line in preview), 2)
        self.assertTrue(all((target / dest / "research-core" / ENTRY_POINT).exists() == has_runtime
                            for dest in DESTINATIONS))
        self.assertEqual(run_distribution(target, dry_run=False, allow_update=True), preview)

        if mirror:
            apply_mirror(target, mirror)
        git(target, "add", "--all")
        verify_git_payload(target, ROOT, "")
        if mirror:
            verify_mirror_index(git, target, mirror)
        commit(target, "Updated managed package")
        self.assertEqual(validate(target), 2)

        if mirror:
            result = self.python(external, target / "scripts" / "validate.py")
            self.assertIn(b"Verified 2", result)
            _, retry = plan_mirror(git_with_published_ref, ROOT, target, candidate)
            self.assertEqual(retry.changes, [])
        else:
            self.assertFalse((target / "skills").exists())
            self.assertFalse((target / "skills-lock.json").exists())

        reports = []
        installed = [target / destination / "research-core" / ENTRY_POINT for destination in DESTINATIONS]
        schemas = (("context-profile.json", ("context",)),
                   ("context-profile.json", ("verify",)),
                   ("context-profile.json", ("route",)),
                   ("roadmap.json", ("roadmap",)),
                   ("usage-trace.json", ("usage",)),
                   ("benchmark-protocol.json", ("benchmark",)),
                   ("checkpoint-record.json", ("checkpoint",)),
                   ("handoff-manifest.json", ("handoff", "build")),
                   ("evidence-records.json", ("evidence",)),
                   ("run-request.json", ("fingerprint",)))
        for host, (entry, receiving_entry) in enumerate(zip(installed, reversed(installed)), start=1):
            for schema, command in schemas:
                self.assertEqual(
                    self.python(external, entry, *command, "--schema", isolated=True).replace(b"\r\n", b"\n"),
                    (ROOT / "skills/research-core/schemas" / schema).read_bytes(),
                )
            report = self.python(external, entry, "context", "--project-root", str(target),
                                 "--revision", revision, "--task", "T1", isolated=True)
            data = json.loads(report)
            self.assertEqual((data["revision"], data["state"]), (revision, "COMPLETE"))
            self.assertEqual([item["id"] for item in data["sections"]],
                             ["roadmap", "state", "protocol", "registry", "request", "usage"])
            reports.append(report)
            check = self.python(external, entry, "checkpoint", "--project-root", str(producer),
                                "--revision", revision, "--task", "T1", isolated=True)
            self.assertEqual(json.loads(check)["state"], "COMPLETE")
            manifest = self.python(external, entry, "handoff", "build", "--project-root", str(producer),
                                   "--revision", revision, "--task", "T1", "--sender", "producer",
                                   "--recipient", "reviewer", isolated=True)
            proof = self.python(external, receiving_entry, "handoff", "verify", "--project-root", str(receiver),
                                "--revision", revision, "--task", "T1", "--recipient", "reviewer",
                                isolated=True, data=manifest)
            self.assertEqual(json.loads(proof)["recipient_access"], "VERIFIED_IN_THIS_CHECKOUT")
            project = ("--project-root", str(receiver), "--revision", revision)
            args = (*project, "--task", "T1")
            index = json.loads(self.python(external, receiving_entry, "evidence", *args, isolated=True))
            fingerprint = json.loads(self.python(external, receiving_entry, "fingerprint", *args, isolated=True))
            eligibility = json.loads(self.python(external, receiving_entry, "reuse", *args,
                                                 "--evidence-id", "E1", isolated=True))
            record, = index["records"]
            self.assertEqual(record["id"], "E1")
            self.assertEqual(fingerprint["execution_sha256"], record["run"]["execution_sha256"])
            self.assertEqual(eligibility["decision"], "REUSE")
            self.assertEqual(eligibility["original_run"], record["run"])
            report_dir = external / f"{target.name}-verify-{host}"
            verification = json.loads(self.python(external, receiving_entry, "verify", *args,
                                                  "--report-dir", str(report_dir), isolated=True))
            self.assertEqual((verification["state"], verification["revision"]), ("PASS", revision))
            manifest = json.loads((report_dir / verification["manifest"]["path"]).read_bytes())
            self.assertEqual(manifest["checks"][0]["evidence_origin"], "executed_now")
            self.assertIsNone(manifest["stage_gate_decision"])
            roadmap = json.loads(self.python(external, receiving_entry, "roadmap", *project, isolated=True))
            self.assertEqual(roadmap["state"], "COMPLETE")
            self.assertEqual(roadmap["gates"][0]["proof_state"], "CURRENT")
            self.assertIsNone(roadmap["gates"][0]["decision"])
            route = json.loads(self.python(external, receiving_entry, "route", *args, isolated=True))
            self.assertEqual((route["state"], route["proposed_owner"]), ("COMPLETE", "producer"))
            usage = json.loads(self.python(external, receiving_entry, "usage", *args, isolated=True))
            self.assertEqual(len(usage["runs"]), 8)
            self.assertTrue(all(run["dataset"] == "synthetic" for run in usage["runs"]))
            benchmark = json.loads(self.python(external, receiving_entry, "benchmark", *project, isolated=True))
            self.assertEqual({(row["host"], row["surface"]) for row in benchmark["cohorts"]},
                             {("codex", "web"), ("codex", "local"), ("claude-code", "web"), ("claude-code", "local")})
            for cohort in benchmark["cohorts"]:
                self.assertEqual((cohort["quality"]["scored_pairs"], cohort["quality"]["state"]), (1, "HOLD"))

        self.assertFalse(list(target.rglob("__pycache__")))
        self.assertEqual(git(target, "status", "--porcelain"), "")
        retry = run_distribution(target, dry_run=True, allow_update=True)
        self.assertEqual(len(retry), 4)
        self.assertTrue(all(line.startswith("unchanged:") for line in retry))
        return reports

    def python(self, external, script, *args, isolated=False, data=None):
        result = subprocess.run(
            [sys.executable, "-B", *(["-I"] if isolated else ["-E", "-S"]), str(script), *args],
            cwd=external, input=data, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout
