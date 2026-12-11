from contextlib import redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from distribution import DESTINATIONS, DistributionError, hashes, run_distribution
from validate import validate


class DistributionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        workspace = Path(temporary.name).resolve()
        self.target = workspace / "target"
        self.target.mkdir()
        self.source = workspace / "source"
        self.source.mkdir()
        shutil.copytree(ROOT / "skills", self.source / "skills")
        self.lock = self.source / "skills-lock.json"
        shutil.copyfile(ROOT / self.lock.name, self.lock)

    def distribute(self, *, dry_run=False, allow_update=True):
        return run_distribution(self.target, dry_run=dry_run, allow_update=allow_update, source=self.source)

    def revise_core(self):
        data = json.loads(self.lock.read_text(encoding="utf-8"))
        entry = data["skills"]["research-core"]
        current = entry["current"]
        entry["previous"].append(dict(current))
        path = self.source / "skills/research-core/SKILL.md"
        updated = path.read_bytes().replace(f'version: "{current["version"]}"'.encode(), b'version: "99.0.0"')
        path.write_bytes(updated)
        current.update(commit="f" * 40, version="99.0.0", files=current["files"] | hashes({"SKILL.md": updated}))
        self.lock.write_text(json.dumps(data), encoding="utf-8")
        return updated

    def test_checked_in_layout(self):
        self.assertGreaterEqual(validate(ROOT), 1)

    def test_missing_install_dry_run_idempotency_and_host_cli(self):
        for filename in ("install.py", "sync.py", "validate.py"):
            if filename == "validate.py":
                self.distribute()
            process = subprocess.run(
                [sys.executable, str(ROOT / "scripts" / filename), "--target", str(self.target), "--dry-run"],
                cwd=self.target, capture_output=True, text=True,
            )
            self.assertEqual(process.returncode, 0, process.stderr)
            if filename != "validate.py":
                self.assertIn("install: .agents/skills/research-core", process.stdout)
                self.assertEqual(list(self.target.iterdir()), [])
        self.assertTrue(all(item.startswith("unchanged:") for item in self.distribute()))
        self.assertEqual(validate(self.target, self.source), 2)

    def test_unknown_local_edit_aborts_preflight(self):
        path = self.target / DESTINATIONS[1] / "research-core/SKILL.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"local")
        with self.assertRaisesRegex(DistributionError, "conflict"):
            self.distribute()
        self.assertFalse((self.target / DESTINATIONS[0]).exists())
        self.assertEqual(path.read_bytes(), b"local")

    def test_install_requires_sync_for_known_older_tree(self):
        self.distribute()
        updated = self.revise_core()
        with self.assertRaisesRegex(DistributionError, "use sync"):
            self.distribute(allow_update=False)
        preview = self.distribute(dry_run=True)
        self.assertEqual(sum(item.startswith("update:") for item in preview), 2)
        path = self.target / DESTINATIONS[0] / "research-core/SKILL.md"
        self.assertNotEqual(path.read_bytes(), updated)
        self.distribute()
        self.assertEqual(path.read_bytes(), updated)
        self.assertEqual(validate(self.target, self.source), 2)
        self.assertEqual(validate(ROOT), 2)

    def test_update_failure_restores_previous_copy(self):
        self.distribute()
        self.revise_core()
        path = self.target / DESTINATIONS[0] / "research-core/SKILL.md"
        original = path.read_bytes()
        rename = Path.rename

        def fail_staged(source, target):
            if source.name == "staged":
                raise OSError("injected failure")
            return rename(source, target)

        with patch.object(Path, "rename", fail_staged):
            with self.assertRaisesRegex(OSError, "injected failure"):
                self.distribute()
        self.assertEqual(path.read_bytes(), original)
        self.distribute()
        self.assertEqual(validate(self.target, self.source), 2)

    def test_extra_file_is_conflict_but_unrelated_skill_is_preserved(self):
        self.distribute()
        unmanaged = self.target / DESTINATIONS[0] / "other-skill"
        unmanaged.mkdir()
        (unmanaged / "SKILL.md").write_text("unmanaged", encoding="utf-8")
        self.distribute()
        warnings = StringIO()
        with redirect_stderr(warnings):
            self.assertEqual(validate(self.target, self.source), 2)
        self.assertIn("warning: skill outside the lockfile: .agents/skills/other-skill/SKILL.md", warnings.getvalue())

        extra = self.target / DESTINATIONS[0] / "research-core/scripts/unlocked.txt"
        extra.parent.mkdir(exist_ok=True)
        extra.write_bytes(b"local")
        with self.assertRaisesRegex(DistributionError, "conflict"):
            self.distribute()
        with self.assertRaisesRegex(DistributionError, "missing or divergent copy"):
            validate(self.target, self.source)
        with self.assertRaisesRegex(DistributionError, "missing or divergent copy"):
            validate(self.target, self.source, strict_inventory=True)
        self.assertEqual(extra.read_bytes(), b"local")
        self.assertEqual((unmanaged / "SKILL.md").read_bytes(), b"unmanaged")

    def test_inventory_validation_distinguishes_central_checkout_and_mirror(self):
        run_distribution(self.source, dry_run=False, allow_update=True, source=self.source)
        manifests = [
            "skills/unlocked/SKILL.md",
            ".agents/skills/unlocked/SKILL.md",
            ".claude/skills/unlocked/SKILL.md",
            "workspace-fixture/.agents/skills/research-core/SKILL.md",
            "workspace-fixture/.claude/skills/unlocked/SKILL.md",
        ]
        for manifest in manifests:
            path = self.source / manifest
            path.parent.mkdir(parents=True)
            path.write_bytes(b"# Unlocked fixture")
        innocent = self.source / "workspace-fixture/docs/SKILL.md"
        innocent.parent.mkdir()
        innocent.write_bytes(b"# A document outside discovery roots")

        scripts = self.source / "scripts"
        scripts.mkdir()
        for script in ("distribution.py", "validate.py"):
            shutil.copyfile(ROOT / "scripts" / script, scripts / script)
        command = [sys.executable, "-B", "scripts/validate.py"]
        options = dict(cwd=self.source, capture_output=True, text=True)
        mirror = subprocess.run(command, **options)
        self.assertEqual(mirror.returncode, 0, mirror.stderr)
        self.assertIn("Verified 2", mirror.stdout)
        strict = subprocess.run([*command, "--strict-inventory"], **options)
        self.assertEqual(strict.returncode, 1, strict.stderr)
        for marker in ("scripts/rollout.py", ".github/workflows/distribute-skills.yml"):
            path = self.source / marker
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        central = subprocess.run(command, **options)
        self.assertEqual(central.returncode, 1, central.stderr)
        for manifest in manifests:
            with self.subTest(manifest=manifest):
                self.assertIn(f"warning: skill outside the lockfile: {manifest}", mirror.stderr)
                self.assertIn(f"skill outside the lockfile: {manifest}", strict.stderr)
                self.assertIn(f"skill outside the lockfile: {manifest}", central.stderr)
                self.assertEqual((self.source / manifest).read_bytes(), b"# Unlocked fixture")
        self.assertNotIn(innocent.relative_to(self.source).as_posix(), central.stderr)

    def test_inventory_reports_a_linked_discovery_root_without_traversing_it(self):
        self.distribute()
        outside = self.target.parent / "outside" / ".agents"
        manifest = outside / "skills/inaccessible-name/SKILL.md"
        manifest.parent.mkdir(parents=True)
        manifest.write_bytes(b"# External fixture")
        nested = self.target / "workspace-fixture"
        nested.mkdir()
        try:
            os.symlink(outside, nested / ".agents", target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {exc}")

        warnings = StringIO()
        with redirect_stderr(warnings):
            self.assertEqual(validate(self.target, self.source), 2)
        self.assertIn("warning: unsafe skill discovery path: workspace-fixture/.agents", warnings.getvalue())
        self.assertNotIn("inaccessible-name", warnings.getvalue())
        with self.assertRaisesRegex(DistributionError, "unsafe skill discovery path"):
            validate(self.target, self.source, strict_inventory=True)
        self.assertEqual(manifest.read_bytes(), b"# External fixture")

    def test_bad_canonical_hash_blocks_writes(self):
        path = self.source / "skills/research-core/SKILL.md"
        path.write_bytes(b"tampered")
        with self.assertRaisesRegex(DistributionError, "canonical tree"):
            self.distribute()
        self.assertEqual(list(self.target.iterdir()), [])

    def test_duplicate_json_key_is_rejected(self):
        self.lock.write_text('{"schema": 1, "schema": 1, "skills": {}}', encoding="utf-8")
        with self.assertRaisesRegex(DistributionError, "duplicate"):
            self.distribute(dry_run=True)

    def test_path_escape_in_manifest_is_rejected(self):
        data = json.loads(self.lock.read_text(encoding="utf-8"))
        files = data["skills"]["research-core"]["current"]["files"]
        files["../SKILL.md"] = files["SKILL.md"]
        self.lock.write_text(json.dumps(data), encoding="utf-8")
        with self.assertRaisesRegex(DistributionError, "portable path"):
            self.distribute(dry_run=True)

    def test_symlink_destination_is_rejected(self):
        outside = self.target / "outside"
        outside.mkdir()
        try:
            os.symlink(outside, self.target / ".agents", target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"symlinks unavailable: {exc}")
        with self.assertRaisesRegex(DistributionError, "symbolic link"):
            self.distribute()
        self.assertEqual(list(outside.iterdir()), [])

    def test_case_insensitive_copy_conflict_leaves_project_untouched(self):
        local = self.target / ".claude/skills/Research-Core"
        local.mkdir(parents=True)
        (local / "SKILL.md").write_bytes(b"local")
        with self.assertRaisesRegex(DistributionError, "case-insensitive managed path conflict"):
            self.distribute()
        self.assertFalse((self.target / ".agents").exists())
        self.assertEqual((local / "SKILL.md").read_bytes(), b"local")

    def test_active_distribution_blocks_writes(self):
        (self.target / ".research-core-sync.lock").mkdir()
        with self.assertRaisesRegex(DistributionError, "may be active"):
            self.distribute()
        self.assertFalse((self.target / ".agents").exists())


if __name__ == "__main__":
    unittest.main()
