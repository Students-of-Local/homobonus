"""Budget and goal tools for a model: add items, then ask for views. Python does every number.

State lives in session["budget"]. Every handler validates its own arguments and returns
{"error": ...} that names the fix (SPEC-budgeting rule 16). No tool moves, pays or sends money.
"""

from __future__ import annotations

import json
import os
import re
from datetime import date
from pathlib import Path

from erastus.core.registry import Tool, array, boolean, integer, num, text

from . import engine as E

NAME_RE = re.compile(r"^[a-z0-9_-]{1,40}$")


def _budget(session: dict) -> dict:
    return session.setdefault("budget", {"income": [], "expenses": [], "goals": []})


def _amount(v, what: str = "amount") -> str | None:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return f"{what} must be a number (no $ or commas), got {v!r}"
    if v < 0:
        return f"{what} must be 0 or more, got {v!r}"
    return None


def _date(v, what: str) -> tuple[date | None, str | None]:
    try:
        return date.fromisoformat(v), None
    except (TypeError, ValueError):
        return None, f"{what} must be a date YYYY-MM-DD, got {v!r}"


def _as_of(args: dict) -> tuple[date | None, str | None]:
    if args.get("as_of") in (None, ""):
        return date.today(), None
    return _date(args["as_of"], "as_of")


def _taken(b: dict, name: str) -> bool:
    n = name.strip().lower()
    return any(x["name"].lower() == n for x in b["income"] + b["expenses"] + b["goals"])


def _item_errors(args: dict, b: dict) -> list[str]:
    errors = []
    if not isinstance(args.get("name"), str) or not args["name"].strip():
        errors.append("name must be short text, e.g. Rent")
    elif _taken(b, args["name"]):
        errors.append(f"name {args['name']!r} is already used; pick another name or call budget_remove_item first")
    if (e := _amount(args.get("amount"))):
        errors.append(e)
    if args.get("frequency") not in E.FREQUENCIES:
        errors.append(f"frequency must be one of {list(E.FREQUENCIES)}, got {args.get('frequency')!r}")
    if args.get("next_date") not in (None, ""):
        _, e = _date(args["next_date"], "next_date")
        if e:
            errors.append(e)
    return errors


def _item(args: dict) -> dict:
    item = {"name": args["name"].strip(), "amount": args["amount"], "frequency": args["frequency"]}
    if args.get("next_date") not in (None, ""):
        item["next_date"] = args["next_date"]
    if "semimonthly_days" in args:
        item["semimonthly_days"] = args["semimonthly_days"]
    return item


def add_income(args: dict, session: dict) -> dict:
    b = _budget(session)
    errors = _item_errors(args, b)
    if errors:
        return {"error": "; ".join(errors)}
    item = _item(args)
    b["income"].append(item)
    return {"ok": True, "saved": item["name"], "monthly": E.money(E.monthly_cents(item["amount"], item["frequency"])),
            "next": "Add every other income, then each expense with budget_add_expense."}


def add_expense(args: dict, session: dict) -> dict:
    b = _budget(session)
    errors = _item_errors(args, b)
    if args.get("category") not in E.CATEGORIES:
        errors.append(f"category must be one of {list(E.CATEGORIES)}, got {args.get('category')!r}")
    if args.get("essential") is not None and not isinstance(args["essential"], bool):
        errors.append("essential must be true or false")
    if errors:
        return {"error": "; ".join(errors)}
    item = _item(args) | {"category": args["category"]}
    if args.get("essential") is not None:
        item["essential"] = args["essential"]
    b["expenses"].append(item)
    return {"ok": True, "saved": item["name"], "monthly": E.money(E.monthly_cents(item["amount"], item["frequency"])),
            "next": "Add the rest, then call budget_summary."}


def remove_item(args: dict, session: dict) -> dict:
    b, n = _budget(session), str(args["name"]).strip().lower()
    for key in ("income", "expenses", "goals"):
        for i, x in enumerate(b[key]):
            if x["name"].lower() == n:
                b[key].pop(i)
                return {"ok": True, "removed": x["name"], "from": key}
    return {"error": f"no item named {args['name']!r}; names: {[x['name'] for k in ('income', 'expenses', 'goals') for x in b[k]]}"}


def do_summary(args: dict, session: dict) -> dict:
    out = E.summary(_budget(session))
    out["say"] = "Show income, each category, left_to_assign, sinking funds and every flag."
    return out


def rule_of_thumb(args: dict, session: dict) -> dict:
    return E.rule_50_30_20(_budget(session))


def emergency(args: dict, session: dict) -> dict:
    saved = args.get("saved", 0) or 0
    if (e := _amount(saved, "saved")):
        return {"error": e}
    return E.emergency_fund(_budget(session), saved)


def check_spending(args: dict, session: dict) -> dict:
    actual = {c: args[c] for c in E.CATEGORIES if args.get(c) is not None}
    if not actual:
        return {"error": f"give actual spending for at least one of {list(E.CATEGORIES)}"}
    for c, v in actual.items():
        if (e := _amount(v, c)):
            return {"error": e}
    return E.check_spending(_budget(session), actual)


def goal_add(args: dict, session: dict) -> dict:
    b, errors = _budget(session), []
    name = args.get("name")
    if not isinstance(name, str) or not name.strip():
        errors.append("name must be short text, e.g. Car repair")
    elif _taken(b, name):
        errors.append(f"name {name!r} is already used; pick another name")
    if (e := _amount(args.get("target"), "target")):
        errors.append(e)
    saved = args.get("saved", 0) or 0
    if (e := _amount(saved, "saved")):
        errors.append(e)
    _, e = _date(args.get("target_date"), "target_date")
    if e:
        errors.append(e)
    prio = args.get("priority", 3)
    if isinstance(prio, bool) or not isinstance(prio, int) or prio < 1:
        errors.append("priority must be a whole number 1 or more (1 is funded first)")
    as_of, e = _as_of(args)
    if e:
        errors.append(e)
    if errors:
        return {"error": "; ".join(errors)}
    g = {"name": name.strip(), "target": args["target"], "target_date": args["target_date"], "saved": saved,
         "start_saved": saved, "priority": prio, "created": as_of.isoformat()}
    b["goals"].append(g)
    left, remaining, each = E.monthly_needed(g, as_of)
    return {"ok": True, "saved": g["name"], "months_left": left, "remaining": E.money(remaining),
            "monthly_needed": E.money(each), "flags": E._due_flag(g, left, remaining),
            "next": "Add other goals, then call goal_plan."}


def goal_plan(args: dict, session: dict) -> dict:
    as_of, e = _as_of(args)
    if e:
        return {"error": e}
    if not _budget(session)["goals"]:
        return {"error": "no goals yet; call goal_add first"}
    out = E.goal_plan(_budget(session), as_of)
    out["say"] = "Show each goal's monthly_needed and allocated, whether covers_all, and every flag."
    return out


def goal_progress(args: dict, session: dict) -> dict:
    b = _budget(session)
    n = str(args["name"]).strip().lower()
    goal = next((g for g in b["goals"] if g["name"].lower() == n), None)
    if goal is None:
        return {"error": f"no goal named {args['name']!r}; goals: {[g['name'] for g in b['goals']]}"}
    c = args.get("contribution")
    if (e := _amount(c, "contribution")) or c == 0:
        return {"error": e or "contribution must be more than 0"}
    as_of, e = _as_of(args)
    if e:
        return {"error": e}
    goal["saved"] = float(E.D(goal.get("saved", 0)) + E.D(c))
    return E.goal_progress(goal, as_of)


def _one_time(v) -> tuple[list, str | None]:
    if v in (None, ""):
        return [], None
    if not isinstance(v, list):
        return [], "one_time must be a list of {name, amount, date, kind}"
    out = []
    for ev in v:
        if not isinstance(ev, dict) or not isinstance(ev.get("name"), str) or not ev["name"].strip():
            return [], "each one_time event needs a name, e.g. Car repair"
        if (e := _amount(ev.get("amount"), f"one_time {ev['name']} amount")):
            return [], e
        d, e = _date(ev.get("date"), f"one_time {ev['name']} date")
        if e:
            return [], e
        if ev.get("kind") not in ("income", "expense"):
            return [], f"one_time {ev['name']} kind must be income or expense, got {ev.get('kind')!r}"
        out.append({"name": ev["name"].strip(), "amount": ev["amount"], "date": d, "kind": ev["kind"]})
    return out, None


def cash_flow(args: dict, session: dict) -> dict:
    b = _budget(session)
    bal = args.get("start_balance")
    if isinstance(bal, bool) or not isinstance(bal, (int, float)):
        return {"error": f"start_balance must be a number (today's checking balance, no $ or commas), got {bal!r}"}
    start, e = _as_of({"as_of": args.get("start")})
    if e:
        return {"error": e.replace("as_of", "start")}
    months = args.get("months", 12)
    if isinstance(months, bool) or not isinstance(months, int):
        return {"error": f"months must be a whole number 1 to 24, got {months!r}"}
    buffer = args.get("buffer", 0) or 0
    if (e := _amount(buffer, "buffer")):
        return {"error": e}
    pct = args.get("income_change_pct", 0) or 0
    if isinstance(pct, bool) or not isinstance(pct, (int, float)):
        return {"error": f"income_change_pct must be a number -100 to 100, got {pct!r}"}
    one_time, e = _one_time(args.get("one_time"))
    if e:
        return {"error": e}
    if not (b["income"] or b["expenses"] or one_time):
        return {"error": "add income and expenses first (budget_add_income, budget_add_expense)"}
    out = E.cash_flow(b, bal, start, months, buffer, pct, one_time)
    if "error" not in out:
        out["say"] = "Say whether it works, the lowest balance and its date, first_short, cushion_needed, and every flag."
    return out


def _dir() -> Path:
    home = os.environ.get("ERASTUS_HOME") or os.path.join(os.path.expanduser("~"), ".local", "share", "erastus")
    return Path(home) / "budgets"


def _name(args: dict) -> tuple[str | None, str | None]:
    n = args.get("name") or "budget"
    if not isinstance(n, str) or not NAME_RE.match(n):
        return None, "name must be 1 to 40 lowercase letters, digits, - or _ (for example home)"
    return n, None


def save(args: dict, session: dict) -> dict:
    n, e = _name(args)
    if e:
        return {"error": e}
    d = _dir()
    d.mkdir(parents=True, exist_ok=True)
    os.chmod(d, 0o700)
    path, tmp = d / f"{n}.json", d / f".{n}.json.tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump({"version": 1, "budget": _budget(session)}, fh, indent=2, sort_keys=True)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    return {"ok": True, "path": str(path)}


def load(args: dict, session: dict) -> dict:
    n, e = _name(args)
    if e:
        return {"error": e}
    path = _dir() / f"{n}.json"
    if not path.is_file():
        saved = sorted(p.stem for p in _dir().glob("*.json")) if _dir().is_dir() else []
        return {"error": f"no saved budget named {n!r}; saved budgets: {saved}"}
    data = json.loads(path.read_text())
    b = data.get("budget", {})
    session["budget"] = {"income": b.get("income", []), "expenses": b.get("expenses", []), "goals": b.get("goals", [])}
    return {"ok": True, "loaded": n, "counts": {k: len(v) for k, v in session["budget"].items()}}


_freq = text("how often", list(E.FREQUENCIES))
_asof = text("today's date YYYY-MM-DD (optional)")
_next = text("next date it happens YYYY-MM-DD (required for semimonthly cash flow)")
_days = array("Two semimonthly days in order, e.g. [15, 31]. Use 31 for month end.", {"type": "integer"})
_event = {"type": "object", "properties": {
    "name": text("short name"), "amount": num("dollars"), "date": text("date YYYY-MM-DD"),
    "kind": text("income or expense", ["income", "expense"]),
}, "required": ["name", "amount", "date", "kind"]}
T = "erastus-budgeting"
TOOLS = [
    Tool("budget_add_income", "Add one take-home income source.", {
        "name": text("short name, e.g. Job"), "amount": num("take-home dollars each time"), "frequency": _freq,
        "next_date": _next, "semimonthly_days": _days,
    }, add_income, T, ["name", "amount", "frequency"]),
    Tool("budget_add_expense", "Add one planned expense with its category.", {
        "name": text("short name, e.g. Rent"), "amount": num("dollars each time"), "frequency": _freq,
        "category": text("category", list(E.CATEGORIES)), "essential": boolean("must pay even in a hard month"),
        "next_date": _next, "semimonthly_days": _days,
    }, add_expense, T, ["name", "amount", "frequency", "category"]),
    Tool("budget_remove_item", "Remove an income, expense or goal by name.", {"name": text("item name")}, remove_item, T, ["name"]),
    Tool("budget_summary", "Show the monthly budget and money left to assign.", {}, do_summary, T),
    Tool("budget_rule_of_thumb", "Compare the budget to the 50/30/20 rule of thumb.", {}, rule_of_thumb, T),
    Tool("budget_emergency_fund", "Show emergency fund targets from essential expenses.", {
        "saved": num("dollars already in emergency savings"),
    }, emergency, T),
    Tool("budget_check_spending", "Compare one month's actual spending to the plan.", {
        c: num(f"actual {c} spending this month") for c in E.CATEGORIES
    }, check_spending, T),
    Tool("budget_save", "Save the budget to this computer.", {"name": text("file name, e.g. home")}, save, T),
    Tool("budget_load", "Load a saved budget.", {"name": text("file name, e.g. home")}, load, T),
    Tool("goal_add", "Add a savings goal with a target date.", {
        "name": text("goal name"), "target": num("dollars needed"), "target_date": text("date YYYY-MM-DD"),
        "saved": num("dollars already saved"), "priority": integer("1 is funded first"), "as_of": _asof,
    }, goal_add, T, ["name", "target", "target_date"]),
    Tool("goal_plan", "Plan monthly amounts for every goal from money left.", {"as_of": _asof}, goal_plan, T),
    Tool("goal_progress", "Record money added to a goal and check pace.", {
        "name": text("goal name"), "contribution": num("dollars added"), "as_of": _asof,
    }, goal_progress, T, ["name", "contribution"]),
    Tool("budget_cash_flow", "Check the budget day by day: lowest balance and first short date.", {
        "start_balance": num("checking balance on the start date"), "start": text("first day YYYY-MM-DD (default today)"),
        "months": integer("months to check, 1 to 24 (default 12)"), "buffer": num("lowest balance wanted (default 0)"),
        "income_change_pct": num("pay change in percent, e.g. -10"),
        "one_time": array("one-time income or expenses", _event),
    }, cash_flow, T, ["start_balance"]),
]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
