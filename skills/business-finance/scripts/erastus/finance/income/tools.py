"""Income tools for a model: pay conversions, offer math, side income set-aside, pointers.

Offers live in session["income"]. The set-aside reads the taxes skill's session["tax_facts"]
when asked and never changes it. No tool applies for a benefit or claims someone qualifies.
"""

from __future__ import annotations

from erastus.core.registry import Tool, boolean, integer, num, text

from . import engine as E

GROSS = "Gross pay, before taxes and deductions."
QUALIFY = "These are official screening tools. Only the agency that runs a program decides who qualifies."


def _state(session: dict) -> dict:
    return session.setdefault("income", {"offers": []})


def _positive(v, what: str, top=None) -> str | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return f"{what} must be a number (no $ or commas), got {v!r}"
    if v <= 0:
        return f"{what} must be more than 0, got {v!r}"
    if top is not None and v > top:
        return f"{what} must be {top} or less, got {v!r}"
    return None


def _zero_up(v, what: str) -> str | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0:
        return f"{what} must be a number 0 or more, got {v!r}"
    return None


def hourly_to_pay(args: dict, session: dict) -> dict:
    errors = [e for e in (_positive(args["hourly_rate"], "hourly_rate"), _positive(args["hours_per_week"], "hours_per_week", 168)) if e]
    if errors:
        return {"error": "; ".join(errors)}
    return {**E.from_hourly(args["hourly_rate"], args["hours_per_week"]), "note": GROSS}


def salary_to_hourly(args: dict, session: dict) -> dict:
    errors = [e for e in (_positive(args["salary"], "salary"), _positive(args["hours_per_week"], "hours_per_week", 168)) if e]
    if errors:
        return {"error": "; ".join(errors)}
    return {**E.from_salary(args["salary"], args["hours_per_week"]), "note": GROSS}


def add_offer(args: dict, session: dict) -> dict:
    errors = []
    name = args.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("name must be short text, e.g. Current job")
    if args.get("pay_type") not in ("hourly", "salary"):
        errors.append("pay_type must be hourly or salary")
    for k, top in (("pay", None), ("hours_per_week", 168)):
        if (e := _positive(args.get(k), k, top)):
            errors.append(e)
    for k in ("benefits_per_year", "commute_per_year", "other_costs_per_year"):
        if args.get(k) is not None and (e := _zero_up(args[k], k)):
            errors.append(e)
    if errors:
        return {"error": "; ".join(errors)}
    offer = {k: v for k, v in args.items() if v is not None}
    offer["name"] = name.strip()
    offers = _state(session)["offers"]
    for i, o in enumerate(offers):
        if o["name"].lower() == offer["name"].lower():
            offers[i] = offer
            break
    else:
        offers.append(offer)
    v = E.offer_value(offer)
    return {"ok": True, "saved": offer["name"], "net_yearly": E.money(v["net_yearly"]), "offers": len(offers),
            "next": "Add the other offer, then call income_compare_offers." if len(offers) < 2 else "Call income_compare_offers."}


def compare(args: dict, session: dict) -> dict:
    offers = _state(session)["offers"]
    if len(offers) < 2:
        return {"error": f"need at least 2 offers to compare, have {len(offers)}; call income_add_offer"}
    return {**E.compare_offers(offers), "say": "Show each offer's net_yearly and difference_vs_first. Do not recommend one."}


def side_setaside(args: dict, session: dict) -> dict:
    extra = args["extra_income"]
    if (e := _positive(extra, "extra_income")) or E.whole(extra) <= 0:
        return {"error": e or "extra_income must be at least 1 dollar"}
    kind = args.get("kind") or "self_employment"
    if kind not in E.KINDS:
        return {"error": f"kind must be one of {list(E.KINDS)}"}
    if args.get("use_tax_facts"):
        facts = session.get("tax_facts")
        if not facts or not facts.get("filing_status"):
            return {"error": "no tax facts in this session; enter them with the taxes skill (tax_start and tax_add_*) or call again with filing_status and age"}
    else:
        status, age = args.get("filing_status"), args.get("age")
        errors = []
        if status not in E.STATUSES:
            errors.append(f"filing_status must be one of {list(E.STATUSES)}")
        for k in ("age", "spouse_age", "children_under_17"):
            v = args.get(k)
            if v is not None and (isinstance(v, bool) or not isinstance(v, int) or v < 0 or v > 120):
                errors.append(f"{k} must be a whole number 0 to 120")
        if age is None:
            errors.append("age is required (age on Dec 31, 2025); ask the person")
        if status == "mfj" and args.get("spouse_age") is None:
            errors.append("spouse_age is required when filing jointly")
        for k in ("wages", "spouse_wages"):
            if args.get(k) is not None and (e := _zero_up(args[k], k)):
                errors.append(e)
        if errors:
            return {"error": "; ".join(errors)}
        facts = E.simple_facts(status, age, args.get("wages") or 0, args.get("children_under_17") or 0,
                               args.get("spouse_age"), args.get("spouse_wages") or 0, args.get("municipality"))
    out = E.setaside(facts, extra, kind)
    if "error" not in out:
        out["say"] = "Report set_aside_percent and set_aside_dollars, the change by tax, then every flag. This is an estimate, not a return."
    return out


def benefit_pointers(args: dict, session: dict) -> dict:
    topic = args.get("topic") or "all"
    topics = sorted({p["topic"] for p in E.pointers()}) + ["all"]
    if topic not in topics:
        return {"error": f"topic must be one of {topics}"}
    return {"pointers": E.pointers(topic), "say": QUALIFY}


def help_checklist(args: dict, session: dict) -> dict:
    topic = args.get("topic")
    if topic not in E.TOPICS:
        return {"error": f"topic must be one of {list(E.TOPICS)}"}
    return {"topic": topic, "steps": E.checklist(topic), "say": "Read the steps in order. Do not add advice."}


T = "erastus-income"
_hours = num("hours worked per week")
TOOLS = [
    Tool("income_hourly_to_yearly", "Convert an hourly rate to yearly and per-paycheck pay.", {
        "hourly_rate": num("dollars per hour"), "hours_per_week": _hours,
    }, hourly_to_pay, T, ["hourly_rate", "hours_per_week"]),
    Tool("income_salary_to_hourly", "Convert a yearly salary to hourly and per-paycheck pay.", {
        "salary": num("yearly salary in dollars"), "hours_per_week": _hours,
    }, salary_to_hourly, T, ["salary", "hours_per_week"]),
    Tool("income_add_offer", "Add one job (current or offered) for comparison.", {
        "name": text("short name, e.g. Current job"), "pay_type": text("pay type", ["hourly", "salary"]),
        "pay": num("hourly rate or yearly salary"), "hours_per_week": _hours,
        "benefits_per_year": num("yearly dollar value the person gives benefits"),
        "commute_per_year": num("yearly commute cost"), "other_costs_per_year": num("other yearly job costs"),
    }, add_offer, T, ["name", "pay_type", "pay", "hours_per_week"]),
    Tool("income_compare_offers", "Compare the added jobs by net yearly value.", {}, compare, T),
    Tool("income_side_setaside", "Estimate tax on extra income and the percent to set aside.", {
        "extra_income": num("extra yearly net income in dollars"), "kind": text("kind of income", list(E.KINDS)),
        "use_tax_facts": boolean("use facts entered with the taxes skill"),
        "filing_status": text("filing status", list(E.STATUSES)), "age": integer("age on Dec 31, 2025"),
        "wages": num("yearly W-2 wages now"), "children_under_17": integer("children under 17 at home"),
        "spouse_age": integer("spouse age, joint returns"), "spouse_wages": num("spouse yearly W-2 wages"),
        "municipality": text("PA municipality, e.g. ERIE CITY"),
    }, side_setaside, T, ["extra_income"]),
    Tool("income_benefit_pointers", "List official benefit and tax credit screening tools.", {
        "topic": text("topic", ["tax_credits", "tax_help", "general", "health", "withholding", "pay", "all"]),
    }, benefit_pointers, T),
    Tool("income_help_checklist", "List next steps for raising income or checking withholding.", {
        "topic": text("topic", list(E.TOPICS)),
    }, help_checklist, T, ["topic"]),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
