"""Verify that installed skill copies carry the complete Context Builder."""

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

PUBLISHED = "7814b38d104f9025868e05490a70ed1fdb4ca436"
PUBLISHED_REF = "refs/tags/research-core-v1.1.0^{commit}"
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
            profile = {
                "schema_version": "1.0", "project": "package-fixture",
                "tasks": {"T1": {"sources": [
                    {"id": "state", "level": "L1", "path": "CURRENT_STATE.md",
                     "anchor": "T1", "required": True},
                ]}},
                "budget": {"limit": 4096, "unit": "bytes"},
            }
            (seed / "research-context.json").write_bytes(json.dumps(profile).encode("utf-8"))
            (seed / "CURRENT_STATE.md").write_bytes(b"# State\n\n## T1\n\nReady.\n")
            git(seed, "add", "--all")
            revision = commit(seed, "Synthetic project context")
            candidate = git(ROOT, "rev-parse", "HEAD")

            paths = tuple(path.as_posix() for path in DESTINATIONS)
            archived = git(ROOT, "archive", "--format=zip", PUBLISHED,
                           "--", *paths, "skills", *TOOLKIT, raw=True)
            reports = []
            with ZipFile(BytesIO(archived)) as baseline:
                for name in ("host-only", "mirror"):
                    with self.subTest(layout=name):
                        target = external / name
                        git(external, "clone", "--quiet", "--no-tags", str(seed), str(target))
                        for item in baseline.infolist():
                            path = item.filename
                            host_file = path.startswith(tuple(f"{root}/" for root in paths))
                            if not item.is_dir() and (name == "mirror" or host_file):
                                file = target / path
                                file.parent.mkdir(parents=True, exist_ok=True)
                                file.write_bytes(baseline.read(item))
                        git(target, "add", "--all")
                        commit(target, "Installed published v1.1.0")
                        reports.extend(self.verify_installation(
                            external, target, revision, candidate, mirrored=name == "mirror",
                        ))
            self.assertEqual(len(reports), 4)
            for report in reports[1:]:
                self.assertEqual(report, reports[0])

    def verify_installation(self, external, target, revision, candidate, *, mirrored):
        _, mirror = plan_mirror(git_with_published_ref, ROOT, target, candidate)
        self.assertEqual(mirror is not None, mirrored)
        preview = run_distribution(target, dry_run=True, allow_update=True)
        self.assertEqual(sum(line.startswith("update:") for line in preview), 2)
        self.assertTrue(all(not (target / dest / "research-core" / ENTRY_POINT).exists()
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
        expected_schema = json.loads(
            (ROOT / "skills/research-core/schemas/context-profile.json").read_bytes()
        )
        for destination in DESTINATIONS:
            entry = target / destination / "research-core" / ENTRY_POINT
            self.assertEqual(json.loads(self.python(external, entry, "context", "--schema")),
                             expected_schema)
            report = self.python(external, entry, "context", "--project-root", str(target),
                                 "--revision", revision, "--task", "T1")
            data = json.loads(report)
            self.assertEqual((data["revision"], data["state"]), (revision, "COMPLETE"))
            self.assertEqual([item["id"] for item in data["sections"]], ["state"])
            reports.append(report)

        self.assertFalse(list(target.rglob("__pycache__")))
        self.assertEqual(git(target, "status", "--porcelain"), "")
        retry = run_distribution(target, dry_run=True, allow_update=True)
        self.assertEqual(len(retry), 4)
        self.assertTrue(all(line.startswith("unchanged:") for line in retry))
        return reports

    def python(self, external, script, *args):
        result = subprocess.run(
            [sys.executable, "-B", "-E", "-S", str(script), *args],
            cwd=external, capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
        return result.stdout
