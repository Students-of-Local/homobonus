"""Local household and business cash checks. Python 3.11+, standard library only."""
import json
import re
import sys
from decimal import Decimal

FIELDS = ("sales", "business_costs", "draw_paid", "outside_income", "home_costs", "draw_received")


def reconcile(row):
    if not isinstance(row, dict) or row.keys() != set(FIELDS):
        raise ValueError("Supply exactly these monthly amounts: " + ", ".join(FIELDS))
    for key, value in row.items():
        if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,12}(?:[.][0-9]{1,2})?", value):
            raise ValueError(f"{key}: use a nonnegative dollar string with at most two decimals")
    sales, costs, paid, income, home_costs, received = (Decimal(row[k]) for k in FIELDS)
    if paid != received:
        raise ValueError("Draw mismatch. Compare the two records before combining.")
    business = sales - costs - paid
    home = income - home_costs + received
    combined = sales + income - costs - home_costs
    if home + business != combined:
        raise ValueError("Combined cash does not reconcile")
    return dict(business=f"{business:.2f}", home=f"{home:.2f}", combined=f"{combined:.2f}")


def catalog():
    from erastus.core.registry import all_tools
    # The stdin batch cannot attest which text came directly from the user.
    host_only = {"budget_save", "budget_load", "give_compare", "aid_sai_from_taxes"}
    return {t.name: t for t in all_tools(["finance"])
            if t.name not in host_only and not t.name.startswith("tax_")}


def check_value(path, value, schema):
    types = {"boolean": (bool,), "integer": (int,), "number": (int, float),
             "string": (str,), "array": (list,), "object": (dict,)}
    if type(value) not in types.get(schema.get("type"), ()) or ("enum" in schema and value not in schema["enum"]):
        raise ValueError(f"Check parameter {path} against the tool schema")
    if isinstance(value, list):
        for i, item in enumerate(value):
            check_value(f"{path}[{i}]", item, schema["items"])
    elif isinstance(value, dict):
        if missing := set(schema.get("required", [])) - value.keys():
            raise ValueError(f"{path} needs {sorted(missing)}")
        for key, item in value.items():
            check_value(f"{path}.{key}", item, schema["properties"].get(key, {}))


def batch(calls):
    if not isinstance(calls, list) or not calls:
        raise ValueError("Supply a nonempty JSON array of tool calls")
    from copy import deepcopy
    tools, session, results = catalog(), {}, []
    for i, call in enumerate(calls, 1):
        if (not isinstance(call, dict) or call.keys() != {"tool", "args"}
                or not isinstance(call["tool"], str) or call["tool"] not in tools
                or not isinstance(call["args"], dict)):
            raise ValueError(f"Call {i}: use a listed tool and an args object")
        tool = tools[call["tool"]]
        try:
            check_value("args", call["args"], tool.schema()["function"]["parameters"])
            result = tool.call(call["args"], session)
            if "error" in result:
                raise ValueError(result["error"])
        except (ArithmeticError, ValueError, TypeError, AttributeError, KeyError, IndexError) as error:
            raise ValueError(f"Call {i}: {error}") from error
        results.append(deepcopy(result))
    return results


def unique(pairs):
    row = dict(pairs)
    if len(row) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return row


def finite(value):
    import math
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Use finite numbers")
    return number


def main(argv):
    if argv[:1] == ["business"]:
        from biz_calc import main as business
        return business(argv[1:])
    try:
        if argv == ["tools"]:
            result = sorted(catalog())
        elif len(argv) == 2 and argv[0] == "schema" and argv[1] in catalog():
            result = catalog()[argv[1]].schema()["function"]
        elif argv in (["batch"], ["reconcile"]):
            data = json.load(sys.stdin, object_pairs_hook=unique, parse_constant=finite, parse_float=finite)
            result = batch(data) if argv == ["batch"] else reconcile(data)
        else:
            raise ValueError("Use tools, schema NAME, batch < calls.json, reconcile < month.json or business --help")
        print(json.dumps(result, default=str, allow_nan=False))
        return 0
    except (ValueError, RecursionError) as error:
        print(json.dumps({"error": str(error)}))
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
