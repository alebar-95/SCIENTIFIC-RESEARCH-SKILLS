"""Rehearse the SOLARIS pilot in disposable Git repositories."""

import hashlib
import importlib.util
import json
from io import BytesIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

from test_checkpoint_handoff import checkpoint_record
from test_context_package import (
    DESTINATIONS, ENTRY_POINT, PUBLISHED, ROOT, TOOLKIT, commit, git, git_with_published_ref,
)
from distribution import DistributionError, run_distribution
from mirror import apply_mirror, plan_mirror, verify_mirror_index
from rollout import verify_git_payload
from validate import validate


SNAPSHOT = importlib.util.spec_from_file_location("solaris_snapshot", ROOT / "tests/manual/solaris_snapshot.py")
solaris_snapshot = importlib.util.module_from_spec(SNAPSHOT)
SNAPSHOT.loader.exec_module(solaris_snapshot)

TASK = "S001-T02"
TASK_CARD = f"docs/tasks/{TASK}.md"
SPECTRA = "CORE/data/spectra.json"
STATUS = {
    "project": "SOLARIS", "revision": "S001-fixture", "as_of": "2026-01-01", "phase": "feasibility",
    "simulation_results_validated": False, "physical_prototype": False,
    "areas": {"CORE": "in_progress"}, "next_milestone": "synthetic_S001_inputs",
}
TEST_SOURCE = b"""import json
from pathlib import Path
import unittest

from CORE.data.prepare_spectra import FIXTURE


class FixtureInputs(unittest.TestCase):
    def test_candidate_receives_the_synthetic_manifest(self):
        manifest = json.loads(Path("CORE/data/spectra.json").read_bytes())
        self.assertEqual(manifest["kind"], FIXTURE)
"""


class SolarisPilotTests(unittest.TestCase):
    def write(self, repo, path, data):
        file = repo / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def json_bytes(self, data):
        return (json.dumps(data, ensure_ascii=False, indent=2) + "\n").encode("utf-8")

    def initialize(self, temp):
        project = temp / "project"
        project.mkdir()
        git(project, "init", "--quiet", "-b", "main")
        git(project, "config", "core.autocrlf", "false")
        scope = (*[path.as_posix() for path in DESTINATIONS], "skills", *TOOLKIT)
        with ZipFile(BytesIO(git(ROOT, "archive", "--format=zip", PUBLISHED, "--", *scope, raw=True))) as archive:
            for entry in archive.infolist():
                if not entry.is_dir():
                    self.write(project, entry.filename, archive.read(entry))
        self.write(project, "status.json", self.json_bytes(STATUS))
        self.write(project, "04_ROADMAP.md",
                   "# Roadmap\n\n## S001 · Baseline spettrale e bilancio energetico\n\nFixture sintetica.\n".encode())
        self.write(project, TASK_CARD, b"# S001-T02\n\n## Criteri di accettazione\n\nSynthetic transport fixture.\n")
        self.write(project, SPECTRA, self.json_bytes({"kind": "synthetic-pilot"}))
        self.write(project, "CORE/data/prepare_spectra.py", b'FIXTURE = "synthetic-pilot"\n')
        self.write(project, "CORE/tests/test_spectral_inputs.py", TEST_SOURCE)
        profile = json.loads((ROOT / "docs/rc2-08/solaris-profile.json").read_bytes())
        self.write(project, "research-context.json", self.json_bytes(profile))
        git(project, "add", "--all")
        baseline = commit(project, "Synthetic SOLARIS with published package")
        return project, profile, scope, baseline

    def install_candidate(self, project):
        self.assertEqual(validate(project, source=project), 2)
        first, second = [project / dest / "research-core" / "SKILL.md" for dest in DESTINATIONS]
        original_first, original_second = first.read_bytes(), second.read_bytes()
        edited = original_second + b"\nLocal edit to the managed file.\n"
        second.write_bytes(edited)
        for dry_run in (True, False):
            with self.assertRaisesRegex(DistributionError, "conflict"):
                run_distribution(project, source=ROOT, dry_run=dry_run, allow_update=True)
        self.assertEqual((first.read_bytes(), second.read_bytes()), (original_first, edited))
        self.assertEqual(git(project, "status", "--porcelain", "--untracked-files=all"),
                         f"M {second.relative_to(project).as_posix()}")
        second.write_bytes(original_second)
        candidate = git(ROOT, "rev-parse", "HEAD")
        _, mirror = plan_mirror(git_with_published_ref, ROOT, project, candidate)
        self.assertIsNotNone(mirror)
        preview = run_distribution(project, source=ROOT, dry_run=True, allow_update=True)
        self.assertEqual(sum(row.startswith("update:") for row in preview), 2)
        self.assertEqual(run_distribution(project, source=ROOT, dry_run=False, allow_update=True), preview)
        apply_mirror(project, mirror)
        git(project, "add", "--all")
        verify_git_payload(project, ROOT, "")
        verify_mirror_index(git, project, mirror)
        installed = commit(project, "Install candidate in synthetic SOLARIS")
        self.assertEqual(validate(project), 2)
        retry = run_distribution(project, source=ROOT, dry_run=True, allow_update=True)
        self.assertEqual(len(retry), 4)
        self.assertTrue(all(row.startswith("unchanged:") for row in retry))
        return installed

    def checkpoint(self, project, profile, installed):
        task = profile["tasks"][TASK]
        task["checkpoint"] = {"source_id": "pilot-checkpoint"}
        task["sources"].append({"id": "pilot-checkpoint", "level": "L1", "path": TASK_CARD, "anchor": "Handoff"})
        record = checkpoint_record(installed)
        record.update(project="SOLARIS", task_id=TASK, milestone_id="S001", owner="claude",
                      requirement_ids=["PILOT-TRANSPORT"], objective="Review the synthetic transport",
                      scope="Versioned transport fixture.", claimed_paths=[TASK_CARD, SPECTRA],
                      gates=[{"id": "S001", "criterion": "Human decision on the scientific baseline.", "outcome": "pending"}],
                      artifacts=[{"id": "spectra-manifest", "path": SPECTRA,
                                  "sha256": hashlib.sha256((project / SPECTRA).read_bytes()).hexdigest()}],
                      next_action="Replay the approved spectral inputs smoke and review its limits.")
        raw = (project / TASK_CARD).read_bytes()
        self.write(project, TASK_CARD, raw + b"\n## Handoff\n\n```json research-checkpoint\n"
                   + self.json_bytes(record) + b"```\n")
        self.write(project, "research-context.json", self.json_bytes(profile))
        git(project, "add", "--all")
        return commit(project, "Record the synthetic pilot checkpoint")

    def cli(self, project, host, revision, *args, data=None, exit_code=0):
        script = project / host / "skills/research-core" / ENTRY_POINT
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(script), *args, "--project-root", str(project),
             "--revision", revision, "--task", TASK],
            cwd=project.parent, capture_output=True, input=data, timeout=60,
        )
        self.assertEqual(result.returncode, exit_code,
                         result.stderr.decode(errors="replace") + result.stdout.decode())
        return result.stdout

    def test_install_smoke_handoff_and_revert_preserve_project_records(self):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory).resolve()
            project, profile, managed, baseline = self.initialize(temp)
            installed = self.install_candidate(project)
            revision = self.checkpoint(project, profile, installed)
            context = json.loads(self.cli(project, ".claude", revision, "context"))
            self.assertEqual(context["state"], "COMPLETE")
            output = temp / "verify"
            proof = json.loads(self.cli(project, ".claude", revision, "verify", "--report-dir", str(output),
                                        "--save-logs"))
            manifest = json.loads((output / proof["manifest"]["path"]).read_bytes())
            self.assertEqual((proof["state"], manifest["checks"][0]["evidence_origin"]), ("PASS", "executed_now"))
            self.assertIsNone(manifest["stage_gate_decision"])
            observed = solaris_snapshot.observations(context, proof, output)
            self.assertEqual(observed["observed_context"]["sources"], ["pilot-checkpoint", "roadmap", "status", "task-card"])
            self.assertEqual(observed["observed_verify"]["test_cases_passed"],
                             ["test_candidate_receives_the_synthetic_manifest"])
            self.assertEqual((observed["observed_verify"]["exit_code"], observed["observed_verify"]["evidence_origin"]),
                             (0, "executed_now"))
            log = output / manifest["checks"][0]["log"]["path"]
            log.write_bytes(log.read_bytes().replace(b" ... ok", b" ... skipped 'offline'"))
            with self.assertRaisesRegex(RuntimeError, "check log"):
                solaris_snapshot.observations(context, proof, output)
            handoff = self.cli(project, ".claude", revision, "handoff", "build", "--sender", "claude",
                               "--recipient", "codex", "--format", "markdown")
            receiver = temp / "receiver"
            git(temp, "clone", "--quiet", "--no-local", "-c", "core.autocrlf=false", str(project), str(receiver))
            receipt = json.loads(self.cli(receiver, ".agents", revision, "handoff", "verify",
                                          "--recipient", "codex", data=handoff))
            self.assertEqual(receipt["recipient_access"], "VERIFIED_IN_THIS_CHECKOUT")
            rejected = json.loads(self.cli(receiver, ".agents", installed, "handoff", "verify",
                                           "--recipient", "codex", data=handoff, exit_code=2))
            self.assertEqual(rejected["state"], "BLOCKED")
            paths = [TASK_CARD, "research-context.json", "status.json", "CORE", "04_ROADMAP.md"]
            status_bytes = (project / "status.json").read_bytes()
            git(project, "revert", "--no-commit", installed)
            restored = commit(project, "Restore the prior managed package")
            self.assertEqual(git(project, "diff", "--name-only", baseline, restored, "--", *managed), "")
            self.assertEqual(git(project, "diff", "--name-only", revision, restored, "--", *paths), "")
            self.assertEqual((project / "status.json").read_bytes(), status_bytes)
            self.assertEqual(validate(project, source=project), 2)
            retry = run_distribution(project, source=project, dry_run=True, allow_update=True)
            self.assertEqual(len(retry), 4)
            self.assertTrue(all(row.startswith("unchanged:") for row in retry))
            self.assertEqual(git(project, "status", "--porcelain"), "")
