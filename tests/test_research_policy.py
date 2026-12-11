import json
from pathlib import Path
import unittest


SKILL = Path(__file__).resolve().parents[1] / "skills/research-core"


def example_table(reference, heading):
    text = (SKILL / "references" / reference).read_text(encoding="utf-8")
    section = text.split(f"\n## {heading}\n", 1)[1].split("\n## ", 1)[0]
    rows = [line.strip("|").split("|") for line in section.splitlines() if line.startswith("|")]
    return {case.strip(): tuple(cell.strip() for cell in values) for case, *values in rows[2:]}


class ResearchPolicyFixtures(unittest.TestCase):
    """Check the examples shipped with the skill without invoking an agent."""

    def test_claim_type_verification_and_criterion_are_independent(self):
        examples = example_table("scientific-audit.md", "Claim-to-evidence examples")
        self.assertEqual(
            examples["Negative result refutes a mechanism"],
            ("Hypothesis", "Counterexample independently checked", "Failed"),
        )
        self.assertEqual(
            examples["Approximate value without an executed calculation"],
            ("Estimate", "Check not performed", "Pending"),
        )
        self.assertEqual(
            examples["A published value with its table locator"],
            ("Fact attributed to a source", "Source and locator checked", "Not applicable"),
        )
        self.assertEqual(
            examples["Solver output with a passing convergence check"],
            ("Numerical result", "Convergence checked", "Experimental validation pending"),
        )
        self.assertEqual(
            examples["Legacy numerical result with no supporting check"],
            ("Numerical result", "Unknown", "Pending"),
        )

    def test_matching_fingerprint_does_not_replace_required_new_checks(self):
        examples = example_table("scientific-audit.md", "Freshness and reuse examples")
        self.assertEqual(
            examples["Software completion requires a fresh check"],
            ("Yes", "Execute the required check on the current revision"),
        )
        self.assertEqual(
            examples["Scientific gate requires independent reproduction"],
            ("Yes", "Run an independent reproduction"),
        )
        self.assertEqual(
            examples["Scientific gate permits reuse and prior evidence remains applicable"],
            ("Yes", "Cite the prior run and record reused evidence"),
        )
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("even with a matching fingerprint", skill)

    def test_restricted_saved_model_record_uses_local_fields(self):
        text = (SKILL / "references/model-selection.md").read_text(encoding="utf-8")
        raw_record = text.split("```json\n", 1)[1].split("\n```", 1)[0]
        self.assertEqual(json.loads(raw_record), {"model_tier": "advanced", "reasoning_effort": "high"})
