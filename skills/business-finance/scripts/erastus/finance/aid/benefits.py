"""Pennsylvania benefit screener: compares a household's income to each program's published limit.

It never says anyone qualifies. Every result says the agency decides and points to where to
apply. Rule numbers refer to docs/SPEC-aid.md.
"""

from __future__ import annotations

from decimal import ROUND_CEILING, Decimal

from erastus.core.money import D

from .sai import cite, data, poverty, source

MAY = "You may be eligible; the agency decides."
OVER = "Your income is over this published limit. You can still apply; the agency decides."
COMPASS = "Apply online at PA COMPASS or on paper at your county assistance office."


def ceil(x) -> int:
    return int(D(x).to_integral_value(rounding=ROUND_CEILING))


def sized(values: list, add: int, size: int) -> int:
    """Rule 31: printed value for the sizes in the table, then the printed add-on per extra person."""
    n = len(values)
    return values[size - 1] if size <= n else values[-1] + add * (size - n)


def meals_limits(size: int) -> dict:
    """Rule 35: free 130% and reduced 185% of the 2026 guideline, rounded up; monthly is annual / 12 rounded up."""
    m = data("benefits_pa")["school_meals"]
    pov = poverty(m["poverty_year"], size)
    free = ceil(D(pov) * D(m["free_rate"]))
    reduced = ceil(D(pov) * D(m["reduced_rate"]))
    return {"free_annual": free, "free_monthly": ceil(Decimal(free) / 12),
            "reduced_annual": reduced, "reduced_monthly": ceil(Decimal(reduced) / 12)}


def _program(name, status, limit, basis, yours, src, at, apply, message, notes=()):
    return {"program": name, "status": status, "limit": limit, "limit_basis": basis, "your_amount": yours,
            "message": message, "notes": list(notes), "cite": cite(src, at), "source_url": source(src)["url"], "apply": apply}


def _compass(extra: str = "") -> dict:
    return {"url": source("compass")["url"], "how": (COMPASS + (" " + extra if extra else "")).strip()}


def snap(size, gross, net, elderly_or_disabled) -> dict:
    """Rule 32: PA gross guideline (200% FPIG), with the FNS net-only rule for elderly or disabled members."""
    b = data("benefits_pa")
    pa, fns = b["snap_pa"], b["snap_fns"]
    limit = sized(pa["gross_max"], pa["gross_max_add"], size)
    net_limit = sized(fns["net_100"], fns["net_100_add"], size)
    notes = [pa["note"],
             f"Federal SNAP limits for {size} people: gross {sized(fns['gross_130'], fns['gross_130_add'], size)}, net {net_limit} a month (FNS Table 1).",
             f"FNS resource limits: {fns['resources']}, or {fns['resources_60_or_disabled']} with a member 60 or older or disabled. Pennsylvania's rules may differ."]
    if gross <= limit:
        status, msg = "under_limit", MAY
    elif elderly_or_disabled and net is not None and net <= net_limit:
        status, msg = "under_limit", MAY + " " + fns["elderly_disabled_rule"] + f" Your net income is at or under {net_limit}."
    elif elderly_or_disabled:
        status, msg = "review", "Your gross income is over the Pennsylvania guideline, but " + fns["elderly_disabled_rule"][0].lower() + fns["elderly_disabled_rule"][1:] + " Enter monthly net income to compare. The agency decides."
    else:
        status, msg = "over_limit", OVER
    return _program("SNAP (food assistance)", status, limit, "monthly gross income", gross, "pa_snap", pa["at"], _compass(), msg, notes)


def wic(size, gross, pregnant, ages) -> dict:
    """Rule 33: WIC 185% monthly limit for pregnant women, infants and children under 5."""
    w = data("benefits_pa")["wic"]
    apply = {"url": source("fns_wic_tool")["url"], "how": w["apply"]}
    if not pregnant and not any(a < 5 for a in ages):
        return _program("WIC", "not_applicable", None, "monthly gross income", gross, "wic2627", w["at"], apply,
                        "WIC serves " + w["who"] + ". No one in this household fits, from what was entered.")
    limit = sized(w["monthly_185"], w["monthly_185_add"], size)
    notes = [w["pregnancy_size"], w["adjunct"]]
    status, msg = ("under_limit", MAY) if gross <= limit else ("over_limit", OVER)
    return _program("WIC", status, limit, "monthly gross income", gross, "wic2627", w["at"], apply, msg, notes)


def meals(size, gross, in_school) -> dict:
    """Rule 35: free and reduced-price school meals."""
    m = data("benefits_pa")["school_meals"]
    apply = {"url": source("fns_meals_apply")["url"], "how": m["apply"]}
    if not in_school:
        return _program("School meals", "not_applicable", None, "monthly gross income", gross, "meals2627", m["at"], apply,
                        "No child in school was entered.")
    lim = meals_limits(size)
    notes = [m["snap_auto"], f"Free meals limit {lim['free_monthly']} a month; reduced-price limit {lim['reduced_monthly']} a month."]
    if gross <= lim["free_monthly"]:
        status, msg = "under_limit", MAY + " (free meals)"
    elif gross <= lim["reduced_monthly"]:
        status, msg = "under_limit", MAY + " (reduced-price meals)"
    else:
        status, msg = "over_limit", OVER
    return _program("School meals", status, lim["reduced_monthly"], "monthly gross income", gross, "meals2627", m["at"], apply, msg, notes)


def liheap(size, gross) -> dict:
    """Rule 34: PA LIHEAP maximum annual income."""
    h = data("benefits_pa")["liheap"]
    limit = sized(h["annual_max"], h["annual_max_add"], size)
    annual = gross * 12
    notes = [f"Season: {h['season']}.", h["grants"], "Track an application at https://trackmybenefits.pa.gov"]
    status, msg = ("under_limit", MAY) if annual <= limit else ("over_limit", OVER)
    return _program("LIHEAP (heating help)", status, limit, "annual gross income (monthly x 12)", annual, "pa_liheap", h["at"], _compass(), msg, notes)


def medicaid(size, gross, pregnant, ages) -> list[dict]:
    """Rule 36: PA Medicaid limits for pregnant women and children (monthly) and adults (annual 138%)."""
    b = data("benefits_pa")
    mc, ma = b["medicaid_children"], b["medicaid_adult"]
    note = "Medicaid counts income by its own rules; this compares the gross income you entered."
    out = []
    groups = []
    if pregnant:
        groups.append(("Medicaid, pregnant woman", "pregnant_infant_215"))
    if any(a < 1 for a in ages):
        groups.append(("Medicaid, infant under 1", "pregnant_infant_215"))
    if any(1 <= a <= 5 for a in ages):
        groups.append(("Medicaid, child age 1 to 5", "age_1_to_5_157"))
    if any(6 <= a <= 18 for a in ages):
        groups.append(("Medicaid, child age 6 to 18", "age_6_to_18_133"))
    for name, key in groups:
        limit = sized(mc[key], mc[f"{key}_add"], size)
        status, msg = ("under_limit", MAY) if gross <= limit else ("over_limit", OVER)
        out.append(_program(name, status, limit, "monthly gross income", gross, "pa_fpig", mc["at"], _compass(), msg, [note]))
    limit = sized(ma["annual_138"], ma["annual_138_add"], size)
    status, msg = ("under_limit", MAY) if gross * 12 <= limit else ("over_limit", OVER)
    out.append(_program("Medicaid, adults", status, limit, "annual gross income (monthly x 12)", gross * 12, "pa_fpig", ma["at"], _compass(), msg,
                        [note, "Adult Medicaid has other rules (age, Medicare, citizenship) that only the agency applies."]))
    return out


def chip_band(size: int, annual: int, age: int) -> tuple[str, int | None]:
    """Rule 37: the CHIP chart band for one child. Returns (band, average monthly premium)."""
    c = data("benefits_pa")["chip"]
    if size > 10:
        return "review", None
    i = size - 1
    low = c["infant_low"][i] if age < 1 else (c["free_low_1_5"][i] if age <= 5 else c["free_low_6_18"][i])
    if annual < low:
        return "medical_assistance", None
    if age >= 1 and annual <= c["free_upper"][i]:
        return "free", c["premiums"]["free"]
    for key in ("low_65", "low_91", "low_104"):
        if annual <= c[f"{key}_upper"][i]:
            return key, c["premiums"][key]
    return "full", c["premiums"]["full"]


def chip(size, gross, ages) -> dict:
    c = data("benefits_pa")["chip"]
    kids = [a for a in ages if a < 19]
    apply = {"url": source("compass")["url"], "how": f"{COMPASS} CHIP questions: {c['phone']}."}
    if not kids:
        return _program("CHIP", "not_applicable", None, "annual gross income", gross * 12, "pa_chip", c["at"], apply,
                        "CHIP covers children under 19. No child was entered.")
    annual = gross * 12
    rows = []
    for a in kids:
        band, premium = chip_band(size, annual, a)
        rows.append({"age": a, "band": band, "average_monthly_premium": premium})
    if any(r["band"] == "review" for r in rows):
        status, msg = "review", "The CHIP chart prints sizes 1 to 10. Call " + c["phone"] + "; the agency decides."
    elif all(r["band"] == "medical_assistance" for r in rows):
        status, msg = "review", "Income is below the CHIP chart, so the children may be eligible for Medical Assistance (Medicaid) instead. The agency decides."
    else:
        status, msg = "under_limit", MAY
    out = _program("CHIP", status, None, "annual gross income (monthly x 12)", annual, "pa_chip", c["at"], apply, msg,
                   ["Edges are shared between bands on the chart; at an edge the agency decides which band applies.",
                    "Premiums are average monthly costs per child; co-pays apply in the low and full cost bands."])
    out["children"] = rows
    return out


def screen(size: int, gross: int, net: int | None, pregnant: bool, ages: list[int], age_60_plus: bool,
           disabled: bool, in_school: bool) -> dict:
    """Rule 30: run every program for one household."""
    programs = [snap(size, gross, net, age_60_plus or disabled), wic(size, gross, pregnant, ages),
                meals(size, gross, in_school), liheap(size, gross)]
    programs += medicaid(size, gross, pregnant, ages)
    programs.append(chip(size, gross, ages))
    return {"household_size": size, "monthly_gross": gross, "monthly_net": net, "programs": programs,
            "apply": {"url": source("compass")["url"], "how": COMPASS}, "say": MAY}


def snap_net(size, earned, unearned, dependent_care, child_support_paid, medical, shelter, elderly_or_disabled,
             standard_deduction=None) -> dict:
    """Rule 38: the FNS Table 3 net income worksheet, in cents."""
    f = data("benefits_pa")["snap_fns"]
    if standard_deduction is None:
        if size > 3:
            return {"net": None, "flags": [{"level": "review", "message": "FNS prints the standard deduction only for 1 to 3 people ($217); larger households get a higher amount the county office applies.",
                                            "cite": cite("fns_snap", "What deductions are allowed in SNAP?")}]}
        standard_deduction = f["standard_deduction_1_to_3"]
    c = lambda x: D(x)  # noqa: E731
    gross = c(earned) + c(unearned)
    L = {"gross": gross}
    L["earned_deduction"] = c(earned) * D(f["earned_deduction"])
    L["after_earned"] = gross - L["earned_deduction"]
    L["after_standard"] = L["after_earned"] - c(standard_deduction)
    L["after_dependent_care"] = L["after_standard"] - c(dependent_care)
    L["after_child_support"] = L["after_dependent_care"] - c(child_support_paid)
    med = max(c(medical) - f["medical_floor"], Decimal(0)) if elderly_or_disabled else Decimal(0)
    L["adjusted"] = L["after_child_support"] - med
    L["half_adjusted"] = L["adjusted"] / 2
    excess = max(c(shelter) - L["half_adjusted"], Decimal(0))
    L["excess_shelter"] = excess if elderly_or_disabled else min(excess, Decimal(f["shelter_cap"]))
    L["net"] = L["adjusted"] - L["excess_shelter"]
    limit = sized(f["net_100"], f["net_100_add"], size)
    out = {k: float(v.quantize(Decimal("0.01"))) for k, v in L.items()}
    out.update({"net_limit": limit, "meets_net_test": L["net"] <= limit, "flags": [],
                "cite": cite("fns_snap", "Table 3: How to Calculate SNAP Net Income")})
    return out
