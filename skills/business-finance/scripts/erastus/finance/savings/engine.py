"""Saving for kids and other goals: pure functions, one per rule in docs/SPEC-savings.md.

Returns are assumptions the person picks, never predictions, so every projection shows 0% next
to the person's rate. Account facts come from data/savings.toml with their sources.
"""

from __future__ import annotations

import tomllib
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal, localcontext
from functools import lru_cache
from pathlib import Path

from erastus.core.money import D, whole

CENT = Decimal("0.01")
LABEL = "assumption, not a prediction"
OWNERS = ("taxpayer", "spouse")
NO_ADVICE = ("These are account types and math, not a pick. For advice on what to buy, see a fee-only "
             "fiduciary adviser.")


@lru_cache(maxsize=1)
def data() -> dict:
    return tomllib.loads((Path(__file__).parent / "data" / "savings.toml").read_text())


def cite(entry: dict, src: str | None = None) -> str:
    s = data()["sources"][src or entry["src"]]
    return f"{s['title']}: {entry['at']} <{s['url']}>"


def cents(x: Decimal) -> Decimal:
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


def check_rate(rate, name: str = "annual_rate") -> str | None:
    a = data()["assumptions"]
    if isinstance(rate, bool) or not isinstance(rate, (int, float)):
        return f"{name}: a percent as a number, e.g. 5 for 5%"
    if not a["min_rate"] <= rate <= a["max_rate"]:
        return f"{name}: pick a percent from {a['min_rate']} to {a['max_rate']}"
    return None


def check_years(years) -> str | None:
    if isinstance(years, bool) or not isinstance(years, int) or not 1 <= years <= data()["assumptions"]["max_years"]:
        return f"years: a whole number from 1 to {data()['assumptions']['max_years']}"
    return None


def future_value(start, monthly, years: int, annual_rate) -> Decimal:
    """SPEC rules 2 and 3: monthly compounding, deposits at the end of each month."""
    with localcontext() as ctx:
        ctx.prec = 28
        r = D(annual_rate) / 100 / 12
        n = 12 * years
        if r == 0:
            return cents(D(start) + D(monthly) * n)
        g = (1 + r) ** n
        return cents(D(start) * g + D(monthly) * (g - 1) / r)


def _scenario(start, monthly, years, rate) -> dict:
    fv = future_value(start, monthly, years, rate)
    deposited = cents(D(start) + D(monthly) * 12 * years)
    return {"annual_rate": rate, "label": LABEL, "future_value": str(fv), "deposited": str(deposited),
            "growth": str(fv - deposited)}


def projection(start, monthly, years: int, annual_rate) -> dict:
    """SPEC rules 1 to 5."""
    rates = [0] if annual_rate == 0 else [0, annual_rate]
    out = {"years": years, "start": start, "monthly": monthly,
           "scenarios": [_scenario(start, monthly, years, r) for r in rates],
           "formula": "FV = start x (1 + r)^n + monthly x ((1 + r)^n - 1) / r, r = rate / 12, n = 12 x years, deposits at month end",
           "say": "Show both scenarios and say the rates are assumptions the person chose, not predictions.",
           "flags": []}
    if annual_rate > data()["assumptions"]["high_rate"]:
        out["flags"].append({"level": "info", "message": f"{annual_rate}% a year is a high assumption. Returns are not guaranteed and can be negative.", "cite": ""})
    return out


def _monthly_needed(gap: Decimal, years: int, rate) -> Decimal:
    if gap <= 0:
        return Decimal("0.00")
    with localcontext() as ctx:
        ctx.prec = 28
        r = D(rate) / 100 / 12
        n = 12 * years
        pmt = gap / n if r == 0 else gap * r / ((1 + r) ** n - 1)
        return pmt.quantize(CENT, rounding=ROUND_CEILING)


def college_goal(cost_today, years: int, inflation, saved, annual_rate) -> dict:
    """SPEC rules 6 to 10."""
    with localcontext() as ctx:
        ctx.prec = 28
        future_cost_exact = D(cost_today) * (1 + D(inflation) / 100) ** years
    future_cost = cents(future_cost_exact)
    out = {"years": years, "label": LABEL,
           "assumptions": {"inflation": inflation, "annual_rate": annual_rate},
           "future_cost": str(future_cost)}
    for key, rate in (("monthly_needed", annual_rate), ("monthly_needed_at_0", 0)):
        grown = future_value(saved, 0, years, rate)
        out[key] = str(_monthly_needed(future_cost_exact - grown, years, rate))
        if key == "monthly_needed":
            out["saved_grows_to"] = str(grown)
    if D(out["monthly_needed"]) == 0:
        out["note"] = "Already on track under these assumptions."
    out["say"] = "Monthly amounts are rounded up to the cent. Inflation and return are assumptions the person chose, not predictions."
    return out


def _fits(value) -> bool | str:
    return "ask" if value is None else bool(value)


def compare(child_birth_year=None, child_earned_income=None, us_citizen=None, has_ssn=None, pa_resident=None, setup_year=None) -> dict:
    """SPEC rules 11 to 13."""
    d = data()
    a, cov, cus, roth, tr = d["a529"], d["coverdell"], d["custodial"], d["roth"], d["trump"]
    accounts = []

    facts_529 = [
        {"fact": "Earnings are tax free when spent on qualified education expenses.", "cite": cite(a["tax_free"])},
        {"fact": f"A 529 deposit is a present-interest gift; the five-year election can spread up to ${a['five_year_max']:,} over 5 years (Form 709).", "cite": cite(a["gift"])},
        {"fact": (f"Unused money can move to the beneficiary's Roth IRA if the 529 has been open more than {a['roth_account_years']} years, "
                  f"the money was put in more than {a['roth_money_years']} years before, it moves trustee to trustee, it fits the year's Roth IRA limit, "
                  f"and lifetime rollovers stay at ${a['roth_lifetime']:,} or less."), "cite": cite(a["roth_rollover"])},
    ]
    if pa_resident is not False:
        facts_529 += [
            {"fact": f"Pennsylvania: deduct up to ${a['pa_deduction']['amount']:,} per beneficiary per taxpayer for 2025 (each spouse separately), limited to each person's own PA taxable income.", "cite": cite(a["pa_deduction"])},
            {"fact": "Pennsylvania does not tax 529 earnings used for qualified expenses.", "cite": cite(a["pa_earnings"])},
        ]
    accounts.append({"account": "529 plan", "fits": True, "why": "Anyone can open one for a child.", "facts": facts_529,
                     "numbers": {"pa_deduction_2025": a["pa_deduction"]["amount"], "roth_rollover_lifetime": a["roth_lifetime"]}})

    age = None if child_birth_year is None or setup_year is None else setup_year - child_birth_year
    coverdell = "ask" if age is None or age == cov["under_age"] else 0 <= age < cov["under_age"]
    accounts.append({"account": "Coverdell ESA", "fits": coverdell,
                     "why": f"Contributions only before the child turns {cov['under_age']} (unless special needs).",
                     "facts": [{"fact": (f"At most ${cov['annual']:,} a year in total for one child, in cash. Full contribution only if the giver's MAGI is under "
                                         f"${cov['magi']:,} (${cov['magi_joint']:,} joint). Contributions are not deductible; growth is tax free until withdrawn."),
                                "cite": cite(cov)}],
                     "numbers": {"annual_limit": cov["annual"]}})

    accounts.append({"account": "UTMA/UGMA custodial account", "fits": True, "why": "A gift that belongs to the child.",
                     "facts": [{"fact": "The money belongs to the child; a gift to a minor counts as a present interest under the age 21 conditions.", "cite": cite(cus["gift"])},
                               {"fact": f"The child's unearned income over ${cus['kiddie']['amount']:,} is taxed at the parent's rate if higher (Form 8615).", "cite": cite(cus["kiddie"])},
                               {"fact": "The age the child takes control is set by state law and the account agreement. Unverified here: check the agreement.", "cite": "", "unverified": True}],
                     "numbers": {"kiddie_threshold_2025": cus["kiddie"]["amount"]}})

    if child_earned_income is None:
        rfits, why, limit = "ask", "Needs the child's own earned income (a job or self-employment). Ask.", None
    elif child_earned_income > 0:
        limit = min(roth["limit"], whole(child_earned_income))
        rfits, why = True, f"The child has earned income; 2025 limit is ${limit:,}."
    else:
        rfits, why, limit = False, "No earned income, so no IRA contribution.", 0
    accounts.append({"account": "Custodial Roth IRA", "fits": rfits, "why": why,
                     "facts": [{"fact": f"2025 limit is the lesser of ${roth['limit']:,} or the child's taxable compensation.", "cite": cite(roth)}],
                     "numbers": {"limit_2025": limit}})

    if child_birth_year is None or us_citizen is None or has_ssn is None:
        pilot = "ask"
    else:
        pilot = tr["pilot_born_from"] <= child_birth_year <= tr["pilot_born_to"] and bool(us_citizen) and bool(has_ssn)
    fits = "ask"
    if has_ssn is False:
        fits = False
    elif child_birth_year is not None and setup_year is not None:
        fits = 0 <= setup_year - child_birth_year < 18 and _fits(has_ssn)
    accounts.append({"account": "Trump account", "fits": fits,
                     "why": "Needs a valid SSN and the child under 18 at the end of the year it is set up.",
                     "pilot_1000_fits": pilot,
                     "facts": [{"fact": (f"One-time ${tr['pilot']:,} federal contribution for U.S. citizen children born {tr['pilot_born_from']} through {tr['pilot_born_to']} "
                                         "with a valid SSN. You must elect it on Form 4547, even if the account was opened automatically."), "cite": cite(tr)},
                               {"fact": f"No contributions before July 4, 2026. Up to ${tr['annual']:,} a year (indexed after 2027), invested only in eligible U.S. index funds.", "cite": cite(tr["rules"])},
                               {"fact": "No withdrawals before the year the child turns 18, and contributions before then are not deductible.", "cite": cite(tr["statute"])}],
                     "numbers": {"pilot": tr["pilot"], "annual_limit": tr["annual"]}})
    return {"accounts": accounts, "no_advice": NO_ADVICE, "no_advice_cite": cite(d["advice"]),
            "say": "Show each account's facts with cites and the no_advice line. Do not name funds or companies."}


def pa_529(contributions: list[dict], income: dict | None = None) -> dict:
    """SPEC rules 14 to 17."""
    a = data()["a529"]
    cap = a["pa_deduction"]["amount"]
    income = income or {}
    sums: dict[tuple, Decimal] = {}
    for c in contributions:
        key = (c.get("owner", "taxpayer"), c["beneficiary"])
        sums[key] = sums.get(key, Decimal(0)) + D(c["amount"])
    per_owner = {}
    flags = []
    for (owner, ben), amt in sums.items():
        row = per_owner.setdefault(owner, {"beneficiaries": {}, "total": 0})
        allowed = min(whole(amt), cap)
        if whole(amt) > cap:
            flags.append({"level": "info", "message": f"{owner} gave ${whole(amt):,} for {ben}; PA allows ${cap:,} per beneficiary per taxpayer.", "cite": cite(a["pa_deduction"])})
        row["beneficiaries"][ben] = allowed
        row["total"] += allowed
    for owner, row in per_owner.items():
        inc = income.get(owner)
        if inc is None or inc < 0:
            return {"error": f"Confirm pa_income_{owner}, including zero, before estimating a deduction."}
        if row["total"] > whole(inc):
            flags.append({"level": "info", "message": f"The {owner}'s deduction is limited to that person's own PA taxable income (${whole(inc):,}).", "cite": cite(a["pa_income_cap"])})
            row["total"] = max(whole(inc), 0)
    total = sum(r["total"] for r in per_owner.values())
    from erastus.finance.taxes import yeardata
    rate = yeardata.load(2025).pa["rate"]
    return {"per_owner": per_owner, "deduction_total": total,
            "pa_tax_saved_estimate": whole(D(total) * D(rate["value"])),
            "estimate_note": f"Estimate: deduction x {(D(rate['value']) * 100).normalize()}% PA rate ({rate['at']}).",
            "flags": flags, "cite": cite(a["pa_deduction"]),
            "tax_add_529_calls": [{"owner": o, "beneficiary": b, "amount": float(amt),
                                   "text": f"{'My spouse' if o == 'spouse' else 'I'} contributed {D(amt):,.2f} to {b}'s PA 529 account in 2025."}
                                  for (o, b), amt in sums.items()],
            "next": "Review the totals by owner and child with a preparer. Batches cannot update a return."}
