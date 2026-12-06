"""Run real CLI tests with: python -m unittest -v."""
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
BANK = ROOT / "examples" / "bank.json"
QUOTAS = ROOT / "examples" / "quotas.json"


def run(bank=BANK, quotas=QUOTAS, *extra):
    return subprocess.run(
        [sys.executable, str(ROOT / "worksheet_balance.py"), str(bank), str(quotas), *extra],
        capture_output=True, text=True, encoding="utf-8", check=False,
    )


class WorksheetCLI(unittest.TestCase):
    def test_exact_quotas_with_rerouting(self):
        result = run()
        self.assertEqual(result.returncode, 0, result.stderr)
        payload = json.loads(result.stdout)
        ids = payload["question_ids"]
        self.assertEqual(len(ids), len(set(ids)))
        bank = {q["id"]: q for q in json.loads(BANK.read_text())}
        quotas = json.loads(QUOTAS.read_text())
        for field in ("topic", "difficulty"):
            key = "topics" if field == "topic" else "difficulties"
            self.assertEqual(Counter(bank[q][field] for q in ids), quotas[key])
        self.assertIn("alg-03", ids)

    def test_impossible_despite_equal_totals(self):
        result = run(BANK, ROOT / "examples" / "impossible.json")
        self.assertEqual(result.returncode, 1, result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report["status"], "impossible")
        self.assertEqual((report["max_assignable"], report["required"]), (4, 5))
        self.assertEqual(sum(report["unfilled_topics"].values()), 1)
        self.assertEqual(sum(report["unfilled_difficulties"].values()), 1)
        self.assertNotIn("question_ids", report)

    def test_same_seed_ignores_input_order(self):
        bank = json.loads(BANK.read_text())
        with tempfile.TemporaryDirectory() as temp:
            reordered = Path(temp) / "bank.json"
            reordered.write_text(json.dumps(list(reversed(bank))))
            first = run(BANK, QUOTAS, "--seed", "12")
            second = run(reordered, QUOTAS, "--seed", "12")
            self.assertEqual((first.returncode, second.returncode), (0, 0))
            self.assertEqual(first.stdout, second.stdout)

    def test_different_seeds_can_pick_different_items(self):
        a, b = [json.loads(run(BANK, QUOTAS, "--seed", str(s)).stdout)
                for s in (1, 2)]
        self.assertNotEqual(set(a["question_ids"]), set(b["question_ids"]))

    def test_duplicate_question_id(self):
        bank = json.loads(BANK.read_text())
        with tempfile.TemporaryDirectory() as temp:
            duplicate = Path(temp) / "dup.json"
            duplicate.write_text(json.dumps(bank + [bank[0]]))
            result = run(duplicate)
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate question id", result.stderr)
            self.assertFalse(result.stdout)

    def test_mismatched_quota_totals(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "quotas.json"
            path.write_text('{"topics":{"Algebra":1},"difficulties":{"intro":2}}')
            result = run(BANK, path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("quota totals must match", result.stderr)

    def test_json_duplicate_quota_key(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "quotas.json"
            path.write_text('{"topics":{"Algebra":1,"Algebra":2},"difficulties":{"intro":2}}')
            result = run(BANK, path)
            self.assertEqual(result.returncode, 2)
            self.assertIn("duplicate JSON key", result.stderr)

    def test_zero_quotas(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "quotas.json"
            path.write_text('{"topics":{"Algebra":0},"difficulties":{"intro":0}}')
            result = run(BANK, path)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["question_ids"], [])


if __name__ == "__main__":
    unittest.main()
