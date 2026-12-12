"""Student aid and benefit tools for a model: SAI and Pell, dependency, poverty lines, the PA
benefit screener, PA State Grant facts, FAFSA checklist, scholarship search terms, scam check.

The SAI case lives in session["aid"]. The taxes skill's session["tax_facts"] is read only when
aid_sai_from_taxes is called and is never changed. No tool applies for, sends or submits anything.
"""

from __future__ import annotations

from datetime import date

from erastus.core.registry import Tool, array, boolean, integer, num, text

from . import benefits as B
from . import guide as G
from . import sai as S

YEARS = list(S.YEARS)


def _state(session: dict) -> dict:
    return session.setdefault("aid", {})


def _whole(v, what: str, low=0, top=None) -> str | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v:
        return f"{what} must be a whole number (no $ or commas), got {v!r}"
    if v < low or (top is not None and v > top):
        return f"{what} must be from {low} to {top}, got {v!r}" if top is not None else f"{what} must be {low} or more, got {v!r}"
    return None


def _year(args, errors) -> str | None:
    y = args.get("award_year")
    if y not in YEARS:
        errors.append(f"award_year must be one of {YEARS}")
    return y


def poverty_line(args: dict, session: dict) -> dict:
    errors = []
    yr = args.get("year")
    if yr not in (2024, 2025, 2026):
        errors.append("year must be 2024, 2025 or 2026")
    if (e := _whole(args.get("household_size"), "household_size", 1, 30)):
        errors.append(e)
    pct = args.get("percent")
    if pct is not None and (isinstance(pct, bool) or not isinstance(pct, (int, float)) or pct <= 0 or pct > 1000):
        errors.append("percent must be a number above 0, e.g. 130 or 185")
    if errors:
        return {"error": "; ".join(errors)}
    where = S.area(args.get("state"))
    base = S.poverty(yr, int(args["household_size"]), where)
    out = {"year": yr, "household_size": int(args["household_size"]), "area": where, "guideline": base,
           "cite": S.cite(f"fpg{yr}", S.data("poverty")["fpg"][str(yr)]["at"])}
    if pct is not None:
        out["percent"] = pct
        out["exact"] = str(S.D(base) * S.D(pct) / 100)
        out["note"] = "Each program publishes its own rounded table. Use aid_benefit_screen for program limits."
    return out


def dependency_check(args: dict, session: dict) -> dict:
    errors = []
    yr = _year(args, errors)
    born = args.get("birth_date")
    if born is not None:
        try:
            date.fromisoformat(born)
        except (TypeError, ValueError):
            errors.append("birth_date must be YYYY-MM-DD")
    if errors:
        return {"error": "; ".join(errors)}
    out = S.dependency(yr, args)
    out["say"] = "This follows the FAFSA questions. The school's financial aid office makes the final call."
    return out


def sai_start(args: dict, session: dict) -> dict:
    errors = []
    yr = _year(args, errors)
    if not isinstance(args.get("dependent"), bool):
        errors.append("dependent must be true or false; call aid_dependency_check first if unsure")
    if not isinstance(args.get("married"), bool):
        errors.append("married must be true or false (dependent: parents married, remarried or unmarried and living together)")
    if (e := _whole(args.get("family_size"), "family_size", 1, 30)):
        errors.append(e)
    if errors:
        return {"error": "; ".join(errors)}
    case = {"award_year": yr, "dependent": args["dependent"], "married": args["married"], "family_size": int(args["family_size"]),
            "state": args.get("state") or "PA", "means_tested_benefit": bool(args.get("means_tested_benefit")),
            "is_parent": args.get("student_is_parent"), "persons": {}, "assets": {}}
    _state(session)["case"] = case
    need = [r + (" (skip if on a joint return)" if r.endswith("_spouse") else "") for r in _roles(case)]
    return {"ok": True, "award_year": yr, "tax_year": S.year(yr)["tax_year"], "people_to_add": need,
            "next": "Call aid_sai_add_person for each person, aid_sai_add_assets, then aid_sai_compute. A joint tax return goes on the first person only."}


def _case(session) -> dict | None:
    return _state(session).get("case")


def _roles(case, people=None):
    people = case["persons"] if people is None else people
    roles = ["parent", "student"] if case["dependent"] else ["student"]
    if case["married"] and not people.get(roles[0], {}).get("joint_return"):
        roles.insert(1, roles[0] + "_spouse")
    return roles


def _save_person(case, role, person):
    people = {**case["persons"], role: person}
    lead = "parent" if case["dependent"] else "student"
    joint = bool(person.get("joint_return"))
    if joint != (person.get("filing_status") == "mfj") or (joint and (not case["married"] or role != lead)):
        return "A joint return needs mfj and joint_return=true on the married lead contributor only."
    if extra := people.keys() - set(_roles(case, people)):
        return f"Unexpected or duplicate contributor: {sorted(extra)}. Check the spouse and joint return."
    case["persons"] = people


def add_person(args: dict, session: dict) -> dict:
    case = _case(session)
    if not case:
        return {"error": "no SAI case; call aid_sai_start first"}
    errors = []
    role = args.get("role")
    if role not in S.ROLES:
        errors.append(f"role must be one of {list(S.ROLES)}")
    if not isinstance(args.get("filed_taxes"), bool):
        errors.append("filed_taxes must be true or false")
    status = args.get("filing_status")
    if args.get("filed_taxes") and status not in S.STATUSES:
        errors.append(f"filing_status must be one of {list(S.STATUSES)} when filed_taxes is true")
    for k in S.MONEY_FIELDS:
        v = args.get(k)
        if v is not None and (e := _whole(v, k, low=-10**9)):
            errors.append(e)
    for k in ("income_earned_from_work", "income_tax_paid", "untaxed_ira", "ira_rollover", "untaxed_pension", "pension_rollover",
              "ira_deductions", "tax_exempt_interest", "taxable_grants", "education_credits", "work_study"):
        if (args.get(k) or 0) < 0:
            errors.append(f"{k} cannot be negative")
    if errors:
        return {"error": "; ".join(errors)}
    person = {k: v for k, v in args.items() if v is not None and k != "role"}
    if not person["filed_taxes"]:
        person.pop("filing_status", None)
    if error := _save_person(case, role, person):
        return {"error": error}
    return {"ok": True, "saved": role, "people": sorted(case["persons"]), "next": "Add the next person, the assets, then call aid_sai_compute."}


def from_taxes(args: dict, session: dict) -> dict:
    case = _case(session)
    if not case:
        return {"error": "no SAI case; call aid_sai_start first"}
    if case["award_year"] != "2027-28":
        return {"error": "the taxes skill prepares 2025 returns, which feed only the 2027-28 FAFSA; start a 2027-28 case or enter numbers with aid_sai_add_person"}
    role = args.get("role")
    if role not in S.ROLES:
        return {"error": f"role must be one of {list(S.ROLES)}"}
    facts = session.get("tax_facts")
    if not facts or not facts.get("filing_status"):
        return {"error": "no tax facts in this session; enter them with the taxes skill first, or use aid_sai_add_person"}
    from erastus.finance.taxes.engine import compute
    result = compute(facts)
    if result.get("outcome") in ("invalid", "refused"):
        return {"error": f"the tax return could not be prepared ({result.get('outcome')}); fix it in the taxes skill or enter numbers with aid_sai_add_person"}
    mapped = S.from_tax_result(result, facts)
    person = mapped["person"]
    person["joint_return"] = person["filing_status"] == "mfj" and role in ("parent", "student")
    if error := _save_person(case, role, person):
        return {"error": error}
    flags = [{"level": "review", "message": "IRA and pension rollovers, the Schedule A to H question and a foreign income exclusion are not in this mapping when the taxes skill did not prepare them; the person must check them on the FAFSA.",
              "cite": S.cite("fafsa2728", "Student and Parent 2025 Tax Return Information")}]
    return {"ok": True, "saved": role, "award_year": "2027-28", "tax_year": 2025,
            "label": "2025 tax return facts for the 2027-28 FAFSA (July 1, 2027 to June 30, 2028)",
            "mapping": mapped["mapping"], "flags": flags, "next": "Add the other people and the assets, then call aid_sai_compute."}


def add_assets(args: dict, session: dict) -> dict:
    case = _case(session)
    if not case:
        return {"error": "no SAI case; call aid_sai_start first"}
    group = args.get("group")
    if group not in ("parents", "student"):
        return {"error": "group must be parents or student (student includes the spouse)"}
    errors = []
    for k in S.ASSET_FIELDS:
        v = args.get(k)
        if v is not None and (e := _whole(v, k, low=-10**9)):
            errors.append(e)
    if (args.get("cash") or 0) < 0 or (args.get("child_support_received") or 0) < 0:
        errors.append("cash and child_support_received cannot be negative")
    if errors:
        return {"error": "; ".join(errors)}
    case["assets"][group] = {k: args[k] for k in S.ASSET_FIELDS if args.get(k) is not None}
    return {"ok": True, "saved": group, "next": "Call aid_sai_compute when every person is in."}


def sai_compute(args: dict, session: dict) -> dict:
    case = _case(session)
    if not case:
        return {"error": "no SAI case; call aid_sai_start first"}
    p = case["persons"]
    need = _roles(case)
    if p.keys() - set(need):
        return {"error": "Unexpected contributor. Check the spouse and joint return."}
    missing = [r for r in need if r not in p]
    if missing:
        return {"error": f"add these people first with aid_sai_add_person: {missing}"}
    out = S.compute(case)
    out["say"] = "Report sai, formula, the Pell status and amount (or that it is not set yet), then every flag. The FAFSA result is official; this is an estimate."
    return out


def pell_tool(args: dict, session: dict) -> dict:
    errors = []
    yr = _year(args, errors)
    if (e := _whole(args.get("sai"), "sai", -1500, 999999)):
        errors.append(e)
    if errors:
        return {"error": "; ".join(errors)}
    out = S.pell(yr, int(args["sai"]), bool(args.get("max_pell_indicator")), bool(args.get("min_pell_indicator")))
    return out


def benefit_screen(args: dict, session: dict) -> dict:
    errors = []
    if (e := _whole(args.get("household_size"), "household_size", 1, 30)):
        errors.append(e)
    gross = args.get("monthly_gross")
    if isinstance(gross, bool) or not isinstance(gross, (int, float)) or gross < 0:
        errors.append("monthly_gross must be a number 0 or more (all household members, before taxes)")
    net = args.get("monthly_net")
    if net is not None and (isinstance(net, bool) or not isinstance(net, (int, float)) or net < 0):
        errors.append("monthly_net must be a number 0 or more")
    ages = args.get("children_ages") or []
    if not isinstance(ages, list) or any(_whole(a, "age", 0, 25) for a in ages):
        errors.append("children_ages must be a list of whole-number ages, e.g. [0, 4, 9]")
    if errors:
        return {"error": "; ".join(errors)}
    in_school = args.get("children_in_school")
    if in_school is None:
        in_school = any(5 <= a <= 18 for a in ages)
    return B.screen(int(args["household_size"]), gross, net, bool(args.get("pregnant")), [int(a) for a in ages],
                    bool(args.get("age_60_plus")), bool(args.get("disabled")), bool(in_school))


def snap_net_income(args: dict, session: dict) -> dict:
    errors = []
    if (e := _whole(args.get("household_size"), "household_size", 1, 30)):
        errors.append(e)
    vals = {}
    for k in ("earned", "unearned", "dependent_care", "child_support_paid", "medical", "shelter"):
        v = args.get(k) or 0
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            errors.append(f"{k} must be a monthly amount 0 or more")
        vals[k] = v
    if errors:
        return {"error": "; ".join(errors)}
    out = B.snap_net(int(args["household_size"]), vals["earned"], vals["unearned"], vals["dependent_care"],
                     vals["child_support_paid"], vals["medical"], vals["shelter"], bool(args.get("elderly_or_disabled")))
    out["say"] = B.MAY
    return out


def pa_state_grant(args: dict, session: dict) -> dict:
    errors = []
    yr = _year(args, errors)
    kinds = ["degree_or_transferable"] + S.data("college")["pa_grant"]["aug1_programs"]
    if args.get("program_type") not in kinds:
        errors.append(f"program_type must be one of {kinds}")
    if not isinstance(args.get("first_time"), bool):
        errors.append("first_time must be true or false")
    if errors:
        return {"error": "; ".join(errors)}
    return G.pa_grant(yr, args["first_time"], args["program_type"], args.get("pa_resident_12_months"), args.get("high_school_diploma"))


def aid_checklist(args: dict, session: dict) -> dict:
    errors = []
    yr = _year(args, errors)
    if errors:
        return {"error": "; ".join(errors)}
    return G.checklist(yr, date.today().isoformat())


def search_terms(args: dict, session: dict) -> dict:
    traits = args.get("traits") or []
    bad = [t for t in traits if t not in G.TRAITS]
    if bad:
        return {"error": f"unknown traits {bad}; allowed: {sorted(G.TRAITS)}"}
    return G.search_terms(args)


def scam_check(args: dict, session: dict) -> dict:
    t = args.get("text")
    if not isinstance(t, str) or not t.strip():
        return {"error": "text must be the message or offer, pasted as plain text"}
    return G.scam_check(t)


def sources(args: dict, session: dict) -> dict:
    return {"sources": [{"key": k, **v} for k, v in sorted(S.data("sources")["sources"].items())]}


T = "erastus-aid"
_money = lambda d: num(d + " (whole dollars)")  # noqa: E731
_person = {
    "role": text("whose numbers", list(S.ROLES)),
    "filed_taxes": boolean("filed a federal tax return for the FAFSA tax year"),
    "filing_status": text("tax filing status", list(S.STATUSES)),
    "joint_return": boolean("this return is joint with the spouse"),
    "agi": _money("adjusted gross income, Form 1040 line 11a"),
    "income_earned_from_work": _money("wages plus business and farm profit"),
    "income_tax_paid": _money("income tax paid, Form 1040 line 24"),
    "ira_deductions": _money("IRA and SEP deductions, Schedule 1 lines 16 and 20"),
    "tax_exempt_interest": _money("tax-exempt interest, Form 1040 line 2a"),
    "untaxed_ira": _money("untaxed IRA distributions, line 4a minus 4b"),
    "ira_rollover": _money("IRA rollovers"),
    "untaxed_pension": _money("untaxed pensions, line 5a minus 5b"),
    "pension_rollover": _money("pension rollovers"),
    "foreign_income_exclusion": _money("foreign earned income exclusion"),
    "taxable_grants": _money("college grants reported as income"),
    "education_credits": _money("education credits"),
    "work_study": _money("federal work-study earnings"),
    "eitc": boolean("received the earned income credit"),
    "schedule_c_net": _money("Schedule C net profit or loss"),
    "schedules_abdefh": boolean("filed Schedule A, B, D, E, F or H"),
}
TOOLS = [
    Tool("aid_poverty_line", "HHS poverty guideline for a household size and year.", {
        "year": integer("guideline year: 2024, 2025 or 2026"), "household_size": integer("people in the household"),
        "state": text("two-letter state; AK and HI differ"), "percent": num("optional percent, e.g. 185"),
    }, poverty_line, T, ["year", "household_size"]),
    Tool("aid_dependency_check", "Check FAFSA dependency status from the official questions.", {
        "award_year": text("award year", YEARS), "birth_date": text("student birth date YYYY-MM-DD"),
        "married": boolean("student married or remarried"), "graduate_student": boolean("master's or doctoral program"),
        "active_duty": boolean("active duty, not training"), "veteran": boolean("U.S. Armed Forces veteran"),
        "supports_dependents": boolean("supports children or other dependents"),
        "orphan_foster_ward": boolean("orphan, foster care or ward of court after 13"),
        "emancipated_minor": boolean("court-ruled emancipated minor"), "legal_guardianship": boolean("court-ordered legal guardianship"),
        "homeless_determination": boolean("has an official homeless determination"),
        "unusual_circumstances": boolean("unusual circumstances keep parents out"),
    }, dependency_check, T, ["award_year"]),
    Tool("aid_sai_start", "Start a Student Aid Index estimate for one student.", {
        "award_year": text("award year", YEARS), "dependent": boolean("student is dependent"),
        "married": boolean("dependent: parents married; independent: student married"),
        "family_size": integer("FAFSA family size"), "state": text("two-letter state of residence"),
        "means_tested_benefit": boolean("family got Medicaid, SNAP, WIC, school meals, EITC, SSI, TANF, housing or marketplace aid"),
        "student_is_parent": boolean("independent student has children"),
    }, sai_start, T, ["award_year", "dependent", "married", "family_size"]),
    Tool("aid_sai_add_person", "Add one person's tax-year income to the SAI case.", _person, add_person, T, ["role", "filed_taxes"]),
    Tool("aid_sai_from_taxes", "Fill a person's FAFSA tax answers from the taxes skill.", {
        "role": text("whose return this is", list(S.ROLES)),
    }, from_taxes, T, ["role"]),
    Tool("aid_sai_add_assets", "Add current assets for parents or the student.", {
        "group": text("whose assets", ["parents", "student"]),
        "child_support_received": _money("child support received last year"), "cash": _money("cash, savings and checking"),
        "investments": _money("net worth of investments, not home or retirement"),
        "business_farm": _money("net worth of businesses and farms"),
    }, add_assets, T, ["group"]),
    Tool("aid_sai_compute", "Compute the SAI, Pell indicators and Pell estimate.", {}, sai_compute, T),
    Tool("aid_pell", "Estimate the scheduled Pell Grant from an SAI.", {
        "award_year": text("award year", YEARS), "sai": integer("Student Aid Index"),
        "max_pell_indicator": boolean("FAFSA showed maximum Pell eligibility"), "min_pell_indicator": boolean("FAFSA showed minimum Pell eligibility"),
    }, pell_tool, T, ["award_year", "sai"]),
    Tool("aid_benefit_screen", "Compare household income to Pennsylvania benefit limits.", {
        "household_size": integer("people in the household"), "monthly_gross": num("household monthly income before taxes"),
        "monthly_net": num("monthly net income for SNAP, if known"),
        "children_ages": array("age of each child", {"type": "integer"}), "pregnant": boolean("someone is pregnant"),
        "age_60_plus": boolean("someone is 60 or older"), "disabled": boolean("someone has a disability"),
        "children_in_school": boolean("a child attends school"),
    }, benefit_screen, T, ["household_size", "monthly_gross"]),
    Tool("aid_snap_net_income", "Work the federal SNAP net income worksheet.", {
        "household_size": integer("people in the household"), "earned": num("monthly earned income"),
        "unearned": num("monthly unearned income"), "dependent_care": num("monthly dependent care paid"),
        "child_support_paid": num("monthly child support paid"), "medical": num("monthly medical costs, elderly or disabled"),
        "shelter": num("monthly rent or mortgage and utilities"), "elderly_or_disabled": boolean("someone is 60+ or disabled"),
    }, snap_net_income, T, ["household_size"]),
    Tool("aid_pa_state_grant", "PA State Grant requirements, deadline and published maximum.", {
        "award_year": text("award year", YEARS), "first_time": boolean("first PA State Grant year"),
        "program_type": text("kind of program", ["degree_or_transferable", "community_college", "open_admission", "trade_technical", "hospital_nursing", "two_year_nontransferable"]),
        "pa_resident_12_months": boolean("12 months PA residency before deadline"), "high_school_diploma": boolean("diploma, GED or Keystone Diploma"),
    }, pa_state_grant, T, ["award_year", "first_time", "program_type"]),
    Tool("aid_checklist", "FAFSA steps, documents and confirmed deadlines.", {
        "award_year": text("award year", YEARS),
    }, aid_checklist, T, ["award_year"]),
    Tool("aid_search_terms", "Turn a student profile into scholarship search terms.", {
        "field_of_study": text("planned major or field"), "level": text("level", ["undergraduate", "graduate", "trade"]),
        "state": text("state name"), "county": text("county name"), "school": text("college name"),
        "traits": array("facts about the student", {"type": "string", "enum": sorted(G.TRAITS)}),
        "affiliations": array("clubs, churches, unions", {"type": "string"}), "employer": text("parent or student employer"),
    }, search_terms, T),
    Tool("aid_scam_check", "Check an aid offer against FTC scam warning signs.", {
        "text": text("the message or offer, pasted"),
    }, scam_check, T, ["text"]),
    Tool("aid_sources", "List every official source the aid tools use.", {}, sources, T),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
