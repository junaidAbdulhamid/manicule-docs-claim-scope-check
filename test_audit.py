import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from audit import audit

ROOT = Path(__file__).resolve().parent
DEMO = json.loads((ROOT / "demo.json").read_text())
CLAIM = DEMO["claims"][0]
SOURCE = DEMO["sources"][1]


class AuditTests(unittest.TestCase):
    def check(self, claim=None, sources=None):
        return audit({"claims": [claim or CLAIM], "sources": sources or [SOURCE]})["claims"][0]

    def test_demo(self):
        self.assertEqual(audit(DEMO)["counts"], {"CONFLICT": 1, "SCOPE_MISMATCH": 1, "VERIFIED": 1})

    def test_only_matching_scope_supports(self):
        self.assertEqual(self.check()["status"], "VERIFIED")

    def test_wrong_plan_and_release_are_distinct(self):
        row = self.check(sources=[dict(SOURCE, plan="starter", release="2.3.0")])
        self.assertEqual(row["status"], "SCOPE_MISMATCH")
        self.assertEqual(row["evidence"], {"team-help": ["WRONG_PLAN", "WRONG_RELEASE"]})

    def test_wrong_capability_cannot_pass(self):
        row = self.check(sources=[dict(SOURCE, capability="manual-pdf")])
        self.assertEqual(row["evidence"], {"team-help": ["WRONG_CAPABILITY"]})

    def test_negative_supported(self):
        row = self.check(dict(CLAIM, enabled=False), [dict(SOURCE, enabled=False)])
        self.assertEqual(row["status"], "VERIFIED")

    def test_negative_source_contradicts_positive_claim(self):
        self.assertEqual(self.check(sources=[dict(SOURCE, enabled=False)])["status"], "CONFLICT")

    def test_support_does_not_hide_conflict(self):
        row = self.check(dict(CLAIM, cites=["team-help", "opposite"]),
                         [SOURCE, dict(SOURCE, id="opposite", enabled=False)])
        self.assertEqual(row["status"], "CONFLICT")

    def test_old_version_is_not_a_contradiction(self):
        row = self.check(dict(CLAIM, cites=["team-help", "old"]),
                         [SOURCE, dict(SOURCE, id="old", enabled=False, release="2.3.0")])
        self.assertEqual(row["status"], "MIXED_SCOPE")

    def test_unknown_source_not_ignored(self):
        self.assertEqual(self.check(dict(CLAIM, cites=["team-help", "missing"]))["status"], "MISSING_SOURCE")

    def test_duplicate_source_fails(self):
        with self.assertRaisesRegex(ValueError, "duplicate ID"):
            self.check(sources=[SOURCE, SOURCE])

    def test_duplicate_citation_fails(self):
        with self.assertRaisesRegex(ValueError, "duplicate citation"):
            self.check(dict(CLAIM, cites=["team-help", "team-help"]))

    def test_truthy_strings_not_allowed(self):
        with self.assertRaisesRegex(ValueError, "boolean"):
            self.check(dict(CLAIM, enabled="false"))

    def test_version_ranges_not_allowed(self):
        with self.assertRaisesRegex(ValueError, "exact"):
            self.check(dict(CLAIM, release="2.x"))

    def test_output_stable_if_input_order_changes(self):
        changed = copy.deepcopy(DEMO)
        for group in changed.values():
            group.reverse()
        for claim in changed["claims"]:
            claim["cites"].reverse()
        self.assertEqual(audit(changed), audit(DEMO))

    def run_cli(self, data):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "input.json"
            path.write_text(data)
            return subprocess.run([sys.executable, str(ROOT / "audit.py"), str(path)],
                                  capture_output=True, text=True)

    def test_cli_exit_zero_for_verified(self):
        p = self.run_cli(json.dumps({"claims": [CLAIM], "sources": [SOURCE]}))
        self.assertEqual(p.returncode, 0)
        self.assertEqual(json.loads(p.stdout)["counts"], {"VERIFIED": 1})

    def test_cli_exit_one_for_demo(self):
        p = self.run_cli(json.dumps(DEMO))
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout), audit(DEMO))

    def test_cli_rejects_duplicate_json_keys(self):
        p = self.run_cli('{"claims":[],"claims":[],"sources":[]}')
        self.assertEqual(p.returncode, 2)
        self.assertFalse(p.stdout)
        self.assertIn("duplicate JSON key", p.stderr)

    def test_cli_rejects_oversize(self):
        p = self.run_cli(" " * 262145)
        self.assertEqual(p.returncode, 2)
        self.assertIn("input exceeds", p.stderr)


if __name__ == "__main__":
    unittest.main()
