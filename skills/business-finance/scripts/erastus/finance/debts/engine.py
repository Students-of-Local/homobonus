"""Debt math in whole cents: payoff plans, card minimums and Regulation Z repayment
disclosures, balance transfers, loan APR (Appendix J), amortization, DTI and hardship triage.

Pure functions, no I/O. Rule numbers refer to docs/SPEC-debts.md.
"""

from __future__ import annotations

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

from erastus.core.money import D

from . import appendix_j as J
from .rules import RULES, cite

KINDS = ("credit_card", "auto", "student_federal", "student_private", "medical", "personal", "payday", "mortgage", "collections")
SECURED_KINDS = ("auto", "mortgage")
METHODS = ("avalanche", "snowball", "custom")
MAX_MONTHS = 600


def cents(x) -> int:
    """Dollars to whole cents, half up (rule 2)."""
    return int((D(x) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def dollars(c: int) -> str:
    sign = "-" if c < 0 else ""
    return f"{sign}{abs(c) // 100}.{abs(c) % 100:02d}"


def _round_cents(x: Decimal) -> int:
    return int(x.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def month_label(start: str, k: int) -> str:
    """YYYY-MM of month k (1 = the start month)."""
    y, m = int(start[:4]), int(start[5:7])
    y2, m2 = divmod(y * 12 + m - 1 + k - 1, 12)
    return f"{y2:04d}-{m2 + 1:02d}"


def days_in(start: str, k: int) -> int:
    lab = month_label(start, k)
    return calendar.monthrange(int(lab[:4]), int(lab[5:7]))[1]


def monthly_interest(bal: int, apr, method: str = "monthly", days: int | None = None) -> int:
    """Rule 3. apr is a percent number. Returns cents."""
    rate = D(apr) / 100
    if method == "daily":
        if days is None:
            raise ValueError("the daily method needs the number of days in the month")
        return _round_cents(Decimal(bal) * rate / 365 * days)
    return _round_cents(Decimal(bal) * rate / 12)


def minimum_payment(bal: int, interest: int, rule: dict) -> int:
    """Rule 5. bal is the balance at the start of the month, interest this month's charge."""
    owed = bal + interest
    if rule.get("min_payment") is not None:
        pay = cents(rule["min_payment"])
    else:
        pay = _round_cents(Decimal(bal) * D(rule["min_percent"]) / 100)
        if rule.get("min_plus_interest"):
            pay += interest
        pay = max(pay, cents(rule.get("min_floor") or 0))
    return min(pay, owed)


# ---------- payoff plans (rules 6 to 8) ----------

def plan_order(debts: list[dict], method: str, order: list[str] | None = None) -> list[str]:
    idx = {d["name"]: i for i, d in enumerate(debts)}
    if method == "avalanche":
        return [d["name"] for d in sorted(debts, key=lambda d: (-D(d["apr"]), cents(d["balance"]), idx[d["name"]]))]
    if method == "snowball":
        return [d["name"] for d in sorted(debts, key=lambda d: (cents(d["balance"]), -D(d["apr"]), idx[d["name"]]))]
    if method == "custom":
        order = list(order or [])
        missing = [n for n in idx if n not in order]
        extra = [n for n in order if n not in idx]
        dupes = sorted({n for n in order if order.count(n) > 1})
        if missing or extra or dupes:
            raise ValueError(f"custom order must name every debt once; missing {missing}, unknown {extra}, repeated {dupes}")
        return order
    raise ValueError(f"method must be one of {list(METHODS)}")


def plan(debts: list[dict], method: str, extra=0, order: list[str] | None = None,
         interest_method: str = "monthly", start: str | None = None) -> dict:
    """Simulate a payoff plan month by month. method may also be 'minimums' (no rollover)."""
    if interest_method not in ("monthly", "daily"):
        raise ValueError("interest_method must be monthly or daily")
    if interest_method == "daily" and not start:
        raise ValueError("interest_method daily needs start_month (YYYY-MM) to count days")
    if D(extra) < 0:
        raise ValueError("extra must be 0 or more")
    seq = [] if method == "minimums" else plan_order(debts, method, order)
    bal = {d["name"]: cents(d["balance"]) for d in debts}
    paid_month = {n: None if b else 0 for n, b in bal.items()}
    interest = {n: 0 for n in bal}
    by = {d["name"]: d for d in debts}
    budget = None
    shortfall = 0
    flags = []
    total_paid = 0
    month = 0
    while any(b > 0 for b in bal.values()) and month < MAX_MONTHS:
        month += 1
        days = days_in(start, month) if interest_method == "daily" else None
        mins, accrued = {}, {}
        for n, b in bal.items():
            if b <= 0:
                continue
            i = monthly_interest(b, by[n]["apr"], interest_method, days)
            mins[n] = minimum_payment(b, i, by[n])
            accrued[n] = i
        if budget is None:
            budget = sum(mins.values()) + cents(extra)
        if sum(mins.values()) > budget:
            shortfall = sum(mins.values()) - budget
            flags.append({"level": "review", "message": f"Month {month} minimums exceed the budget by ${dollars(shortfall)}. Totals stop before that month.", "cite": "Monthly minimums minus budget"})
            month -= 1
            break
        spent = 0
        for n, m in mins.items():
            bal[n] += accrued[n]
            interest[n] += accrued[n]
            bal[n] -= m
            spent += m
        if method != "minimums":
            left = max(budget - spent, 0)
            for n in seq:
                if left <= 0:
                    break
                if bal[n] > 0:
                    x = min(left, bal[n])
                    bal[n] -= x
                    left -= x
                    spent += x
        total_paid += spent
        for n in mins:
            if bal[n] <= 0 and paid_month[n] is None:
                paid_month[n] = month
    rows = []
    for d in debts:
        n = d["name"]
        row = {"name": n, "payoff_month": paid_month[n], "interest": dollars(interest[n])}
        if paid_month[n] is None and not shortfall:
            row["never_paid"] = True
            row["balance_after_600_months"] = dollars(bal[n])
            flags.append({"level": "review", "message": f"{n} still owes ${dollars(bal[n])} after {MAX_MONTHS} months. Totals cover only those months.", "cite": "SPEC-debts rule 7"})
        elif start and paid_month[n]:
            row["payoff_date"] = month_label(start, paid_month[n])
        rows.append(row)
    out = {
        "shortfall": dollars(shortfall), "shortfall_month": month + 1 if shortfall else None,
        "method": method, "order": seq, "monthly_budget": dollars(budget or 0), "debts": rows,
        "months": month if not any(bal.values()) else None, "months_simulated": month,
        "paid_off": not any(bal.values()), "balance_remaining": dollars(sum(bal.values())),
        "total_interest": dollars(sum(interest.values())), "total_paid": dollars(total_paid),
        "interest_method": interest_method, "estimate": RULES["interest"][interest_method]["label"],
        "flags": flags,
    }
    if method == "snowball":
        out["note"] = RULES["methods"]["snowball"]["label"]
    return out


def compare(debts, extra=0, order=None, interest_method="monthly", start=None) -> dict:
    methods = ["avalanche", "snowball"] + (["custom"] if order else []) + ["minimums"]
    plans = {m: plan(debts, m, extra if m != "minimums" else 0, order, interest_method, start) for m in methods}
    fields = ("shortfall", "shortfall_month", "months", "months_simulated", "paid_off", "balance_remaining", "total_interest", "total_paid", "flags")
    summary = {m: {k: p[k] for k in fields} for m, p in plans.items()}
    finished = {m: p for m, p in plans.items() if p["months"] is not None}
    out = {"summary": summary, "plans": plans}
    if finished:
        low = min(cents(p["total_interest"]) for p in finished.values())
        fast = min(p["months"] for p in finished.values())
        out["lowest_interest"] = [m for m, p in finished.items() if cents(p["total_interest"]) == low]
        out["fastest"] = [m for m, p in finished.items() if p["months"] == fast]
    return out


# ---------- Regulation Z repayment disclosures (rule 9) ----------

def _r2(x: Decimal) -> Decimal:
    return x.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def disclosed_years(months: int) -> int:
    """1026.7(b)(12)(i)(B): years rounded to the nearest whole year (half up)."""
    return int((Decimal(months) / 12).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def disclosed_estimate(months: int) -> str:
    cutoff = RULES["m1"]["months_cutoff"]
    if months < cutoff:
        return f"{months} months"
    y = disclosed_years(months)
    return f"{y} year" if y == 1 else f"{y} years"


def m1_estimate_ok(ours: int, theirs: int) -> bool:
    """M1 (b)(5): within 2 months before rounding, or the same disclosed years."""
    if abs(ours - theirs) <= RULES["m1"]["estimate_tolerance_months"]:
        return True
    return disclosed_estimate(ours) == disclosed_estimate(theirs)


def m1_payment_ok(ours, theirs) -> bool:
    """M1 (d)(4): within 10 percent of the 36-month payment (after rounding)."""
    ours, theirs = D(ours), D(theirs)
    return abs(theirs - ours) <= ours * Decimal(RULES["m1"]["payment_tolerance_percent"]) / 100


def repayment_disclosure(balances: list[tuple], dmin, pmin, promo_months: int = 0, regular_apr=None) -> dict:
    """Appendix M1 estimates computed as the Appendix M2 sample code does.

    balances: [(dollars, apr_percent)], any order; sorted lowest APR first (M1 (b)(4)(ix)).
    A promotional rate, if any, is the lowest-APR balance's rate; regular_apr replaces it after
    all promo_months have elapsed. pmin is a percent (2 means 2 percent).
    """
    with localcontext() as ctx:
        ctx.prec = 34
        bals = sorted(((D(b), D(a) / 100) for b, a in balances), key=lambda x: x[1])
        days = Decimal(365) / 12
        per = [a / 365 * days for _, a in bals]
        cbal = [b for b, _ in bals]
        tbal = sum(cbal)
        dmin, pmin = D(dmin), D(pmin) / 100
        rrate = D(regular_apr) / 100 if regular_apr is not None else None
        # 36-month payment, M1 (d) and M2
        x1a = per[0]
        if promo_months and rrate is not None:
            promo_share = Decimal(min(promo_months, 36)) / 36
            x1a = promo_share * per[0] + (1 - promo_share) * (rrate / 365) * days
        weighted = (cbal[0] * x1a + sum(c * p for c, p in zip(cbal[1:], per[1:]))) / tbal
        if weighted == 0:
            pmt36 = _r2(tbal / 36)
        else:
            pvaf = (1 - (1 + weighted) ** -36) / weighted
            pmt36 = _r2(tbal / pvaf)
        total36 = pmt36 * 36
        # minimum payment repayment estimate, M1 (b) and (c)
        month, total, first_min, first_fc = 0, Decimal(0), None, None
        start_tbal = tbal
        while tbal > 0 and month < MAX_MONTHS:
            month += 1
            pmt = _r2(pmin * tbal)
            if promo_months and rrate is not None and month > promo_months:
                per[0] = (rrate / 365) * days
            if pmt < dmin:
                pmt = dmin
            grown = [_r2(c * (1 + p)) for c, p in zip(cbal, per)]
            fc = sum(grown) - tbal
            owed = sum(grown)
            if pmt > owed:
                pmt = owed
            if month == 1:
                first_min, first_fc = pmt, fc
                if owed - pmt >= start_tbal:
                    break
            left = pmt
            for i, g in enumerate(grown):
                x = min(left, g)
                cbal[i] = g - x
                left -= x
            total += pmt
            tbal = sum(cbal)
    m1 = RULES["m1"]
    if tbal > 0 and month == MAX_MONTHS:
        return {"never_pays_off": None, "months": None, "months_simulated": month,
                "balance_remaining": str(_r2(tbal)), "warning": "Payoff unresolved at the simulation limit.",
                "first_minimum": str(_r2(first_min)), "first_interest": str(_r2(first_fc))}
    if tbal > 0:  # negative or no amortization, 1026.7(b)(12)(ii)
        return {
            "never_pays_off": True, "first_minimum": str(_r2(first_min)), "first_interest": str(_r2(first_fc)),
            "warning": m1["negative_amortization_text"], "also_say": m1["pay_more_text"],
            "payment_36_months": str(pmt36), "cite": cite("m1", "negative_amortization_text"),
        }
    out = {
        "never_pays_off": False, "months": month, "disclosed_as": disclosed_estimate(month),
        "total_cost": str(_r2(total)), "first_minimum": str(_r2(first_min)), "first_interest": str(_r2(first_fc)),
        "payment_36_months": str(pmt36), "total_cost_36_months": str(_r2(total36)),
        "savings_36_months": str(total.quantize(Decimal(1), rounding=ROUND_HALF_UP) - total36.quantize(Decimal(1), rounding=ROUND_HALF_UP)),
        "warning": m1["warning_text"],
        "assumptions": m1["assumptions"],
        "cite": cite("m1", "warning_text"),
    }
    short = month < m1["months_cutoff"] or disclosed_years(month) <= 3
    if short or pmt36 < first_min:
        out["show_36_month_lines"] = False
        out["why_36_month_lines_omitted"] = m1["omit_36_text"]
    else:
        out["show_36_month_lines"] = True
    return out


# ---------- balance transfer (rule 10) ----------

def _payoff(bal: int, payment: int, rate_for_month) -> dict:
    month, interest, paid = 0, 0, 0
    while bal > 0 and month < MAX_MONTHS:
        month += 1
        i = monthly_interest(bal, rate_for_month(month))
        bal += i
        interest += i
        x = min(payment, bal)
        bal -= x
        paid += x
        if month == 1 and i >= payment:
            break  # the payment does not cover the interest
    return {"months": month if bal <= 0 else None, "interest": interest, "paid": paid, "balance_left": bal}


def transfer(balance, apr, payment, fee_pct, promo_apr, promo_months: int, go_to_apr) -> dict:
    if not 0 <= promo_months <= MAX_MONTHS:
        raise ValueError(f"promo_months must be from 0 to {MAX_MONTHS}")
    b, p = cents(balance), cents(payment)
    fee = _round_cents(Decimal(b) * D(fee_pct) / 100)
    stay = _payoff(b, p, lambda m: apr)
    move = _payoff(b + fee, p, lambda m: promo_apr if m <= promo_months else go_to_apr)

    def remaining(payment):
        bal = b + fee
        for _ in range(promo_months):
            bal = max(0, bal + monthly_interest(bal, promo_apr) - payment)
            if not bal:
                break
        return bal

    bal, clear = remaining(p), None
    if promo_months:
        # Find the smallest whole-cent payment that clears the actual rounded schedule.
        low, clear = 0, b + fee + monthly_interest(b + fee, promo_apr)
        while low < clear:
            mid = (low + clear) // 2
            if remaining(mid):
                low = mid + 1
            else:
                clear = mid

    def show(s, fees):
        return {"months": s["months"], "interest": dollars(s["interest"]), "fees": dollars(fees),
                "total_paid": dollars(s["paid"]), "cost_beyond_balance": dollars(s["interest"] + fees),
                **({"never_paid": True} if s["months"] is None else {})}
    out = {
        "stay": show(stay, 0), "transfer": show(move, fee), "fee": dollars(fee),
        "balance_when_promo_ends": dollars(bal),
        "payment_to_clear_by_promo_end": dollars(clear) if clear is not None else None,
        "transfer_saves": dollars((stay["interest"]) - (move["interest"] + fee)) if stay["months"] and move["months"] else None,
        "assumptions": RULES["transfer"]["assumptions"],
        "flags": [{"level": "review", "message": RULES["transfer"]["deferred_interest_text"], "cite": cite("transfer", "deferred_interest_text")}],
    }
    return out


# ---------- closed-end loans (rules 11 and 12) ----------

def loan_apr(amount, payments: list, unit: str, loan_date: date, first_date: date) -> dict:
    """Single advance, payments one unit-period apart starting first_date (Appendix J)."""
    if unit not in J.UNITS:
        raise ValueError(f"frequency must be one of {list(J.UNITS)}")
    t, f = J.unit_periods(loan_date, first_date, unit)
    flows = J.series_flows([D(p) for p in payments], t, f)
    apr = J.apr_actuarial([(D(amount), 0, Fraction(0))], flows, J.UNITS[unit][2])
    middle = [D(p) for p in payments[1:-1]]
    irregular = len(set(middle)) > 1
    return {"apr": J.round2(apr), "t": t, "f": f, "irregular": irregular, "exact": apr}


def amortize(principal, apr, months: int | None = None, payment=None) -> dict:
    """Rule 12. Either months or payment must be given."""
    P = cents(principal)
    r = D(apr) / 1200
    if payment is None:
        if not months or months < 1:
            raise ValueError("give months (number of payments) or payment")
        with localcontext() as ctx:
            ctx.prec = 34
            pay = _round_cents(Decimal(P) / months) if r == 0 else _round_cents(Decimal(P) * r / (1 - (1 + r) ** -months))
    else:
        pay = cents(payment)
    bal, rows, total_int, paid = P, [], 0, 0
    while bal > 0 and len(rows) < MAX_MONTHS:
        i = _round_cents(Decimal(bal) * r)
        if len(rows) == 0 and pay <= i:
            raise ValueError("the payment does not cover the first month's interest; the loan would never be paid")
        x = min(pay, bal + i)
        if months and len(rows) == months - 1:
            x = bal + i  # the last payment clears the balance
        bal = bal + i - x
        total_int += i
        paid += x
        rows.append({"n": len(rows) + 1, "payment": dollars(x), "interest": dollars(i), "principal": dollars(x - i), "balance": dollars(bal)})
    if bal > 0:
        raise ValueError(f"Unpaid balance after {MAX_MONTHS} payments. Check the payment or term.")
    return {"payment": dollars(pay), "months": len(rows), "total_interest": dollars(total_int),
            "total_paid": dollars(paid), "rows": rows, "final_payment": rows[-1]["payment"] if rows else "0.00"}


# ---------- DTI (rule 13) ----------

def dti(payments: list, income) -> dict:
    total = sum(cents(p) for p in payments)
    inc = cents(income)
    if inc <= 0:
        raise ValueError("gross_monthly_income must be more than 0")
    pct = (Decimal(total) * 100 / Decimal(inc)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return {"monthly_debt_payments": dollars(total), "gross_monthly_income": dollars(inc), "dti_percent": str(pct),
            "label": RULES["dti"]["label"], "cite": cite("dti", "label")}


# ---------- hardship triage (rules 14 and 15) ----------

CATEGORIES = tuple(RULES["triage"]["categories"])


def debt_category(debt: dict) -> str:
    if debt.get("kind") == "mortgage":
        return "housing"
    if debt.get("kind") == "auto" and debt.get("needed_for_work"):
        return "work"
    if debt.get("secured", debt.get("kind") in SECURED_KINDS):
        return "secured_debt"
    return "unsecured_debt"


def hardship(available, bills: list[dict], debts: list[dict] | None = None) -> dict:
    tiers = RULES["triage"]["categories"]
    left = cents(available)
    items = []
    for k, b in enumerate(bills):
        cat = b["category"]
        if cat not in tiers:
            raise ValueError(f"bill {b.get('name')!r}: category must be one of {list(tiers)}")
        items.append((tiers[cat]["tier"], k, b, cat))
    items.sort(key=lambda x: (x[0], x[1]))
    funded, partial, unfunded = [], [], []
    for tier, _, b, cat in items:
        amt = cents(b["amount"])
        row = {"name": b["name"], "category": cat, "tier": tier, "amount": dollars(amt), "why": tiers[cat]["why"]}
        if left >= amt and not partial and not unfunded:
            funded.append(row)
            left -= amt
        elif left > 0 and not partial and not unfunded:
            row["pay"] = dollars(left)
            row["short_by"] = dollars(amt - left)
            partial.append(row)
            left = 0
        else:
            unfunded.append(row)
    total = sum(cents(b["amount"]) for b in bills)
    kinds = {d.get("kind") for d in (debts or [])} | {b.get("kind") for b in bills}
    old = any(d.get("old_debt") for d in (debts or [])) or any(b.get("old_debt") for b in bills) or "collections" in kinds
    warnings = []
    for key, w in RULES["warnings"].items():
        when = w.get("when", "always")
        if when == "always" or (when == "old_debt" and old) or (when == "student_federal" and "student_federal" in kinds):
            warnings.append({"message": w["text"], "cite": cite("warnings", key)})
    return {
        "funded": funded, "partial": partial, "unfunded": unfunded,
        "left_over": dollars(left), "shortfall": dollars(max(total - cents(available), 0)),
        "order_source": RULES["triage"]["label"], "warnings": warnings,
        "say": "This is an order to consider, not legal advice. The person decides and calls creditors themselves.",
    }
