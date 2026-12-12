"""The facts a return is computed from, and strict validation of them.

Facts are plain JSON. Unknown keys, unknown documents and wrong types are errors that name the
allowed shape (SPEC rule 4), so a small model gets a precise correction instead of a guess.
"""

from __future__ import annotations

import copy
from datetime import date

NUM = "number"
BOOL = "bool"
STR = "string"
DATE = "date YYYY-MM-DD"
INT = "integer"
LIMIT = 10**12  # SPEC-taxes rule 4: a number must be finite and under this size

STATUSES = ("single", "mfj", "mfs", "hoh", "qss")
OWNERS = ("taxpayer", "spouse")

PERSON = {"dob": DATE, "blind": BOOL, "can_be_claimed": BOOL, "ssn_valid": BOOL, "full_time_student": BOOL}
DEPENDENT = {
    "name": STR, "dob": DATE, "relationship": STR, "months_lived": INT, "ssn_valid": BOOL,
    "full_time_student": BOOL, "disabled": BOOL, "kind": ("qualifying_child", "qualifying_relative"),
}
W2 = {
    "owner": OWNERS, "employer": STR, "box1": NUM, "box2": NUM, "box3": NUM, "box4": NUM,
    "box5": NUM, "box6": NUM, "box7": NUM, "box12": "list of {code, amount}", "box16": NUM,
    "box17": NUM, "box18": NUM, "box19": NUM, "box20": STR, "lst_withheld": NUM,
    "work_municipality": STR, "statutory_employee": BOOL,
}
F1099INT = {"owner": OWNERS, "payer": STR, "box1": NUM, "box2": NUM, "box3": NUM, "box4": NUM, "box8": NUM}
F1099DIV = {"owner": OWNERS, "payer": STR, "box1a": NUM, "box1b": NUM, "box2a": NUM, "box4": NUM, "box12": NUM}
F1099NEC = {"owner": OWNERS, "payer": STR, "box1": NUM, "box4": NUM}
F1099G = {"owner": OWNERS, "payer": STR, "box1": NUM, "box2": NUM, "box4": NUM}
EXPENSE_LINES = {
    "advertising": "8", "car_actual": "9", "commissions": "10", "contract_labor": "11",
    "depreciation": "13", "insurance": "15", "interest_mortgage": "16a", "interest_other": "16b",
    "legal_professional": "17", "office": "18", "rent_vehicles": "20a", "rent_other": "20b",
    "repairs": "21", "supplies": "22", "taxes_licenses": "23", "travel": "24a", "meals": "24b",
    "utilities": "25", "wages": "26", "other": "27a",
}
BUSINESS = {
    "owner": OWNERS, "name": STR, "gross_receipts": NUM, "returns": NUM, "cogs": NUM,
    "other_income": NUM, "business_miles": NUM, "parking_tolls": NUM, "home_office_sqft": NUM,
    "work_municipality": STR, **{k: NUM for k in EXPENSE_LINES},
}
F1098T = {
    "student": STR, "school": STR, "box1": NUM, "box5": NUM, "half_time": BOOL, "graduate": BOOL,
    "course_materials": NUM, "aotc_years_claimed": INT, "completed_four_years": BOOL,
    "felony_drug": BOOL,
}
DEDUCTIONS = {
    "mortgage_interest": NUM, "real_estate_tax": NUM, "personal_property_tax": NUM, "medical": NUM,
    "charity_cash": NUM, "charity_noncash": NUM, "student_loan_interest": NUM,
    "educator_expenses_taxpayer": NUM, "educator_expenses_spouse": NUM, "force_itemize": BOOL,
    "mfs_spouse_itemizes": BOOL, "state_local_tax_paid_other": NUM,
}
PAYMENTS = {
    "federal_estimated": NUM, "federal_prior_overpayment": NUM, "pa_estimated": NUM,
    "pa_prior_credit": NUM, "pa_extension": NUM, "local_estimated_taxpayer": NUM,
    "local_estimated_spouse": NUM,
}
PA = {
    "ue_expenses_taxpayer": NUM, "ue_expenses_spouse": NUM, "other_deductions": NUM,
    "use_tax": NUM, "other_eligibility_income": NUM, "out_of_state_muni_interest": NUM,
    "contributions_529": [{"owner": OWNERS, "beneficiary": STR, "amount": NUM}],
    "hsa_taxpayer": NUM, "hsa_spouse": NUM, "able_taxpayer": NUM, "able_spouse": NUM,
    "student_loan_interest_taxpayer": NUM, "student_loan_interest_spouse": NUM,
}
LOCAL = {"municipality": STR, "school_district": STR}

TOP = {
    "year": INT, "filing_status": STATUSES, "taxpayer": PERSON, "spouse": PERSON,
    "dependents": [DEPENDENT], "w2": [W2], "f1099int": [F1099INT], "f1099div": [F1099DIV],
    "f1099nec": [F1099NEC], "f1099g": [F1099G], "businesses": [BUSINESS], "f1098t": [F1098T],
    "deductions": DEDUCTIONS, "payments": PAYMENTS, "pa": PA, "local": LOCAL,
    "main_home_us": BOOL, "unsupported_documents": [STR],
}

# Documents and situations the engine refuses, with the citation for why (SPEC section 2).
UNSUPPORTED = {
    "ssa-1099": ("Social Security benefits need the Social Security Benefits Worksheet", "i1040 Lines 6a and 6b"),
    "1099-r": ("Pensions, annuities and IRA distributions", "i1040 Lines 4a-5b"),
    "1099-b": ("Sales of stock or property need Form 8949 and Schedule D", "i1040 Line 7"),
    "1099-k": ("Payment card and third-party network income", "i1040 Schedule 1 Line 8z and Schedule C instructions"),
    "1095-a": ("Marketplace coverage needs Form 8962", "i1040 Line 31 / Schedule 2 line 1a"),
    "1099-misc": ("Rents, royalties and other income", "i1040 Schedule 1 lines 5 and 8"),
    "k-1": ("Partnership, S corporation or trust income", "i1040 Schedule 1 Line 5"),
    "w-2g": ("Gambling winnings", "i1040 Schedule 1 Line 8b"),
    "1098-e": ("Use tax_set_deductions student_loan_interest instead", "i1040 Schedule 1 Line 21"),
}


def _check(value, spec, path, errors):
    if isinstance(spec, dict):
        if not isinstance(value, dict):
            errors.append(f"{path}: expected an object with keys {sorted(spec)}")
            return
        for k, v in value.items():
            if k not in spec:
                errors.append(f"{path}.{k}: unknown key; allowed keys are {sorted(spec)}")
            else:
                _check(v, spec[k], f"{path}.{k}", errors)
    elif isinstance(spec, list):
        if not isinstance(value, list):
            errors.append(f"{path}: expected a list")
            return
        for i, item in enumerate(value):
            _check(item, spec[0], f"{path}[{i}]", errors)
    elif isinstance(spec, tuple):
        if value not in spec:
            errors.append(f"{path}: {value!r} is not one of {list(spec)}")
    elif spec == NUM:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(f"{path}: expected a number (no $ or commas), got {value!r}")
        elif not -LIMIT < value < LIMIT:  # also false for NaN
            errors.append(f"{path}: expected a finite number under {LIMIT:,}, got {value!r}")
    elif spec == INT:
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(f"{path}: expected a whole number, got {value!r}")
        elif not -LIMIT < value < LIMIT:
            errors.append(f"{path}: expected a whole number under {LIMIT:,}, got {value!r}")
    elif spec == BOOL:
        if not isinstance(value, bool):
            errors.append(f"{path}: expected true or false, got {value!r}")
    elif spec == DATE:
        try:
            date.fromisoformat(value)
        except (TypeError, ValueError):
            errors.append(f"{path}: expected a date YYYY-MM-DD, got {value!r}")
    elif spec == STR:
        if not isinstance(value, str):
            errors.append(f"{path}: expected text, got {value!r}")
    elif spec.startswith("list of"):
        if not isinstance(value, list) or not all(
            isinstance(x, dict) and set(x) == {"code", "amount"} and isinstance(x["code"], str) for x in value
        ):
            errors.append(f"{path}: expected a list of {{code, amount}} objects, each with both keys")
            return
        for i, x in enumerate(value):
            _check(x["amount"], NUM, f"{path}[{i}].amount", errors)


def validate(facts: dict) -> list[str]:
    errors: list[str] = []
    _check(facts, TOP, "facts", errors)
    if not errors:
        if facts.get("filing_status") is None:
            errors.append("facts.filing_status: required, one of " + str(list(STATUSES)))
        if not facts.get("taxpayer", {}).get("dob"):
            errors.append("facts.taxpayer.dob: required (age decides several rules)")
        if facts.get("filing_status") == "mfj" and not facts.get("spouse", {}).get("dob"):
            errors.append("facts.spouse.dob: required when filing jointly")
        for i, c in enumerate(facts.get("pa", {}).get("contributions_529", [])):
            for k in ("beneficiary", "amount"):
                if k not in c:
                    errors.append(f"facts.pa.contributions_529[{i}].{k}: required")
        for i, d in enumerate(facts.get("dependents", [])):
            if not d.get("dob"):
                errors.append(f"facts.dependents[{i}].dob: required (age tests decide every credit)")
    return errors


def normalize(facts: dict) -> dict:
    """Fill defaults so the engine can read every key. Validation must pass first."""
    f = copy.deepcopy(facts)
    f.setdefault("year", 2025)
    for who in ("taxpayer", "spouse"):
        p = f.get(who)
        if p is None:
            continue
        p.setdefault("blind", False)
        p.setdefault("can_be_claimed", False)
        p.setdefault("ssn_valid", True)
        p.setdefault("full_time_student", False)
    for d in f.setdefault("dependents", []):
        d.setdefault("months_lived", 12)
        d.setdefault("ssn_valid", True)
        d.setdefault("full_time_student", False)
        d.setdefault("disabled", False)
        d.setdefault("kind", "qualifying_child")
        d.setdefault("relationship", "child")
        d.setdefault("name", "dependent")
    for key in ("w2", "f1099int", "f1099div", "f1099nec", "f1099g", "businesses", "f1098t", "unsupported_documents"):
        f.setdefault(key, [])
    for w in f["w2"]:
        w.setdefault("owner", "taxpayer")
        w.setdefault("box12", [])
    for key in ("f1099int", "f1099div", "f1099nec", "f1099g", "businesses"):
        for item in f[key]:
            item.setdefault("owner", "taxpayer")
    for t in f["f1098t"]:
        t.setdefault("student", "taxpayer")
        t.setdefault("half_time", True)
        t.setdefault("graduate", False)
        t.setdefault("aotc_years_claimed", 0)
        t.setdefault("completed_four_years", False)
        t.setdefault("felony_drug", False)
    for key in ("deductions", "payments", "pa", "local"):
        f.setdefault(key, {})
    f["local"].setdefault("municipality", "ERIE CITY")
    f.setdefault("main_home_us", True)
    return f


def age_at_year_end(dob: str, year: int) -> int:
    """Plain age on December 31 of the tax year (child age tests: CTC under 17, EIC under 19)."""
    return year - date.fromisoformat(dob).year


def age_day_before_rule(dob: str, year: int) -> int:
    """Age on December 31 counting a birthday as reached the day before it, as i1040 does for
    the 65-or-older box (born before January 2, 1961) and Pub 596 for the EIC 25-to-64 test."""
    b = date.fromisoformat(dob)
    return year + 1 - b.year - ((1, 1) < (b.month, b.day))
