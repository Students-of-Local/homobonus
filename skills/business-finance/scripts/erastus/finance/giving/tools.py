"""Giving tools for a model: log donations, check records and limits, compare deductions, gifts.

The model copies what the person tells it into give_add; every rule and number comes from the
engine. Nothing here files a return, pays a charity or contacts anyone (SPEC case 40).
"""

from __future__ import annotations

from erastus.core.registry import Tool, array, boolean, integer, num, text

from . import engine as E


def _state(session: dict) -> dict:
    return session.setdefault("giving", {"donations": []})


def _year(args: dict):
    y = args.get("year")
    if y is not None and (isinstance(y, bool) or not isinstance(y, int)):
        raise ValueError("year must be a whole number such as 2025")
    return y


def add(args: dict, session: dict) -> dict:
    d = {k: v for k, v in args.items() if v is not None}
    d.setdefault("goods_value", 0)
    errors = E.validate_donation(d)
    if errors:
        return {"error": "; ".join(errors)}
    _state(session)["donations"].append(d)
    return {"ok": True, "saved": f"donation #{len(_state(session)['donations'])}", "deductible": E.deductible(d),
            "next": "Use give_check with year=2025 for 2025 donations only."}


def list_(args: dict, session: dict) -> dict:
    rows = E.in_year(_state(session)["donations"], _year(args))
    return {"donations": rows, "count": len(rows),
            "cash_total": sum(E.deductible(d) for d in rows if d["kind"] == "cash"),
            "noncash_total": sum(E.deductible(d) for d in rows if d["kind"] == "noncash")}


def check(args: dict, session: dict) -> dict:
    out = E.check(_state(session)["donations"], _year(args))
    out["say"] = "Show each finding with its page. Missing records are review items; the person gathers them."
    return out


def limits(args: dict, session: dict) -> dict:
    agi = args["agi"]
    if isinstance(agi, bool) or not isinstance(agi, (int, float)) or agi < 0:
        return {"error": "agi: a number, 0 or more (Form 1040 line 11b)"}
    donations = _state(session)["donations"]
    if _year(args) not in (None, 2025) or len(E.in_year(donations, 2025)) != len(donations):
        return {"error": "give_limits supports only 2025. Supply only donations from that year."}
    return {"year": 2025, **E.agi_limits(agi, E.buckets(donations), args.get("carryover_from_prior") or 0)}


def compare(args: dict, session: dict) -> dict:
    facts = session.get("tax_facts")
    if not facts or not facts.get("filing_status"):
        return {"error": "No tax facts yet. Call tax_start and add the person's tax documents first, then give_compare."}
    if not E.in_year(_state(session)["donations"], 2025):
        return {"error": "No 2025 donations logged. Add them with give_add first."}
    return E.compare(facts, _state(session)["donations"])


def notes_2026(args: dict, session: dict) -> dict:
    return E.notes_2026(args.get("agi"), args.get("cash_gifts"), args.get("filing_status"))


def find_charity(args: dict, session: dict) -> dict:
    t = E.teos()
    name = args.get("name")
    how = "Search the exact legal name, then check the city and state. A gift is deductible only if the organization is qualified."
    return {"url": t["url"], "search_for": name, "how": how, "cite": t["cite"]}


def gift_check(args: dict, session: dict) -> dict:
    gifts = args["gifts"]
    if not isinstance(gifts, list) or not gifts:
        return {"error": "gifts: a list of {donee, amount, kind} objects"}
    for i, g in enumerate(gifts):
        if not isinstance(g, dict) or not g.get("donee"):
            return {"error": f"gifts[{i}]: needs donee (name) and amount"}
        a = g.get("amount")
        if isinstance(a, bool) or not isinstance(a, (int, float)) or a <= 0:
            return {"error": f"gifts[{i}].amount: a number over 0"}
        if g.get("kind", "present") not in E.GIFT_KINDS:
            return {"error": f"gifts[{i}].kind: one of {list(E.GIFT_KINDS)}"}
        extra = set(g) - {"donee", "amount", "kind", "elect_5yr"}
        if extra:
            return {"error": f"gifts[{i}]: unknown key(s) {sorted(extra)}; allowed donee, amount, kind, elect_5yr"}
    year = args.get("year")
    try:
        E.gift_year(year)
    except ValueError as e:
        return {"error": str(e)}
    return E.gift_check(gifts, year, bool(args.get("split_with_spouse")), args.get("prior_taxable_gifts") or 0)


def gift_received(args: dict, session: dict) -> dict:
    return E.gift_received()


_rec = "true if the person has it, false if not; leave out if unknown"
_gift = {"type": "object", "properties": {
    "donee": text("who received it"), "amount": num("dollars or value"),
    "kind": text("gift type", list(E.GIFT_KINDS)), "elect_5yr": boolean("529 five-year election"),
}, "required": ["donee", "amount"]}

TOOLS = [
    Tool("give_add", "Log one charitable donation.", {
        "date": text("date YYYY-MM-DD"), "organization": text("charity name"), "kind": text("cash or noncash", list(E.KINDS)),
        "amount": num("cash paid, or fair market value of items"), "goods_value": num("value of goods or services received back"),
        "vehicle": boolean("a car, boat or airplane"), "vehicle_proceeds": num("gross proceeds on Form 1098-C"),
        "item_group": text("similar items group, e.g. clothing, books"), "household_item": boolean("clothing or household item"),
        "good_used_condition": boolean("in good used condition or better"), "capital_gain_property": boolean("stock or property held over 1 year that rose in value"),
        "publicly_traded": boolean("publicly traded securities"), "org_type": text("charity type", list(E.ORG_TYPES)),
        "bank_record": boolean(_rec), "acknowledgment": boolean(_rec), "qpq_statement": boolean(_rec),
        "appraisal": boolean(_rec), "form_1098c": boolean(_rec),
    }, add, "erastus-giving", ["date", "organization", "kind", "amount"]),
    Tool("give_list", "List logged donations and totals.", {"year": integer("tax year, e.g. 2025")}, list_, "erastus-giving"),
    Tool("give_check", "Check 2025 donation records (IRS Pub 526).", {
        "year": {**integer("2025 only"), "enum": [2025]},
    }, check, "erastus-giving", ["year"]),
    Tool("give_limits", "Check AGI limits on charitable deductions for 2025.", {
        "agi": num("adjusted gross income, Form 1040 line 11b"), "year": {**integer("2025 only"), "enum": [2025]},
        "carryover_from_prior": num("charity carryover from earlier years"),
    }, limits, "erastus-giving", ["agi"]),
    Tool("give_compare", "Compare 2025 tax: itemize with donations versus standard deduction.", {}, compare, "erastus-giving"),
    Tool("give_2026", "Explain 2026 charitable deduction changes.", {
        "agi": num("expected 2026 AGI"), "cash_gifts": num("expected 2026 cash gifts"),
        "filing_status": text("filing status", ["single", "mfj", "mfs", "hoh", "qss"]),
    }, notes_2026, "erastus-giving"),
    Tool("give_find_charity", "Where to confirm a charity is qualified.", {"name": text("charity name")}, find_charity, "erastus-giving"),
    Tool("gift_check", "Check whether gifts to people need Form 709.", {
        "gifts": array("gifts made this year", _gift), "year": {**integer("gift year"), "enum": [2025, 2026]},
        "split_with_spouse": boolean("spouses elect to split gifts"), "prior_taxable_gifts": num("taxable gifts reported in earlier years"),
    }, gift_check, "erastus-giving", ["gifts", "year"]),
    Tool("gift_received", "Tax notes for someone who received a gift.", {}, gift_received, "erastus-giving"),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
