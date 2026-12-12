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
            home.write_text(HOME.replace("100,", "101,"))
            self.assertIn("changed", run(1)["next"])
            home.write_text(HOME)
            self.assertEqual(run(0)["cash_change"], result["cash_change"])
