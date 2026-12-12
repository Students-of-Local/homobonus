"""Form 1040 for tax year 2025 with Schedules 1, 1-A (seniors), 2, 3, A, B, C, SE, 8812,
Form 8863, Form 8995 and the earned income credit.

Every function here is plain arithmetic over facts and the year's data file. Line keys follow
SPEC rule 8. Each worksheet is its own function so it can be checked alone against an official
worked example (Pub 4491, Pub 596, Pub 970, IRS ATS scenarios).
"""

from __future__ import annotations

from decimal import Decimal

from erastus.core.money import D, ceil_to, ratio3, whole

from . import tables
from .facts import EXPENSE_LINES, UNSUPPORTED, age_at_year_end, age_day_before_rule
from .ret import Return


def _sum(items, key) -> Decimal:
    return sum((D(i.get(key, 0)) for i in items), Decimal(0))


def _of(items, owner):
    return [i for i in items if i.get("owner", "taxpayer") == owner]


class Federal:
    def __init__(self, facts: dict, yd, ret: Return):
        self.f = facts
        self.yd = yd
        self.fed = yd.federal
        self.r = ret
        self.status = facts["filing_status"]
        self.year = yd.year
        self.people = ["taxpayer"] + (["spouse"] if self.status == "mfj" else [])

    def cite(self, table: str) -> str:
        return self.yd.cite("federal", table)

    # ------------------------------------------------------------------ screens
    def screens(self) -> None:
        r, f = self.r, self.f
        for doc in f["unsupported_documents"]:
            why = UNSUPPORTED.get(doc.lower())
            if doc.startswith("could not read: "):
                why = (f"This could not be read reliably ({doc[16:]}); a person must enter it", "docs/SPEC-extract.md rule 11")
            msg, at = why if why else (f"Document {doc} is not covered by this skill", "SPEC section 2")
            r.flag("refuse", f"unsupported:{doc.lower()}", msg + ". A person must prepare this part.", at)
        for w in f["w2"]:
            if w.get("statutory_employee"):
                r.flag("refuse", "statutory_employee", "Statutory employee wages go on Schedule C; not covered.", "i1040 Line 1a, W-2 box 13")
        if f["taxpayer"]["can_be_claimed"]:
            unearned = _sum(f["f1099int"], "box1") + _sum(f["f1099div"], "box1a") + _sum(f["f1099div"], "box2a")
            if unearned > 2700:
                r.flag("refuse", "kiddie_tax", "A dependent with over $2,700 of investment income may owe tax at the parent's rate (Form 8615); not covered.", "i1040 Line 16, Form 8615")
        if self.status == "mfs" and not self.f["deductions"].get("mfs_spouse_itemizes", False) is False:
            pass
        rate = D(self.fed["w2_medicare"]["rate"])
        for w in f["w2"]:
            if D(w.get("box6", 0)) - D(w.get("box5", 0)) * rate > 1:
                r.flag("refuse", "form_8959_withheld", f"W-2 from {w.get('employer', 'an employer')} shows Medicare tax in box 6 above 1.45% of box 5, so it includes Additional Medicare Tax withheld. That amount is claimed on Form 8959 line 24 and Form 1040 line 25c; not covered.", self.cite("w2_medicare"))
        for g in f["f1099g"]:
            if D(g.get("box2", 0)) > 0:
                r.flag("review", "state_refund", "A state or local tax refund (1099-G box 2) is taxable only if you itemized last year; confirm with last year's return.", "i1040 Schedule 1 Line 1, State and Local Income Tax Refund Worksheet")
        if any(D(i.get("box8", 0)) > 0 for i in f["f1099int"]) or any(D(i.get("box12", 0)) > 0 for i in f["f1099div"]):
            r.flag("info", "tax_exempt_interest", "Tax-exempt interest is reported on line 2a; it is not taxed but counts for EIC investment income.", "i1040 Line 2a")

    # ------------------------------------------------------------------ income
    def income(self) -> None:
        r, f = self.r, self.f
        r.set("f1040.1a", whole(_sum(f["w2"], "box1")), "i1040 Line 1a: total of W-2 box 1")
        r.set("f1040.1z", r.get("f1040.1a"), "Form 1040 line 1z: add lines 1a through 1h")
        exempt = _sum(f["f1099int"], "box8") + _sum(f["f1099div"], "box12")
        r.set("f1040.2a", whole(exempt), "i1040 Line 2a: 1099-INT box 8 and 1099-DIV box 12")
        interest = _sum(f["f1099int"], "box1") + _sum(f["f1099int"], "box3")
        r.set("f1040.2b", whole(interest), "i1040 Line 2b: 1099-INT boxes 1 and 3")
        r.set("f1040.3a", whole(_sum(f["f1099div"], "box1b")), "i1040 Line 3a: 1099-DIV box 1b")
        r.set("f1040.3b", whole(_sum(f["f1099div"], "box1a")), "i1040 Line 3b: 1099-DIV box 1a")
        cgd = whole(_sum(f["f1099div"], "box2a"))
        r.set("f1040.7", cgd, "i1040 Line 7: capital gain distributions only (1099-DIV box 2a); Schedule D not required")
        if r.get("f1040.2b") > self.fed["schedule_b"]["threshold"] or r.get("f1040.3b") > self.fed["schedule_b"]["threshold"]:
            r.set("sb.2", r.get("f1040.2b"), self.cite("schedule_b"))
            r.set("sb.4", r.get("f1040.2b"))
            r.set("sb.6", r.get("f1040.3b"))
        self.schedule_c()
        r.set("s1.3", sum(r.get(f"sc{i + 1}.31") for i in range(len(f["businesses"]))), "Schedule 1 line 3: Schedule C line 31")
        r.set("s1.7", whole(_sum(f["f1099g"], "box1")), "i1040 Schedule 1 Line 7: unemployment compensation, 1099-G box 1")
        r.set("s1.10", r.get("s1.3") + r.get("s1.7"), "Schedule 1 line 10: combine lines 1 through 7 and 9")
        r.set("f1040.8", r.get("s1.10"), "Form 1040 line 8: Schedule 1 line 10")
        r.set("f1040.9", sum(r.get(k) for k in ("f1040.1z", "f1040.2b", "f1040.3b", "f1040.7", "f1040.8")), "Form 1040 line 9: total income")

    def schedule_c(self) -> None:
        r, f = self.r, self.f
        sc = self.fed["schedule_c"]
        nec_by_owner = {o: _sum(_of(f["f1099nec"], o), "box1") for o in ("taxpayer", "spouse")}
        for o in ("taxpayer", "spouse"):
            if nec_by_owner[o] > 0 and not _of(f["businesses"], o):
                f["businesses"].append({"owner": o, "name": "1099-NEC work", "gross_receipts": float(nec_by_owner[o])})
                r.flag("review", "nec_without_business", f"1099-NEC income for the {o} was put on a Schedule C with no expenses. Ask about business expenses.", "i1040sc Line 1; 1099-NEC box 1")
        for i, b in enumerate(f["businesses"]):
            p = f"sc{i + 1}."
            gross = D(b.get("gross_receipts", 0))
            r.set(p + "1", whole(gross), "Schedule C line 1: gross receipts")
            r.set(p + "2", whole(b.get("returns", 0)))
            r.set(p + "3", r.get(p + "1") - r.get(p + "2"))
            r.set(p + "4", whole(b.get("cogs", 0)))
            r.set(p + "5", r.get(p + "3") - r.get(p + "4"))
            r.set(p + "6", whole(b.get("other_income", 0)))
            r.set(p + "7", r.get(p + "5") + r.get(p + "6"), "Schedule C line 7: gross income")
            total = Decimal(0)
            for key, line in EXPENSE_LINES.items():
                amt = D(b.get(key, 0))
                if key == "meals":
                    amt = amt * D(sc["meals_rate"])
                if key == "car_actual":
                    amt = amt + D(b.get("business_miles", 0)) * D(sc["mileage_rate"]) + D(b.get("parking_tolls", 0))
                    if b.get("car_actual") and b.get("business_miles"):
                        r.flag("review", "car_both_methods", "Both actual car expenses and business miles were given; use one method.", self.cite("schedule_c"))
                if amt:
                    v = r.set(p + line, whole(amt), self.cite("schedule_c") if key in ("meals", "car_actual") else "")
                    total += v
            r.set(p + "28", whole(total), "Schedule C line 28: total expenses")
            r.set(p + "29", r.get(p + "7") - r.get(p + "28"))
            sqft = min(D(b.get("home_office_sqft", 0)), Decimal(300))
            office = whole(sqft * 5) if r.get(p + "29") > 0 else 0
            office = min(office, max(r.get(p + "29"), 0))
            if office:
                r.set(p + "30", office, "i1040sc Line 30 simplified method: $5 a square foot, up to 300 square feet, limited to line 29")
            r.set(p + "31", r.get(p + "29") - office, "Schedule C line 31: net profit or (loss)")
            if r.get(p + "31") < 0:
                r.flag("review", "schedule_c_loss", f"Schedule C {b.get('name', i + 1)} shows a loss; confirm all investment is at risk (line 32a) and the activity is engaged in for profit.", "i1040sc Lines 31-32")

    # ------------------------------------------------------------------ SE tax
    def schedule_se(self) -> None:
        r, f = self.r, self.f
        se = self.fed["self_employment"]
        total_tax = 0
        total_ded = 0
        for o in ("taxpayer", "spouse"):
            profit = sum(r.get(f"sc{i + 1}.31") for i, b in enumerate(f["businesses"]) if b.get("owner", "taxpayer") == o)
            if not any(b.get("owner", "taxpayer") == o for b in f["businesses"]):
                continue
            p = "sse_tp." if o == "taxpayer" else "sse_sp."
            r.set(p + "2", profit, self.cite("self_employment"))
            r.set(p + "3", profit)
            l4a = whole(D(profit) * D(se["net_earnings_factor"])) if profit > 0 else profit
            r.set(p + "4a", l4a)
            l4c = l4a if l4a >= se["minimum_net_earnings"] else 0
            r.set(p + "4c", l4c)
            if l4c == 0:
                continue
            r.set(p + "6", l4c)
            r.set(p + "7", se["ss_wage_base"])
            ssw = whole(sum(D(w.get("box3", 0)) + D(w.get("box7", 0)) for w in _of(f["w2"], o)))
            r.set(p + "8a", ssw)
            r.set(p + "8d", ssw)
            l9 = max(se["ss_wage_base"] - ssw, 0)
            r.set(p + "9", l9)
            l10 = whole(D(min(l4c, l9)) * D(se["ss_rate"]))
            l11 = whole(D(l4c) * D(se["medicare_rate"]))
            r.set(p + "10", l10)
            r.set(p + "11", l11)
            r.set(p + "12", l10 + l11, "Schedule SE line 12: self-employment tax")
            r.set(p + "13", whole(D(l10 + l11) * D(se["deduction_rate"])), "Schedule SE line 13: deduction for one-half of self-employment tax")
            total_tax += l10 + l11
            total_ded += r.get(p + "13")
        r.set("s2.4", total_tax, "Schedule 2 line 4: self-employment tax (Schedule SE line 12)")
        r.set("s1.15", total_ded, "Schedule 1 line 15: deductible part of self-employment tax")

    # ------------------------------------------------------------------ adjustments
    def adjustments(self) -> None:
        r, f = self.r, self.f
        ded = f["deductions"]
        adj = self.fed["adjustments"]
        cap = adj["educator_max_each"]
        edu = min(D(ded.get("educator_expenses_taxpayer", 0)), D(cap))
        if self.status == "mfj":
            edu += min(D(ded.get("educator_expenses_spouse", 0)), D(cap))
        if edu:
            r.set("s1.11", whole(edu), self.cite("adjustments"))
        penalty = whole(_sum(f["f1099int"], "box2"))
        if penalty:
            r.set("s1.18", penalty, "i1040 Schedule 1 Line 18: 1099-INT box 2")
        sli = D(ded.get("student_loan_interest", 0))
        if sli > 0:
            if self.status == "mfs":
                r.flag("info", "sli_mfs", "Student loan interest is not deductible when married filing separately.", self.cite("adjustments"))
            elif f["taxpayer"]["can_be_claimed"]:
                r.flag("info", "sli_dependent", "A person who can be claimed as a dependent cannot deduct student loan interest.", self.cite("adjustments"))
            else:
                l1 = min(sli, D(adj["student_loan_max"]))
                other_adj = r.get("s1.11") + r.get("s1.15") + r.get("s1.18")
                l4 = D(r.get("f1040.9") - other_adj)
                start = adj["student_loan_phase_start"][self.status]
                if l4 > start:
                    ratio = ratio3(l4 - start, adj["student_loan_phase_range"][self.status])
                    ratio = min(ratio, Decimal(1))
                    ded_amt = l1 - whole(l1 * ratio)
                else:
                    ded_amt = l1
                r.set("s1.21", whole(max(ded_amt, Decimal(0))), self.cite("adjustments"))
        r.set("s1.26", sum(r.get(k) for k in ("s1.11", "s1.15", "s1.18", "s1.21")), "Schedule 1 line 26: total adjustments")
        r.set("f1040.10", r.get("s1.26"), "Form 1040 line 10: Schedule 1 line 26")
        r.set("f1040.11a", r.get("f1040.9") - r.get("f1040.10"), "Form 1040 line 11a: adjusted gross income")
        r.set("f1040.11b", r.get("f1040.11a"))

    # ------------------------------------------------------------------ deductions
    def earned_income(self) -> int:
        """Earned income as the EIC and Schedule 8812 worksheets count it: wages plus net
        self-employment earnings (Schedule SE line 3) minus the deductible part of SE tax."""
        r = self.r
        se_net = r.get("sse_tp.3") + r.get("sse_sp.3")
        return r.get("f1040.1z") + se_net - r.get("s1.15")

    def standard_deduction(self) -> int:
        f, sd = self.f, self.fed["standard_deduction"]
        base = sd["amount"][self.status]
        boxes = 0
        for who in self.people + (["spouse"] if self.status == "mfs" and f.get("spouse", {}).get("dob") and False else []):
            p = f[who]
            if p["dob"] < sd["born_before"]:
                boxes += 1
            if p.get("blind"):
                boxes += 1
        if f["taxpayer"]["can_be_claimed"]:
            earned = self.r.get("f1040.1z") + max(self.r.get("sse_tp.3") - self.r.get("sse_tp.13"), 0)
            base = min(max(sd["dependent_floor"], earned + sd["dependent_earned_add"]), base)
        return base + boxes * sd["additional"][self.status]

    def schedule_a(self) -> int:
        r, f = self.r, self.f
        ded = f["deductions"]
        a = self.fed["schedule_a"]
        agi = r.get("f1040.11b")
        med = whole(ded.get("medical", 0))
        l4 = max(med - whole(D(agi) * D(a["medical_floor"])), 0)
        income_taxes = _sum(f["w2"], "box17") + _sum(f["w2"], "box19") + D(ded.get("state_local_tax_paid_other", 0))
        income_taxes += D(f["payments"].get("pa_estimated", 0)) + D(f["payments"].get("local_estimated_taxpayer", 0)) + D(f["payments"].get("local_estimated_spouse", 0))
        l5a = whole(income_taxes)
        l5b = whole(ded.get("real_estate_tax", 0))
        l5c = whole(ded.get("personal_property_tax", 0))
        l5d = l5a + l5b + l5c
        cap = D(a["salt_cap"][self.status])
        over = D(agi) - D(a["salt_phase_start"][self.status])
        if over > 0:
            cap = max(cap - whole(over * D(a["salt_phase_rate"])), D(a["salt_floor"][self.status]))
        l5e = min(l5d, int(cap))
        l8a = whole(ded.get("mortgage_interest", 0))
        l11 = whole(ded.get("charity_cash", 0))
        l12 = whole(ded.get("charity_noncash", 0))
        if l12 > 500:
            r.flag("refuse", "form_8283", "Noncash gifts over $500 need Form 8283; not covered.", "i1040sca Line 12")
        total = l4 + l5e + l8a + l11 + l12
        self._sa = {"sa.1": med, "sa.2": agi, "sa.3": whole(D(agi) * D(a["medical_floor"])), "sa.4": l4,
                    "sa.5a": l5a, "sa.5b": l5b, "sa.5c": l5c, "sa.5d": l5d, "sa.5e": l5e, "sa.7": l5e,
                    "sa.8a": l8a, "sa.8e": l8a, "sa.10": l8a, "sa.11": l11, "sa.12": l12, "sa.14": l11 + l12,
                    "sa.17": total}
        return total

    def deductions(self) -> None:
        r, f = self.r, self.f
        std = self.standard_deduction()
        itemized = self.schedule_a()
        ded = f["deductions"]
        must_itemize = self.status == "mfs" and ded.get("mfs_spouse_itemizes", False)
        if must_itemize or ded.get("force_itemize") or itemized > std:
            for k, v in self._sa.items():
                r.set(k, v, self.cite("schedule_a") if k in ("sa.5e", "sa.4") else "")
            r.set("f1040.12e", itemized, "Form 1040 line 12e: itemized deductions (Schedule A line 17)")
        else:
            r.set("f1040.12e", std, self.cite("standard_deduction"))
        self.senior_deduction()
        self.qbi()
        r.set("f1040.14", r.get("f1040.12e") + r.get("f1040.13a") + r.get("f1040.13b"), "Form 1040 line 14")
        r.set("f1040.15", max(r.get("f1040.11b") - r.get("f1040.14"), 0), "Form 1040 line 15: taxable income")

    def senior_deduction(self) -> None:
        r, f = self.r, self.f
        s = self.fed["senior_deduction"]
        seniors = [w for w in self.people if f[w]["dob"] < self.fed["standard_deduction"]["born_before"] and f[w].get("ssn_valid", True)]
        if not seniors:
            r.set("f1040.13b", 0)
            return
        if self.status == "mfs":
            r.flag("info", "senior_mfs", "The enhanced deduction for seniors is not allowed when married filing separately.", self.cite("senior_deduction"))
            r.set("f1040.13b", 0)
            return
        magi = r.get("f1040.11b")
        r.set("s1a.1", magi, "Schedule 1-A line 1: Form 1040 line 11b")
        r.set("s1a.3", magi, "Schedule 1-A line 3: line 1 plus line 2e (lines 2a-2d not covered)")
        r.set("s1a.31", magi)
        r.set("s1a.32", s["magi_threshold"][self.status])
        over = max(magi - s["magi_threshold"][self.status], 0)
        r.set("s1a.33", over)
        l34 = whole(D(over) * D(s["rate"]))
        r.set("s1a.34", l34)
        each = max(s["amount"] - l34, 0)
        r.set("s1a.35", each, self.cite("senior_deduction"))
        for who, line in (("taxpayer", "s1a.36a"), ("spouse", "s1a.36b")):
            if who in seniors:
                r.set(line, each, "Schedule 1-A line 36a/36b: line 35 for each person born before January 2, 1961 with a valid SSN")
        total = each * len(seniors)
        r.set("s1a.37", total)
        r.set("s1a.38", total, "Schedule 1-A line 38: total to Form 1040 line 13b")
        r.set("f1040.13b", total)

    def qbi(self) -> None:
        r, f = self.r, self.f
        q = self.fed["qbi"]
        if not f["businesses"]:
            r.set("f1040.13a", 0)
            return
        per_owner_ded = {"taxpayer": r.get("sse_tp.13"), "spouse": r.get("sse_sp.13")}
        qbi_total = 0
        for i, b in enumerate(f["businesses"]):
            o = b.get("owner", "taxpayer")
            owner_profit = sum(r.get(f"sc{j + 1}.31") for j, bb in enumerate(f["businesses"]) if bb.get("owner", "taxpayer") == o)
            share = Decimal(0) if owner_profit <= 0 else D(r.get(f"sc{i + 1}.31")) / D(owner_profit)
            qbi_i = r.get(f"sc{i + 1}.31") - whole(D(per_owner_ded[o]) * share)
            r.set(f"f8995.1c_{i + 1}", qbi_i)
            qbi_total += qbi_i
        r.set("f8995.2", qbi_total)
        l4 = max(qbi_total, 0)
        r.set("f8995.4", l4)
        l5 = whole(D(l4) * D(q["rate"]))
        r.set("f8995.5", l5)
        r.set("f8995.10", l5)
        ti_before = r.get("f1040.11a") - r.get("f1040.12e") - r.get("f1040.13b")
        if ti_before > q["threshold"][self.status]:
            r.flag("refuse", "form_8995a", "Taxable income before the QBI deduction is over the Form 8995 threshold; Form 8995-A is needed.", self.cite("qbi"))
        r.set("f8995.11", ti_before, "i8995 Line 11: Form 1040 line 11a minus lines 12e and 13b")
        ncg = r.get("f1040.3a") + r.get("f1040.7")
        r.set("f8995.12", ncg)
        l13 = max(ti_before - ncg, 0)
        r.set("f8995.13", l13)
        l14 = whole(D(l13) * D(q["rate"]))
        r.set("f8995.14", l14)
        l15 = min(l5, l14)
        r.set("f8995.15", l15, self.cite("qbi"))
        if qbi_total < 0:
            r.set("f8995.16", qbi_total)
            r.flag("review", "qbi_carryforward", "Net business loss: carry the qualified business loss forward to 2026 (Form 8995 line 16).", self.cite("qbi"))
        r.set("f1040.13a", l15)

    # ------------------------------------------------------------------ tax
    def tax(self) -> None:
        r = self.r
        ti = r.get("f1040.15")
        qd, cgd = r.get("f1040.3a"), r.get("f1040.7")
        if qd > 0 or cgd > 0:
            tax = self.qdcg(ti, qd, cgd)
            r.set("f1040.16", tax, self.cite("qdcg"))
        else:
            r.set("f1040.16", tables.tax_on(ti, self.status, self.fed), self.cite("tax_table") if ti < 100000 else self.cite("brackets"))
        r.set("f1040.17", 0, "Form 1040 line 17: Schedule 2 line 3 (AMT and excess advance premium tax credit not covered)")
        r.set("f1040.18", r.get("f1040.16") + r.get("f1040.17"))

    def qdcg(self, ti: int, qd: int, cgd: int) -> int:
        r, q = self.r, self.fed["qdcg"]
        L = {}
        L[1] = ti
        L[2] = qd
        L[3] = cgd
        L[4] = L[2] + L[3]
        L[5] = max(L[1] - L[4], 0)
        L[6] = q["zero_rate_top"][self.status]
        L[7] = min(L[1], L[6])
        L[8] = min(L[5], L[7])
        L[9] = L[7] - L[8]
        L[10] = min(L[1], L[4])
        L[11] = L[9]
        L[12] = L[10] - L[11]
        L[13] = q["fifteen_rate_top"][self.status]
        L[14] = min(L[1], L[13])
        L[15] = L[5] + L[9]
        L[16] = max(L[14] - L[15], 0)
        L[17] = min(L[12], L[16])
        L[18] = whole(D(L[17]) * D("0.15"))
        L[19] = L[9] + L[17]
        L[20] = L[10] - L[19]
        L[21] = whole(D(L[20]) * D("0.20"))
        L[22] = tables.tax_on(L[5], self.status, self.fed)
        L[23] = L[18] + L[21] + L[22]
        L[24] = tables.tax_on(L[1], self.status, self.fed)
        L[25] = min(L[23], L[24])
        for k, v in L.items():
            r.set(f"qdcg.{k}", v)
        return L[25]

    # ------------------------------------------------------------------ credits
    def dependents(self):
        f, y = self.f, self.year
        ctc_kids, others = [], []
        for d in f["dependents"]:
            age = age_at_year_end(d["dob"], y)
            if d["kind"] == "qualifying_child" and age < self.fed["ctc"]["child_age_under"] and d["ssn_valid"]:
                ctc_kids.append(d)
            else:
                others.append(d)
        return ctc_kids, others

    def education(self) -> None:
        """Form 8863. Sets 8863 line 8 (refundable AOTC) and line 19 (nonrefundable credits)."""
        r, f = self.r, self.f
        e = self.fed["education"]
        if not f["f1098t"]:
            return
        if self.status == "mfs":
            r.flag("info", "edu_mfs", "Education credits are not allowed when married filing separately.", self.cite("education"))
            return
        if f["taxpayer"]["can_be_claimed"]:
            r.flag("info", "edu_dependent", "A person who can be claimed as a dependent cannot claim education credits; the person who claims them can.", self.cite("education"))
            return
        aotc_total, llc_expenses = 0, 0
        for i, t in enumerate(f["f1098t"]):
            p = f"f8863_s{i + 1}."
            qualified = D(t.get("box1", 0)) + D(t.get("course_materials", 0)) - D(t.get("box5", 0))
            if qualified < 0:
                r.flag("review", "taxable_scholarship", f"Scholarships exceed qualified expenses for {t['student']}; the excess may be taxable income. A person must decide how to allocate it.", "Pub 970 chapter 1; i8863 Adjusted Qualified Education Expenses")
                qualified = Decimal(0)
            aotc_ok = (t.get("half_time", True) and not t.get("graduate", False) and not t.get("completed_four_years", False)
                       and int(t.get("aotc_years_claimed", 0)) < e["aotc_max_years"] and not t.get("felony_drug", False))
            if aotc_ok:
                l27 = min(whole(qualified), e["aotc_first"] + e["aotc_second"])
                r.set(p + "27", l27)
                l28 = max(l27 - e["aotc_first"], 0)
                r.set(p + "28", l28)
                l29 = whole(D(l28) * D(e["aotc_second_rate"]))
                r.set(p + "29", l29)
                l30 = e["aotc_first"] + l29 if l28 > 0 else l27
                r.set(p + "30", l30, self.cite("education"))
                aotc_total += l30
            else:
                r.set(p + "31", whole(qualified), self.cite("education"))
                llc_expenses += whole(qualified)
        magi = r.get("f1040.11b")
        top, rng = e["phase_top"][self.status], e["phase_range"][self.status]

        def phase(amount):
            room = top - magi
            if room <= 0:
                return 0, Decimal(0)
            ratio = Decimal(1) if room >= rng else ratio3(room, rng)
            return amount, ratio

        l1 = aotc_total
        r.set("f8863.1", l1)
        _, ratio = phase(l1)
        r.set("f8863.2", top)
        r.set("f8863.3", magi)
        r.set("f8863.4", max(top - magi, 0))
        r.set("f8863.5", rng)
        r.set("f8863.6_x1000", int(ratio * 1000))
        l7 = whole(D(l1) * ratio)
        r.set("f8863.7", l7)
        tp_age = age_at_year_end(f["taxpayer"]["dob"], self.year)
        if tp_age < 24 and l7 > 0:
            r.flag("review", "aotc_under24", "The filer is under 24; if the Form 8863 line 7 conditions apply, none of the AOTC is refundable. Confirm age, support and parents.", "i8863 Line 7")
        l8 = whole(D(l7) * D(e["aotc_refundable_rate"]))
        r.set("f8863.8", l8, self.cite("education"))
        r.set("f8863.9", l7 - l8)
        r.set("f8863.10", llc_expenses)
        l11 = min(llc_expenses, e["llc_max_expenses"])
        r.set("f8863.11", l11)
        l12 = whole(D(l11) * D(e["llc_rate"]))
        r.set("f8863.12", l12)
        _, ratio2 = phase(l12)
        l18 = whole(D(l12) * ratio2)
        r.set("f8863.18", l18)
        # Credit Limit Worksheet (i8863): limited by tax on Form 1040 line 18.
        cl3 = l18 + r.get("f8863.9")
        cl6 = r.get("f1040.18")
        l19 = min(cl3, cl6)
        r.set("f8863.19", l19, "i8863 Credit Limit Worksheet: smaller of lines 3 and 6")
        r.set("s3.3", l19, "Schedule 3 line 3: education credits (Form 8863 line 19)")
        r.set("f1040.29", l8, "Form 1040 line 29: American opportunity credit (Form 8863 line 8)")

    def ctc(self) -> None:
        r = self.r
        c = self.fed["ctc"]
        kids, others = self.dependents()
        if not kids and not others:
            r.set("f1040.19", 0)
            return
        r.set("s8812.1", r.get("f1040.11b"))
        r.set("s8812.3", r.get("f1040.11b"))
        r.set("s8812.4", len(kids))
        r.set("s8812.5", len(kids) * c["per_child"], self.cite("ctc"))
        r.set("s8812.6", len(others))
        r.set("s8812.7", len(others) * c["per_other"])
        l8 = r.get("s8812.5") + r.get("s8812.7")
        r.set("s8812.8", l8)
        r.set("s8812.9", c["phase_start"][self.status])
        l10 = ceil_to(max(r.get("s8812.3") - r.get("s8812.9"), 0), 1000)
        r.set("s8812.10", l10)
        l11 = whole(D(l10) * D(c["phase_rate"]))
        r.set("s8812.11", l11)
        l12 = max(l8 - l11, 0)
        r.set("s8812.12", l12)
        if l12 == 0:
            r.set("f1040.19", 0)
            return
        # Credit Limit Worksheet A.
        r.set("clwa.1", r.get("f1040.18"))
        r.set("clwa.2", r.get("s3.3"))
        r.set("clwa.3", max(r.get("clwa.1") - r.get("clwa.2"), 0))
        r.set("clwa.4", 0)
        r.set("clwa.5", r.get("clwa.3"))
        r.set("s8812.13", r.get("clwa.5"))
        l14 = min(l12, r.get("s8812.13"))
        r.set("s8812.14", l14, self.cite("ctc"))
        r.set("f1040.19", l14, "Form 1040 line 19: Schedule 8812 line 14")
        self._actc_inputs = (kids, l12, l14)

    def actc(self) -> None:
        """Schedule 8812 Part II-A and II-B. Runs after the EIC because line 24 uses it."""
        r, f = self.r, self.f
        c = self.fed["ctc"]
        if not hasattr(self, "_actc_inputs"):
            return
        kids, l12, l14 = self._actc_inputs
        l16a = l12 - l14
        r.set("s8812.16a", l16a)
        if l16a <= 0 or not kids:
            return
        l16b = len(kids) * c["actc_per_child"]
        r.set("s8812.16b", l16b)
        l17 = min(l16a, l16b)
        r.set("s8812.17", l17)
        earned = self.earned_income()
        r.set("eiw.1a", r.get("f1040.1z"))
        se_net = r.get("sse_tp.3") + r.get("sse_sp.3") - r.get("s1.15")
        r.set("eiw.2b", se_net)
        r.set("eiw.3", earned)
        r.set("eiw.5", 0)
        r.set("eiw.7", earned)
        r.set("s8812.18a", earned)
        l19 = max(earned - c["actc_floor"], 0)
        r.set("s8812.19", l19)
        l20 = whole(D(l19) * D(c["actc_rate"]))
        r.set("s8812.20", l20)
        if len(kids) < 3 or l20 >= l17:
            l27 = min(l17, l20)
        else:
            l21 = whole(sum(D(w.get("box4", 0)) + D(w.get("box6", 0)) for w in f["w2"]))
            r.set("s8812.21", l21)
            r.set("s8812.22", r.get("s1.15"))
            l23 = l21 + r.get("s1.15")
            r.set("s8812.23", l23)
            l24 = r.get("f1040.27a") + r.get("s3.11")
            r.set("s8812.24", l24)
            l25 = max(l23 - l24, 0)
            r.set("s8812.25", l25)
            l26 = max(l20, l25)
            r.set("s8812.26", l26)
            l27 = min(l17, l26)
        r.set("s8812.27", l27, self.cite("ctc"))
        r.set("f1040.28", l27, "Form 1040 line 28: additional child tax credit (Schedule 8812 line 27)")

    def eic(self) -> None:
        r, f = self.r, self.f
        e = self.fed["eic"]
        mfj = self.status == "mfj"
        if self.status == "mfs":
            r.flag("review", "eic_mfs", "A married person filing separately can take the EIC only if separated under the 2025 rules; not determined here.", "Pub 596 Rule 3")
            return
        if any(not f[w].get("ssn_valid", True) for w in self.people):
            return
        if f["taxpayer"]["can_be_claimed"]:
            return
        inv = r.get("f1040.2a") + r.get("f1040.2b") + r.get("f1040.3b") + r.get("f1040.7")
        if inv > e["investment_income_limit"]:
            r.flag("info", "eic_investment_income", f"Investment income ${inv} is over ${e['investment_income_limit']}, so no EIC.", self.cite("eic"))
            return
        kids = []
        for d in f["dependents"]:
            age = age_at_year_end(d["dob"], self.year)
            young = age < e["child_age_under"] or (d["full_time_student"] and age < e["student_age_under"]) or d["disabled"]
            if d["kind"] == "qualifying_child" and d["months_lived"] > 6 and young and d["ssn_valid"]:
                kids.append(d)
        n = min(len(kids), 3)
        if n == 0:
            ages = [age_day_before_rule(f[w]["dob"], self.year) for w in self.people]
            if not any(e["no_child_age_min"] <= a <= e["no_child_age_max"] for a in ages):
                return
            if not f.get("main_home_us", True):
                return
        earned = self.earned_income()
        agi = r.get("f1040.11b")
        if earned <= 0:
            return
        l2 = tables.eic_table(earned, n, mfj, e)
        start = (e["phase_start_mfj"] if mfj else e["phase_start"])[n]
        if agi == earned or agi < start:
            credit = l2
        else:
            credit = min(l2, tables.eic_table(agi, n, mfj, e))
        r.set("eic.earned", earned)
        r.set("eic.kids", n)
        if credit:
            r.set("f1040.27a", credit, self.cite("eic"))
            r.flag("info", "due_diligence_eic", "EIC claimed: a preparer must complete Form 8867 due diligence (qualifying child residency and relationship documents).", "Treas. Reg. 1.6695-2; Form 8867")

    def excess_ss(self) -> None:
        r, f = self.r, self.f
        for o in self.people:
            ws = _of(f["w2"], o)
            employers = {w.get("employer", str(i)) for i, w in enumerate(ws)}
            withheld = sum(D(w.get("box4", 0)) for w in ws)
            if len(employers) > 1 and withheld > D(self.fed["excess_ss"]["max_withheld"]):
                r.set("s3.11", r.get("s3.11") + whole(withheld - D(self.fed["excess_ss"]["max_withheld"])), self.cite("excess_ss"))

    # ------------------------------------------------------------------ totals
    def totals(self) -> None:
        r, f = self.r, self.f
        r.set("s3.8", r.get("s3.3"), "Schedule 3 line 8: total nonrefundable credits")
        r.set("f1040.20", r.get("s3.8"))
        r.set("f1040.21", r.get("f1040.19") + r.get("f1040.20"))
        r.set("f1040.22", max(r.get("f1040.18") - r.get("f1040.21"), 0))
        r.set("s2.21", r.get("s2.4"), "Schedule 2 line 21: total other taxes")
        r.set("f1040.23", r.get("s2.21"))
        r.set("f1040.24", r.get("f1040.22") + r.get("f1040.23"), "Form 1040 line 24: total tax")
        r.set("f1040.25a", whole(_sum(f["w2"], "box2")), "i1040 Line 25a: W-2 box 2")
        other_wh = _sum(f["f1099int"], "box4") + _sum(f["f1099div"], "box4") + _sum(f["f1099nec"], "box4") + _sum(f["f1099g"], "box4")
        r.set("f1040.25b", whole(other_wh), "i1040 Line 25b: Form 1099 federal withholding")
        r.set("f1040.25c", 0)
        r.set("f1040.25d", r.get("f1040.25a") + r.get("f1040.25b") + r.get("f1040.25c"))
        pay = f["payments"]
        r.set("f1040.26", whole(D(pay.get("federal_estimated", 0)) + D(pay.get("federal_prior_overpayment", 0))), "i1040 Line 26: 2025 estimated payments and amount applied from 2024")
        r.set("s3.15", r.get("s3.11"), "Schedule 3 line 15: other payments and refundable credits")
        r.set("f1040.31", r.get("s3.15"))
        r.set("f1040.32", sum(r.get(k) for k in ("f1040.27a", "f1040.28", "f1040.29", "f1040.31")), "Form 1040 line 32: total other payments and refundable credits")
        r.set("f1040.33", r.get("f1040.25d") + r.get("f1040.26") + r.get("f1040.32"), "Form 1040 line 33: total payments")
        diff = r.get("f1040.33") - r.get("f1040.24")
        if diff > 0:
            r.set("f1040.34", diff, "Form 1040 line 34: overpaid")
            r.set("f1040.35a", diff)
            r.set("f1040.37", 0)
        else:
            r.set("f1040.34", 0)
            r.set("f1040.35a", 0)
            r.set("f1040.37", -diff, "Form 1040 line 37: amount you owe")
        self.final_screens()

    def final_screens(self) -> None:
        r, f, s = self.r, self.f, self.fed["screens"]
        wages = _sum(f["w2"], "box5") + r.get("sse_tp.6") + r.get("sse_sp.6")
        if wages > s["addl_medicare"][self.status]:
            r.flag("refuse", "form_8959", "Wages and self-employment income are over the Additional Medicare Tax threshold; Form 8959 is needed.", self.cite("screens"))
        inv = r.get("f1040.2b") + r.get("f1040.3b") + r.get("f1040.7")
        if inv > 0 and r.get("f1040.11b") > s["niit"][self.status]:
            r.flag("refuse", "form_8960", "Modified AGI is over the Net Investment Income Tax threshold; Form 8960 is needed.", self.cite("screens"))
        amt_income = r.get("f1040.15") + (r.get("sa.7") if "sa.7" in r.lines else 0)
        if amt_income > s["amt_exemption"][self.status]:
            r.flag("review", "amt_screen", "Income is above the AMT exemption; complete the Form 6251 worksheet to confirm no AMT.", self.cite("screens"))
        if r.get("f1040.37") > 1000 and not f["payments"].get("federal_estimated"):
            r.flag("review", "penalty_2210", "More than $1,000 is owed with no estimated payments; an underpayment penalty (Form 2210) may apply.", "i1040 Line 38; Form 2210")
        if r.get("f1040.19") or r.get("f1040.28"):
            r.flag("info", "due_diligence_ctc", "Child tax credit claimed: Form 8867 due diligence applies to paid preparers (relationship, residency, SSN).", "Treas. Reg. 1.6695-2; Form 8867")
        if r.get("f1040.29") or r.get("s3.3"):
            r.flag("info", "due_diligence_aotc", "Education credit claimed: keep Form 1098-T and receipts; Form 8867 covers the AOTC.", "Treas. Reg. 1.6695-2; i8863")
        if self.status == "hoh":
            r.flag("info", "due_diligence_hoh", "Head of household: confirm the qualifying person and that the filer paid over half the cost of keeping up the home.", "Pub 501; Form 8867 Part IV")

    def run(self) -> None:
        self.screens()
        self.income()
        self.schedule_se()
        self.adjustments()
        self.deductions()
        self.tax()
        self.education()
        self.ctc()
        self.excess_ss()
        self.eic()
        self.actc()
        self.totals()
