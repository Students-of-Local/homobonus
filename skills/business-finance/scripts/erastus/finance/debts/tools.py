"""Debt tools for a model: record debts, then plan, compare and explain with exact math.

The model copies numbers off statements into these tools; it never computes interest. Every
handler returns {"error": ...} with the fix for bad input. No tool pays, transfers money,
signs in or contacts a creditor (SPEC-debts rule 17).
"""

from __future__ import annotations

from datetime import date

from erastus.core.money import D
from erastus.core.registry import Tool, array, boolean, integer, num, text

from . import appendix_j as J
from . import engine as E
from .rules import RULES, cite

T = "erastus-debts"


def _debts(session: dict) -> list[dict]:
    return session.setdefault("debts", {"list": []})["list"]


def _num(args: dict, key: str, low=0, high=None):
    v = args.get(key)
    if v is None:
        return None
    try:
        d = D(v)
    except Exception:
        raise ValueError(f"{key} must be a number, without $ or commas")
    if d < low or (high is not None and d > high):
        raise ValueError(f"{key} must be between {low} and {high}" if high is not None else f"{key} must be {low} or more")
    return v


def _date(args: dict, key: str) -> date:
    try:
        return date.fromisoformat(str(args[key]))
    except ValueError:
        raise ValueError(f"{key} must be a date YYYY-MM-DD")


def _month(v):
    if v is None:
        return None
    s = str(v)
    if len(s) != 7 or s[4] != "-" or not s[:4].isdigit() or not s[5:].isdigit() or not 1 <= int(s[5:]) <= 12:
        raise ValueError("start_month must be YYYY-MM, for example 2027-01")
    return s


def _guard(fn):
    def handler(args: dict, session: dict) -> dict:
        try:
            return fn(args, session)
        except ValueError as e:
            return {"error": str(e)}
    return handler


@_guard
def add(args: dict, session: dict) -> dict:
    kind = args["kind"]
    if kind not in E.KINDS:
        return {"error": f"kind must be one of {list(E.KINDS)}"}
    name = str(args["name"]).strip()
    if any(d["name"] == name for d in _debts(session)):
        return {"error": f"a debt named {name!r} already exists; use another name or debt_remove it first"}
    _num(args, "balance"); _num(args, "apr", 0, 1000); _num(args, "min_payment"); _num(args, "min_percent", 0, 100); _num(args, "min_floor")
    if args.get("min_payment") is None and args.get("min_percent") is None:
        return {"error": "give min_payment (dollars a month) or min_percent (card formula, with min_floor)"}
    if args.get("min_payment") is not None and args.get("min_percent") is not None:
        return {"error": "give min_payment or min_percent, not both"}
    d = {k: args[k] for k in ("name", "kind", "balance", "apr", "min_payment", "min_percent", "min_floor", "min_plus_interest", "needed_for_work", "old_debt") if args.get(k) is not None}
    d["name"] = name
    d["secured"] = args["secured"] if args.get("secured") is not None else kind in E.SECURED_KINDS
    _debts(session).append(d)
    return {"ok": True, "saved": name, "count": len(_debts(session)),
            "next": "Add every other debt with debt_add, then call debt_compare."}


def list_debts(args: dict, session: dict) -> dict:
    return {"debts": _debts(session)}


def remove(args: dict, session: dict) -> dict:
    lst = _debts(session)
    for i, d in enumerate(lst):
        if d["name"] == args["name"]:
            lst.pop(i)
            return {"ok": True, "removed": args["name"], "note": "Removed from this conversation's list only."}
    return {"error": f"no debt named {args['name']!r}; names: {[d['name'] for d in lst]}"}


def _need_debts(session):
    if not _debts(session):
        raise ValueError("no debts yet; call debt_add for each debt first")
    return _debts(session)


@_guard
def do_plan(args: dict, session: dict) -> dict:
    debts = _need_debts(session)
    method = args["method"]
    if method not in E.METHODS:
        return {"error": f"method must be one of {list(E.METHODS)}"}
    if method == "custom" and not args.get("order"):
        return {"error": "method custom needs order: a list of every debt name, first to pay off first"}
    _num(args, "extra")
    out = E.plan(debts, method, args.get("extra") or 0, args.get("order"), args.get("interest_method") or "monthly", _month(args.get("start_month")))
    out["say"] = "Show months, total interest and each payoff month. Say the interest is an estimate."
    return out


@_guard
def do_compare(args: dict, session: dict) -> dict:
    debts = _need_debts(session)
    _num(args, "extra")
    out = E.compare(debts, args.get("extra") or 0, args.get("order"), args.get("interest_method") or "monthly", _month(args.get("start_month")))
    out.pop("plans")
    out["note"] = RULES["methods"]["snowball"]["label"]
    out["say"] = "Show every flag, remaining balance and simulation horizon. Only paid_off plans have final totals. The person chooses."
    return out


@_guard
def card_min(args: dict, session: dict) -> dict:
    _num(args, "balance"); _num(args, "apr", 0, 1000); _num(args, "min_percent", 0, 100); _num(args, "min_floor")
    b = E.cents(args["balance"])
    i = E.monthly_interest(b, args["apr"])
    rule = {"min_percent": args["min_percent"], "min_floor": args.get("min_floor") or 0, "min_plus_interest": bool(args.get("plus_interest"))}
    m = E.minimum_payment(b, i, rule)
    return {"minimum_payment": E.dollars(m), "interest_this_month": E.dollars(i), "pays_in_full": m == b + i,
            "note": "Estimate. Your card agreement sets the real formula; check your statement."}


@_guard
def card_disc(args: dict, session: dict) -> dict:
    _num(args, "balance"); _num(args, "apr", 0, 1000); _num(args, "promo_apr", 0, 1000)
    pct = args.get("min_percent")
    floor = args.get("min_floor")
    if pct is None:
        pct = 2
    if floor is None:
        floor = 20
    promo = args.get("promo_months") or 0
    if not 0 <= promo <= E.MAX_MONTHS:
        return {"error": f"promo_months must be from 0 to {E.MAX_MONTHS}"}
    if promo and args.get("promo_apr") is None:
        return {"error": "promo_months needs promo_apr"}
    if promo:
        out = E.repayment_disclosure([(args["balance"], args["promo_apr"])], floor, pct, int(promo), args["apr"])
    else:
        out = E.repayment_disclosure([(args["balance"], args["apr"])], floor, pct)
    out["formula_used"] = f"{pct} percent of the balance or {floor} dollars, whichever is greater (Appendix M2 sample formula unless you gave your card's)"
    return out


@_guard
def card_bt(args: dict, session: dict) -> dict:
    for k in ("balance", "monthly_payment", "fee_percent"):
        _num(args, k)
    for k in ("current_apr", "promo_apr", "go_to_apr"):
        _num(args, k, 0, 1000)
    if E.cents(args["monthly_payment"]) <= 0:
        return {"error": "monthly_payment must be more than 0"}
    return E.transfer(args["balance"], args["current_apr"], args["monthly_payment"], args["fee_percent"],
                      args["promo_apr"], int(args["promo_months"]), args["go_to_apr"])


@_guard
def loan_apr(args: dict, session: dict) -> dict:
    n = int(args["number_of_payments"])
    if not 1 <= n <= E.MAX_MONTHS:
        return {"error": f"number_of_payments must be from 1 to {E.MAX_MONTHS}"}
    freq = args["frequency"]
    _num(args, "amount_financed"); _num(args, "payment"); _num(args, "first_payment"); _num(args, "final_payment")
    ld, fd = _date(args, "loan_date"), _date(args, "first_payment_date")
    if fd <= ld:
        return {"error": "first_payment_date must be after loan_date"}
    if freq == "single_payment" or n == 1:
        r = J.single_payment(args["amount_financed"], args.get("final_payment") or args["payment"], ld, fd)
        out = {"apr": str(r["apr"]), "irregular": False}
    else:
        if freq not in J.UNITS:
            return {"error": f"frequency must be one of {list(J.UNITS) + ['single_payment']}"}
        pays = [args["payment"]] * n
        if args.get("first_payment") is not None:
            pays[0] = args["first_payment"]
        if args.get("final_payment") is not None:
            pays[-1] = args["final_payment"]
        r = E.loan_apr(args["amount_financed"], pays, freq, ld, fd)
        out = {"apr": str(r["apr"]), "irregular": r["irregular"], "first_period": {"unit_periods": r["t"], "fraction": str(r["f"])}}
    out["method"] = "Actuarial method, Regulation Z Appendix J"
    out["cite"] = cite("apr_tolerance")
    flags = []
    if args.get("disclosed_apr") is not None:
        ok = J.tolerance_ok(args["disclosed_apr"], r["exact"], out["irregular"])
        out["disclosed_apr"] = args["disclosed_apr"]
        out["within_tolerance"] = ok
        out["tolerance_points"] = RULES["apr_tolerance"]["irregular" if out["irregular"] else "regular"]
        if not ok:
            flags.append({"level": "review", "message": "The disclosed APR is outside the Regulation Z tolerance by this calculation. Check the amounts and dates; a lawyer or legal aid can say what it means.", "cite": cite("apr_tolerance")})
    if args.get("secured_by_home"):
        flags.append({"level": "review", "message": RULES["apr_tolerance"]["mortgage_note"], "cite": cite("apr_tolerance")})
    out["flags"] = flags
    return out


@_guard
def do_amortize(args: dict, session: dict) -> dict:
    _num(args, "principal"); _num(args, "apr", 0, 1000); _num(args, "payment")
    if args.get("months") is None and args.get("payment") is None:
        return {"error": "give months (number of payments) or payment"}
    out = E.amortize(args["principal"], args["apr"], args.get("months"), args.get("payment"))
    rows = out.pop("rows")
    k = max(1, min(int(args.get("rows") or 3), 12))
    out["first_rows"] = rows[:k]
    out["last_row"] = rows[-1]
    session.setdefault("debts", {"list": []})["schedule"] = rows
    out["note"] = "Interest each month = balance x APR / 12, rounded to the cent. Your lender's schedule may differ by a few cents."
    return out


@_guard
def do_dti(args: dict, session: dict) -> dict:
    _num(args, "gross_monthly_income")
    pays = args.get("monthly_debt_payments")
    if pays is None:
        debts = _need_debts(session)
        pays = []
        for d in debts:
            b = E.cents(d["balance"])
            pays.append(E.dollars(E.minimum_payment(b, E.monthly_interest(b, d["apr"]), d)))
    return E.dti(pays, args["gross_monthly_income"])


@_guard
def do_hardship(args: dict, session: dict) -> dict:
    _num(args, "money_available")
    bills = args["bills"]
    if not isinstance(bills, list) or not bills:
        return {"error": "bills must be a list of {name, category, amount}"}
    for b in bills:
        if not isinstance(b, dict) or not {"name", "category", "amount"} <= set(b):
            return {"error": "each bill needs name, category and amount"}
        _num(b, "amount")
    return E.hardship(args["money_available"], bills, _debts(session))


_debt_params = {
    "name": text("short name, e.g. Visa or car loan"),
    "kind": text("type of debt", list(E.KINDS)),
    "balance": num("current balance in dollars"),
    "apr": num("APR percent, e.g. 24.99"),
    "min_payment": num("fixed minimum payment per month"),
    "min_percent": num("card minimum: percent of balance"),
    "min_floor": num("card minimum: lowest payment in dollars"),
    "min_plus_interest": boolean("card minimum adds the month's interest"),
    "secured": boolean("backed by property the lender can take"),
    "needed_for_work": boolean("car needed to get to work"),
    "old_debt": boolean("old debt, possibly past the time to sue"),
}
_plan_params = {
    "extra": num("extra dollars per month beyond minimums"),
    "order": array("debt names, first to pay off first", {"type": "string"}),
    "interest_method": text("monthly (APR/12) or daily (APR/365 x days)", ["monthly", "daily"]),
    "start_month": text("first month YYYY-MM, for payoff dates"),
}
_bill = {"type": "object", "properties": {
    "kind": _debt_params["kind"], "old_debt": _debt_params["old_debt"],
    "name": {"type": "string"},
    "category": {"type": "string", "enum": list(E.CATEGORIES)},
    "amount": {"type": "number"},
}, "required": ["name", "category", "amount"]}

TOOLS = [
    Tool("debt_add", "Record one debt from a statement.", _debt_params, add, T, ["name", "kind", "balance", "apr"]),
    Tool("debt_list", "Show the debts recorded so far.", {}, list_debts, T),
    Tool("debt_remove", "Take one debt off the list (corrections only).", {"name": text("debt name")}, remove, T, ["name"]),
    Tool("debt_plan", "Month-by-month payoff plan: avalanche, snowball or custom order.",
         {"method": text("plan method", list(E.METHODS)), **_plan_params}, do_plan, T, ["method"]),
    Tool("debt_compare", "Compare avalanche, snowball and minimum-only payoff.", _plan_params, do_compare, T),
    Tool("card_minimum", "Estimate a credit card's minimum payment.", {
        "balance": num("card balance"), "apr": num("APR percent"), "min_percent": num("percent of balance"),
        "min_floor": num("lowest payment in dollars"), "plus_interest": boolean("formula adds the month's interest"),
    }, card_min, T, ["balance", "apr", "min_percent"]),
    Tool("card_disclosure", "Minimum-payment payoff time and 3-year payment (Regulation Z).", {
        "balance": num("statement balance"), "apr": num("APR percent (regular rate)"),
        "min_percent": num("minimum: percent of balance, default 2"), "min_floor": num("minimum: lowest dollars, default 20"),
        "promo_apr": num("promotional APR percent"), "promo_months": integer("months the promo rate lasts"),
    }, card_disc, T, ["balance", "apr"]),
    Tool("card_compare_offer", "Compare keeping a card balance with a balance transfer offer.", {
        "balance": num("balance to move"), "current_apr": num("current APR percent"),
        "monthly_payment": num("planned monthly payment"), "fee_percent": num("transfer fee percent"),
        "promo_apr": num("promo APR percent"), "promo_months": integer("promo length in months"),
        "go_to_apr": num("APR after the promo"),
    }, card_bt, T, ["balance", "current_apr", "monthly_payment", "fee_percent", "promo_apr", "promo_months", "go_to_apr"]),
    Tool("debt_loan_apr", "Find a loan's true APR (Regulation Z Appendix J).", {
        "amount_financed": num("amount financed in dollars"), "payment": num("regular payment"),
        "number_of_payments": integer("how many payments"),
        "frequency": text("payment frequency", list(J.UNITS) + ["single_payment"]),
        "loan_date": text("YYYY-MM-DD"), "first_payment_date": text("YYYY-MM-DD"),
        "first_payment": num("first payment if different"), "final_payment": num("final payment if different"),
        "disclosed_apr": num("APR printed on the loan papers"), "secured_by_home": boolean("loan secured by a home"),
    }, loan_apr, T, ["amount_financed", "payment", "number_of_payments", "frequency", "loan_date", "first_payment_date"]),
    Tool("debt_amortize", "Loan amortization schedule: payment, interest and balance.", {
        "principal": num("amount borrowed"), "apr": num("APR percent"), "months": integer("number of monthly payments"),
        "payment": num("monthly payment, if known"), "rows": integer("rows to show, 1 to 12"),
    }, do_amortize, T, ["principal", "apr"]),
    Tool("debt_dti", "Debt-to-income ratio, as lenders screen it.", {
        "gross_monthly_income": num("income before taxes per month"),
        "monthly_debt_payments": array("each monthly debt payment", {"type": "number"}),
    }, do_dti, T, ["gross_monthly_income"]),
    Tool("debt_hardship", "Order bills when money is short, with warnings.", {
        "money_available": num("money available this month"),
        "bills": array("bills due this month", _bill),
    }, do_hardship, T, ["money_available", "bills"]),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
