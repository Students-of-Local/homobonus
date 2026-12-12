"""Budget arithmetic: frequency conversion, zero-based view, 50/30/20, emergency fund, goals,
and the day by day cash flow of one checking account.

Pure functions, no I/O except reading the packaged rules file once. Money is whole cents (int)
inside and a two-decimal string on the way out (SPEC-budgeting rule 2). Rule numbers below refer
to docs/SPEC-budgeting.md.
"""

from __future__ import annotations

import calendar
import tomllib
from datetime import date, timedelta
from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from erastus.core.money import D

# Rule 3: monthly = amount * num / den.
FREQUENCIES = {
    "weekly": (52, 12), "biweekly": (26, 12), "semimonthly": (2, 1),
    "monthly": (1, 1), "quarterly": (1, 3), "annual": (1, 12),
}
CATEGORIES = ("needs", "wants", "savings", "debt")
ESSENTIAL_DEFAULT = {"needs": True, "debt": True, "wants": False, "savings": False}
SINKING = ("quarterly", "annual")


@lru_cache(maxsize=1)
def rules() -> dict:
    with open(Path(__file__).parent / "data" / "rules.toml", "rb") as fh:
        return tomllib.load(fh)


def cents(dollars) -> int:
    return int((D(dollars) * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def money(c: int) -> str:
    sign = "-" if c < 0 else ""
    c = abs(c)
    return f"{sign}{c // 100}.{c % 100:02d}"


def monthly_cents(amount, frequency: str) -> int:
    n, d = FREQUENCIES[frequency]
    return int((D(amount) * 100 * n / d).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def pct1(part: int, whole: int) -> float:
    """Percent rounded half up to one decimal (rules 8 and 13)."""
    return float((Decimal(part) * 100 / Decimal(whole)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def months_between(a: date, b: date) -> int:
    """Whole months from a to b, floored at 0 (rule 11)."""
    m = (b.year - a.year) * 12 + (b.month - a.month) - (1 if b.day < a.day else 0)
    return max(m, 0)


def _essential(e: dict) -> bool:
    return e["essential"] if e.get("essential") is not None else ESSENTIAL_DEFAULT[e["category"]]


def totals(budget: dict) -> dict:
    """Monthly cents: income, each category, outflow and left to assign."""
    t = {"income": sum(monthly_cents(i["amount"], i["frequency"]) for i in budget.get("income", []))}
    for c in CATEGORIES:
        t[c] = sum(monthly_cents(e["amount"], e["frequency"]) for e in budget.get("expenses", []) if e["category"] == c)
    t["outflow"] = sum(t[c] for c in CATEGORIES)
    t["left_to_assign"] = t["income"] - t["outflow"]
    return t


def summary(budget: dict) -> dict:
    t = totals(budget)
    items = [{"name": i["name"], "kind": "income", "amount": money(cents(i["amount"])), "frequency": i["frequency"],
              "monthly": money(monthly_cents(i["amount"], i["frequency"]))} for i in budget.get("income", [])]
    items += [{"name": e["name"], "kind": e["category"], "amount": money(cents(e["amount"])), "frequency": e["frequency"],
               "monthly": money(monthly_cents(e["amount"], e["frequency"])), "essential": _essential(e)}
              for e in budget.get("expenses", [])]
    sinking = [{"name": e["name"], "amount": money(cents(e["amount"])), "frequency": e["frequency"],
                "set_aside_monthly": money(monthly_cents(e["amount"], e["frequency"]))}
               for e in budget.get("expenses", []) if e["frequency"] in SINKING]
    flags = []
    if t["left_to_assign"] < 0:
        flags.append({"level": "review", "message": f"Planned outflows are {money(-t['left_to_assign'])} more than income each month. Cut or move expenses until left_to_assign is 0 or more.", "cite": "SPEC-budgeting rule 6"})
    out = {k: money(v) for k, v in t.items()}
    out.update({"items": items, "sinking_funds": sinking, "flags": flags})
    return out


def rule_50_30_20(budget: dict) -> dict:
    t, r = totals(budget), rules()["rule_50_30_20"]
    if t["income"] <= 0:
        return {"error": "Add take-home income first (budget_add_income); the shares are percent of income."}
    groups = {"needs": t["needs"], "wants": t["wants"], "savings_and_debt": t["savings"] + t["debt"]}
    out = {"label": r["label"], "rule_of_thumb": True, "income": money(t["income"]), "shares": {}, "targets": {}, "difference": {}}
    for g, actual in groups.items():
        target = int((Decimal(t["income"]) * r[g] / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))
        out["shares"][g] = pct1(actual, t["income"])
        out["targets"][g] = money(target)
        out["difference"][g] = money(actual - target)
    out["shares"]["unassigned"] = pct1(t["left_to_assign"], t["income"])
    out["target_percent"] = {g: r[g] for g in groups}
    return out


def emergency_fund(budget: dict, saved=0) -> dict:
    r = rules()["emergency_fund"]
    ess = sum(monthly_cents(e["amount"], e["frequency"]) for e in budget.get("expenses", []) if _essential(e))
    have = cents(saved)
    targets = {"starter": r["starter_dollars"] * 100}
    names = {1: "one_month", 3: "three_months", 6: "six_months"}
    for m in r["months"]:
        targets[names[m]] = ess * m
    return {
        "essential_monthly": money(ess), "saved": money(have),
        "targets": {k: money(v) for k, v in targets.items()},
        "gaps": {k: money(max(v - have, 0)) for k, v in targets.items()},
        "label": r["label"], "cfpb": r["cfpb"], "rule_of_thumb": True,
        "cite": rules()["sources"][r["src"]]["url"],
    }


def monthly_needed(goal: dict, as_of: date) -> tuple[int, int, int]:
    """(months_left, remaining cents, monthly cents rounded up) for one goal (rule 11)."""
    left = months_between(as_of, date.fromisoformat(goal["target_date"]))
    remaining = max(cents(goal["target"]) - cents(goal.get("saved", 0)), 0)
    each = int((Decimal(remaining) / max(left, 1)).to_integral_value(rounding=ROUND_CEILING))
    return left, remaining, each


def _due_flag(goal: dict, left: int, remaining: int) -> list[dict]:
    if left == 0 and remaining > 0:
        return [{"level": "review", "message": f"Goal {goal['name']} is due this month or past due; the whole remaining amount is shown as needed now. Ask whether to move the date.", "cite": "SPEC-budgeting rule 11"}]
    return []


def order(goals: list[dict]) -> list[dict]:
    return sorted(goals, key=lambda g: (g.get("priority", 3), g["target_date"], g["name"].lower()))


def goal_plan(budget: dict, as_of: date) -> dict:
    available = max(totals(budget)["left_to_assign"], 0)
    pool, rows, flags, need_total = available, [], [], 0
    for g in order(budget.get("goals", [])):
        left, remaining, each = monthly_needed(g, as_of)
        give = min(each, pool)
        pool -= give
        need_total += each
        flags += _due_flag(g, left, remaining)
        rows.append({"name": g["name"], "priority": g.get("priority", 3), "target_date": g["target_date"],
                     "months_left": left, "remaining": money(remaining), "monthly_needed": money(each),
                     "allocated": money(give), "short": money(each - give), "covered": give == each})
    return {"available": money(available), "goals": rows, "total_needed": money(need_total),
            "covers_all": need_total <= available, "unassigned_after_goals": money(pool), "flags": flags}


def goal_progress(goal: dict, as_of: date) -> dict:
    target, saved, start = cents(goal["target"]), cents(goal.get("saved", 0)), cents(goal.get("start_saved", 0))
    created, due = date.fromisoformat(goal["created"]), date.fromisoformat(goal["target_date"])
    total = months_between(created, due)
    elapsed = min(months_between(created, as_of), total)
    if total == 0:
        expected = target
    else:
        expected = int((Decimal(start) + Decimal(target - start) * elapsed / total).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    status = "reached" if saved >= target else ("on_track" if saved >= expected else "behind")
    left, remaining, each = monthly_needed(goal, as_of)
    return {"name": goal["name"], "target": money(target), "saved": money(saved),
            "percent_done": pct1(saved, target) if target else 100.0, "expected_by_now": money(expected),
            "status": status, "months_left": left, "monthly_needed": money(each),
            "flags": _due_flag(goal, left, remaining)}


def check_spending(budget: dict, actual: dict) -> dict:
    t = totals(budget)
    rows, overruns, short, planned_sum, actual_sum = [], [], [], 0, 0
    for c in CATEGORIES:
        if actual.get(c) is None:
            continue
        a = cents(actual[c])
        diff = a - t[c]
        planned_sum += t[c]
        actual_sum += a
        row = {"category": c, "planned": money(t[c]), "actual": money(a), "difference": money(diff)}
        rows.append(row)
        if diff > 0:
            overruns.append((diff, row))
        elif diff < 0 and c in ("savings", "debt"):
            short.append(row)
    overruns.sort(key=lambda x: -x[0])
    return {"rows": rows, "overruns": [r for _, r in overruns], "short": short,
            "planned": money(planned_sum), "actual": money(actual_sum), "difference": money(actual_sum - planned_sum)}


# Cash flow (rules 17 to 24).

INCOME_PERIOD_DAYS = {"weekly": 6, "biweekly": 13, "semimonthly": 14}
STEP_MONTHS = {"monthly": 1, "quarterly": 3, "annual": 12}
LOOKBACK_DAYS = 366


def add_months(d: date, k: int, day: int | None = None) -> date:
    """k calendar months after d, on min(day, last day of that month); day defaults to d.day (rule 17)."""
    y, m = divmod(d.month - 1 + k, 12)
    y += d.year
    return date(y, m + 1, min(day or d.day, calendar.monthrange(y, m + 1)[1]))


def _iso(v) -> date:
    return v if isinstance(v, date) else date.fromisoformat(v)


def event_dates(anchor: date, frequency: str, start: date, end: date, days=None) -> list[date]:
    """Every date from anchor on that falls in [start, end) (rule 18)."""
    out = []
    if frequency in ("weekly", "biweekly"):
        step = timedelta(days=7 if frequency == "weekly" else 14)
        d = anchor
        while d < end:
            if d >= start:
                out.append(d)
            d += step
    elif frequency in STEP_MONTHS:
        k = 0
        while (d := add_months(anchor, STEP_MONTHS[frequency] * k, anchor.day)) < end:
            if d >= start:
                out.append(d)
            k += 1
    elif frequency == "semimonthly":
        if (not isinstance(days, list) or len(days) != 2 or any(type(d) is not int for d in days)
                or not 1 <= days[0] < days[1] <= 31 or anchor not in [add_months(anchor, 0, d) for d in days]):
            raise ValueError("Supply semimonthly_days matching next_date, e.g. [15, 31] for the 15th and last day.")
        month = anchor.replace(day=1)
        while month < end:
            if add_months(month, 0, days[0]) == add_months(month, 0, days[1]):
                raise ValueError("Two semimonthly days coincide in a short month. Supply exact one-time events.")
            for day in days:
                d = add_months(month, 0, day)
                if anchor <= d < end and d >= start:
                    out.append(d)
            month = add_months(month, 1)
    else:
        raise ValueError(f"unknown frequency {frequency!r}")
    return out


def worst_anchor(kind: str, frequency: str, start: date) -> date:
    """Anchor for an undated item: bills on the first day, pay on the last day of its first period (rule 19)."""
    if kind == "expense":
        return start
    if frequency in INCOME_PERIOD_DAYS:
        return start + timedelta(days=INCOME_PERIOD_DAYS[frequency])
    return add_months(start, STEP_MONTHS[frequency], start.day) - timedelta(days=1)


def _scaled(c: int, pct) -> int:
    """One income event scaled by 1 + pct/100, rounded half up to the cent (rule 20)."""
    return int((Decimal(c) * (100 + D(pct)) / 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def cash_flow(budget: dict, start_balance, start: date, months: int = 12, buffer=0,
              income_change_pct=0, one_time=()) -> dict:
    """Simulate checking one day at a time: outflows, then inflows, on each item's own dates."""
    if isinstance(months, bool) or not isinstance(months, int) or not 1 <= months <= 24:
        return {"error": f"months must be a whole number 1 to 24, got {months!r}"}
    if not -100 <= D(income_change_pct) <= 100:
        return {"error": f"income_change_pct must be -100 to 100 (for example -10 for a 10% pay cut), got {income_change_pct!r}"}
    end = add_months(start, months)
    earliest = start - timedelta(days=LOOKBACK_DAYS)
    outs: dict[date, int] = {}
    ins: dict[date, int] = {}
    assumed, events = [], 0
    items = [("income", i) for i in budget.get("income", [])] + [("expense", e) for e in budget.get("expenses", [])]
    for kind, item in items:
        if item["frequency"] == "semimonthly" and not item.get("next_date"):
            return {"error": f"Supply next_date and semimonthly_days for {item['name']}."}
        if item.get("next_date"):
            anchor = _iso(item["next_date"])
            if not earliest <= anchor < end:
                return {"error": f"next_date for {item['name']} must be from {earliest} to {end - timedelta(days=1)} "
                                 f"(no more than {LOOKBACK_DAYS} days before start, before the window ends), got {anchor}"}
        else:
            anchor = worst_anchor(kind, item["frequency"], start)
            assumed.append(item["name"])
        c = cents(item["amount"])
        if kind == "income" and not item.get("next_date") and item["frequency"] in STEP_MONTHS:
            step = STEP_MONTHS[item["frequency"]]
            dates = (add_months(start, k) - timedelta(days=1) for k in range(step, months + 1, step))
        else:
            dates = event_dates(anchor, item["frequency"], start, end, item.get("semimonthly_days"))
        for d in dates:
            events += 1
            if kind == "income":
                ins[d] = ins.get(d, 0) + _scaled(c, income_change_pct)
            else:
                outs[d] = outs.get(d, 0) + c
    for ev in one_time:
        d = _iso(ev["date"])
        if not start <= d < end:
            return {"error": f"one_time {ev['name']} date must be from {start} to {end - timedelta(days=1)}, got {d}"}
        if ev["kind"] not in ("income", "expense"):
            return {"error": f"one_time {ev['name']} kind must be income or expense, got {ev['kind']!r}"}
        book = ins if ev["kind"] == "income" else outs
        book[d] = book.get(d, 0) + cents(ev["amount"])
        events += 1

    opening, floor = cents(start_balance), cents(buffer)
    bal, low, low_date, first_short, short_days = opening, None, start, None, 0
    total_in = total_out = 0
    periods = []
    for k in range(months):
        p_from, p_end = add_months(start, k), add_months(start, k + 1)
        p_open, p_in, p_out, p_low = bal, 0, 0, None
        d = p_from
        while d < p_end:
            o, i = outs.get(d, 0), ins.get(d, 0)
            bal -= o
            if low is None or bal < low:
                low, low_date = bal, d
            if p_low is None or bal < p_low:
                p_low = bal
            if bal < floor:
                short_days += 1
                if first_short is None:
                    first_short = d
            bal += i
            p_in, p_out = p_in + i, p_out + o
            d += timedelta(days=1)
        # Rule 23: a period closes on its own sums and the next opens where it closed.
        if p_open + p_in - p_out != bal:
            raise AssertionError(f"cash flow period {p_from} does not balance")
        total_in, total_out = total_in + p_in, total_out + p_out
        periods.append({"from": p_from.isoformat(), "to": (p_end - timedelta(days=1)).isoformat(),
                        "in": money(p_in), "out": money(p_out), "end_balance": money(bal), "low": money(p_low)})
    if opening + total_in - total_out != bal or sum(ins.values()) != total_in or sum(outs.values()) != total_out:
        raise AssertionError("cash flow totals do not balance")

    cushion = max(floor - low, 0)
    flags = []
    if assumed:
        flags.append({"level": "review", "message": f"No date given for {', '.join(assumed)}: bills were put on the first day and pay on the last day of each period. Give each item's next_date for a closer plan.", "cite": "SPEC-budgeting rule 19"})
    if first_short is not None:
        flags.append({"level": "review", "message": f"The balance falls to {money(low)} on {low_date}, below {money(floor)}, first on {first_short}. Starting with {money(cushion)} more makes it work.", "cite": "SPEC-budgeting rule 24"})
    return {
        "start_balance": money(opening), "end_balance": money(bal), "total_in": money(total_in),
        "total_out": money(total_out), "lowest": {"balance": money(low), "date": low_date.isoformat()},
        "first_short": first_short.isoformat() if first_short else None, "short_days": short_days,
        "buffer": money(floor), "cushion_needed": money(cushion), "works": first_short is None,
        "events": events, "window": {"from": start.isoformat(), "to": (end - timedelta(days=1)).isoformat()},
        "periods": periods, "assumed": assumed, "flags": flags,
    }
