"""Savings tools for a model: projections under chosen assumptions, college goals, kids' accounts.

The model never picks an investment (FINRA Rule 2111). It shows math under rates the person
chooses and official facts about account types. Nothing here buys, sells or moves money (SPEC
case 23).
"""

from __future__ import annotations

from erastus.core.registry import Tool, array, boolean, integer, num, text

from . import engine as E


def _money(args: dict, *names: str) -> str | None:
    for n in names:
        v = args.get(n, 0)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
            return f"{n}: a dollar amount, 0 or more (no $ or commas)"
    return None


def future_value(args: dict, session: dict) -> dict:
    err = E.check_years(args["years"]) or E.check_rate(args["annual_rate"]) or _money(args, "start", "monthly")
    if err:
        return {"error": err}
    return E.projection(args.get("start", 0), args.get("monthly", 0), args["years"], args["annual_rate"])


def college_goal(args: dict, session: dict) -> dict:
    err = (E.check_years(args["years"]) or E.check_rate(args["annual_rate"]) or E.check_rate(args["inflation"], "inflation")
           or _money(args, "cost_today", "saved"))
    if err:
        return {"error": err}
    return E.college_goal(args["cost_today"], args["years"], args["inflation"], args.get("saved", 0), args["annual_rate"])


def compare(args: dict, session: dict) -> dict:
    y = args.get("child_birth_year")
    if y is not None and (isinstance(y, bool) or not isinstance(y, int)):
        return {"error": "child_birth_year: a year such as 2025"}
    if args.get("child_earned_income") is not None and _money(args, "child_earned_income"):
        return {"error": _money(args, "child_earned_income")}
    return E.compare(y, args.get("child_earned_income"), args.get("us_citizen"), args.get("has_ssn"), args.get("pa_resident"), args.get("setup_year"))


def pa_529(args: dict, session: dict) -> dict:
    items = args["contributions"]
    if not isinstance(items, list) or not items:
        return {"error": "contributions: a list of {owner, beneficiary, amount}"}
    for i, c in enumerate(items):
        if not isinstance(c, dict) or not c.get("beneficiary"):
            return {"error": f"contributions[{i}]: needs beneficiary (child's name) and amount"}
        if c.get("owner", "taxpayer") not in E.OWNERS:
            return {"error": f"contributions[{i}].owner: one of {list(E.OWNERS)}"}
        a = c.get("amount")
        if isinstance(a, bool) or not isinstance(a, (int, float)) or a <= 0:
            return {"error": f"contributions[{i}].amount: dollars contributed in 2025, over 0"}
    income = {o: args[f"pa_income_{o}"] for o in E.OWNERS if args.get(f"pa_income_{o}") is not None}
    return E.pa_529(items, income)


_contrib = {"type": "object", "properties": {
    "owner": text("who contributed", list(E.OWNERS)), "beneficiary": text("child's name"), "amount": num("dollars in 2025"),
}, "required": ["beneficiary", "amount"]}

TOOLS = [
    Tool("save_future_value", "Project savings at 0% and a chosen return.", {
        "start": num("dollars saved now"), "monthly": num("dollars added each month"),
        "years": integer("years to save"), "annual_rate": num("assumed yearly return, percent"),
    }, future_value, "erastus-savings", ["years", "annual_rate"]),
    Tool("save_college_goal", "Monthly saving needed for a college cost.", {
        "cost_today": num("cost in today's dollars"), "years": integer("years until college"),
        "inflation": num("assumed yearly cost increase, percent"), "saved": num("dollars saved now"),
        "annual_rate": num("assumed yearly return, percent"),
    }, college_goal, "erastus-savings", ["cost_today", "years", "inflation", "annual_rate"]),
    Tool("save_compare", "Compare savings accounts for a child, with official facts.", {
        "setup_year": integer("year the account would be opened"),
        "child_birth_year": integer("child's birth year"), "child_earned_income": num("child's own job income this year"),
        "us_citizen": boolean("child is a U.S. citizen"), "has_ssn": boolean("child has a valid SSN"),
        "pa_resident": boolean("family lives in Pennsylvania"),
    }, compare, "erastus-savings"),
    Tool("save_pa_529_deduction", "Figure the 2025 PA deduction for 529 contributions.", {
        "contributions": array("529 contributions made in 2025", _contrib),
        "pa_income_taxpayer": num("taxpayer's own PA taxable income"), "pa_income_spouse": num("spouse's own PA taxable income"),
    }, pa_529, "erastus-savings", ["contributions"]),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
