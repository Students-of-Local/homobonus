"""Student Aid Index (SAI) and Pell Grant eligibility for the 2026-27 and 2027-28 award years.

Follows ED's SAI and Pell Grant Eligibility Guide for each year line by line. Pure functions apart
from reading the packaged data files. Rule numbers refer to docs/SPEC-aid.md.
"""

from __future__ import annotations

import tomllib
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from erastus.core.money import D

DATA = Path(__file__).parent / "data"
YEARS = ("2026-27", "2027-28")
STATUSES = ("single", "mfj", "mfs", "hoh", "qss")
ROLES = ("parent", "parent_spouse", "student", "student_spouse")
MONEY_FIELDS = ("agi", "income_earned_from_work", "income_tax_paid", "ira_deductions", "tax_exempt_interest",
                "untaxed_ira", "ira_rollover", "untaxed_pension", "pension_rollover", "foreign_income_exclusion",
                "taxable_grants", "education_credits", "work_study", "schedule_c_net")
ASSET_FIELDS = ("child_support_received", "cash", "investments", "business_farm")


@lru_cache(maxsize=None)
def data(name: str) -> dict:
    with open(DATA / f"{name}.toml", "rb") as fh:
        return tomllib.load(fh)


def source(key: str) -> dict:
    s = data("sources")["sources"][key]
    return {"title": s["title"], "url": s["url"]}


def cite(key: str, at: str) -> str:
    return f"{source(key)['title']}, {at}"


def r3(x) -> Decimal:
    """Rule 2: round to three decimals, half away from zero."""
    return D(x).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)


def rnd(x) -> int:
    """Rule 2: three decimals first, then a whole number, half away from zero."""
    return int(r3(x).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def round5(x) -> int:
    """GEN-26-01: Pell awards round to the nearest $5."""
    return int((D(x) / 5).quantize(Decimal(1), rounding=ROUND_HALF_UP)) * 5


def area(state: str | None) -> str:
    s = (state or "").strip().upper()
    return {"AK": "alaska", "ALASKA": "alaska", "HI": "hawaii", "HAWAII": "hawaii"}.get(s, "other")


def poverty(year: int, size: int, where: str = "other") -> int:
    """Rule 3: printed guideline for sizes 1 to 8, then the printed add-on per extra person."""
    t = data("poverty")["fpg"][str(year)]
    if size <= 8:
        return t[where][size - 1]
    return t[where][7] + t[f"{where}_add"] * (size - 8)


def table_size(table: dict, add: int, size: int) -> int:
    sizes = sorted(int(k) for k in table)
    if size <= sizes[-1]:
        return table[str(max(size, sizes[0]))]
    return table[str(sizes[-1])] + add * (size - sizes[-1])


def bands(value: int, rows: list) -> int:
    """Apply a [low, base, rate, over] band table (Tables A3, A5, B2, C4, C6)."""
    chosen = None
    for low, base, rate, over in rows:
        if value >= low:
            chosen = (base, rate, over)
    base, rate, over = chosen
    return rnd(D(base) + D(rate) * (value - over))


def business_adjust(y: dict, net_worth: int) -> int:
    if net_worth < 1:
        return 0
    return bands(net_worth, y["business"]["bands"])


def aai_contribution(y: dict, aai: int) -> int:
    t = y["aai"]
    if aai < t["below"]:
        return t["below_value"]
    return bands(aai, t["bands"])


def year(award_year: str) -> dict:
    return data("sai")["year"][award_year]


# ---- Payroll (Tables A1, B1, C1) ----

def payroll(y: dict, people: list[tuple[str, int]]) -> dict:
    """Rule 6: HI and OASDI per filer at three decimals, summed, then rounded once.

    Two returns that are both MFJ are combined first and taxed once at the MFJ thresholds.
    """
    p = y["payroll"]
    groups = list(people)
    if len(groups) == 2 and all(s == "mfj" for s, _ in groups):
        groups = [("mfj", groups[0][1] + groups[1][1])]
    hi_parts, oa_parts = [], []
    for status, iefw in groups:
        status = status if status in STATUSES else "single"
        t = p["hi_threshold"][status]
        hi_parts.append(r3(D(p["hi_rate"]) * min(iefw, t) + D(p["hi_extra_rate"]) * max(iefw - t, 0)))
        oa_parts.append(r3(D(p["oasdi_rate"]) * min(iefw, p["oasdi_base"][status])))
    return {"hi_parts": [str(x) for x in hi_parts], "oasdi_parts": [str(x) for x in oa_parts],
            "hi": rnd(sum(hi_parts, Decimal(0))), "oasdi": rnd(sum(oa_parts, Decimal(0)))}


# ---- Shared income lines ----

def _g(p: dict, k: str) -> int:
    return int(p.get(k) or 0)


def income(people: list[dict]) -> dict:
    """Lines a to i, the income total and the tax paid for one contributor group."""
    L = {
        "a": sum(_g(p, "agi") for p in people),
        "b": sum(_g(p, "ira_deductions") for p in people),
        "c": sum(_g(p, "tax_exempt_interest") for p in people),
        "d": sum(max(0, _g(p, "untaxed_ira") - _g(p, "ira_rollover")) for p in people),
        "e": sum(max(0, _g(p, "untaxed_pension") - _g(p, "pension_rollover")) for p in people),
        "f": sum(abs(_g(p, "foreign_income_exclusion")) for p in people),
        "g": sum(_g(p, "taxable_grants") for p in people),
        "h": sum(_g(p, "education_credits") for p in people),
        "i": sum(_g(p, "work_study") for p in people),
    }
    L["additions"] = sum(L[k] for k in "abcdef")
    L["offsets"] = sum(L[k] for k in "ghi")
    L["total"] = L["additions"] - L["offsets"]
    L["tax"] = sum(max(0, _g(p, "income_tax_paid")) for p in people)
    L["iefw"] = sum(_g(p, "income_earned_from_work") for p in people)
    return L


def _payroll_people(people: list[dict]) -> list[tuple[str, int]]:
    return [(p.get("filing_status") or "single", _g(p, "income_earned_from_work")) for p in people]


def net_worth(a: dict, y: dict, with_child_support: bool = True) -> dict:
    cs = _g(a, "child_support_received") if with_child_support else 0
    out = {"child_support": cs, "cash": _g(a, "cash"), "investments": max(0, _g(a, "investments")),
           "business_farm": business_adjust(y, _g(a, "business_farm"))}
    out["net_worth"] = out["child_support"] + out["cash"] + out["investments"] + out["business_farm"]
    return out


# ---- Formulas ----

def formula_a(y: dict, parents: list[dict], student: dict, pa: dict, sa: dict, family_size: int) -> dict:
    """Rule 10: Formula A, dependent students, worksheet lines 1 to 37."""
    a = y["a"]
    L = {}
    pi = income(parents)
    L.update({k: pi[k] for k in "abcdefghi"})
    L["1"], L["2"], L["3"], L["4"] = pi["additions"], pi["offsets"], pi["total"], pi["tax"]
    pr = payroll(y, _payroll_people(parents))
    L["5a"], L["5b"] = pr["hi"], pr["oasdi"]
    L["5a_parts"], L["5b_parts"] = pr["hi_parts"], pr["oasdi_parts"]
    L["6"] = table_size(a["ipa_parents"], a["ipa_parents_add"], family_size)
    L["7_35pct"] = rnd(D(a["eea_rate"]) * pi["iefw"])
    L["7"] = min(L["7_35pct"], a["eea_cap"])
    L["8"] = L["4"] + L["5a"] + L["5b"] + L["6"] + L["7"]
    L["9"] = L["3"] - L["8"]
    nw = net_worth(pa, y)
    L["10"], L["11"], L["12"], L["13"] = nw["child_support"], nw["cash"], nw["investments"], nw["business_farm"]
    L["14"] = nw["net_worth"]
    L["15"] = y["apa"]["all"]
    L["17"] = max(0, rnd((L["14"] - L["15"]) * D(a["parent_asset_rate"])))
    L["18"] = L["9"] + L["17"]
    L["19"] = aai_contribution(y, L["18"])
    si = income([student])
    for k in "abcdefghi":
        L[f"s{k}"] = si[k]
    L["20"], L["21"], L["22"], L["23"] = si["additions"], si["offsets"], si["total"], si["tax"]
    sp = payroll(y, [("single", si["iefw"])])
    L["24a"], L["24b"] = sp["hi"], sp["oasdi"]
    L["24a_parts"], L["24b_parts"] = sp["hi_parts"], sp["oasdi_parts"]
    L["25"] = a["student_ipa"]
    L["26"] = -L["18"] if L["18"] < 0 else 0
    L["27"] = L["23"] + L["24a"] + L["24b"] + L["25"] + L["26"]
    L["28"] = L["22"] - L["27"]
    L["30"] = max(0, rnd(L["28"] * D(a["student_income_rate"])))
    sn = net_worth(sa, y, with_child_support=False)
    L["31"], L["32"], L["33"] = sn["cash"], sn["investments"], sn["business_farm"]
    L["34"] = sn["net_worth"]
    L["36"] = max(0, rnd(L["34"] * D(a["student_asset_rate"])))
    L["37"] = L["19"] + L["30"] + L["36"]
    return {"formula": "A", "lines": L, "raw_sai": L["37"]}


def formula_b(y: dict, people: list[dict], sa: dict, married: bool) -> dict:
    """Rule 11: Formula B, independent students without dependents other than a spouse."""
    b = y["b"]
    L = {}
    si = income(people)
    L.update({k: si[k] for k in "abcdefghi"})
    L["1"], L["2"], L["3"], L["4"] = si["additions"], si["offsets"], si["total"], si["tax"]
    pr = payroll(y, _payroll_people(people))
    L["5a"], L["5b"] = pr["hi"], pr["oasdi"]
    L["5a_parts"], L["5b_parts"] = pr["hi_parts"], pr["oasdi_parts"]
    L["6"] = b["ipa_married"] if married else b["ipa_unmarried"]
    L["7"] = min(rnd(D(b["eea_rate"]) * si["iefw"]), b["eea_cap"]) if married else 0
    L["8"] = L["4"] + L["5a"] + L["5b"] + L["6"] + L["7"]
    L["9"] = L["3"] - L["8"]
    L["11"] = rnd(L["9"] * D(b["income_rate"]))
    nw = net_worth(sa, y)
    L["12"], L["13"], L["14"], L["15"] = nw["child_support"], nw["cash"], nw["investments"], nw["business_farm"]
    L["16"] = nw["net_worth"]
    L["17"] = y["apa"]["all"]
    L["18"] = L["16"] - L["17"]
    L["20"] = max(0, rnd(L["18"] * D(b["asset_rate"])))
    L["21"] = L["11"] + L["20"]
    return {"formula": "B", "lines": L, "raw_sai": L["21"]}


def formula_c(y: dict, people: list[dict], sa: dict, married: bool, family_size: int) -> dict:
    """Rule 12: Formula C, independent students with dependents other than a spouse."""
    c = y["c"]
    L = {}
    si = income(people)
    L.update({k: si[k] for k in "abcdefghi"})
    L["1"], L["2"], L["3"], L["4"] = si["additions"], si["offsets"], si["total"], si["tax"]
    pr = payroll(y, _payroll_people(people))
    L["5a"], L["5b"] = pr["hi"], pr["oasdi"]
    L["5a_parts"], L["5b_parts"] = pr["hi_parts"], pr["oasdi_parts"]
    if married:
        L["6"] = table_size(c["ipa_married"], c["ipa_married_add"], family_size)
    else:
        L["6"] = table_size(c["ipa_single"], c["ipa_single_add"], family_size)
    L["7"] = min(rnd(D(c["eea_rate"]) * si["iefw"]), c["eea_cap"])
    L["8"] = L["4"] + L["5a"] + L["5b"] + L["6"] + L["7"]
    L["9"] = L["3"] - L["8"]
    nw = net_worth(sa, y)
    L["10"], L["11"], L["12"], L["13"] = nw["child_support"], nw["cash"], nw["investments"], nw["business_farm"]
    L["14"] = nw["net_worth"]
    L["15"] = y["apa"]["all"]
    L["16"] = L["14"] - L["15"]
    L["18"] = max(0, rnd(L["16"] * D(c["asset_rate"])))
    L["19"] = L["9"] + L["18"]
    L["20"] = aai_contribution(y, L["19"])
    return {"formula": "C", "lines": L, "raw_sai": L["20"]}


# ---- Indicators (Appendices C, F, G; Steps 1 and 3) ----

def has_dependents(married: bool, family_size: int) -> bool:
    """Rule 14 (Table 7)."""
    return family_size >= 3 if married else family_size >= 2


def single_parent(dependent: bool, married: bool, family_size: int, person: dict) -> bool:
    """Rule 15 (Table 8). person is the parent (dependent) or the student (independent)."""
    if married:
        return False
    if not dependent and not has_dependents(married, family_size):
        return False
    return person.get("filing_status") in ("hoh", "qss") or bool(person.get("eitc"))


def assumed_size(dependent: bool, married: bool, family_size: int) -> int:
    """Rule 13: the assumed minimum family size (Table 4)."""
    floor = (3 if married else 2) if dependent else (2 if married else 1)
    return max(family_size, floor)


def pct_text(pct: str) -> str:
    return f"{D(pct) * 100:f}".rstrip("0").rstrip(".")


def threshold(pov: int, pct: str) -> int:
    """Rule 16: base times percent, rounded to a whole number before comparing."""
    return rnd(D(pov) * D(pct))


def compute(case: dict) -> dict:
    """Run Steps 1 to 3 and the right formula for a case built by the tools. Rules 1 to 25."""
    yr = case["award_year"]
    y = year(yr)
    rules = data("sai")["pell_rules"]
    dependent = case["dependent"]
    married = case["married"]
    flags = []
    persons = case["persons"]
    for role, person in persons.items():
        if person["filed_taxes"] and (missing := {*MONEY_FIELDS, "eitc", "schedules_abdefh"} - person.keys()):
            raise ValueError(f"Confirm {role} income fields, including zeros: {sorted(missing)}")
    if dependent:
        contributors = [persons[r] for r in ("parent", "parent_spouse") if r in persons]
        lead = persons.get("parent", {})
    else:
        contributors = [persons[r] for r in ("student", "student_spouse") if r in persons]
        lead = persons.get("student", {})
    student = persons.get("student", {})
    size_in = case["family_size"]
    size = assumed_size(dependent, married, size_in)
    if size != size_in:
        flags.append({"level": "info", "message": f"Family size {size_in} is below the assumed minimum; the guide uses {size}.",
                      "cite": cite(y["src"], "Appendix C, Table 4")})
    where = area(case.get("state"))
    pov = poverty(y["poverty_year"], size, where)
    sp = single_parent(dependent, married, size, lead)
    agi_fei = sum(_g(p, "agi") + abs(_g(p, "foreign_income_exclusion")) for p in contributors)
    nonfilers = bool(contributors) and all(not p.get("filed_taxes") for p in contributors)

    # Step 1: maximum Pell indicator (Rule 17)
    max_ind = None
    max_pct = rules["max_single_parent"] if sp else rules["max_other"]
    max_line = threshold(pov, max_pct)
    if nonfilers:
        max_ind = 1
    elif 0 < agi_fei <= max_line:
        max_ind = 2 if sp else 3

    # Step 3: minimum Pell indicator (Rule 18)
    if dependent:
        min_choices = [(1, rules["min_dep_single_parent"])] if sp else [(2, rules["min_dep_other"])]
    else:
        is_parent = case.get("is_parent")
        if is_parent is None:
            is_parent = has_dependents(married, size)
        if sp:
            min_choices = [(3, rules["min_ind_single_parent"])]
        elif is_parent:
            min_choices = [(4, rules["min_ind_parent"])]
        else:
            min_choices = [(5, rules["min_ind_not_parent"])]
    min_ind, (min_code, min_pct) = None, min_choices[0]
    min_line = threshold(pov, min_pct)
    if agi_fei <= min_line:
        min_ind = min_code

    # Assets (Rule 19)
    exempt, why = asset_exempt(case, contributors, max_ind is not None)
    if exempt:
        flags.append({"level": "info", "message": f"Assets are not counted: {why}.", "cite": cite("avg2627", data("sai")["asset_exempt"]["at"])})
        if yr != "2026-27" and why != "a family member got a means-tested federal benefit":
            flags.append({"level": "review", "message": "This asset exemption comes from the 2026-27 handbook; confirm it with the school for 2027-28.",
                          "cite": cite("avg2627", "ch. 3")})
    if not exempt:
        for group in (("parents", "student") if dependent else ("student",)):
            if missing := set(ASSET_FIELDS) - case["assets"].get(group, {}).keys():
                raise ValueError(f"Confirm {group} assets, including zeros: {sorted(missing)}")
    pa = {} if exempt else case.get("assets", {}).get("parents", {})
    sa = {} if exempt else case.get("assets", {}).get("student", {})

    if max_ind == 1:
        result = {"formula": "none", "lines": {}, "raw_sai": y["floor"]}
        sai = y["floor"]
    else:
        if dependent:
            result = formula_a(y, contributors, student, pa, sa, size)
        elif not has_dependents(married, size):
            result = formula_b(y, contributors, sa, married)
        else:
            result = formula_c(y, contributors, sa, married, size)
        sai = min(max(result["raw_sai"], y["floor"]), y["cap"])
        if max_ind in (2, 3):
            sai = min(sai, 0)
    out = {
        "award_year": yr, "tax_year": y["tax_year"], "model": "dependent" if dependent else "independent",
        "formula": result["formula"], "family_size": size, "state_area": where,
        "poverty_guideline": {"year": y["poverty_year"], "amount": pov},
        "single_parent": sp, "agi_plus_foreign_exclusion": agi_fei,
        "max_pell_indicator": max_ind, "max_pell_line": {"percent": pct_text(max_pct), "amount": max_line},
        "min_pell_indicator": min_ind, "min_pell_line": {"percent": pct_text(min_pct), "amount": min_line},
        "assets_counted": not exempt, "lines": result["lines"], "sai": sai,
        "cites": [cite(y["src"], y["at"]), cite(f"fpg{y['poverty_year']}", "poverty guideline table")],
    }
    out["pell"] = pell(yr, sai, max_ind is not None, min_ind is not None)
    out["flags"] = flags + out["pell"].pop("flags")
    return out


def asset_exempt(case: dict, contributors: list[dict], max_pell: bool) -> tuple[bool, str]:
    """Rule 19: AVG 2026-27 ch. 3, who does not report assets."""
    rule = data("sai")["asset_exempt"]
    if max_pell:
        return True, "the student qualifies for a maximum Pell Grant"
    if case.get("means_tested_benefit"):
        return True, "a family member got a means-tested federal benefit"
    agi = sum(_g(p, "agi") for p in contributors)
    schedules = any(p.get("schedules_abdefh") for p in contributors) or case.get("schedules_abdefh")
    sch_c = sum(_g(p, "schedule_c_net") for p in contributors)
    if agi < rule["agi_below"] and not schedules and abs(sch_c) <= rule["schedule_c_within"]:
        return True, "combined AGI is under $60,000 with no Schedule A, B, D, E, F or H and any Schedule C within $10,000"
    return False, ""


def pell(award_year: str, sai: int, max_pell: bool, min_pell: bool) -> dict:
    """Rules 20 to 23: scheduled Pell award from the SAI and the two indicators."""
    p = data("pell")["award"][award_year]
    if p.get("unverified"):
        msg = f"The {award_year} maximum Pell Grant has not been announced; no award amount is given."
        status = "maximum_pell" if max_pell or sai <= 0 else "unknown"
        return {"status": status, "scheduled_award": None, "flags": [{"level": "review", "message": msg, "cite": cite(p["src"], p["at"])}]}
    mx, mn = p["max"], p["min"]
    c = cite(p["src"], p["at"])
    if max_pell or sai <= 0:
        status, amount = "maximum_pell", mx
    elif sai <= mx - mn:
        status, amount = "sai_calculated", round5(mx - sai)
    elif min_pell and sai < 2 * mx:
        status, amount = "minimum_pell", mn
    else:
        status, amount = "not_eligible", 0
    flags = [{"level": "info", "message": "This is the full-time scheduled award. Cost of attendance, enrollment intensity, the 150% rule and the 12-semester lifetime limit can change it; the school sets the actual award.",
              "cite": c}]
    return {"status": status, "scheduled_award": amount, "max": mx, "min": mn, "twice_max": 2 * mx, "flags": flags}


def dependency(award_year: str, answers: dict) -> dict:
    """Rule 26: Appendix B dependency questions."""
    y = year(award_year)
    reasons = []
    born = answers.get("birth_date")
    if born and born < y["born_before"]:
        reasons.append(f"born before {y['born_before']}")
    labels = {
        "married": "married or remarried (not separated or divorced)",
        "graduate_student": "will be in a master's or doctoral program",
        "active_duty": "on active duty in the U.S. Armed Forces (not for training)",
        "veteran": "a veteran of the U.S. Armed Forces",
        "supports_dependents": "has children or other dependents who get more than half their support from the student",
        "orphan_foster_ward": "since age 13, both parents deceased, or in foster care, or a dependent or ward of the court",
        "emancipated_minor": "an emancipated minor as determined by a court",
        "legal_guardianship": "in legal guardianship as determined by a court",
        "homeless_determination": f"determined homeless or at risk of homelessness on or after {y['homeless_on_or_after']}",
    }
    for k, text in labels.items():
        if answers.get(k):
            reasons.append(text)
    c = cite(y["src"], "Appendix B, Dependency Status")
    if reasons:
        return {"status": "independent", "reasons": reasons, "cite": c}
    if answers.get("unusual_circumstances"):
        return {"status": "provisionally_independent", "reasons": [],
                "message": "Unusual circumstances can make a student provisionally independent. Only the school's financial aid office can approve it.",
                "cite": c}
    missing = [k for k in ("birth_date", *labels, "unusual_circumstances") if answers.get(k) is None]
    if missing:
        return {"status": "incomplete", "missing": missing, "reasons": [],
                "message": "Ask for the missing answers before deciding dependency.", "cite": c}
    return {"status": "dependent", "reasons": [], "message": "The student must report parent information.", "cite": c}


def from_tax_result(result: dict, facts: dict) -> dict:
    """Rule 27: map a 2025 taxes-engine return to FAFSA 2027-28 tax questions (form pages 10-17)."""
    L = result.get("lines", {})
    g = lambda k: int(L.get(k, 0) or 0)  # noqa: E731
    pos = lambda k: max(0, g(k))  # noqa: E731
    status = facts.get("filing_status")
    person = {
        "filed_taxes": True,
        "filing_status": status,
        "agi": g("f1040.11a"),
        "income_earned_from_work": pos("f1040.1z") + pos("s1.3") + pos("s1.6"),
        "income_tax_paid": pos("f1040.24"),
        "tax_exempt_interest": g("f1040.2a"),
        "untaxed_ira": max(0, g("f1040.4a") - g("f1040.4b")),
        "untaxed_pension": max(0, g("f1040.5a") - g("f1040.5b")),
        "ira_deductions": g("s1.16") + g("s1.20"),
        "education_credits": g("s3.3") + g("f1040.29"),
        "eitc": g("f1040.27a") > 0,
        "schedule_c_net": g("s1.3"),
        "foreign_income_exclusion": g("s1.8d"),
        "schedules_abdefh": any(k.startswith(("sa.", "sb.", "sd.", "se.", "sf.", "sh.")) for k in L),
    }
    mapping = [
        ("agi", "Form 1040 line 11a"),
        ("income_earned_from_work", "Form 1040 line 1z + Schedule 1 lines 3 + 6 (negative lines count as zero)"),
        ("income_tax_paid", "Form 1040 line 24 (if negative, zero)"),
        ("tax_exempt_interest", "Form 1040 line 2a"),
        ("untaxed_ira", "Form 1040 line 4a minus 4b"),
        ("untaxed_pension", "Form 1040 line 5a minus 5b"),
        ("ira_deductions", "Schedule 1 lines 16 + 20"),
        ("education_credits", "Schedule 3 line 3 + Form 1040 line 29"),
        ("eitc", "Form 1040 line 27a"),
        ("schedule_c_net", "Schedule C line 31 (Schedule 1 line 3)"),
        ("foreign_income_exclusion", "Schedule 1 line 8d"),
        ("schedules_abdefh", "filed Schedule A, B, D, E, F or H"),
    ]
    return {"person": person, "mapping": [{"field": f, "value": person[f], "from": src} for f, src in mapping]}
