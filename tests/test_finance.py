"""Offline checks for the shared household and business entry point."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/business-finance/scripts/finance.py"
MONTH = dict(sales="1000", business_costs="100", draw_paid="200", outside_income="50",
             home_costs="80", draw_received="200")
PAY = {"tool": "budget_add_income", "args": {"name": "Job", "amount": 900, "frequency": "biweekly"}}
SUMMARY = {"tool": "budget_summary", "args": {}}


class TestFinance(unittest.TestCase):
    def run_cli(self, *args, data=None, rc=0):
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, "-B", SCRIPT, *args], cwd=tmp, text=True,
                               capture_output=True, input=data if isinstance(data, str) else json.dumps(data),
                               env=dict(os.environ, ERASTUS_HOME=tmp))
            self.assertEqual(p.returncode, rc, p.stdout + p.stderr)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            out = json.loads(p.stdout)
            if rc:
                self.assertEqual(set(out), {"error"})
            return out

    def test_draw_cancels(self):
        self.assertEqual(self.run_cli("reconcile", data=MONTH),
                         dict(business="700.00", home="170.00", combined="870.00"))
        cents = dict(zip(MONTH, ("1000.01", "100.02", "200.03", "50.04", "80.05", "200.03")))
        self.assertEqual(self.run_cli("reconcile", data=cents),
                         dict(business="699.96", home="170.02", combined="869.98"))

    def test_incomplete_and_invalid_ledgers(self):
        for data in [{k: v for k, v in MONTH.items() if k != "draw_received"},
                     dict(MONTH, draw_received="199.99"), dict(MONTH, surprise="0"),
                     dict(MONTH, draw_paid="1.001", draw_received="1.001"),
                     '{"sales":"1",' + json.dumps(MONTH)[1:],
                     *[dict(MONTH, sales=x) for x in (None, True, "-1", "NaN", "1e2", "9"*13)]]:
            with self.subTest(data=data):
                self.run_cli("reconcile", data=data, rc=2)

    def test_batch_is_ephemeral(self):
        self.assertEqual(self.run_cli("batch", data=[PAY, SUMMARY])[1]["income"], "1950.00")
        self.assertEqual(self.run_cli("batch", data=[SUMMARY])[0]["income"], "0.00")
        for tool in ["budget_save", "budget_load", "tax_start", "tax_compute", "give_compare", "unknown"]:
            self.run_cli("batch", data=[dict(tool=tool, args={"name": "home"})], rc=2)
        for args in [{"unknown": 1}, dict(PAY["args"], amount=True), dict(PAY["args"], amount=float("inf"))]:
            self.run_cli("batch", data=[PAY, dict(PAY, args=args)], rc=2)
        error = self.run_cli("batch", data=[PAY, dict(SUMMARY, args={"unknown": 1})], rc=2)
        self.assertIn("Call 2", error["error"])

    def test_tools_and_business(self):
        tools = self.run_cli("tools")
        self.assertFalse(any(t.startswith("tax_") for t in tools))
        self.assertNotIn("aid_sai_from_taxes", tools)
        for prefix in ("aid", "budget", "debt", "give", "income", "save"):
            self.assertTrue(any(t.startswith(prefix + "_") for t in tools))
        self.assertIn("amount", self.run_cli("schema", "budget_add_income")["parameters"]["required"])
        self.assertTrue(self.run_cli("business", "margin", "--price", "120", "--cost", "45", "--json"))
