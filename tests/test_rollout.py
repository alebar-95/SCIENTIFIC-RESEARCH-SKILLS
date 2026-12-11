"""Exercise delivery against a local bare Git remote with a simulated GitHub API."""

import json
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import rollout
from distribution import DistributionError, load_lock
from mirror import LEGACY, TOOLKIT

REPO = "test-team/project"
TAG = "research-core-v1.1.0"
REF = "refs/heads/research-core/rollout-v1.1.0"
GIT = rollout.git


class RolloutTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name).resolve()
        self.remote = self.path / "remote.git"
        GIT(self.path, "init", "--bare", "--quiet", str(self.remote))
        self.seed = self.path / "seed"
        GIT(self.path, "init", "--quiet", "-b", "main", str(self.seed))
        (self.seed / "AGENTS.md").write_bytes(b"project instructions\n")
        other = self.seed / ".claude/skills/other"
        other.mkdir(parents=True)
        (other / "SKILL.md").write_bytes(b"local skill\n")
        self.commit_base("Initial project")
        self.source_commit = GIT(ROOT, "rev-parse", "HEAD")
        self.pulls = []
        self.closed = []
        self.publish_calls = 0
        self.fail_publish = False
        self.enter(patch.object(rollout, "git", self.local_git))
        self.enter(patch.object(rollout, "api", self.fake_api))
        self.enter(patch.object(rollout, "publish", self.fake_publish))

    def enter(self, mock):
        mock.start()
        self.addCleanup(mock.stop)

    def commit_base(self, message):
        GIT(self.seed, "add", ".")
        GIT(self.seed, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", message)
        GIT(self.seed, "push", "--quiet", str(self.remote), "HEAD:refs/heads/main")

    def local_git(self, cwd, *args, **kwargs):
        args = tuple(str(self.remote) if arg == f"https://github.com/{REPO}.git" else arg for arg in args)
        return GIT(cwd, *args, **kwargs)

    def fake_api(self, path):
        if path == f"repos/{REPO}":
            return {"full_name": REPO, "default_branch": "main", "archived": False, "disabled": False}
        if "state=open" in path:
            return self.pulls
        if "state=closed" in path:
            return self.closed
        self.fail(f"unexpected API path: {path}")

    def fake_publish(self, repo, base, branch, tag, commit):
        self.publish_calls += 1
        if self.fail_publish:
            raise rollout.subprocess.CalledProcessError(1, ["gh", "api"])
        sha = GIT(self.remote, "rev-parse", REF)
        self.pulls.append({"head": {"repo": {"full_name": repo}, "ref": branch, "sha": sha},
                           "base": {"ref": base}, "html_url": "https://example.invalid/pr"})
        return self.pulls[-1]["html_url"]

    def deliver(self, dry_run=False):
        with tempfile.TemporaryDirectory(dir=self.path) as workspace:
            return rollout.deliver(ROOT, REPO, TAG, self.source_commit, dry_run, Path(workspace))

    def branch(self):
        return GIT(self.remote, "for-each-ref", "--format=%(refname)", REF)

    def install_legacy_package(self):
        paths = (*TOOLKIT, "skills/research-core", "skills/verification-before-completion",
                 ".agents/skills/research-core", ".agents/skills/verification-before-completion",
                 ".claude/skills/research-core", ".claude/skills/verification-before-completion")
        snapshot = GIT(ROOT, "ls-tree", "-r", "--name-only", LEGACY, "--", *paths).splitlines()
        for name in snapshot:
            path = self.seed / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(GIT(ROOT, "show", f"{LEGACY}:{name}", raw=True))
        self.commit_base("Approved v1.0.0 package")

    def verify_local_package(self, ref):
        project = self.path / "merged-preview"
        GIT(self.path, "clone", "--quiet", "--single-branch", "--branch", ref, str(self.remote), str(project))
        self.assertIn("Verified 2", subprocess.check_output(
            [sys.executable, "-B", "scripts/validate.py"], cwd=project, text=True))
        dry_run = subprocess.check_output(
            [sys.executable, "-B", "scripts/sync.py", "--dry-run"], cwd=project, text=True)
        self.assertEqual(len([line for line in dry_run.splitlines() if line.startswith("unchanged:")]), 4)

    def test_rollout_updates_an_approved_local_mirror(self):
        self.install_legacy_package()
        other = self.seed / "skills/other-research/SKILL.md"
        other.parent.mkdir(parents=True)
        other.write_bytes(b"Unrelated canonical skill")
        self.commit_base("Independent skill")
        self.assertEqual(self.deliver(dry_run=True)[0], "would-open")
        self.assertEqual(self.branch(), "")
        self.assertEqual(self.deliver()[0], "opened")
        self.verify_local_package(REF.removeprefix("refs/heads/"))
        self.assertEqual(GIT(self.remote, "show", f"{REF}:skills/other-research/SKILL.md"),
                         "Unrelated canonical skill")
        self.assertEqual(self.deliver()[0], "already-open")

    def test_repairs_the_same_pr_by_fast_forward_and_is_idempotent(self):
        self.install_legacy_package()
        with patch.object(rollout, "plan_mirror", return_value=([], None)):
            self.assertEqual(self.deliver()[0], "opened")
        original = GIT(self.remote, "rev-parse", REF)
        self.assertEqual(self.deliver(dry_run=True)[0], "would-repair")
        self.assertEqual(GIT(self.remote, "rev-parse", REF), original)
        self.assertEqual(self.deliver()[0], "repaired")
        self.assertEqual(GIT(self.remote, "rev-parse", f"{REF}^"), original)
        self.assertEqual(self.publish_calls, 1)
        self.pulls[0]["head"]["sha"] = GIT(self.remote, "rev-parse", REF)
        self.verify_local_package(REF.removeprefix("refs/heads/"))
        self.assertEqual(self.deliver()[0], "already-open")

    def test_preserves_local_toolkit_customization(self):
        self.install_legacy_package()
        (self.seed / "scripts/validate.py").write_text("# local customization\n")
        self.commit_base("Custom tool")
        with self.assertRaisesRegex(DistributionError, "local mirror differs"):
            self.deliver()
        self.assertEqual(self.branch(), "")

    def test_refuses_open_rollout_modified_by_project_member(self):
        self.install_legacy_package()
        with patch.object(rollout, "plan_mirror", return_value=([], None)):
            self.assertEqual(self.deliver()[0], "opened")
        GIT(self.seed, "fetch", str(self.remote), REF)
        GIT(self.seed, "checkout", "--quiet", "--detach", "FETCH_HEAD")
        (self.seed / "AGENTS.md").write_bytes(b"local change on rollout branch")
        GIT(self.seed, "add", "AGENTS.md")
        GIT(self.seed, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "Concurrent change")
        GIT(self.seed, "push", "--quiet", str(self.remote), f"HEAD:{REF}")
        tip = GIT(self.remote, "rev-parse", REF)
        self.pulls[0]["head"]["sha"] = tip
        with self.assertRaisesRegex(DistributionError, "unrecognized history"):
            self.deliver()
        self.assertEqual(GIT(self.remote, "rev-parse", REF), tip)

    def test_preview_open_and_retry_preserve_project_files(self):
        self.assertEqual(self.deliver(dry_run=True), ("would-open", None))
        self.assertEqual(self.branch(), "")
        self.assertEqual(self.deliver()[0], "opened")
        self.assertEqual(self.deliver()[0], "already-open")
        self.assertEqual(self.publish_calls, 1)
        self.assertEqual(GIT(self.remote, "show", f"{REF}:AGENTS.md"), "project instructions")
        self.assertEqual(GIT(self.remote, "show", f"{REF}:.claude/skills/other/SKILL.md"), "local skill")
        rollout.verify_git_payload(self.remote, ROOT, REF)
        GIT(self.remote, "update-ref", "refs/heads/main", GIT(self.remote, "rev-parse", REF))
        self.assertEqual(self.deliver(), ("unchanged", None))

    def test_local_conflict_has_no_remote_effect(self):
        local = self.seed / ".agents/skills/research-core"
        local.mkdir(parents=True)
        (local / "SKILL.md").write_bytes(b"local changes\n")
        self.commit_base("Local override")
        with self.assertRaisesRegex(DistributionError, "conflict"):
            self.deliver()
        self.assertEqual(self.branch(), "")
        self.assertEqual(self.publish_calls, 0)

    def test_closed_pr_does_not_reopen(self):
        self.closed = [{"number": 1}]
        self.assertEqual(self.deliver(), ("previously-closed", None))
        self.assertEqual(self.branch(), "")

    def test_other_pending_release_blocks_duplicate(self):
        self.pulls = [{"head": {"repo": {"full_name": REPO}, "ref": "research-core/rollout-v1.0.0"},
                       "base": {"ref": "main"}}]
        with self.assertRaisesRegex(DistributionError, "another rollout"):
            self.deliver()
        self.assertEqual(self.branch(), "")

    def test_retry_recovers_an_orphaned_branch(self):
        self.fail_publish = True
        with self.assertRaisesRegex(DistributionError, "retry to recover"):
            self.deliver()
        self.assertEqual(self.branch(), REF)
        sha = GIT(self.remote, "rev-parse", REF)
        self.assertEqual(self.deliver(dry_run=True), ("would-recover", None))
        self.fail_publish = False
        self.assertEqual(self.deliver()[0], "recovered")
        self.assertEqual(GIT(self.remote, "rev-parse", REF), sha)

    def test_existing_branch_owned_by_someone_else_is_preserved(self):
        original = GIT(self.seed, "rev-parse", "HEAD")
        GIT(self.remote, "update-ref", REF, original)
        with self.assertRaisesRegex(DistributionError, "unrecognized history"):
            self.deliver()
        self.assertEqual(GIT(self.remote, "rev-parse", REF), original)

    def test_target_git_filters_cannot_modify_approved_payload(self):
        (self.seed / ".gitattributes").write_bytes(b".agents/skills/research-core/SKILL.md working-tree-encoding=UTF-16\n")
        self.commit_base("Add project filter")
        with self.assertRaises(rollout.subprocess.CalledProcessError):
            self.deliver()
        self.assertEqual(self.branch(), "")


class ReleaseTests(unittest.TestCase):
    def test_registry_opt_in_and_duplicate_detection(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "targets.json"
            rows = [{"repository": REPO, "enabled": True}, {"repository": "test-team/off", "enabled": False}]
            path.write_text(json.dumps({"schema": 1, "repositories": rows}))
            entries = rollout.registry(path)
            self.assertEqual(rollout.targets(entries, ""), [REPO])
            with self.assertRaises(DistributionError):
                rollout.targets(entries, "test-team/off")
            rows.append({"repository": "TEST-TEAM/PROJECT", "enabled": True})
            path.write_text(json.dumps({"schema": 1, "repositories": rows}))
            with self.assertRaises(DistributionError):
                rollout.registry(path)

    def test_release_gate_rejects_draft_or_prerelease_before_git(self):
        for state in ("draft", "prerelease"):
            metadata = {"tag_name": TAG, "draft": False, "prerelease": False, "published_at": "2026-11-30"}
            metadata[state] = True
            with patch.object(rollout, "api", return_value=metadata), patch.object(rollout, "git") as git:
                with self.assertRaisesRegex(DistributionError, "not published"):
                    rollout.prepare(TAG, "", "")
                git.assert_not_called()

    def test_core_history_and_public_license_provenance_present(self):
        skills = {skill.name: skill for skill in load_lock(ROOT)}
        core = skills["research-core"]
        previous = {release.version for release in core.previous}
        self.assertTrue({"1.0.0", "1.1.0", "2.0.0-rc.2", "2.0.0-rc.3", "2.0.0-rc.4", "2.0.0-rc.5", "2.0.0-rc.6"} <= previous)
        self.assertEqual(skills["verification-before-completion"].current.source_paths, {"LICENSE": "LICENSE"})


if __name__ == "__main__":
    unittest.main()
