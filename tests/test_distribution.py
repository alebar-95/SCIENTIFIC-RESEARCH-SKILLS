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
        extra = self.target / DESTINATIONS[0] / "research-core/notes.md"
        extra.write_bytes(b"local")
        with self.assertRaisesRegex(DistributionError, "conflict"):
            self.distribute()
        self.assertTrue(extra.exists())
        self.assertTrue((unmanaged / "SKILL.md").exists())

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
