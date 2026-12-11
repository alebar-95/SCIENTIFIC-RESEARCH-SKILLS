"""Exercise the Context Builder against immutable synthetic Git projects."""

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
RULES = "# Regole\nProteggere le evidenze. Perché.\n".encode()
CHECKPOINT = (
    "# Stato\n"
    "## T1\n"
    "Stato pertinente.\n"
    "```markdown\n"
    "## T1\n"
    "Questa intestazione è un esempio, non una seconda ancora.\n"
    "```\n"
    "## Sibling\n"
    "OUTSIDE_SELECTED_SECTION\n"
).encode()
LARGE_RAW = b"unrequested artifact" * 60_000


class ContextBuilderTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.project = self.root / "project"
        self.project.mkdir()
        self.git("init", "--quiet")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "gc.auto", "0")
        self.profile = {
            "schema_version": "1.0",
            "project": "fixture",
            "sources": [
                {"id": "rules", "level": "L0", "path": "AGENTS.md", "required": True},
            ],
            "tasks": {
                "T0": {
                    "milestone": "M0",
                    "sources": [
                        {"id": "other-task", "level": "L1", "path": "T0.md"},
                    ],
                },
                "T1": {
                    "milestone": "M1",
                    "sources": [
                        {"id": "raw", "level": "L3", "path": "data/raw.bin"},
                        {"id": "decisions", "level": "L2", "path": "status.json", "anchor": "/T~1~0"},
                        {"id": "checkpoint", "level": "L1", "path": "CURRENT_STATE.md",
                         "anchor": "T1", "required": True},
                    ],
                    "dependencies": ["T0"],
                },
            },
            "budget": {"limit": 6000, "unit": "tokens"},
            "model_policy": {"allow_model_id": False},
        }
        self.write("AGENTS.md", RULES)
        self.write("CURRENT_STATE.md", CHECKPOINT)
        self.write("T0.md", b"OTHER_TASK_CONTENT\n")
        self.write("status.json", json.dumps({
            "T/~": {"verdict": "PENDING", "value": "NOT_INDEX_TEXT"},
            "T2": "OTHER_TASK_JSON",
        }).encode())
        self.write("data/raw.bin", LARGE_RAW)

    def write(self, name, data):
        path = self.project / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def git(self, *args, data=None):
        return subprocess.run(
            ["git", "-C", str(self.project), *args],
            input=data,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        ).stdout.strip()

    def commit(self, *, write_profile=True):
        if write_profile:
            self.write(PROFILE, json.dumps(self.profile, ensure_ascii=False).encode())
        self.git("add", "--all")
        return self.commit_index()

    def commit_index(self):
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                 "-c", "commit.gpgSign=false", "commit", "--quiet", "-m", "Synthetic context")
        return self.git("rev-parse", "HEAD").decode("ascii")

    def invoke(self, revision, *args):
        return subprocess.run(
            [sys.executable, "-B", str(SCRIPT), "context",
             "--project-root", str(self.project), "--revision", revision,
             "--profile", PROFILE, "--task", "T1", *args],
            cwd=self.root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=30,
        )

    def read_report(self, result, code=0):
        self.assertEqual(result.returncode, code, result.stderr.decode(errors="replace"))
        report = json.loads(result.stdout)
        return report, {item["id"]: item for item in report["sections"]}

    def test_selects_committed_sections_and_only_indexes_raw_artifacts(self):
        revision = self.commit()
        first = self.invoke(revision, "--milestone", "M1")
        report, sections = self.read_report(first)
        self.assertEqual(report["state"], "COMPLETE")
        self.assertEqual(report["task_id"], "T1")
        self.assertEqual(report["milestone_id"], "M1")
        self.assertEqual(report["budget_status"], "INCOMPLETE")
        unfiltered_size = len(RULES) + len(CHECKPOINT) + (self.project / "status.json").stat().st_size
        self.assertLess(report["size_bytes"], unfiltered_size)
        self.assertEqual(list(sections), ["rules", "checkpoint", "decisions", "raw"])
        self.assertEqual(sections["rules"]["sha256"], hashlib.sha256(RULES).hexdigest())
        self.assertEqual(sections["checkpoint"]["revision"], revision)
        self.assertTrue(sections["checkpoint"]["sha256"])
        self.assertTrue(sections["decisions"]["sha256"])
        self.assertFalse(sections["raw"].get("sha256"))
        self.assertIn(b"T0", json.dumps(report["dependencies"]).encode())
        for excluded in (b"unrequested artifact", b"OUTSIDE_SELECTED_SECTION",
                         b"OTHER_TASK_CONTENT", b"OTHER_TASK_JSON", b"NOT_INDEX_TEXT"):
            self.assertNotIn(excluded, first.stdout)

        self.write("CURRENT_STATE.md", b"Uncommitted replacement\n")
        self.write(PROFILE, b"Malformed uncommitted profile\n")
        before = self.git("status", "--porcelain")
        second = self.invoke(revision, "--milestone", "M1")
        self.assertEqual(second.returncode, 0, second.stderr.decode(errors="replace"))
        self.assertEqual(first.stdout, second.stdout)
        self.assertEqual(self.git("status", "--porcelain"), before)
        later_revision = self.commit(write_profile=False)
        self.assertNotEqual(later_revision, revision)
        pinned = self.invoke(revision, "--milestone", "M1")
        self.assertEqual(pinned.returncode, 0, pinned.stderr.decode(errors="replace"))
        self.assertEqual(first.stdout, pinned.stdout)

    def test_byte_budget_measures_content_and_retains_required_section(self):
        self.profile["budget"] = {"unit": "bytes", "limit": 1}
        revision = self.commit()
        report, sections = self.read_report(self.invoke(revision))
        self.assertEqual(report["budget_status"], "OVER_BUDGET")
        self.assertGreaterEqual(report["size_bytes"], len(RULES))
        self.assertEqual(sections["rules"]["sha256"], hashlib.sha256(RULES).hexdigest())

    def test_large_byte_budget_has_a_decidable_comparison(self):
        self.profile["budget"] = {"unit": "bytes", "limit": 10_000}
        revision = self.commit()
        report, _ = self.read_report(self.invoke(revision))
        self.assertEqual(report["budget_status"], "WITHIN_BUDGET")

    def test_missing_and_duplicate_required_markdown_anchor_are_incomplete(self):
        for contents in (b"# Missing\n", b"# T1\nA\n# T1\nB\n"):
            with self.subTest(contents=contents):
                self.write("CURRENT_STATE.md", contents)
                revision = self.commit()
                report, sections = self.read_report(self.invoke(revision), code=2)
                self.assertEqual(report["state"], "INCOMPLETE")
                checkpoint = sections["checkpoint"]
                self.assertTrue(checkpoint["reason"])
                self.assertFalse(checkpoint.get("sha256"))

    def test_required_file_absent_at_revision_cannot_be_filled_from_worktree(self):
        (self.project / "CURRENT_STATE.md").unlink()
        revision = self.commit()
        self.write("CURRENT_STATE.md", CHECKPOINT)
        report, sections = self.read_report(self.invoke(revision), code=2)
        self.assertEqual(report["state"], "INCOMPLETE")
        self.assertFalse(sections["checkpoint"].get("sha256"))

    def test_unavailable_required_json_selection_is_incomplete(self):
        self.profile["tasks"]["T1"]["sources"][1]["required"] = True
        for contents in (b'{"other":17}', b'{"T/~":17,"T/~":19}', b'{"T/~":1e309}'):
            with self.subTest(contents=contents):
                self.write("status.json", contents)
                revision = self.commit()
                report, sections = self.read_report(self.invoke(revision), code=2)
                self.assertEqual(report["state"], "INCOMPLETE")
                self.assertTrue(sections["decisions"]["reason"])
                self.assertFalse(sections["decisions"].get("sha256"))

    def test_missing_profile_blob_returns_blocked_with_fallback(self):
        revision = self.commit()
        oid = self.git("rev-parse", f"{revision}:{PROFILE}").decode("ascii")
        blob = self.project / ".git" / "objects" / oid[:2] / oid[2:]
        blob.rename(self.root / "held-profile-blob")
        result = self.invoke(revision)
        self.assertEqual(result.returncode, 2, result.stderr.decode(errors="replace"))
        report = json.loads(result.stdout)
        self.assertEqual(report["state"], "BLOCKED")
        self.assertTrue(report["next_action"])

    def test_required_symlink_is_not_a_source_even_inside_the_project(self):
        self.commit()
        target = self.git("hash-object", "-w", "--stdin", data=b"CURRENT_STATE.md").decode("ascii")
        self.git("update-index", "--add", "--cacheinfo", f"120000,{target},linked.md")
        self.profile["tasks"]["T1"]["sources"][2]["path"] = "linked.md"
        self.write(PROFILE, json.dumps(self.profile).encode())
        self.git("add", "--", PROFILE)
        revision = self.commit_index()
        report, sections = self.read_report(self.invoke(revision), code=2)
        self.assertIn(report["state"], ("BLOCKED", "INCOMPLETE"))
        self.assertFalse(sections["checkpoint"].get("sha256"))

    def test_disallows_parent_relative_locator(self):
        outside = self.root / "outside.md"
        outside.write_bytes(b"# T1\nOUTSIDE_PROJECT_MARKER\n")
        self.profile["tasks"]["T1"]["sources"][2]["path"] = "../outside.md"
        revision = self.commit()
        result = self.invoke(revision)
        self.assertIn(result.returncode, (1, 2))
        self.assertNotIn(b"OUTSIDE_PROJECT_MARKER", result.stdout + result.stderr)

    def test_rejects_case_aliases_in_selected_locators(self):
        self.profile["sources"].append({"id": "alias", "level": "L2", "path": "agents.md"})
        result = self.invoke(self.commit())
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"ambiguous path aliases", result.stderr)

    def test_model_policy_projects_levels_without_identifiers(self):
        secret = "EXAMPLE_RESTRICTED_MODEL_ID"
        self.write("status.json", json.dumps({
            "T/~": {"model_id": secret, "model_tier": "high", "reasoning_effort": "standard"},
        }).encode())
        self.profile["agent"] = {
            "recommended": {"capability_tier": "high", "reasoning_effort": "max"},
            "observed": {"model_tier": "standard", "reasoning_effort": "high"},
        }
        self.profile["model_policy"]["capability_key"] = "model_tier"
        revision = self.commit()
        result = self.invoke(revision)
        report, sections = self.read_report(result)
        self.assertTrue(sections["decisions"]["sha256"])
        self.assertEqual(report["agent"], {
            "recommended": {"model_tier": "high", "reasoning_effort": "max"},
            "observed": {"model_tier": "standard", "reasoning_effort": "high"},
        })
        self.assertNotIn(secret.encode(), result.stdout + result.stderr)

    def test_model_id_requires_an_explicit_policy_permission(self):
        test_model = "EXAMPLE_OPTIONAL_MODEL_ID"
        self.profile["agent"] = {
            "observed": {"capability_tier": "high", "reasoning_effort": "standard", "model_id": test_model},
        }
        del self.profile["model_policy"]
        default = self.commit()
        rejected = self.invoke(default)
        self.assertEqual(rejected.returncode, 1)
        self.assertIn(b"model_id is forbidden", rejected.stderr)
        self.assertNotIn(test_model.encode(), rejected.stdout + rejected.stderr)

        self.profile["model_policy"] = {"allow_model_id": False}
        explicit = self.invoke(self.commit())
        self.assertEqual(explicit.returncode, 1)
        self.assertNotIn(test_model.encode(), explicit.stdout + explicit.stderr)

        self.profile["model_policy"] = {"allow_model_id": True}
        permitted = self.commit()
        permitted_report, _ = self.read_report(self.invoke(permitted))
        self.assertEqual(permitted_report["agent"]["observed"]["model_id"], test_model)

    def test_rejects_an_unknown_schema_major(self):
        self.profile["schema_version"] = "9.0"
        revision = self.commit()
        result = self.invoke(revision)
        self.assertEqual(result.returncode, 1)
        self.assertNotIn(b"Traceback", result.stdout + result.stderr)

    def test_new_optional_same_major_profile_fields_leave_source_unchanged(self):
        self.profile["schema_version"] = "1.7"
        self.profile["future_extension"] = {"keep": "policy metadata"}
        revision = self.commit()
        before = (self.project / PROFILE).read_bytes()
        self.read_report(self.invoke(revision))
        self.assertEqual((self.project / PROFILE).read_bytes(), before)
        self.assertEqual(self.git("status", "--porcelain"), b"")


if __name__ == "__main__":
    unittest.main()
