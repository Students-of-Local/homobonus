"""Offline checks for the shared household and business entry point."""
import json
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


FILER = dict(agi=0, income_earned_from_work=0, income_tax_paid=0, ira_deductions=0, tax_exempt_interest=0,
             untaxed_ira=0, ira_rollover=0, untaxed_pension=0, pension_rollover=0, foreign_income_exclusion=0,
             taxable_grants=0, education_credits=0, work_study=0, schedule_c_net=0, eitc=False, schedules_abdefh=False)


def call(tool, **args):
    return dict(tool=tool, args=args)


class TestFinance(unittest.TestCase):
    def run_cli(self, *args, data=None, rc=0):
        with tempfile.TemporaryDirectory() as tmp:
            p = subprocess.run([sys.executable, "-BES", SCRIPT, *args], cwd=tmp, text=True,
                               capture_output=True, input=data if isinstance(data, str) else json.dumps(data),
                               env={"HOME": tmp, "ERASTUS_HOME": tmp})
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
        for received in ("199.99", "200.01"):
            self.assertIn("Draw mismatch", self.run_cli("reconcile", data=dict(MONTH, draw_received=received), rc=2)["error"])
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
        for args in [{"unknown": 1}, dict(PAY["args"], amount=True), dict(PAY["args"], amount=float("inf"))]:
            self.run_cli("batch", data=[PAY, dict(PAY, args=args)], rc=2)
        error = self.run_cli("batch", data=[PAY, dict(SUMMARY, args={"unknown": 1})], rc=2)
        self.assertIn("Call 2", error["error"])

    def test_tools_and_business(self):
        tools = self.run_cli("tools")
        self.assertFalse(any(t.startswith("tax_") for t in tools))
        for entry in (call("budget_save", name="home"), call("budget_load", name="home"),
                      call("give_compare"), call("aid_sai_from_taxes", role="student"),
                      call("tax_start", filing_status="single", taxpayer_dob="2000-01-01"),
                      call("tax_compute"), call("unknown")):
            self.assertNotIn(entry["tool"], tools)
            self.run_cli("schema", entry["tool"], rc=2)
            self.assertIn("listed tool", self.run_cli("batch", data=[entry], rc=2)["error"])
        for prefix in ("aid", "budget", "debt", "give", "income", "save"):
            self.assertTrue(any(t.startswith(prefix + "_") for t in tools))
        self.assertIn("amount", self.run_cli("schema", "budget_add_income")["parameters"]["required"])
        self.assertEqual(self.run_cli("business", "margin", "--price", "120", "--cost", "45", "--json")["gross_margin_pct"], 62.5)
        income, giving = self.run_cli("batch", data=[call("income_hourly_to_yearly", hourly_rate=10, hours_per_week=40),
                                                     call("give_list")])
        self.assertEqual((income["annual"], giving["count"]), ("20800.00", 0))

    def test_sai_contributors(self):
        for dep, lead in [(True, "parent"), (False, "student")]:
            start = [call("aid_sai_start", dependent=dep, married=True, family_size=2 + dep, award_year="2027-28")]
            if dep:
                start.append(call("aid_sai_add_person", role="student", filed_taxes=False))
            separate = call("aid_sai_add_person", role=lead, filed_taxes=True, filing_status="mfs", **dict(FILER, agi=12000))
            joint = call("aid_sai_add_person", role=lead, filed_taxes=True, filing_status="mfj", joint_return=True, **dict(FILER, agi=12000))
            spouse = call("aid_sai_add_person", role=lead + "_spouse", filed_taxes=False)
            compute = call("aid_sai_compute")
            for bad in ([separate, compute], [joint, spouse], [spouse, joint]):
                with self.subTest(dep=dep, calls=bad):
                    self.assertIn("spouse", self.run_cli("batch", data=start + bad, rc=2)["error"])
            for good in ([joint], [separate, spouse], [spouse, separate]):
                self.assertIn("sai", self.run_cli("batch", data=start + good + [compute])[-1])

    def test_promotion_and_amortization_boundaries(self):
        # $20 in month one, then $10.20 in month two at the regular rate.
        promo = call("card_disclosure", balance=30, apr=24, promo_apr=0, promo_months=1)
        result = self.run_cli("batch", data=[promo])[0]
        self.assertEqual((result["first_interest"], result["total_cost"]), ("0.00", "30.20"))
        loan = dict(apr=0, payment=1)
        schedule = self.run_cli("batch", data=[call("debt_amortize", principal=600, **loan)])[0]
        self.assertEqual((schedule["months"], schedule["total_paid"], schedule["last_row"]["balance"]), (600, "600.00", "0.00"))
        self.assertIn("600", self.run_cli("batch", data=[call("debt_amortize", principal=601, **loan)], rc=2)["error"])

    def test_promo_payment_replays_to_zero(self):
        for rate in (0, 12):
            args = dict(balance=100, current_apr=18, monthly_payment=10, fee_percent=0, promo_apr=rate, promo_months=3, go_to_apr=24)
            payment = self.run_cli("batch", data=[call("card_compare_offer", **args)])[0]["payment_to_clear_by_promo_end"]
            args["monthly_payment"] = float(payment)
            replay = self.run_cli("batch", data=[call("card_compare_offer", **args)])[0]
            self.assertEqual(replay["balance_when_promo_ends"], "0.00")

    def test_snap_net_basis(self):
        args = dict(household_size=1, age_60_plus=True, monthly_gross=2661)
        calls = [call("aid_benefit_screen", **args)] + [call("aid_benefit_screen", monthly_net=n, **args) for n in (1330, 1331)]
        results = [r["programs"][0] for r in self.run_cli("batch", data=calls)]
        self.assertEqual([r["status"] for r in results], ["review", "under_limit", "over_limit"])
        for r, net in zip(results[1:], (1330, 1331)):
            self.assertEqual((r["limit_basis"], r["your_amount"], r["limit"]), ("monthly net income", net, 1330))

    def test_setup_age(self):
        calls = [call("save_compare", has_ssn=True, setup_year=2026, child_birth_year=y) for y in (2009, 2008)]
        calls.extend([call("save_compare", has_ssn=True), call("save_compare", setup_year=2026, child_birth_year=2009)])
        self.assertEqual([next(a["fits"] for a in r["accounts"] if a["account"] == "Trump account")
                          for r in self.run_cli("batch", data=calls)], [True, False, "ask", "ask"])

    def test_budget_names_and_list_snapshots(self):
        goal = call("goal_add", name="Car", target=200, target_date="2027-02-01", as_of="2027-01-01")
        expense = call("budget_add_expense", name="car", amount=10, category="needs", frequency="monthly")
        for pair in ([goal, expense], [expense, goal]):
            self.run_cli("batch", data=pair, rc=2)
        remove = call("budget_remove_item", name="CAR")
        self.assertEqual(self.run_cli("batch", data=[goal, remove, expense])[1]["from"], "goals")
        debt = call("debt_add", name="Car", kind="auto", balance=200, apr=5, min_payment=10)
        history = self.run_cli("batch", data=[debt, call("debt_list"), call("debt_remove", name="Car"), call("debt_list")])
        self.assertEqual([len(history[i]["debts"]) for i in (1, 3)], [1, 0])

    def test_term_limits_before_schedule_creation(self):
        apr = dict(amount_financed=1000, payment=100, frequency="monthly",
                   loan_date="2025-01-01", first_payment_date="2025-02-01")
        offer = dict(balance=100, current_apr=18, monthly_payment=10, fee_percent=0, promo_apr=0, go_to_apr=24)
        for term in (-1, 601):
            for entry in [call("debt_loan_apr", number_of_payments=term, **apr),
                          call("card_compare_offer", promo_months=term, **offer),
                          call("card_disclosure", balance=100, apr=24, promo_apr=0, promo_months=term)]:
                with self.subTest(entry=entry):
                    self.assertIn("600", self.run_cli("batch", data=[entry], rc=2)["error"])
        self.assertIn("apr", self.run_cli("batch", data=[call("debt_loan_apr", number_of_payments=12, **apr)])[0])

    def test_nested_schema(self):
        gift = dict(donee="Child", amount=95000, kind="qtp_529", elect_5yr=False)
        self.run_cli("batch", data=[call("gift_check", year=2025, gifts=[gift])])
        for malformed in (dict(gift, elect_5yr="false"), dict(gift, kind="other"), dict(gift, amount=True),
                          dict(gift, typo=True), {"amount": 10}, 10):
            with self.subTest(item=malformed):
                error = self.run_cli("batch", data=[call("gift_check", year=2025, gifts=[gift, malformed])], rc=2)
                self.assertIn("gifts[1]", error["error"])

    def test_both_paths_must_have_prepared_returns(self):
        from unittest.mock import patch
        sys.path.insert(0, str(SCRIPT.parent))
        self.addCleanup(sys.path.pop, 0)
        from erastus.finance.giving import engine as giving
        from erastus.finance.income import engine as income
        good = dict(outcome="prepared", lines={"f1040.11b": 10000}, flags=[])
        salary = {"w2": [{"box1": 80000, "box2": 10000}]}
        with patch.object(income, "compute", side_effect=[good, dict(good, lines={"f1040.22": 50, "f1040.37": 0})]):
            estimate = income.setaside(salary, 500, "self_employment")
        self.assertEqual(estimate["marginal_total"], 50)
        self.assertNotIn("dollars owed", str(estimate["flags"]))
        with patch.object(income, "compute", side_effect=[good, dict(good, lines={"f1040.22": 5000})]):
            business = income.setaside({}, 100000 - 80000, "self_employment")
        self.assertEqual((business["set_aside_percent"], business["set_aside_dollars"]), (25, 5000))
        self.assertIn("set_aside_percent to net profit", " ".join(income.checklist("side_business")))
        for outcome in ("refused", "needs_human", "invalid"):
            bad = (dict(outcome=outcome, errors=["Verify the input"]) if outcome == "invalid" else
                   dict(outcome=outcome, lines={}, flags=[dict(level="refuse", code="unknown", message="Verify the input", cite="")]))
            for path, run in [("erastus.finance.taxes.engine.compute", lambda: giving.compare({}, [])),
                              ("erastus.finance.income.engine.compute", lambda: income.setaside({}, 100, "wages"))]:
                for i in (0, 1):
                    with self.subTest(path=path, outcome=outcome, index=i):
                        results = [good, good]
                        results[i] = bad
                        with patch(path, side_effect=results):
                            result = run()
                        self.assertEqual(set(result), {"error"})
                        self.assertIn("Verify the input", result["error"])

    def test_gift_year_and_coverdell_age(self):
        gifts = [dict(donee="Spouse", amount=192000, kind="spouse_noncitizen")]
        self.run_cli("batch", data=[call("gift_check", gifts=gifts)], rc=2)
        results = self.run_cli("batch", data=[call("gift_check", year=y, gifts=gifts) for y in (2025, 2026)])
        self.assertEqual([r["form_709_required"] for r in results], [True, False])
        calls = [call("save_compare", child_birth_year=2008, setup_year=y) for y in (2025, 2026, 2027)]
        self.assertEqual([next(a["fits"] for a in r["accounts"] if a["account"] == "Coverdell ESA")
                          for r in self.run_cli("batch", data=calls + [call("save_compare")])], [True, "ask", False, "ask"])

    def test_apr_tolerance_uses_full_precision(self):
        loan = call("debt_loan_apr", amount_financed=100000, payment=110124, frequency="yearly", number_of_payments=1,
                    loan_date="2025-01-01", first_payment_date="2026-01-01", disclosed_apr=9.998)
        result = self.run_cli("batch", data=[loan])[0]
        self.assertEqual((result["apr"], result["within_tolerance"]), ("10.12", False))

    def test_annual_529_election(self):
        def gift(amount, elected=True):
            return dict(donee="Child", amount=amount, kind="qtp_529", elect_5yr=elected)
        for total in (30000, 120000):
            single, split = self.run_cli("batch", data=[call("gift_check", year=2025, gifts=gifts)
                for gifts in ([gift(total)], [gift(total // 2), gift(total // 2)])])
            self.assertEqual(single, split)
        self.run_cli("batch", data=[call("gift_check", year=2025, gifts=[gift(15000), gift(15000, False)])], rc=2)

    def test_giving_limits_only_for_supported_donations(self):
        for year in (2025, 2026):
            donation = call("give_add", date=f"{year}-01-05", amount=1000, kind="cash", organization="Charity")
            limits = call("give_limits", agi=100000, year=year)
            if year == 2025:
                result = self.run_cli("batch", data=[donation, limits])[1]
                self.assertEqual((result["year"], result["allowed_total"]), (2025, 1000))
            else:
                for request in (limits, call("give_limits", agi=100000)):
                    self.run_cli("batch", data=[donation, request], rc=2)

    def test_dependency_requires_answers(self):
        def assess(**answers):
            return call("aid_dependency_check", award_year="2027-28", **answers)
        partial, adult, veteran = self.run_cli("batch", data=[assess(), assess(birth_date="1990-01-01"), assess(veteran=True)])
        self.assertEqual([r["status"] for r in (partial, adult, veteran)], ["incomplete", "independent", "independent"])
        answers = dict.fromkeys(partial["missing"], False)
        answers["birth_date"] = "2010-01-01"
        self.assertEqual(self.run_cli("batch", data=[assess(**answers)])[0]["status"], "dependent")
        del answers["married"]
        self.assertEqual(self.run_cli("batch", data=[assess(**answers)])[0]["missing"], ["married"])

    def test_unpaid_comparison_has_balance_and_horizon(self):
        debt = call("debt_add", kind="credit_card", name="Card", balance=1000, apr=24, min_payment=10)
        result = self.run_cli("batch", data=[debt, call("debt_compare")])[1]
        self.assertNotIn("fastest", result)
        for row in result["summary"].values():
            self.assertFalse(row["paid_off"])
            self.assertEqual(row["months_simulated"], 600)
            self.assertGreater(float(row["balance_remaining"]), 0)
            self.assertEqual(row["flags"][0]["level"], "review")

    def test_semimonthly_schedule_crosses_february(self):
        pay = dict(name="Pay", amount=100, frequency="semimonthly", next_date="2027-01-31")
        flow = call("budget_cash_flow", start="2027-01-31", start_balance=0, months=2,
                    one_time=[dict(name="Bill", amount=150, date="2027-02-16", kind="expense")])
        for days in (None, [15], [1, 15], [15, 32]):
            args = pay if days is None else dict(pay, semimonthly_days=days)
            self.run_cli("batch", data=[call("budget_add_income", **args), flow], rc=2)
        for day, works in [(15, True), (16, False)]:
            income = call("budget_add_income", **pay, semimonthly_days=[day, 31])
            result = self.run_cli("batch", data=[income, flow])[1]
            self.assertEqual((result["works"], result["total_in"]), (works, "400.00"))

    def test_sai_needs_confirmed_income_and_counted_assets(self):
        start = call("aid_sai_start", dependent=False, married=False, family_size=1, award_year="2026-27")
        filer = dict(role="student", filed_taxes=True, filing_status="single")
        compute = call("aid_sai_compute")
        self.run_cli("batch", data=[start, call("aid_sai_add_person", **filer), compute], rc=2)
        assets = dict(group="student", cash=0, investments=0, business_farm=0, child_support_received=0)
        complete = [start, call("aid_sai_add_person", **filer, **dict(FILER, agi=80000, income_earned_from_work=80000))]
        for entries in ([], [call("aid_sai_add_assets", group="student", cash=0)]):
            self.assertIn("assets", self.run_cli("batch", data=complete + entries + [compute], rc=2)["error"])
        def estimate(cash):
            return self.run_cli("batch", data=complete + [call("aid_sai_add_assets", **dict(assets, cash=cash)), compute])[-1]["sai"]
        self.assertEqual(estimate(50000) - estimate(0), 10000)
        parent = dict(filer, role="parent", **dict(FILER, agi=80000, income_earned_from_work=80000))
        dependent = [call("aid_sai_start", dependent=True, married=False, family_size=2, award_year="2026-27"),
                     call("aid_sai_add_person", **parent), call("aid_sai_add_person", role="student", filed_taxes=False),
                     call("aid_sai_add_assets", **assets)]
        self.assertIn("parents", self.run_cli("batch", data=dependent + [compute], rc=2)["error"])
        self.assertIn("sai", self.run_cli("batch", data=[start, call("aid_sai_add_person", **filer, **FILER), compute])[-1])

    def test_payment_budget_and_payoff_horizon(self):
        debt = call("debt_add", kind="credit_card", name="Card", balance=1000, apr=24, min_percent=1)
        result = self.run_cli("batch", data=[debt, call("debt_compare")])[1]
        self.assertNotIn("fastest", result)
        for row in result["summary"].values():
            self.assertEqual((row["shortfall_month"], row["shortfall"], row["total_paid"]), (2, "0.10", "10.00"))
        slow, long, growing = self.run_cli("batch", data=[call("card_disclosure", balance=10000, apr=23.99),
            call("card_disclosure", balance=20000, apr=0, min_percent=0.1), call("card_disclosure", balance=1000, apr=36)])
        for row in (slow, long):
            self.assertIsNone(row["never_pays_off"])
            self.assertEqual(row["months_simulated"], 600)
        self.assertEqual(long["balance_remaining"], "8000.00")
        self.assertTrue(growing["never_pays_off"])

    def test_month_end_cash_flow(self):
        pay = call("budget_add_income", name="Job", amount=100, frequency="monthly")
        flow = call("budget_cash_flow", start="2027-01-31", start_balance=0, months=2,
                    one_time=[dict(name="Bill", amount=150, date="2027-03-29", kind="expense")])
        result = self.run_cli("batch", data=[pay, flow])[1]
        self.assertEqual((result["first_short"], result["cushion_needed"]), ("2027-03-29", "50.00"))
        for date in ("0001-01-01", "9999-12-31"):
            error = self.run_cli("batch", data=[pay, call("budget_cash_flow", start=date, start_balance=0, months=1)], rc=2)
            self.assertIn("Call 2", error["error"])

    def test_contribution_income_by_owner(self):
        items = [dict(owner=o, amount=19000, beneficiary="Child") for o in ("taxpayer", "spouse")]
        args = dict(contributions=items, pa_income_taxpayer=5000)
        tool = "save_pa_529_deduction"
        self.assertIn("spouse", self.run_cli("batch", data=[call(tool, **args)], rc=2)["error"])
        result = self.run_cli("batch", data=[call(tool, **args, pa_income_spouse=0)])[0]
        self.assertEqual((result["deduction_total"], result["per_owner"]["spouse"]["total"]), (5000, 0))

    def test_donation_records_by_year(self):
        log = [call("give_add", date=f"{y}-01-01", organization="Charity", kind="noncash",
                    item_group="clothing", amount=300) for y in (2025, 2026)]
        for args in ({}, {"year": 2026}):
            self.run_cli("batch", data=log + [call("give_check", **args)], rc=2)
        check = self.run_cli("batch", data=log + [call("give_check", year=2025)])[-1]
        self.assertEqual((check["noncash_total"], check["year_findings"]), (300, []))

    def test_standalone_collections_warning(self):
        bill = dict(name="Bill", amount=100, category="unsecured_debt", kind="collections")
        result = self.run_cli("batch", data=[call("debt_hardship", bills=[bill], money_available=0)])[0]
        self.assertIn("old debt", str(result["warnings"]))
