"""Unit tests for Homobonus repository checks and biz_calc.py CLI."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
BIZ_CALC = REPO_ROOT / "skills" / "business-finance" / "scripts" / "biz_calc.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "skills" / "business-finance" / "scripts"))

import biz_calc  # noqa: E402
import check  # noqa: E402


def _run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(BIZ_CALC), *args],
        capture_output=True,
        text=True,
        check=False,
    )


class TestRepoCheck(unittest.TestCase):
    def test_live_repo_passes(self) -> None:
        errors = check.run_checks(REPO_ROOT)
        self.assertEqual(errors, [], f"Unexpected check errors: {errors}")

    def test_negative_control_root_skill_drift(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, copy_root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            (copy_root / "SKILL.md").write_text("---\nname: homobonus\ndescription: Use when drifted.\n---\n", encoding="utf-8")
            errors = check.run_checks(copy_root)
            self.assertTrue(any("not byte-identical" in e for e in errors), errors)

    def test_negative_control_em_dash_outside_fence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, copy_root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            target = copy_root / "skills" / "sales" / "SKILL.md"
            target.write_text(target.read_text(encoding="utf-8") + "\nBad dash \u2014 here.\n", encoding="utf-8")
            errors = check.run_checks(copy_root)
            self.assertTrue(any("em or en dash" in e for e in errors), errors)

    def test_negative_control_missing_reference_and_bad_front_matter(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, copy_root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            target = copy_root / "skills" / "marketing" / "SKILL.md"
            target.write_text(
                "---\nname: wrong-name\ndescription: Does not start with trigger.\n---\n"
                "See references/does-not-exist.md for details.\n",
                encoding="utf-8",
            )
            errors = check.run_checks(copy_root)
            self.assertTrue(any("directory name" in e for e in errors), errors)
            self.assertTrue(any("Use when" in e for e in errors), errors)
            self.assertTrue(any("does-not-exist.md" in e for e in errors), errors)

    def test_negative_control_privacy_leak_and_bad_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            copy_root = Path(tmp) / "repo"
            shutil.copytree(REPO_ROOT, copy_root, ignore=shutil.ignore_patterns(".git", "__pycache__"))
            leak_file = copy_root / "README.md"
            synthetic_path = "/" + "Users" + "/alice/secret"
            leak_file.write_text(
                leak_file.read_text(encoding="utf-8") + f"\nPath: {synthetic_path}\nToken: secretorgtoken\n",
                encoding="utf-8",
            )
            manifest = copy_root / ".cursor-plugin" / "plugin.json"
            manifest.write_text('{"name": "wrong-plugin"}', encoding="utf-8")
            errors = check.run_checks(copy_root, extra_blocked_tokens=("secretorgtoken",))
            self.assertTrue(any("local path match" in e for e in errors), errors)
            self.assertTrue(any("blocked private identifier" in e for e in errors), errors)
            self.assertTrue(any("wrong-plugin" in e for e in errors), errors)


class TestBizCalc(unittest.TestCase):
    def test_margin_cli_json_and_zero_cost(self) -> None:
        proc = _run_cli("margin", "--price", "120", "--cost", "45", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["gross_profit"], 75.0)
        self.assertEqual(data["gross_margin_pct"], 62.5)
        self.assertAlmostEqual(data["markup_pct"], 166.67, places=2)
        self.assertTrue(data["profitable"])

        zero_cost = biz_calc.calc_margin(price=50.0, cost=0.0)
        self.assertIsNone(zero_cost["markup_pct"])
        self.assertEqual(zero_cost["gross_margin_pct"], 100.0)

    def test_breakeven_and_edge_cases(self) -> None:
        proc = _run_cli("breakeven", "--fixed-costs", "12000", "--price", "80", "--variable-cost", "30", "--json")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["contribution_margin_per_unit"], 50.0)
        self.assertEqual(data["breakeven_units_whole"], 240)
        self.assertEqual(data["breakeven_revenue"], 19200.0)

        # Variable cost >= price must fail cleanly
        bad = _run_cli("breakeven", "--fixed-costs", "1000", "--price", "30", "--variable-cost", "30")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("price must exceed variable_cost", bad.stderr)

    def test_runway_burning_and_profitable(self) -> None:
        proc = _run_cli(
            "runway", "--cash", "180000", "--monthly-revenue", "25000", "--monthly-expenses", "40000", "--json"
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["net_monthly_burn"], 15000.0)
        self.assertEqual(data["runway_months"], 12.0)
        self.assertEqual(data["status"], "burning_cash")

        pos = biz_calc.calc_runway(cash=50000, monthly_revenue=30000, monthly_expenses=20000)
        self.assertIsNone(pos["runway_months"])
        self.assertEqual(pos["net_monthly_surplus"], 10000.0)
        self.assertEqual(pos["status"], "cash_flow_positive_or_breakeven")

    def test_quote_fixed_and_hourly(self) -> None:
        proc = _run_cli(
            "quote",
            "--hours",
            "40",
            "--rate",
            "150",
            "--mode",
            "fixed",
            "--buffer",
            "1.2",
            "--passthrough",
            "250",
            "--deposit-pct",
            "0.5",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["base_labor"], 6000.0)
        self.assertEqual(data["scope_buffer_amount"], 1200.0)
        self.assertEqual(data["total_quote"], 7450.0)
        self.assertEqual(data["deposit_due"], 3725.0)

        hourly = biz_calc.calc_quote(hours=10, rate=100, mode="hourly", buffer_multiplier=1.5, passthrough=50)
        self.assertEqual(hourly["labor_total"], 1000.0)
        self.assertEqual(hourly["total_quote"], 1050.0)

    def test_unit_econ_and_invalid_churn(self) -> None:
        proc = _run_cli(
            "--json",
            "unit-econ",
            "--arpa",
            "200",
            "--gross-margin",
            "0.8",
            "--monthly-churn",
            "0.04",
            "--cac",
            "1200",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["monthly_gross_profit_per_account"], 160.0)
        self.assertEqual(data["avg_customer_lifetime_months"], 25.0)
        self.assertEqual(data["ltv"], 4000.0)
        self.assertAlmostEqual(data["ltv_to_cac"], 3.33, places=2)
        self.assertEqual(data["cac_payback_months"], 7.5)

        bad = _run_cli("unit-econ", "--arpa", "200", "--gross-margin", "0.8", "--monthly-churn", "0", "--cac", "1000")
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("monthly_churn", bad.stderr)

    def test_landed_cost_with_target_price_and_defect_rate(self) -> None:
        proc = _run_cli(
            "landed-cost",
            "--unit-price",
            "10",
            "--quantity",
            "1000",
            "--freight",
            "1500",
            "--tariff-rate",
            "0.20",
            "--customs-fees",
            "300",
            "--insurance",
            "100",
            "--packaging-per-unit",
            "0.50",
            "--tooling",
            "600",
            "--defect-rate",
            "0.05",
            "--target-price",
            "40",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        # goods=10000, pkg=500, duty=2000, freight=1500, customs=300, ins=100, tooling=600 -> total=15000
        self.assertEqual(data["total_batch_cost"], 15000.0)
        self.assertEqual(data["sellable_units"], 950.0)
        self.assertEqual(data["landed_cost_per_ordered_unit"], 15.0)
        self.assertAlmostEqual(data["landed_cost_per_sellable_unit"], 15.7895, places=4)
        self.assertAlmostEqual(data["gross_margin_pct"], 60.53, places=2)

        bad_defect = _run_cli("landed-cost", "--unit-price", "10", "--quantity", "100", "--defect-rate", "1.0")
        self.assertNotEqual(bad_defect.returncode, 0)
        self.assertIn("defect_rate", bad_defect.stderr)

    def test_reorder_max_minus_average_and_explicit(self) -> None:
        proc = _run_cli(
            "reorder",
            "--daily-sales",
            "20",
            "--lead-time-days",
            "30",
            "--max-daily-sales",
            "30",
            "--max-lead-time-days",
            "40",
            "--on-hand",
            "900",
            "--json",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        # lead demand = 600, safety = 1200 - 600 = 600, ROP = 1200
        self.assertEqual(data["lead_time_demand"], 600.0)
        self.assertEqual(data["safety_stock"], 600.0)
        self.assertEqual(data["reorder_point_units"], 1200)
        self.assertEqual(data["days_of_supply"], 45.0)
        self.assertTrue(data["reorder_now"])

        explicit = biz_calc.calc_reorder(daily_sales=10, lead_time_days=14, safety_stock=50, on_hand=250)
        self.assertEqual(explicit["reorder_point_units"], 190)
        self.assertFalse(explicit["reorder_now"])

    def test_invalid_negative_inputs_rejected(self) -> None:
        for cmd in (
            ("margin", "--price", "0", "--cost", "10"),
            ("margin", "--price", "10", "--cost", "-1"),
            ("runway", "--cash", "-500", "--monthly-revenue", "100", "--monthly-expenses", "200"),
            ("quote", "--hours", "10", "--rate", "100", "--mode", "fixed", "--buffer", "0.8"),
            ("landed-cost", "--unit-price", "10", "--quantity", "0"),
            ("reorder", "--daily-sales", "10", "--lead-time-days", "14", "--max-daily-sales", "5"),
        ):
            proc = _run_cli(*cmd)
            self.assertNotEqual(proc.returncode, 0, f"Expected error for {cmd}")


if __name__ == "__main__":
    unittest.main()
