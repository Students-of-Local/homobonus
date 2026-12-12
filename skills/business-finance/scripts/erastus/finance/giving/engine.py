"""Charitable giving and gifts to people: pure functions, one per rule in docs/SPEC-giving.md.

Every threshold comes from data/giving.toml. Each finding carries the page it rests on, so the
model can show the person where a rule comes from instead of restating it from memory.
"""

from __future__ import annotations

import copy
import tomllib
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from erastus.finance import tax_error
from erastus.core.money import D, whole

KINDS = ("cash", "noncash")
ORG_TYPES = ("public", "private_foundation")
RECORDS = ("bank_record", "acknowledgment", "qpq_statement", "appraisal", "form_1098c")
BOOLS = ("vehicle", "household_item", "good_used_condition", "capital_gain_property", "publicly_traded") + RECORDS
GIFT_KINDS = ("present", "future_interest", "tuition_direct", "medical_direct", "spouse_citizen",
              "spouse_noncitizen", "qtp_529", "charity")
BUCKETS = ("cash_60", "noncash_50", "capgain_30", "other_30", "capgain_20")


@lru_cache(maxsize=1)
def data() -> dict:
    return tomllib.loads((Path(__file__).parent / "data" / "giving.toml").read_text())


def cite(src: str, at: str) -> str:
    s = data()["sources"][src]
    return f"{s['title']}: {at} <{s['url']}>"


def _sub(key: str) -> dict:
    return data()["substantiation"][key]


def _c(key: str) -> str:
    entry = _sub(key)
    return cite(entry.get("src", data()["substantiation"]["src"]), entry["at"])


def _finding(rule: str, level: str, message: str, key: str) -> dict:
    return {"rule": rule, "level": level, "message": message, "cite": _c(key)}


def validate_donation(d: dict) -> list[str]:
    errors = []
    try:
        date.fromisoformat(d.get("date"))
    except (TypeError, ValueError):
        errors.append(f"date: expected YYYY-MM-DD, got {d.get('date')!r}")
    if not isinstance(d.get("organization"), str) or not d["organization"].strip():
        errors.append("organization: the charity's name as text")
    if d.get("kind") not in KINDS:
        errors.append(f"kind: one of {list(KINDS)}")
    amt = d.get("amount")
    if isinstance(amt, bool) or not isinstance(amt, (int, float)) or amt <= 0:
        errors.append(f"amount: a number over 0 (no $ or commas), got {amt!r}")
        amt = None
    gv = d.get("goods_value", 0)
    if isinstance(gv, bool) or not isinstance(gv, (int, float)) or gv < 0:
        errors.append(f"goods_value: 0 or more, got {gv!r}")
    elif amt is not None and gv > amt:
        errors.append("goods_value: cannot be more than amount")
    if d.get("org_type", "public") not in ORG_TYPES:
        errors.append(f"org_type: one of {list(ORG_TYPES)}")
    vp = d.get("vehicle_proceeds")
    if vp is not None and (isinstance(vp, bool) or not isinstance(vp, (int, float)) or vp < 0):
        errors.append("vehicle_proceeds: gross proceeds from Form 1098-C, 0 or more")
    for k in BOOLS:
        if k in d and d[k] is not None and not isinstance(d[k], bool):
            errors.append(f"{k}: true or false")
    if d.get("vehicle") and d.get("kind") == "cash":
        errors.append("kind: a vehicle is a noncash donation")
    return errors


def deductible(d: dict) -> int:
    """SPEC rules 4 to 6."""
    value = D(d["amount"]) - D(d.get("goods_value", 0))
    if d.get("vehicle") and D(d["amount"]) > _sub("vehicle")["amount"]:
        proceeds = d.get("vehicle_proceeds")
        if proceeds is not None:
            if D(proceeds) <= _sub("vehicle")["amount"]:
                value = min(D(_sub("vehicle")["amount"]), value)
            else:
                value = min(D(proceeds), value)
    if d.get("household_item") and d.get("good_used_condition") is False:
        if not (D(d["amount"]) > _sub("poor_condition_over_500")["amount"] and d.get("appraisal")):
            value = Decimal(0)
    return whole(value)


def _met(d: dict, *keys: str):
    vals = [d.get(k) for k in keys]
    if any(v is True for v in vals):
        return True
    if any(v is False for v in vals) and all(v is not None for v in vals):
        return False
    return None


def _need(findings: list, rule: str, status, need: str, key: str) -> None:
    if status is True:
        return
    if status is False:
        findings.append(_finding(rule, "review", f"Missing: {need}. Without it the IRS can deny the deduction.", key))
    else:
        findings.append(_finding(rule, "info", f"Make sure you have: {need}.", key))


def donation_findings(d: dict) -> list[dict]:
    """SPEC rules 7 to 12 for one donation."""
    out: list[dict] = []
    ded = deductible(d)
    amount = D(d["amount"])
    if d["kind"] == "cash":
        _need(out, "cash_record", _met(d, "bank_record", "acknowledgment"),
              "a bank or card record, or a receipt or email from the charity, showing its name, the date and the amount", "cash_record")
    elif ded < _sub("noncash_receipt")["amount"] and not d.get("vehicle"):
        _need(out, "noncash_receipt", _met(d, "acknowledgment"),
              "a receipt with the charity's name and address, the date and place, and a description of the items (or your own reliable written records)", "noncash_receipt")
    if ded >= _sub("cwa")["amount"]:
        _need(out, "cwa_250", _met(d, "acknowledgment"),
              "a written acknowledgment from the charity for this single gift of $250 or more (amount or description, and whether you got anything back), received before you file", "cwa")
    gv = D(d.get("goods_value", 0))
    if amount > _sub("qpq")["amount"] and gv > 0:
        _need(out, "qpq_75", _met(d, "qpq_statement", "acknowledgment"),
              "the charity's written statement for a payment over $75 that was partly for goods or services, with its good faith estimate of their value", "qpq")
    if d.get("vehicle") and amount > _sub("vehicle")["amount"]:
        _need(out, "vehicle_1098c", _met(d, "form_1098c"),
              "Copy B of Form 1098-C from the charity, attached to the return (no deduction without it)", "vehicle")
        if d.get("vehicle_proceeds") is None:
            out.append(_finding("vehicle_proceeds", "review", "The deduction is usually the smaller of the vehicle's value and what the charity sold it for (Form 1098-C). Enter vehicle_proceeds.", "vehicle"))
    if d.get("household_item"):
        cond = d.get("good_used_condition")
        if cond is False:
            if amount > _sub("poor_condition_over_500")["amount"]:
                _need(out, "clothing_over_500_poor", _met(d, "appraisal"),
                      "a qualified appraisal and Form 8283 Section B for a single item over $500 not in good used condition", "poor_condition_over_500")
                if d.get("appraisal"):
                    out.append(_finding("clothing_over_500_poor", "info", "Attach the qualified appraisal and Form 8283 Section B for this item.", "poor_condition_over_500"))
            else:
                out.append(_finding("condition", "review", "Clothing and household items must be in good used condition or better; this one is not deductible.", "condition"))
        elif cond is None:
            out.append(_finding("condition", "info", "Clothing and household items must be in good used condition or better. Confirm the condition.", "condition"))
    return out


def in_year(donations: list[dict], year: int | None) -> list[dict]:
    if year is None:
        return list(donations)
    return [d for d in donations if date.fromisoformat(d["date"]).year == year]


def check(donations: list[dict], year: int | None = None) -> dict:
    """SPEC rules 7 to 15 over the log."""
    if year != 2025:
        return {"error": "give_check requires year=2025, the supported publication year."}
    rows = in_year(donations, year)
    per = []
    for i, d in enumerate(rows, 1):
        per.append({"n": i, "date": d["date"], "organization": d["organization"], "kind": d["kind"],
                    "amount": d["amount"], "deductible": deductible(d), "findings": donation_findings(d)})
    noncash = [(d, deductible(d)) for d in rows if d["kind"] == "noncash"]
    noncash_total = sum(v for _, v in noncash)
    cash_total = sum(deductible(d) for d in rows if d["kind"] == "cash")
    year_findings = []
    if noncash_total > _sub("form_8283")["amount"]:
        year_findings.append(_finding("form_8283_a", "info", f"Noncash gifts total ${noncash_total}, over $500: attach Form 8283 (Section A for items or groups of $5,000 or less and for publicly traded securities).", "form_8283"))
    groups: dict[str, list] = {}
    for d, v in noncash:
        if d.get("publicly_traded"):
            continue
        if d.get("vehicle") and d.get("vehicle_proceeds") is not None and d.get("acknowledgment"):
            continue
        key = (d.get("item_group") or f"item:{d['organization']}:{d['date']}:{d['amount']}").strip().lower()
        groups.setdefault(key, []).append((d, v))
    for key, items in groups.items():
        total = sum(v for _, v in items)
        if total > _sub("appraisal")["amount"]:
            label = key if not key.startswith("item:") else "this item"
            marks = [d.get("appraisal") for d, _ in items]
            level = "info" if all(m is True for m in marks) else "review"
            msg = (f"{label}: ${total} claimed for one item or group of similar items (over $5,000, counted across charities). "
                   "You need a qualified appraisal by a qualified appraiser and Form 8283 Section B, one for each charity.")
            f = _finding("appraisal_5000", level, msg, "appraisal")
            f["also"] = _c("similar_items")
            year_findings.append(f)
    flags = [f for p in per for f in p["findings"]] + year_findings
    return {"year": year, "donations": per, "cash_total": cash_total, "noncash_total": noncash_total,
            "year_findings": year_findings,
            "flags": [{"level": f["level"], "message": f["message"], "cite": f["cite"]} for f in flags]}


def bucket_of(d: dict) -> str:
    public = d.get("org_type", "public") == "public"
    cg = bool(d.get("capital_gain_property"))
    if public:
        if d["kind"] == "cash":
            return "cash_60"
        return "capgain_30" if cg else "noncash_50"
    return "capgain_20" if cg else "other_30"


def buckets(donations: list[dict], year: int | None = None) -> dict:
    out = {b: 0 for b in BUCKETS}
    cash_in_other = 0
    for d in in_year(donations, year):
        b = bucket_of(d)
        v = deductible(d)
        out[b] += v
        if b == "other_30" and d["kind"] == "cash":
            cash_in_other += v
    out["_other_30_cash"] = cash_in_other
    return out


def agi_limits(agi, amounts: dict, carryover_from_prior=0) -> dict:
    """SPEC rules 16 to 20: Pub 526 page 25 steps 1 to 5, current-year gifts only."""
    lim = data()["limits"]
    agi = D(agi)
    p60, p50, p30, p20 = (whole(agi * D(lim[k])) for k in ("cash_60", "noncash_50", "thirty", "twenty"))
    c60, c50, cg30, c30, cg20 = (int(amounts.get(b, 0)) for b in BUCKETS[:1] + ("noncash_50", "capgain_30", "other_30", "capgain_20"))
    a1 = min(c60, p60)
    a2 = min(c50, max(0, p50 - c60))
    a3 = min(c30, max(0, min(p30, p50 - (c60 + c50 + cg30))))
    a4 = min(cg30, max(0, min(p30, p50 - (c60 + c50))))
    a5 = min(cg20, max(0, min(p20, p30 - cg30, p30 - c30, p50 - (c60 + c50 + c30 + cg30))))
    contributed = {"cash_60": c60, "noncash_50": c50, "capgain_30": cg30, "other_30": c30, "capgain_20": cg20}
    allowed = {"cash_60": a1, "noncash_50": a2, "capgain_30": a4, "other_30": a3, "capgain_20": a5}
    carry = {b: contributed[b] - allowed[b] for b in BUCKETS if contributed[b] - allowed[b] > 0}
    total_c = sum(contributed.values())
    total_a = sum(allowed.values())
    src = lim["src"]
    flags = []
    under_tip = total_c <= p20
    binds = total_a < total_c
    if under_tip:
        note = "Your gifts are 20% of AGI or less, so no AGI limit applies."
        flags.append({"code": "tip_20", "level": "info", "message": note, "cite": cite(src, lim["tip_20"]["at"])})
    if binds:
        flags.append({"code": "carryover", "level": "info", "message": f"AGI limits cut this year's deduction by ${total_c - total_a}. The rest can be carried over to each of the next {lim['carryover_years']} years until used.",
                      "cite": cite(src, lim["carryover"]["at"])})
        if sum(1 for v in contributed.values() if v) > 1:
            flags.append({"code": "mixed", "level": "review", "message": "Gifts fall in more than one limit category; confirm the amounts with Pub 526 Worksheet 2.",
                          "cite": cite(src, lim["worksheet2"]["at"])})
    if D(carryover_from_prior) > 0:
        flags.append({"code": "prior_carryover", "level": "review", "message": "You have a carryover from an earlier year. This check does not apply carryovers; a person must figure them (Worksheet 2 cannot be used with a carryover).",
                      "cite": cite(src, lim["worksheet2"]["at"])})
    return {"agi": whole(agi), "contributed": contributed, "allowed": allowed, "allowed_total": total_a,
            "carryover": carry, "binds": binds,
            "note": "These limits matter only if you itemize deductions.",
            "flags": flags, "cite": cite(src, lim["at"])}


def _split_allowed(amounts: dict, limits: dict) -> tuple[int, int]:
    """Allowed cash and noncash totals for Schedule A lines 11 and 12 (cash first in other_30)."""
    a = limits["allowed"]
    other_cash = min(a["other_30"], amounts.get("_other_30_cash", 0))
    cash = a["cash_60"] + other_cash
    noncash = a["noncash_50"] + a["capgain_30"] + a["capgain_20"] + (a["other_30"] - other_cash)
    return cash, noncash


def _net(out: dict) -> int:
    L = out["lines"]
    return L.get("f1040.24", 0) - L.get("f1040.33", 0)


def compare(facts: dict, donations: list[dict]) -> dict:
    """SPEC rules 21 to 25: run the 2025 tax engine with and without the donations."""
    from erastus.finance.taxes.engine import compute

    base = copy.deepcopy(facts)
    ded = base.setdefault("deductions", {})
    for k in ("charity_cash", "charity_noncash", "force_itemize"):
        ded.pop(k, None)
    if not ded:
        base.pop("deductions")
    a = compute(copy.deepcopy(base))
    if error := tax_error(a):
        return {"error": error}
    agi = a["lines"].get("f1040.11b", 0)
    amounts = buckets(donations, 2025)
    lim = agi_limits(agi, amounts)
    cash, noncash = _split_allowed(amounts, lim)
    with_gifts = copy.deepcopy(base)
    d2 = with_gifts.setdefault("deductions", {})
    d2.update({"charity_cash": cash, "charity_noncash": noncash, "force_itemize": True})
    b = compute(with_gifts)
    if error := tax_error(b):
        return {"error": error}
    net_a, net_b = _net(a), _net(b)
    path = lambda o, net: {"deduction_f1040_12e": o["lines"].get("f1040.12e"), "total_tax_f1040_24": o["lines"].get("f1040.24"),
                           "net_federal": net, "outcome": o["outcome"]}
    better = "itemize" if net_b < net_a else "standard"
    flags = [f for f in lim["flags"] if f["code"] != "tip_20"]
    seen = set()
    for o in (a, b):
        for f in o["flags"]:
            if f["level"] in ("refuse", "review") and f["code"] not in seen:
                seen.add(f["code"])
                flags.append({"code": f["code"], "level": f["level"], "message": f["message"], "cite": f["cite"]})
    ignored = len(donations) - len(in_year(donations, 2025))
    pa = data()["pa"]
    return {
        "year": 2025,
        "standard_path": path(a, net_a),
        "itemize_path": path(b, net_b),
        "charity_cash_used": cash, "charity_noncash_used": noncash,
        "better": better, "savings": net_a - net_b,
        "pa_note": "PA and local tax do not change: PA allows no itemized deductions.",
        "pa_cite": cite(pa["src"], pa["at"]),
        "ignored_other_years": ignored,
        "flags": flags,
        "say": "net_federal is total tax minus payments (positive owed, negative refund). Prepared only; a person reviews and files.",
    }


def notes_2026(agi=None, cash_gifts=None, filing_status=None) -> dict:
    """SPEC rules 26 to 29."""
    y = data()["y2026"]
    notes = [
        {"year": 2026, "topic": "non_itemizer_deduction", "text": f"If you take the standard deduction, you may deduct up to ${y['non_itemizer']['single']:,} of cash gifts to eligible charities (${y['non_itemizer']['joint']:,} married filing jointly). Gifts to donor-advised funds and supporting organizations, noncash gifts and carryovers do not count.",
         "cite": cite(y["non_itemizer"]["src"], y["non_itemizer"]["at"])},
        {"year": 2026, "topic": "floor", "text": "If you itemize, charitable gifts count only above 0.5% of your AGI.",
         "cite": cite(y["floor"]["src"], y["floor"]["at"])},
        {"year": 2026, "topic": "itemized_cap", "text": "Itemized deductions are reduced by 2/37 of the smaller of your itemized deductions or your taxable income above where the 37% bracket starts. Our plain reading (not IRS wording): for people in the 37% bracket the benefit is about 35 cents per dollar; lower brackets are not affected.",
         "cite": cite(y["cap"]["src"], y["cap"]["at"])},
    ]
    out = {"label": "2026 planning notes (tax year 2026, not 2025)", "notes": notes}
    if agi is not None:
        out["floor_dollars"] = whole(D(agi) * D(y["floor"]["rate"]))
    if cash_gifts is not None:
        cap = y["non_itemizer"]["joint" if filing_status == "mfj" else "single"]
        out["non_itemizer_deduction"] = min(whole(cash_gifts), cap)
    return out


def teos() -> dict:
    t = data()["teos"]
    return {"url": data()["sources"]["teos"]["url"], "cite": cite(t["src"], t["at"])}


def gift_year(year: int) -> dict:
    g = data()["gift"]
    if str(year) not in g:
        raise ValueError(f"year must be one of {sorted(k for k in g if k.isdigit())}")
    return g[str(year)]


def gift_check(gifts: list[dict], year: int = 2025, split_with_spouse: bool = False, prior_taxable_gifts=0) -> dict:
    """SPEC rules 31 to 41."""
    fig = gift_year(year)
    rules = data()["gift"]["rules"]
    ycite = cite(fig["src"], fig["at"])
    rc = lambda key: cite(rules["src"], rules[key])
    excl = fig["annual_exclusion"]
    reasons: list[dict] = []
    per: dict[str, dict] = {}
    share = Decimal("0.5") if split_with_spouse else Decimal(1)
    if split_with_spouse:
        reasons.append({"reason": "You chose to split gifts with your spouse. Splitting requires Form 709 whatever the amount; your spouse may need to file too.", "cite": rc("splitting")})
    noncitizen_spouse_total = 0
    # Every call covers one year. Apply an election once to the beneficiary's annual total.
    annual, entries = {}, []
    for g in gifts:
        if g.get("kind") != "qtp_529":
            entries.append(g)
            continue
        if g["donee"] not in annual:
            annual[g["donee"]] = dict(g, amount=Decimal(0))
            entries.append(annual[g["donee"]])
        total = annual[g["donee"]]
        if total.get("elect_5yr") != g.get("elect_5yr"):
            raise ValueError("Confirm one elect_5yr answer per beneficiary and year.")
        total["amount"] += D(g["amount"])
    for g in entries:
        kind = g.get("kind", "present")
        donee = g["donee"]
        amt = D(g["amount"])
        row = per.setdefault(donee, {"donee": donee, "counted": Decimal(0), "future": Decimal(0), "excluded_direct": Decimal(0), "notes": []})
        if kind in ("tuition_direct", "medical_direct"):
            row["excluded_direct"] += amt
            row["notes"].append("Paid straight to the school (tuition only) or the care provider: not a gift for gift tax.")
        elif kind == "spouse_citizen":
            row["notes"].append("Gift to a U.S. citizen spouse: unlimited marital deduction, no Form 709 for it.")
        elif kind == "spouse_noncitizen":
            noncitizen_spouse_total += whole(amt)
            row["notes"].append(f"Gift to a spouse who is not a U.S. citizen: excluded up to ${fig['noncitizen_spouse']:,} this year.")
        elif kind == "charity":
            row["notes"].append("Gift of your entire interest to a charity: no Form 709 needed if these are your only gifts.")
        elif kind == "future_interest":
            row["future"] += amt * share
        elif kind == "qtp_529" and amt > excl and "elect_5yr" not in g:
            raise ValueError("Confirm elect_5yr for the beneficiary's annual 529 total.")
        elif kind == "qtp_529" and g.get("elect_5yr") and amt > excl:
            cap = excl * rules["qtp_years"]
            elected = min(amt, D(cap))
            row["counted"] += (elected / rules["qtp_years"] + (amt - elected)) * share
            row["notes"].append(f"529 five-year election: ${whole(elected):,} spread over 5 years (${whole(elected / rules['qtp_years']):,} counts each year), made on Form 709 line B.")
            reasons.append({"reason": f"{donee}: the 529 five-year election is made on Form 709.", "cite": rc("qtp_election")})
        elif kind in ("present", "qtp_529"):
            row["counted"] += amt * share
        else:
            raise ValueError(f"kind must be one of {list(GIFT_KINDS)}")
    out_rows = []
    taxable_total = 0
    for donee, row in per.items():
        counted = whole(row["counted"])
        future = whole(row["future"])
        excluded = min(counted, excl)
        taxable = counted - excluded + future
        if counted > excl:
            reasons.append({"reason": f"{donee}: ${counted:,} of present-interest gifts is over the ${excl:,} annual exclusion.", "cite": rc("who_must_file")})
        if future > 0:
            reasons.append({"reason": f"{donee}: a gift of a future interest gets no annual exclusion.", "cite": rc("annual")})
        taxable_total += taxable
        out_rows.append({"donee": donee, "counted_this_year": counted, "annual_exclusion_used": excluded,
                         "future_interest": future, "excluded_direct_payments": whole(row["excluded_direct"]),
                         "over_exclusion": counted - excluded, "taxable_gift": taxable, "notes": row["notes"]})
    if noncitizen_spouse_total > fig["noncitizen_spouse"]:
        over = noncitizen_spouse_total - fig["noncitizen_spouse"]
        taxable_total += over
        reasons.append({"reason": f"Gifts to your non-citizen spouse total ${noncitizen_spouse_total:,}, over ${fig['noncitizen_spouse']:,}.", "cite": rc("spouse")})
        for r in out_rows:
            if any("not a U.S. citizen" in n for n in r["notes"]):
                r["taxable_gift"] += over
                break
    lifetime_used = whole(prior_taxable_gifts) + taxable_total
    left = max(fig["basic_exclusion"] - lifetime_used, 0)
    flags = [{"level": "info", "message": "This uses the basic exclusion only (no unused exclusion from a late spouse, no prior-year rate changes).", "cite": ycite}]
    if lifetime_used > fig["basic_exclusion"]:
        flags.append({"level": "refuse", "message": "Lifetime taxable gifts pass the basic exclusion amount: gift tax may be owed. A person must prepare Form 709; this tool does not compute gift tax.", "cite": ycite})
    required = bool(reasons)
    return {
        "year": year, "form_709_required": required,
        "reasons": reasons,
        "per_donee": out_rows,
        "taxable_gifts_this_year": taxable_total,
        "lifetime": {"basic_exclusion": fig["basic_exclusion"], "prior_taxable_gifts": whole(prior_taxable_gifts),
                     "lifetime_used": lifetime_used, "lifetime_left": left,
                     "tax_owed_now": "none" if left > 0 else "may be owed: a person must prepare Form 709"},
        "say": ("Gift tax is owed only after your lifetime amount "
                f"(${fig['basic_exclusion']:,} for {year}) is used up. Filing Form 709 reports the gift and uses part of that amount; "
                "it does not by itself mean you owe tax. The person who receives a gift does not owe income tax on it."),
        "flags": flags,
        "cite": ycite,
    }


def gift_received() -> dict:
    r = data()["received"]
    return {"notes": [
        {"topic": "federal", "text": "Money or property received as a gift or inheritance is not federal income. Income it earns later (interest, dividends, rent) is taxable.", "cite": cite(r["federal"]["src"], r["federal"]["at"])},
        {"topic": "pa_schedule_sp", "text": "Pennsylvania counts gifts received as eligibility income for Tax Forgiveness (PA-40 Schedule SP line 5), which can lower or remove forgiveness.", "cite": cite(r["pa_sp"]["src"], r["pa_sp"]["at"])},
        {"topic": "pa_inheritance", "text": "Pennsylvania inheritance tax is a separate tax on property passed at death: 0% to a spouse (and to a parent from a child 21 or younger), 4.5% to children and other lineal heirs, 12% to siblings, 15% to others.", "cite": cite(r["pa_inheritance"]["src"], r["pa_inheritance"]["at"])},
    ]}
