"""PA-40 for tax year 2025, with Schedule O deductions and Schedule SP tax forgiveness.

Pennsylvania taxes eight classes of income separately. A loss in one class never offsets
another class, and on a joint return one spouse's loss never offsets the other spouse's income
in the same class (PA-40 instructions, Line 9 and "Married Taxpayers"). So each class is computed
per spouse and only positive amounts are added on Line 9.
"""

from __future__ import annotations

from decimal import Decimal

from erastus.core.money import D, whole

from .ret import Return

PA_DEFERRAL_CODES = ("D", "E", "F", "G", "S")


class PA:
    def __init__(self, facts: dict, yd, ret: Return, people: list[str]):
        self.f = facts
        self.yd = yd
        self.pa = yd.pa
        self.r = ret
        self.people = people

    def cite(self, table: str) -> str:
        return self.yd.cite("pa", table)

    def compensation(self, owner: str) -> int:
        total = Decimal(0)
        for w in self.f["w2"]:
            if w.get("owner", "taxpayer") != owner:
                continue
            if D(w.get("box16", 0)) > 0:
                total += D(w["box16"])
            else:
                total += D(w.get("box1", 0)) + sum(D(c["amount"]) for c in w.get("box12", []) if c["code"].upper() in PA_DEFERRAL_CODES)
                if any(c["code"].upper() in PA_DEFERRAL_CODES for c in w.get("box12", [])):
                    self.r.flag("info", "pa_deferrals_added", "W-2 box 16 was blank, so 401(k)/403(b)/457 deferrals from box 12 were added back for PA.", self.cite("compensation"))
        return whole(total)

    def run(self) -> None:
        r, f = self.r, self.f
        pa = f["pa"]
        per = {}
        for o in self.people:
            comp = self.compensation(o)
            ue = whole(pa.get(f"ue_expenses_{o}", 0))
            interest = whole(sum(D(i.get("box1", 0)) for i in f["f1099int"] if i["owner"] == o))
            divs = whole(sum(D(d.get("box1a", 0)) + D(d.get("box2a", 0)) for d in f["f1099div"] if d["owner"] == o))
            biz = sum(r.get(f"sc{i + 1}.31") for i, b in enumerate(f["businesses"]) if b["owner"] == o)
            per[o] = {"1a": comp, "1b": ue, "1c": max(comp - ue, 0), "2": interest, "3": divs, "4": biz}
        if pa.get("out_of_state_muni_interest"):
            per["taxpayer"]["2"] += whole(pa["out_of_state_muni_interest"])
        for line in ("1a", "1b", "1c", "2", "3", "4"):
            r.set(f"pa40.{line}", sum(p[line] for p in per.values()))
        r.cites["pa40.1a"] = self.cite("compensation")
        r.cites["pa40.3"] = "PA-40 instructions Line 3: report capital gains distributions (1099-DIV box 2a) as dividends"
        if any(i.get("box3") for i in f["f1099int"]):
            r.flag("info", "pa_us_interest", "Interest on U.S. obligations (1099-INT box 3) is exempt from PA tax and left off Line 2; it counts as eligibility income on Schedule SP.", "PA Schedule A line 7; PA-40 instructions Line 2")
        if f["businesses"]:
            r.flag("review", "pa_schedule_c", "PA Line 4 uses the federal Schedule C net profit. PA Schedule C can differ (for example depreciation and the home office); a person should confirm.", "PA-40 instructions Line 4")
        line9 = sum(max(p[k], 0) for p in per.values() for k in ("1c", "2", "3", "4"))
        r.set("pa40.9", line9, self.cite("classes"))
        self.schedule_o(per)
        r.set("pa40.11", max(line9 - r.get("pa40.10"), 0), "PA-40 Line 11: Line 9 minus Line 10")
        r.set("pa40.12", whole(D(r.get("pa40.11")) * D(self.pa["rate"]["value"])), self.cite("rate"))
        r.set("pa40.13", whole(sum(D(w.get("box17", 0)) for w in f["w2"])), "PA-40 instructions Line 13: W-2 box 17 PA withholding")
        pay = f["payments"]
        r.set("pa40.14", whole(pay.get("pa_prior_credit", 0)))
        r.set("pa40.15", whole(pay.get("pa_estimated", 0)))
        r.set("pa40.16", whole(pay.get("pa_extension", 0)))
        r.set("pa40.17", 0)
        r.set("pa40.18", sum(r.get(f"pa40.{n}") for n in (14, 15, 16, 17)), "PA-40 Line 18: add Lines 14-17")
        self.schedule_sp(per)
        r.set("pa40.22", 0)
        r.set("pa40.23", 0)
        r.set("pa40.24", sum(r.get(f"pa40.{n}") for n in (13, 18, 21, 22, 23)), "PA-40 Line 24: add Lines 13, 18, 21, 22 and 23")
        r.set("pa40.25", whole(pa.get("use_tax", 0)), "PA-40 Line 25: use tax on untaxed out-of-state purchases")
        owed = r.get("pa40.12") + r.get("pa40.25") - r.get("pa40.24")
        if owed > 0:
            r.set("pa40.26", owed, "PA-40 Line 26: tax due")
            r.set("pa40.28", owed)
            r.set("pa40.29", 0)
        else:
            r.set("pa40.26", 0)
            r.set("pa40.28", 0)
            r.set("pa40.29", -owed, "PA-40 Line 29: overpayment")
            r.set("pa40.30", -owed)
        self.wptc()
        if not pa.get("use_tax"):
            r.flag("info", "pa_use_tax", "Ask about untaxed online or out-of-state purchases; PA use tax goes on Line 25.", "PA-40 instructions Line 25")

    def wptc(self) -> None:
        """Working Pennsylvanians Tax Credit: 10 percent of the federal EIC, at most $805,
        refundable. The department computes it from the federal return; the 2025 PA-40 has no
        line for it, so it is reported beside the return, not on Line 24."""
        eic = self.r.get("f1040.27a")
        if eic <= 0:
            return
        w = self.pa["wptc"]
        self.r.set("pa.wptc_estimate", min(whole(D(eic) * D(w["rate"])), w["max"]), self.cite("wptc"))
        self.r.flag("review", "pa_wptc", f"Working Pennsylvanians Tax Credit estimate ${self.r.get('pa.wptc_estimate')}: PA Revenue computes it from the federal EIC when the federal Form 1040 accompanies the PA-40. It is not on a PA-40 line, so confirm with myPATH or the department's calculator.", self.cite("wptc"))

    def schedule_o(self, per: dict) -> None:
        """PA Schedule O, Line 10: 529 tuition (up to $19,000 per beneficiary per taxpayer for
        2025), ABLE, HSA, MSA and student loan interest (up to $2,500)."""
        r, pa = self.r, self.f["pa"]
        total = 0
        for o in self.people:
            own = 0
            per_child: dict[str, int] = {}
            for c in pa.get("contributions_529", []):
                if c.get("owner", "taxpayer") == o:
                    who = str(c.get("beneficiary", "beneficiary")).strip().lower()
                    per_child[who] = per_child.get(who, 0) + whole(c["amount"])
            for who, amt in per_child.items():
                if amt > 19000:
                    r.flag("info", "pa_529_cap", f"PA allows at most $19,000 per beneficiary per taxpayer for 2025 ({who}).", "PA-40 instructions Line 10, IRC Section 529 Qualified Tuition Program Contributions")
                own += min(amt, 19000)
            own += whole(pa.get(f"hsa_{o}", 0)) + whole(pa.get(f"able_{o}", 0))
            own += min(whole(pa.get(f"student_loan_interest_{o}", 0)), 2500)
            if o == "taxpayer":
                own += whole(pa.get("other_deductions", 0))
            line9_o = sum(max(per[o][k], 0) for k in ("1c", "2", "3", "4"))
            limited = min(own, line9_o)
            if limited < own:
                r.flag("info", "pa_line10_limit", f"PA Line 10 deductions for the {o} were limited to that person's own Line 9 income.", "PA-40 instructions Line 10 CAUTION")
            total += limited
        r.set("pa40.10", total, "PA-40 instructions Line 10 and PA Schedule O")

    def schedule_sp(self, per: dict) -> None:
        r, f = self.r, self.f
        fg = self.pa["forgiveness"]
        married = f["filing_status"] in ("mfj", "mfs")
        if f["filing_status"] == "mfs":
            r.flag("review", "pa_sp_mfs", "Married filing separately: Schedule SP still counts both spouses' eligibility income (Columns B and C); not computed here.", self.cite("forgiveness"))
            r.set("pa40.21", 0)
            return
        if f["taxpayer"]["can_be_claimed"]:
            r.flag("review", "pa_sp_dependent", "A dependent qualifies for tax forgiveness only if the parent who claims them qualifies; a person must check the parent's Schedule SP.", "PA Schedule SP Section I questions 1-2")
            r.set("pa40.21", 0)
            return
        nontax = whole(sum(D(i.get("box3", 0)) + D(i.get("box8", 0)) for i in f["f1099int"]) + sum(D(d.get("box12", 0)) for d in f["f1099div"]))
        other = whole(f["pa"].get("other_eligibility_income", 0))
        r.set("pasp.1", r.get("pa40.9"), "PA Schedule SP line 1: PA-40 Line 9")
        r.set("pasp.2", nontax, "PA Schedule SP line 2: nontaxable interest and dividends")
        r.set("pasp.10", other, "PA Schedule SP lines 3-10: other nontaxable income the person reports")
        ei = r.get("pasp.1") + nontax + other
        r.set("pasp.11", ei, "PA Schedule SP line 11: total eligibility income")
        r.set("pa40.20", ei)
        if any(D(g.get("box1", 0)) > 0 for g in f["f1099g"]):
            r.flag("review", "pa_sp_unemployment", "Unemployment compensation is not PA-taxable. Ask whether any cash support or other Schedule SP line 3-10 income applies.", "PA-40 instructions Schedule SP Section III")
        kids = len([d for d in f["dependents"] if d["kind"] == "qualifying_child"])
        pct = forgiveness_percent(ei, kids, married, fg)
        r.set("pasp.12", r.get("pa40.12"))
        r.set("pasp.14", r.get("pa40.12"))
        r.set("pasp.15_pct", pct, self.cite("forgiveness"))
        r.set("pasp.16", whole(D(r.get("pa40.12")) * D(pct) / 100), "PA Schedule SP line 16: line 14 times line 15")
        r.set("pa40.21", r.get("pasp.16"), "PA-40 Line 21: Schedule SP line 16")
        if kids:
            r.flag("info", "pa_sp_dependents", "Schedule SP dependents must be the same children claimed as dependents on the federal return.", "PA-40 instructions Schedule SP Section II")


def forgiveness_percent(eligibility_income: int, kids: int, married: bool, fg: dict) -> int:
    """Percent of tax forgiven (100, 90 ... 10, or 0) from the Eligibility Income Tables. Uses the
    printed rows for 0 to 9 children and the published rule (+$9,500 a child) beyond that."""
    rows = fg["table2" if married else "table1"]["rows"]
    if kids < len(rows):
        row = rows[kids]
    else:
        base = fg["base"]["married" if married else "unmarried"] + kids * fg["per_dependent"]
        row = [base + i * fg["step"] for i in range(fg["steps"])]
    for i, limit in enumerate(row):
        if eligibility_income <= limit:
            return 100 - 10 * i
    return 0
