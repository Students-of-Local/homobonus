import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/business-finance/scripts/research.py"
HEADER = "month,field,amount,reference\n"
BIZ = HEADER + """2026-09,sales,400,Sales summary 1
2026-09,business_costs,75,Invoices 2
2026-09,draw_paid,50,Ledger 3
"""
HOME = HEADER + """2026-09,outside_income,100,Pay stubs 1
2026-09,home_costs,120,Receipts 2
2026-09,draw_received,50,Statement 3
"""


class Resume(unittest.TestCase):
    def test_recover_from_new_process_and_detect_drift(self):
        with TemporaryDirectory() as tmp:
            job = Path(tmp) / "new job"

            def run(code, *args):
                with TemporaryDirectory() as cwd:
                    p = subprocess.run([sys.executable, "-B", SCRIPT, job, *args], cwd=cwd,
                                       capture_output=True, text=True)
                self.assertEqual(p.returncode, code, p.stderr + p.stdout)
                return json.loads(p.stdout)

            self.assertIn("business.csv", run(1, "--month", "2026-09")["next"])
            (job / "business.csv").write_text(BIZ)
            home = job / "home.csv"
            for bad in (HOME.replace(",50,", ",51,"), HOME.replace("09,", "10,"),
                        HOME + HOME.splitlines(True)[1], HOME.replace("Pay stubs 1", "")):
                home.write_text(bad)
                self.assertNotIn("cash_change", run(1))
            home.write_text(HOME)
            result = run(0)
            self.assertEqual(result["cash_change"], dict(business="275.00", home="30.00", combined="305.00"))
            self.assertEqual(run(0), result)
            self.assertEqual(result["sources"]["home.csv"]["rows"]["draw_received"], [4, "Statement 3"])
            business, state = job / "business.csv", job / "reconcile.json"
            for source, original, revised in [(home, HOME, HOME.replace(",50,", ",51,")),
                                               (business, BIZ, BIZ.replace("Ledger 3", "Ledger 4")),
                                               (home, HOME, HOME.replace("100,", "101,"))]:
                with self.subTest(revised=revised):
                    source.write_text(revised)
                    rejected = run(1)
                    self.assertNotIn("cash_change", rejected)
                    self.assertIn("start a new job", rejected["next"])
                source.write_text(original)
                self.assertEqual(run(0)["cash_change"], result["cash_change"])
            baseline = state.read_bytes()
            business.write_text(BIZ.replace("400,", "401,"))
            for damaged in (None, {}, {"home.csv": result["sources"]["home.csv"]}):
                with self.subTest(damaged=damaged):
                    state.write_text(json.dumps(dict(json.loads(baseline), accepted=damaged)))
                    self.assertNotIn("cash_change", run(1))
            state.write_bytes(baseline)
            (job / ".checking").mkdir()
            self.assertIn("writer", run(1)["next"])
            self.assertEqual(state.read_bytes(), baseline)

    def test_blank_line_and_edited_locator(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "business.csv").write_text(BIZ.replace(HEADER, HEADER + "\n"))
            (root / "home.csv").write_text(HOME)
            cmd = [sys.executable, "-B", SCRIPT, root]
            source = json.loads(subprocess.check_output(cmd + ["--month", "2026-09"]))["sources"]
            self.assertEqual(source["business.csv"]["rows"]["sales"], [3, "Sales summary 1"])
            path = root / "reconcile.json"
            state = json.loads(path.read_bytes())
            state["accepted"]["business.csv"]["rows"]["sales"][0] = 2
            path.write_text(json.dumps(state))
            result = subprocess.run(cmd, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertIn("Damaged source metadata", json.loads(result.stdout)["next"])
