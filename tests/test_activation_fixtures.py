import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ActivationFixtures(unittest.TestCase):
    def test_cases_are_runnable_and_route_to_valid_references(self):
        cases = json.loads((ROOT / "tests/activation-cases.json").read_text(encoding="utf-8"))
        self.assertEqual(len({case["id"] for case in cases}), len(cases))
        self.assertEqual({case["expected_activation"] for case in cases}, {True, False})
        for case in cases:
            with self.subTest(case=case["id"]):
                self.assertTrue(case["prompt"] and case["must_observe"])
                self.assertNotIn("research-core", case["prompt"].lower())
                self.assertEqual(bool(case["required_references"]), case["expected_activation"])
                for reference in case["required_references"]:
                    self.assertTrue((ROOT / f"skills/research-core/references/{reference}.md").is_file())
