"""Synthetic scientific provenance and reuse checks on pinned Git objects."""

import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from test_checkpoint_handoff import commit, digest, git

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/research-core/scripts/research_core.py"
sys.path.insert(0, str(SCRIPT.parent))
from context_builder import InvalidProfile
from run_fingerprint import canonical_bytes, canonical_digest

CODE = "model/solver.py"
INPUT = "inputs/source.txt"
RESULT = "results/observed.txt"
CODE_BYTES = b"# synthetic model fixture\n"
INPUT_BYTES = b"synthetic inputs\n"
RESULT_BYTES = b"synthetic observation, not physical evidence\n"
EXCLUSIONS = {
    key: "outside this synthetic fixture"
    for key in ("equations", "materials", "geometry", "mesh", "boundary_conditions", "initial_conditions", "tolerances")
}


def fixture_request():
    return {
        "schema_version": "1.0", "target": "integrated",
        "nodes": {"integrated": {
            "execution": {
                "code": [{"id": "solver-code", "path": CODE, "sha256": digest(CODE_BYTES)}],
                "inputs": [{"id": "data", "path": INPUT, "sha256": digest(INPUT_BYTES)}],
                "configuration": {"steps": ["prepare", "solve"]},
                "solver": {"name": "fixture", "version": "1.0", "options": {"solver_mode": "synthetic"}},
                "units": {"temperature": "K"}, "seed": 7, "precision": "binary64",
                "environment": {"backend": "fixture"},
            },
            "not_applicable": dict(EXCLUSIONS),
        }},
        "reuse": {
            "allow_reuse": True, "fresh_required": False,
            "requirement_ids": ["R1"],
            "scope": {"domain": {"case": "synthetic"}, "conditions": {"temperature": {"value": "1.0", "unit": "K"}}},
            "criteria": [{"id": "G1", "definition": {"maximum": {"value": "0.01", "unit": "K"}}}],
        },
    }


def fixture_evidence(request, execution, revision):
    return {
        "id": "E1", "task_id": "T1", "claim_id": "C1", "claim_type": "numerical_result",
        "local_label": "LOCAL_NUMERIC_ONLY", "verification_state": "verified",
        "review_state": "accepted", "validity": "active", "requirement_ids": ["R1"],
        "source": {"path": RESULT}, "scope": copy.deepcopy(request["reuse"]["scope"]),
        "quantities": [{
            "id": "metric", "value": "0.00500", "unit": "K", "uncertainty": {"value": "0.0001", "unit": "K"},
        }],
        "run": {"id": "original-run", "revision": revision, "target": execution["target"],
                "outcome": "completed", "execution_sha256": execution["execution_sha256"]},
        "artifacts": [{"id": "output", "path": RESULT, "sha256": digest(RESULT_BYTES)}],
        "checks": [{"id": "G1", "definition": copy.deepcopy(request["reuse"]["criteria"][0]["definition"]),
                    "outcome": "pass", "artifact_ids": ["output"]}],
    }


def fixture_profile():
    return {
        "schema_version": "1.0", "project": "fixture",
        "tasks": {"T1": {
            "sources": [
                {"id": "registry", "level": "L2", "path": "evidence.json"},
                {"id": "request", "level": "L2", "path": "run-request.json"},
            ],
            "evidence": {"source_id": "registry", "request_source_id": "request"},
        }},
    }


class CanonicalEncodingTests(unittest.TestCase):
    def test_published_encoding_vectors(self):
        for seed, expected in (
            (7, "618241008a8618b20626dc67ae5e8fef27a33724f0ed4a2accb19c2b2827cc3c"),
            (8, "4ec521c94a92096f037165df47cb05a9a45b7e994b37019b77f97bd8c136ab44"),
        ):
            self.assertEqual(canonical_digest({"seed": seed, "units": {"length": "m"}, "profile": "fingerprint/1"}),
                             expected)

    def test_nfc_keys_quantity_notation_and_sequence_order(self):
        left = {"re\u0301sultat": {"value": "+010.000e-1", "unit": "µm"}, "steps": ["a", "b"]}
        right = {"steps": ["a", "b"], "résultat": {"unit": "µm", "value": "1"}}
        self.assertEqual(canonical_bytes(left), canonical_bytes(right))
        self.assertIn("µm".encode(), canonical_bytes(left))
        self.assertFalse(canonical_bytes(left).endswith(b"\n"))
        right["steps"].reverse()
        self.assertNotEqual(canonical_digest(left), canonical_digest(right))
        self.assertEqual(canonical_bytes({"value": "-0.000", "unit": "K"}), b'{"unit":"K","value":"0"}')
        for bad in ({"a\u0301": 1, "á": 2}, {"value": 0.1, "unit": "K"},
                    {"value": "Infinity", "unit": "K"}, {"float": float("nan")}):
            with self.subTest(value=bad), self.assertRaises(InvalidProfile):
                canonical_bytes(bad)

    def test_vector_and_tensor_quantities_normalize_element_by_element(self):
        left = {"lattice": {"value": ["3.6150", "+3.615", "36.15e-1"], "unit": "angstrom"}}
        right = {"lattice": {"value": ["3.615", "3.615", "3.615"], "unit": "angstrom"}}
        self.assertEqual(canonical_bytes(left), canonical_bytes(right))
        tensor = {"cij": {"value": [["168.40", "121.4"], ["121.4", "168.4"]], "unit": "GPa"}}
        self.assertEqual(canonical_bytes(tensor),
                         b'{"cij":{"unit":"GPa","value":[["168.4","121.4"],["121.4","168.4"]]}}')
        for bad in ([], [["1", "2"], ["3"]], ["1", ["2"]], [[[[["1"]]]]], [1.5]):
            with self.subTest(value=bad), self.assertRaises(InvalidProfile):
                canonical_bytes({"q": {"value": bad, "unit": "GPa"}})


class EvidenceReuseTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name).resolve()
        git(self.root, "init", "--quiet", "-b", "main")
        git(self.root, "config", "core.autocrlf", "false")
        self.request = fixture_request()
        self.profile = fixture_profile()
        self.records = []
        self.write(CODE, CODE_BYTES)
        self.write(INPUT, INPUT_BYTES)
        self.write(RESULT, RESULT_BYTES)
        self.base = self.publish()

    def write(self, name, data):
        file = self.root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)

    def publish(self, document=None):
        self.write("run-request.json", json.dumps(self.request).encode())
        self.write("research-context.json", json.dumps(self.profile).encode())
        wrapper = {"schema_version": "1.0", "records": self.records}
        self.write("evidence.json", json.dumps(wrapper if document is None else document).encode())
        git(self.root, "add", "--all")
        return commit(self.root, "Synthetic snapshot", "--allow-empty")

    def invoke(self, revision, command, *args, code=0):
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(SCRIPT), command, "--project-root", str(self.root),
             "--revision", revision, "--task", "T1", *args],
            capture_output=True, timeout=30,
        )
        self.assertEqual(result.returncode, code, result.stderr.decode(errors="replace") + result.stdout.decode())
        return result

    def report(self, revision, command, *args, code=0):
        return json.loads(self.invoke(revision, command, *args, code=code).stdout)

    def assessed(self, revision, *args, evidence_id="E1", code=0):
        return self.report(revision, "reuse", "--evidence-id", evidence_id, *args, code=code)

    def record_run(self, revision=None):
        revision = revision or self.base
        fingerprint = self.report(revision, "fingerprint")
        self.records.append(fixture_evidence(self.request, fingerprint, revision))
        return fingerprint["execution_sha256"]

    def test_reviewed_evidence_reuses_the_original_run(self):
        sha = self.record_run()
        revision = self.publish()
        report = self.assessed(revision)
        self.assertEqual(report["decision"], "REUSE")
        self.assertEqual(report["evidence_origin"], "reused")
        self.assertEqual(report["original_run"]["id"], "original-run")
        self.assertEqual(report["original_run"]["revision"], self.base)
        self.assertEqual(report["original_run"]["execution_sha256"], sha)
        self.assertEqual(report["criterion_ids"], ["G1"])
        self.assertEqual(git(self.root, "status", "--porcelain"), b"")

    def test_changes_in_code_inputs_and_solver_change_the_fingerprint(self):
        expected = self.report(self.base, "fingerprint")["execution_sha256"]
        self.request["author"] = "excluded metadata"
        self.request["timestamp"] = "fixture"
        self.assertEqual(self.report(self.publish(), "fingerprint")["execution_sha256"], expected)
        config = self.request["nodes"]["integrated"]
        changes = (
            ("solver", {"name": "fixture", "version": "1.1", "options": {"solver_mode": "synthetic"}}),
            ("seed", 8), ("units", {"temperature": "mK"}), ("mesh", {"points": 32}),
        )
        original = copy.deepcopy(config)
        for field, value in changes:
            with self.subTest(field=field):
                config["execution"][field] = value
                config["not_applicable"].pop(field, None)
                self.assertNotEqual(self.report(self.publish(), "fingerprint")["execution_sha256"], expected)
                config.clear()
                config.update(copy.deepcopy(original))
        for field, path, original_bytes in (("code", CODE, CODE_BYTES), ("inputs", INPUT, INPUT_BYTES)):
            with self.subTest(field=field):
                self.write(path, b"changed")
                missing_pin = self.report(self.publish(), "fingerprint", code=2)
                self.assertIn("mismatch", missing_pin["reason"])
                config["execution"][field][0]["sha256"] = digest(b"changed")
                self.assertNotEqual(self.report(self.publish(), "fingerprint")["execution_sha256"], expected)
                self.write(path, original_bytes)
                config.clear()
                config.update(copy.deepcopy(original))

    def test_transitive_invalidation_and_declared_output_bindings(self):
        nodes = self.request["nodes"]
        nodes["leaf"] = copy.deepcopy(nodes["integrated"])
        nodes["middle"] = copy.deepcopy(nodes["integrated"])
        nodes["unused"] = copy.deepcopy(nodes["leaf"])
        nodes["middle"]["dependencies"] = [{"id": "leaf", "input_ids": ["data"]}]
        nodes["integrated"]["dependencies"] = [{"id": "middle", "input_ids": ["data"]}]
        revision = self.publish()
        self.record_run(revision)
        prior = self.report(revision, "fingerprint")["nodes"]
        nodes["leaf"]["execution"]["seed"] = 91
        changed = self.publish()
        current = self.report(changed, "fingerprint")["nodes"]
        self.assertEqual(set(current), {"integrated", "middle", "leaf"})
        self.assertTrue(all(current[ident] != prior[ident] for ident in current))
        self.assertEqual(self.assessed(changed, code=2)["reason_code"], "execution_changed")
        nodes["middle"]["dependencies"][0]["input_ids"] = ["absent"]
        self.assertIn("not bound", self.report(self.publish(), "fingerprint", code=2)["reason"])
        nodes["middle"]["dependencies"][0]["input_ids"] = ["data"]
        nodes["leaf"]["dependencies"] = [{"id": "integrated", "input_ids": ["data"]}]
        self.assertIn("cycle", self.report(self.publish(), "fingerprint", code=2)["reason"])
        nodes["leaf"]["dependencies"][0]["id"] = "missing"
        self.assertIn("missing", self.report(self.publish(), "fingerprint", code=2)["reason"])

    def test_changed_gate_or_domain_refuses_matching_execution(self):
        before = self.record_run()
        policy = self.request["reuse"]
        criterion = copy.deepcopy(policy["criteria"][0]["definition"])
        policy["criteria"][0]["definition"]["maximum"]["value"] = "0.001"
        revision = self.publish()
        self.assertEqual(self.report(revision, "fingerprint")["execution_sha256"], before)
        self.assertEqual(self.assessed(revision, code=2)["reason_code"], "acceptance_unproven")
        policy["criteria"][0]["definition"] = criterion
        policy["scope"]["domain"]["case"] = "outside validated domain"
        revision = self.publish()
        self.assertEqual(self.assessed(revision, code=2)["reason_code"], "applicability_changed")

    def test_bypass_precedes_lookup_and_the_pinned_gate_has_priority(self):
        for purpose in ("independent", "convergence", "falsification", "regression", "diagnostic", "fresh_check"):
            with self.subTest(purpose=purpose):
                self.assertEqual(self.assessed(self.base, "--purpose", purpose, code=2)["decision"], "BYPASS")
        self.assertEqual(self.assessed("0" * 40, "--no-cache", code=2)["reason_code"], "explicit_bypass")
        self.request["reuse"]["fresh_required"] = True
        fresh = self.assessed(self.publish(), "--purpose", "routine", code=2)
        self.assertEqual(fresh["reason_code"], "fresh_required")
        self.request["reuse"]["fresh_required"] = False
        self.request["reuse"]["criteria"][0]["fresh_required"] = True
        self.assertEqual(self.assessed(self.publish(), code=2)["decision"], "BYPASS")
        del self.request["reuse"]["fresh_required"]
        self.assertEqual(self.assessed(self.publish(), code=2)["reason_code"], "policy")

    def test_corrupt_output_dirty_input_and_wrong_checkout_block(self):
        self.record_run()
        revision = self.publish()
        self.write(CODE, b"uncommitted input")
        self.assertIn("uncommitted", self.assessed(revision, code=2)["reason"])
        for flag, reset in (("--assume-unchanged", "--no-assume-unchanged"),
                            ("--skip-worktree", "--no-skip-worktree")):
            with self.subTest(flag=flag):
                git(self.root, "update-index", flag, CODE)
                self.assertIn("hidden", self.assessed(revision, code=2)["reason"])
                git(self.root, "update-index", reset, CODE)
        self.write(CODE, CODE_BYTES)
        self.write(RESULT, b"changed output")
        later = self.publish()
        self.assertIn("artifact mismatch", self.assessed(later, code=2)["reason"])
        self.assertIn("HEAD differs", self.assessed(revision, code=2)["reason"])

    def test_failed_and_superseded_evidence_stays_in_the_index(self):
        self.record_run()
        retired = self.records[0]
        replacement = copy.deepcopy(retired)
        replacement.update(id="E2", supersedes=["E1"])
        replacement["run"]["id"] = "failed-run"
        replacement["run"]["outcome"] = "failed"
        negative = copy.deepcopy(retired)
        negative.update(id="E3", claim_type="hypothesis", local_label="REFUTED")
        negative["checks"][0]["outcome"] = "fail"
        self.records.extend((replacement, negative))
        revision = self.publish()
        indexed = self.report(revision, "evidence", "--claim", "C1")["records"]
        self.assertEqual([row["id"] for row in indexed], ["E1", "E2", "E3"])
        self.assertEqual(indexed[0]["effective_validity"], "superseded")
        self.assertEqual(indexed[1]["run"]["outcome"], "failed")
        self.assertEqual(indexed[1]["claim_type"], "numerical_result")
        self.assertEqual(indexed[1]["local_label"], "LOCAL_NUMERIC_ONLY")
        self.assertEqual(indexed[1]["quantities"][0]["value"], "0.005")
        self.assertEqual(indexed[2]["claim_type"], "hypothesis")
        self.assertEqual(indexed[2]["verification_state"], "verified")
        self.assertEqual(indexed[2]["checks"][0]["outcome"], "fail")
        self.assertEqual(self.assessed(revision, code=2)["reason_code"], "evidence_inactive")
        self.assertEqual(self.assessed(revision, evidence_id="E2", code=2)["reason_code"], "no_completed_run")
        self.assertEqual(self.assessed(revision, evidence_id="E3", code=2)["reason_code"], "acceptance_unproven")

    def test_unavailable_evidence_lineage_blocks_but_independent_branch_can_reuse(self):
        self.record_run()
        child = self.records[0]
        upstream = copy.deepcopy(child)
        upstream.update(id="UP", validity="withdrawn")
        independent = copy.deepcopy(child)
        independent.update(id="UNRELATED")
        child["dependencies"] = ["UP"]
        self.records.extend((upstream, independent))
        revision = self.publish()
        self.assertIn("withdrawn", self.assessed(revision, code=2)["reason"])
        self.assertEqual(self.assessed(revision, evidence_id="UNRELATED")["decision"], "REUSE")
        upstream.update(validity="active")
        upstream["quantities"][0]["uncertainty"] = None
        self.assertIn("quantitative uncertainty", self.assessed(self.publish(), code=2)["reason"])
        upstream.update(validity="active", dependencies=["E1"])
        revision = self.publish()
        self.assertIn("cycle", self.assessed(revision, code=2)["reason"])
        self.assertEqual(self.assessed(revision, evidence_id="UNRELATED")["decision"], "REUSE")

    def test_legacy_record_projection_preserves_original_content(self):
        self.record_run()
        row = self.records[0]
        row["legacy_id"] = row.pop("id")
        row["project_extension"] = "untouched"
        adapter = self.profile["tasks"]["T1"]["evidence"]
        adapter.update(records_pointer="/audit/entries", fields={"id": "/legacy_id"})
        revision = self.publish({"audit": {"entries": self.records}})
        original = (self.root / "evidence.json").read_bytes()
        record, = self.report(revision, "evidence")["records"]
        self.assertEqual(record["id"], "E1")
        self.assertEqual(record["record"]["pointer"], "/audit/entries/0")
        self.assertEqual((self.root / "evidence.json").read_bytes(), original)
        self.assertEqual(self.assessed(revision)["decision"], "REUSE")

    def test_unknown_uncertainty_or_missing_check_proof_refuses_reuse(self):
        self.record_run()
        self.records[0]["quantities"][0]["uncertainty"] = None
        self.assertEqual(self.assessed(self.publish(), code=2)["reason_code"], "uncertainty_unknown")
        self.records[0]["quantities"] = []
        self.assertEqual(self.assessed(self.publish(), code=2)["reason_code"], "uncertainty_unknown")
        self.records[0]["checks"][0]["artifact_ids"] = []
        self.assertEqual(self.assessed(self.publish(), code=2)["reason_code"], "acceptance_unproven")

    def test_markdown_record_and_pinned_provenance(self):
        self.record_run()
        self.records[0]["source"] = {"path": "AUDIT.md", "anchor": "Reviewed source"}
        self.profile["tasks"]["T1"]["sources"][0].update(path="AUDIT.md", anchor="Registry")
        registry = json.dumps({"schema_version": "1.0", "records": self.records})
        appendix = f"\n## Registry\n\n```json research-evidence\n{registry}\n```\n"
        self.write("AUDIT.md", (f"## Reviewed source\n\nSynthetic fixture.\n{appendix}").encode())
        revision = self.publish()
        self.assertEqual(self.report(revision, "evidence")["source"]["anchor"], "Registry")
        self.assertEqual(self.assessed(revision)["decision"], "REUSE")
        self.write("AUDIT.md", appendix.encode())
        self.assertIn("pinned provenance", self.assessed(self.publish(), code=2)["reason"])

    def test_doi_reference_and_tensor_quantity_support_reuse(self):
        self.request["nodes"]["integrated"]["not_applicable"].pop("geometry")
        self.request["nodes"]["integrated"]["execution"]["geometry"] = {
            "lattice": {"value": ["3.615", "3.615", "3.615"], "unit": "angstrom"}}
        self.base = self.publish()
        self.record_run()
        record = self.records[0]
        # SICI DOIs contain characters such as < > ; ( ) that are valid in a DOI suffix.
        record["source"] = {"reference": "doi:10.1002/(SICI)1097-4636(199707)36:1<1::AID-JBM1>3.0.CO;2-T"}
        record["quantities"] = [{
            "id": "cij", "value": [["168.4", "121.4"], ["121.4", "168.4"]], "unit": "GPa",
            "uncertainty": {"value": [["0.8", "0.6"], ["0.6", "0.8"]], "unit": "GPa"},
        }]
        revision = self.publish()
        index = self.report(revision, "evidence")
        self.assertEqual(index["issues"], [])
        self.assertEqual(index["records"][0]["quantities"][0]["value"][0], ["168.4", "121.4"])
        self.assertEqual(self.assessed(revision)["decision"], "REUSE")
        record["quantities"][0]["uncertainty"]["value"] = ["0.8", "0.6"]
        self.assertEqual(self.report(self.publish(), "evidence", code=2)["state"], "INCOMPLETE")
