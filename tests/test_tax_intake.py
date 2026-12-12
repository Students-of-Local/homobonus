"""Synthetic intake and reconciliation cases. No filing or network access."""

from pathlib import Path
import copy
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/business-finance/scripts"))
from erastus.core.registry import all_tools
from erastus.finance.taxes import engine, extract, tools

CALL = {t.name: t.call for t in all_tools(["taxes"])}
ABOUT = "Single, born 1990-01-01. I live in ERIE CITY. taxpayer_ssn_valid=yes; main_home_us=yes"
PROFILE = dict(municipality="ERIE CITY", filing_status="single", taxpayer_dob="1990-01-01", text=ABOUT,
               taxpayer_ssn_valid=True, main_home_us=True)
BASE = dict(local={"municipality": "ERIE CITY"}, filing_status="single", taxpayer={"dob": "1990-01-01", "ssn_valid": True}, main_home_us=True)
JOINT = dict(BASE, filing_status="mfj", spouse={"dob": "1991-01-01", "ssn_valid": True})
W2 = "W-2 from Sample: Box 1 $50,000; Box 5 $50,000; Box 18 $50,000; Box 19 $825; Box 20 ERIE CITY"


class TaxIntake(unittest.TestCase):
    def intake(self, *messages, **changes):
        profile = dict(PROFILE, **changes)
        session = tools.session_from_user([profile["text"], *messages])
        self.assertTrue(CALL["tax_start"](profile, session).get("ok"))
        return session

    def invalid(self, **changes):
        result = engine.compute(dict(BASE, **changes))
        self.assertEqual(result["outcome"], "invalid", result.get("errors"))
        self.assertNotIn("lines", result)

    def test_host_capture_and_source_mismatch(self):
        for name, args in (("tax_start", PROFILE), ("tax_read_document", {"text": W2}), ("tax_compute", {})):
            self.assertIn("error", CALL[name](args, {}))
        session = self.intake("private unrelated words")
        self.assertNotIn("private", str(CALL["tax_read_document"]({"text": W2}, session)))
        self.assertNotIn("ok", CALL["tax_read_document"]({"text": W2}, session))

    def test_rejected_calls_do_not_mutate_state(self):
        s = self.intake(W2)
        before = copy.deepcopy(s)
        for bad in (dict(text=W2, answers=42), dict(text=W2, completed_four_years=1), dict(text=[W2])):
            self.assertIn("error", CALL["tax_read_document"](bad, s))
            self.assertEqual(before, s)
        self.assertNotIn("tax_add_w2", CALL)

    def test_joint_to_separate_reset_and_cached_explanations(self):
        words = ("Married filing jointly, born 1990-01-01, spouse born 1991-01-01. "
                 "I live in ERIE CITY. taxpayer_ssn_valid=yes; spouse_ssn_valid=yes; main_home_us=yes")
        separate = ABOUT.replace("Single", "Married filing separately")
        spouse = W2.replace("W-2", "W-2 (spouse)")
        s = self.intake(spouse, separate, text=words, filing_status="mfj", spouse_dob="1991-01-01", spouse_ssn_valid=True)
        self.assertIn("ok", CALL["tax_read_document"]({"text": spouse}, s))
        self.assertIn("error", CALL["tax_start"](dict(PROFILE, filing_status="mfs", text=separate), s))
        s = self.intake(text=separate, filing_status="mfs")
        self.assertNotIn("w2", s["tax_facts"])
        self.assertNotIn("spouse", s["tax_facts"])
        self.assertIn("error", CALL["tax_read_document"]({"text": spouse}, s))
        s = self.intake(W2)
        CALL["tax_read_document"]({"text": W2}, s)
        self.assertIn("key_lines", CALL["tax_compute"]({}, s))
        self.assertIn("ok", CALL["tax_note_document"]({"document": "K-1"}, s))
        self.assertIn("error", CALL["tax_explain"]({"line": "f1040.1z"}, s))
        self.assertNotIn("key_lines", CALL["tax_compute"]({}, s))

    def test_cached_results_and_return_reset(self):
        other = ABOUT.replace("1990", "1992")
        s = self.intake(W2, other)
        self.assertIn("ok", CALL["tax_read_document"]({"text": W2}, s))
        s["tax_result"] = {"lines": {"old": 1}}
        self.assertIn("error", CALL["tax_start"](dict(PROFILE, text=other, taxpayer_dob="1992-01-01"), s))
        self.assertEqual(s["person_words"], (ABOUT, W2, other))
        s = self.intake(text=other, taxpayer_dob="1992-01-01")
        self.assertNotIn("w2", s["tax_facts"])
        self.assertNotIn("tax_forms_read", s)
        self.assertIn("error", CALL["tax_explain"]({"line": "old"}, s))
        self.assertIn("error", CALL["tax_read_document"]({"text": W2}, s))

    def test_box_metadata_and_ambiguity(self):
        for tail in (" for 2025", " (2025)", " ID 123456"):
            self.assertEqual(extract.read_form("W-2: Box 1 $50,000" + tail)["facts"]["box1"], 50000)
        for segment in ("$50,000 and $450", "2025", "year 2025", "ID 123456"):
            self.assertNotIn("box1", extract.read_form("W-2: Box 1 " + segment)["facts"])
        for text in (W2 + "; Box 2 $10 or $80", W2 + "; Box 14 LST $10 or $80", W2.replace("Box 1 $50,000", "Box 1 $50,000 or $450")):
            s = self.intake(text)
            self.assertTrue(CALL["tax_read_document"]({"text": text}, s)["not_read"])
            self.assertNotIn("key_lines", CALL["tax_compute"]({}, s))

    def test_owner_totals_and_exclusive_vehicle_costs(self):
        nec = [{"box1": 20000}]
        self.invalid(f1099nec=nec, businesses=[{"gross_receipts": 5000}])
        self.invalid(**dict(JOINT, f1099nec=nec, businesses=[{"gross_receipts": 5000},
                                                              {"owner": "spouse", "gross_receipts": 20000}]))
        self.invalid(businesses=[dict(gross_receipts=20000, car_actual=3000, business_miles=10000)])
        for method in ({"car_actual": 3000}, {"business_miles": 10000}):
            out = engine.compute(dict(BASE, f1099nec=nec, businesses=[dict(gross_receipts=20000, work_municipality="ERIE CITY", **method)]))
            self.assertEqual(out["lines"]["sc1.1"], 20000)

    def test_duplicates_conflicts_and_twins(self):
        words = ABOUT + ". My children, ChildA born 2015-01-02 has a valid SSN and lived with me 12 months and ChildB born 2015-01-02 has a valid SSN and lived with me 12 months."
        s = self.intake(text=words)
        d = dict(name="ChildA", dob="2015-01-02", has_ssn=True, months_lived_with_you=12)
        for name in ("ChildA", " childa ", "ChildB"):
            self.assertIn("ok", CALL["tax_add_dependent"](dict(d, name=name), s))
        self.assertEqual(len(s["tax_facts"]["dependents"]), 2)
        self.assertIn("error", CALL["tax_add_dependent"](dict(d, relationship="niece"), s))
        self.assertFalse(tools.about_coverage(s))
        s["tax_facts"]["dependents"].append(d)
        self.assertTrue(tools.about_coverage(s))

    def test_nonjoint_owner_and_future_birth(self):
        self.invalid(filing_status="mfs", w2=[dict(owner="spouse", box1=10, box5=10, box20="ERIE CITY")])
        self.invalid(payments={"local_estimated_spouse": 100})
        self.invalid(pa={"contributions_529": [dict(owner="spouse", amount=10, beneficiary="A")]})
        self.invalid(dependents=[{"dob": "2026-03-01", "ssn_valid": True}])
        self.invalid(taxpayer={"dob": "2026-03-01", "ssn_valid": True})
        self.invalid(**dict(JOINT, spouse={"dob": "2026-03-01", "ssn_valid": True}))

    def test_multiple_students_and_explicit_checkboxes(self):
        doc = "1098-T (taxpayer): Box 1 $4,000; Box 8 not checked; Box 9 unchecked"
        row = extract.read_form(doc)["facts"]
        self.assertIs(row["half_time"], False)
        self.assertIs(row["graduate"], False)
        self.assertTrue(extract.read_form(doc.replace("not checked", "checked"))["facts"]["half_time"])
        self.invalid(f1098t=[dict(student="taxpayer", box1=4000)])
        self.invalid(f1098t=[extract.read_form(doc.replace("taxpayer", "taxpayer or spouse"))["facts"]])
        self.assertTrue(extract.read_form(doc.replace("not checked", "unknown"))["unread"])
        self.invalid(f1098t=[row, dict(row, school="Second")])
        self.assertIn("lines", engine.compute(dict(JOINT, f1098t=[row, dict(row, student="spouse")])))

    def test_payment_replacement_refused(self):
        a, b = "Federal estimated payments $1,000.", "Federal estimated payments $1,500."
        s = self.intake(a, b)
        self.assertIn("ok", CALL["tax_set_payments"](dict(text=a, federal_estimated=1000), s))
        self.assertIn("error", CALL["tax_set_payments"](dict(text=b, federal_estimated=1500), s))
        self.assertEqual(s["tax_facts"]["payments"]["federal_estimated"], 1000)
        self.assertNotIn("key_lines", CALL["tax_compute"]({}, s))

    def test_checked_pa_deductions(self):
        a, b = "My ABLE contribution $2,000.", "1098-E (taxpayer): Box 1 $400"
        s = self.intake(W2, a, b)
        for doc in (W2, b):
            self.assertIn("ok", CALL["tax_read_document"]({"text": doc}, s))
        self.assertIn("ok", CALL["tax_set_payments"](dict(text=a, pa_able_taxpayer=2000), s))
        self.assertEqual(s["tax_facts"]["pa"]["student_loan_interest_taxpayer"], 400)
        self.assertIn("key_lines", CALL["tax_compute"]({}, s))
        self.assertEqual(s["tax_result"]["lines"]["pa40.10"], 2400)
        self.invalid(pa={"out_of_state_muni_interest": 500}, f1099int=[{"box8": 500}],
                     w2=[{"box1": 6000, "box5": 6000, "box20": "ERIE CITY"}])
        exempt = "1099-INT: Box 1 $100; Box 8 $500"
        s = self.intake(exempt)
        self.assertIn("ok", CALL["tax_read_document"]({"text": exempt}, s))
        self.assertEqual(CALL["tax_compute"]({}, s)["outcome"], "invalid")
        unknown = b.replace(" (taxpayer)", "")
        self.assertIn("error", CALL["tax_read_document"]({"text": unknown}, self.intake(unknown)))

    def test_checked_eligibility_and_locality(self):
        wages = W2.replace("$50,000", "$10,000")
        for key in ("main_home_us", "taxpayer_ssn_valid"):
            self.assertIn("error", CALL["tax_start"](dict(PROFILE, **{key: False}), tools.session_from_user([ABOUT])))
            for eligible in (True, False):
                text = ABOUT if eligible else ABOUT.replace(key + "=yes", key + "=no")
                s = self.intake(wages, **{key: eligible, "text": text})
                self.assertIn("ok", CALL["tax_read_document"]({"text": wages}, s))
                lines = CALL["tax_compute"]({}, s)["key_lines"]
                self.assertEqual(bool(lines.get("f1040.27a")), eligible)
        self.invalid(taxpayer={"dob": "1990-01-01"})
        self.invalid(w2=[{"box1": 100, "box5": 100, "box18": 100, "box19": 10, "box20": "unresolved"}])
        self.invalid(w2=[{"box1": 100, "box5": 100, "box20": "ERIE CITY", "work_municipality": "MILLCREEK TWP"}])
        s = self.intake(W2, municipality="MILLCREEK TWP", text=ABOUT.replace("ERIE CITY", "MILLCREEK TWP"))
        self.assertIn("ok", CALL["tax_read_document"]({"text": W2}, s))
        self.assertIn("key_lines", CALL["tax_compute"]({}, s))
        self.assertEqual(s["tax_result"]["lines"]["eit_tp.10"], 500)

    def test_opposite_local_balances(self):
        words = ("Married filing jointly. I was born 1990-01-01, my spouse born 1991-01-01. "
                 "I live in ERIE CITY. taxpayer_ssn_valid=yes; spouse_ssn_valid=yes; main_home_us=yes")
        mine = "W-2: Box 1 $10,000; Box 5 $10,000; Box 18 $10,000; Box 19 $365; Box 20 ERIE CITY"
        theirs = mine.replace("W-2:", "W-2 (spouse):").replace("$365", "$15")
        s = self.intake(mine, theirs, text=words, filing_status="mfj", spouse_dob="1991-01-01", spouse_ssn_valid=True)
        for doc in (mine, theirs):
            self.assertIn("ok", CALL["tax_read_document"]({"text": doc}, s))
        lines = CALL["tax_compute"]({}, s)["key_lines"]
        self.assertEqual((lines["eit_tp.14"], lines["eit_sp.16"]), (200, 150))

    def test_restart_keeps_outstanding_sources(self):
        s = self.intake(W2)
        self.assertIn("ok", CALL["tax_start"](PROFILE, s))
        self.assertNotIn("key_lines", CALL["tax_compute"]({}, s))
        self.assertIn("ok", CALL["tax_read_document"]({"text": W2}, s))
        before = copy.deepcopy(s)
        self.assertIn("ok", CALL["tax_start"](PROFILE, s))
        self.assertEqual(s, before)
        self.assertEqual(CALL["tax_compute"]({}, s)["key_lines"]["f1040.1z"], 50000)
