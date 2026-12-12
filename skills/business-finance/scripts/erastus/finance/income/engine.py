"""Income arithmetic: pay conversions, offer comparison, side income set-aside, pointers.

Pure functions apart from reading the packaged data files. Pay math keeps cents (pay stubs do);
the set-aside works in whole dollars because the tax engine does. Rule numbers refer to
docs/SPEC-income.md.
"""

from __future__ import annotations

import copy
import tomllib
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from erastus.finance import tax_error
from erastus.core.money import D, whole
from erastus.finance.budgeting.engine import cents, money
from erastus.finance.taxes.engine import compute

PERIODS = {"weekly": 52, "biweekly": 26, "semimonthly": 24, "monthly": 12}
WEEKS = 52
TAX_YEAR = 2025
STATUSES = ("single", "mfj", "mfs", "hoh", "qss")
KINDS = ("self_employment", "wages")
TOPICS = ("raise", "overtime", "second_job", "side_business", "withholding")
DATA = Path(__file__).parent / "data"


@lru_cache(maxsize=None)
def data(name: str) -> dict:
    with open(DATA / f"{name}.toml", "rb") as fh:
        return tomllib.load(fh)


def _url(src: str) -> str:
    return data("sources")["sources"][src]["url"]


def _half_up(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def per_period(annual_cents: int) -> dict:
    return {p: money(_half_up(Decimal(annual_cents) / n)) for p, n in PERIODS.items()}


def from_hourly(rate, hours_per_week) -> dict:
    """Rule 2: annual = rate * hours * 52; each period = annual / periods per year."""
    annual = _half_up(D(rate) * 100 * D(hours_per_week) * WEEKS)
    return {"hourly": money(cents(rate)), "hours_per_week": float(D(hours_per_week)),
            "annual": money(annual), "per_paycheck": per_period(annual)}


def from_salary(salary, hours_per_week) -> dict:
    """Rule 3: hourly = salary / (hours * 52), half up to the cent."""
    annual = cents(salary)
    hourly = _half_up(Decimal(annual) / (D(hours_per_week) * WEEKS))
    return {"annual": money(annual), "hours_per_week": float(D(hours_per_week)),
            "hourly": money(hourly), "per_paycheck": per_period(annual)}


def offer_value(o: dict) -> dict:
    """Rule 5: net yearly = pay + benefits - commute - other costs, in cents."""
    hours = D(o["hours_per_week"])
    pay = _half_up(D(o["pay"]) * 100 * hours * WEEKS) if o["pay_type"] == "hourly" else cents(o["pay"])
    benefits, commute, other = (cents(o.get(k, 0) or 0) for k in ("benefits_per_year", "commute_per_year", "other_costs_per_year"))
    net = pay + benefits - commute - other
    hours_year = hours * WEEKS
    return {"name": o["name"], "yearly_pay": pay, "benefits": benefits, "commute": commute, "other_costs": other,
            "net_yearly": net, "net_per_hour_worked": _half_up(Decimal(net) / hours_year) if hours_year else 0,
            "hours_per_year": float(hours_year)}


def compare_offers(offers: list[dict]) -> dict:
    vals = [offer_value(o) for o in offers]
    base = vals[0]["net_yearly"]
    rows = []
    for v in vals:
        row = {k: (money(x) if isinstance(x, int) else x) for k, x in v.items()}
        row["difference_vs_first"] = money(v["net_yearly"] - base)
        rows.append(row)
    best = max(vals, key=lambda v: v["net_yearly"])["name"]
    return {"offers": rows, "baseline": vals[0]["name"], "highest_net_yearly": best,
            "note": "Pay is before taxes. Benefit values and costs are the person's own numbers. This is math only, not advice."}


def simple_facts(filing_status: str, age: int, wages=0, children_under_17: int = 0,
                 spouse_age: int | None = None, spouse_wages=0, municipality: str | None = None) -> dict:
    """Rule 7: tax facts from a few plain answers. Ages are age on Dec 31, 2025."""
    def w2(owner, amount):
        return {"owner": owner, "employer": "Main job", **{b: amount for b in ("box1", "box3", "box5", "box16", "box18")}}
    f = {"filing_status": filing_status, "taxpayer": {"dob": f"{TAX_YEAR - age}-07-01"}, "w2": []}
    if wages:
        f["w2"].append(w2("taxpayer", wages))
    if spouse_age is not None:
        f["spouse"] = {"dob": f"{TAX_YEAR - spouse_age}-07-01"}
        if spouse_wages:
            f["w2"].append(w2("spouse", spouse_wages))
    if children_under_17:
        f["dependents"] = [{"name": f"Child {i + 1}", "dob": "2015-07-01", "relationship": "child"} for i in range(children_under_17)]
    if municipality:
        f["local"] = {"municipality": municipality}
    return f


def _totals(L: dict) -> dict:
    g = lambda k: L.get(k, 0)  # noqa: E731
    return {
        "federal_income_tax": g("f1040.22"),
        "self_employment_tax": g("f1040.23"),
        "refundable_credits": g("f1040.27a") + g("f1040.28") + g("f1040.29"),
        "pa_tax": g("pa40.12") - g("pa40.21") - g("pa.wptc_estimate"),
        "local_eit": g("eit.9"),
        "local_services_tax": g("lst.owed"),
    }


def setaside(base: dict, extra, kind: str = "self_employment") -> dict:
    """Rules 8 to 12: compute 2025 twice and report the marginal tax on the extra income."""
    extra_d = whole(extra)
    base = copy.deepcopy(base)
    base["year"] = TAX_YEAR
    more = copy.deepcopy(base)
    if kind == "self_employment":
        more.setdefault("businesses", []).append({"owner": "taxpayer", "name": "Side income (estimate)", "gross_receipts": extra_d})
    else:
        more.setdefault("w2", []).append({"owner": "taxpayer", "employer": "Extra wages (estimate)",
                                          **{b: extra_d for b in ("box1", "box3", "box5", "box16", "box18")}})
    r0, r1 = compute(copy.deepcopy(base)), compute(more)
    for r in (r0, r1):
        if error := tax_error(r):
            return {"error": error}
    t0, t1 = _totals(r0["lines"]), _totals(r1["lines"])
    ch = {k: t1[k] - t0[k] for k in t0}
    fica = 0
    if kind == "wages":
        fc = data("sources")["fica"]
        fica = whole(D(extra_d) * (D(fc["employee_social_security"]) + D(fc["employee_medicare"])))
    total = (ch["federal_income_tax"] + ch["self_employment_tax"] - ch["refundable_credits"]
             + ch["pa_tax"] + ch["local_eit"] + ch["local_services_tax"] + fica)
    ratio = Decimal(total) * 100 / Decimal(extra_d)
    pct = max(int(ratio.to_integral_value(rounding=ROUND_CEILING)), 0)
    flags = _setaside_flags(r1, kind, extra_d, ch)
    return {
        "tax_year": TAX_YEAR, "kind": kind, "extra_income": extra_d,
        "change": {
            "federal_income_tax": ch["federal_income_tax"], "self_employment_tax": ch["self_employment_tax"],
            "refundable_credits_lost": -ch["refundable_credits"], "social_security_medicare_withheld": fica,
            "pa_tax": ch["pa_tax"], "local_eit": ch["local_eit"], "local_services_tax": ch["local_services_tax"],
        },
        "marginal_total": total,
        "marginal_percent": float(ratio.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)),
        "set_aside_percent": pct,
        "set_aside_dollars": whole(D(extra_d) * pct / 100),
        "outcome_with_extra": r1["outcome"],
        "flags": flags,
    }


def _setaside_flags(r1: dict, kind: str, extra: int, ch: dict) -> list[dict]:
    est = data("sources")["estimates"]
    flags = [{"level": "info", "message": f"Uses {TAX_YEAR} federal, PA and local rules. Later years can differ.", "cite": _url("i1040gi")}]
    owes = r1["lines"].get("f1040.37", 0)
    if kind == "self_employment":
        level = "review" if owes >= est["federal_owe_threshold"] else "info"
        flags.append({"level": level, "message": f"With this income the federal return shows {owes} dollars owed. Quarterly estimated payments (IRS Form 1040-ES) are generally required when you expect to owe {est['federal_owe_threshold']} dollars or more after withholding and credits.",
                      "cite": f"{_url('irs_estimated')}; {_url('f1040es')}"})
        level = "review" if extra > est["pa_income_threshold"] else "info"
        flags.append({"level": level, "message": f"Pennsylvania requires estimated payments when income not subject to withholding is expected to exceed {est['pa_income_threshold']} dollars ({est['pa_tax_threshold']} dollars in tax).",
                      "cite": _url("pa_estimated")})
    else:
        flags.append({"level": "review", "message": "The 2025 deduction for qualified overtime pay (Schedule 1-A) is not modeled. If the extra pay is overtime, federal income tax on it can be lower than shown.",
                      "cite": f"{_url('i1040gi')} (Schedule 1-A, Part III No Tax on Overtime)"})
        flags.append({"level": "info", "message": "Extra wages usually have tax withheld. Check withholding with the IRS Tax Withholding Estimator.",
                      "cite": _url("withholding_estimator")})
    for f in r1["flags"]:
        if f["code"] != "human_review" and f["level"] in ("refuse", "review"):
            flags.append({"level": f["level"], "message": f["message"], "cite": f.get("cite", "")})
    return flags


def pointers(topic: str | None = None) -> list[dict]:
    items = data("pointers")["pointer"]
    return [dict(p) for p in items if topic in (None, "all", p["topic"])]


def checklist(topic: str) -> list[str]:
    """Rule 14: fixed next steps per topic, facts only."""
    est = _url("irs_estimated")
    wh = _url("withholding_estimator")
    pay = next(p["url"] for p in data("pointers")["pointer"] if p["id"] == "salary_finder")
    steps = {
        "raise": [
            "Write down current pay both ways with income_hourly_to_yearly or income_salary_to_hourly.",
            f"Look up typical pay for the same job and area: CareerOneStop Salary Finder, {pay}.",
            "List what changed since the last pay review: new duties, certifications, results with dates and numbers.",
            "Ask the supervisor for a meeting about pay. Bring the list and the wage figures.",
            "Ask for the answer and any new pay rate in writing, with the date it starts.",
            "Run income_side_setaside with kind wages and the raise amount to see the tax on it.",
        ],
        "overtime": [
            f"Federal law sets overtime at no less than 1.5 times the regular rate for hours over 40 in a workweek for covered non-exempt workers ({_url('cfr_778_107')}); check the pay stub shows it.",
            "Run income_side_setaside with kind wages and the expected yearly overtime pay to see the tax on it.",
            "The 2025 qualified overtime deduction (Schedule 1-A) is not modeled here; a preparer or the IRS instructions decide it.",
            f"Check withholding with the IRS Tax Withholding Estimator: {wh}.",
        ],
        "second_job": [
            "Decide whether the second job pays wages (W-2) or contract pay (1099-NEC).",
            "Wages: run income_side_setaside with kind wages. Contract pay: run it with kind self_employment and the expected profit.",
            f"With two W-2 jobs, withholding is often too low. Check it with the IRS Tax Withholding Estimator: {wh}.",
            "Add the take-home pay to the budget with budget_add_income.",
        ],
        "side_business": [
            "Estimate yearly profit: money in minus business costs. Keep receipts.",
            "Run income_side_setaside with kind self_employment and that profit.",
            "Move the set_aside_percent of every payment into a separate savings account when it arrives.",
            f"Check whether quarterly estimated payments are required (IRS Form 1040-ES): {est}.",
            "Pennsylvania and the local tax office may also expect estimated payments; see the set-aside flags.",
        ],
        "withholding": [
            "Gather the latest pay stub for every job and last year's tax return.",
            f"Use the IRS Tax Withholding Estimator: {wh}.",
            "If it suggests a new Form W-4, the person gives the new W-4 to their employer. You do not send it.",
        ],
    }
    return steps[topic]
