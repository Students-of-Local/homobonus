"""Pennsylvania local earned income tax (DCED uniform return CLGS-32-1) and a Local Services Tax
check, for a resident of a municipality in the saved DCED register.

Each spouse files their own column on CLGS-32-1, so every line is kept per person:
`eit_tp.<line>` and `eit_sp.<line>`, plus `eit.<line>` for the household total.
"""

from __future__ import annotations

from decimal import Decimal

from erastus.core.money import D, whole

from .ret import Return


def _rate(pct: str) -> Decimal:
    return D(pct or 0) / 100


class Local:
    def __init__(self, facts: dict, yd, ret: Return, people: list[str], pa_comp):
        self.f = facts
        self.yd = yd
        self.r = ret
        self.people = people
        self.pa_comp = pa_comp

    def cite(self, table: str) -> str:
        return self.yd.cite("local", table)

    def home(self) -> dict | None:
        name = self.f["local"]["municipality"].upper()
        known = self.yd.local["municipality"].get(name)
        if known:
            return {"name": name, "rate": D(known["resident_rate_total"]), "collector": known["collector"], "psd": known["psd_code"],
                    "lst_m": known["lst_municipal"], "lst_s": known["lst_school"], "lie_m": known["lst_municipal_low_income_exemption"],
                    "lie_s": known["lst_school_low_income_exemption"], "nonres": D(known["nonresident_rate"]), "checked": True}
        row = self.yd.register.get(name)
        if not row:
            return None
        return {"name": name, "rate": _rate(row["total_resident_eit"]), "collector": row["eit_collector"], "psd": row["psd_code"],
                "lst_m": int(D(row["municipal_lst"] or 0)), "lst_s": int(D(row["school_district_lst"] or 0)),
                "lie_m": int(D(row["municipal_lst_lie"] or 0)), "lie_s": int(D(row["school_district_lst_lie"] or 0)),
                "nonres": _rate(row["municipal_nonresident_eit"]), "checked": False}

    def run(self) -> None:
        r, f = self.r, self.f
        home = self.home()
        if home is None:
            r.flag("refuse", "local_unknown_municipality", f"{f['local']['municipality']} is not in the saved Erie County DCED register; the local return needs the rate and collector for that place.", "DCED Municipal Statistics, EIT/PIT/LST register (Erie County)")
            return
        if not home["checked"]:
            r.flag("review", "local_rate_2026_register", f"The {home['name']} rate comes from the 2026 DCED register. Confirm it also applied for all of 2025.", "DCED Municipal Statistics, EIT/PIT/LST register (Erie County)")
        r.notes["local.collector"] = home["collector"]
        r.notes["local.psd"] = home["psd"]
        r.notes["local.form"] = self.yd.local["return"]["form"]
        r.notes["local.due"] = self.yd.local["return"]["due"]
        totals: dict[str, int] = {}
        for o in self.people:
            p = "eit_tp." if o == "taxpayer" else "eit_sp."
            l1 = self.pa_comp(o)
            l2 = whole(f["pa"].get(f"ue_expenses_{o}", 0))
            l3 = 0
            l4 = max(l1 - l2 + l3, 0)
            profits = [r.get(f"sc{i + 1}.31") for i, b in enumerate(f["businesses"]) if b["owner"] == o]
            l5 = sum(x for x in profits if x > 0)
            l6 = -sum(x for x in profits if x < 0)
            l7 = max(l5 - l6, 0)
            l8 = l4 + l7
            l9 = whole(D(l8) * home["rate"])
            l10 = Decimal(0)
            for w in f["w2"]:
                if w["owner"] != o:
                    continue
                wh = D(w.get("box19", 0))
                work = (w.get("work_municipality") or home["name"]).upper()
                row = self.yd.register.get(work)
                if row and _rate(row["municipal_nonresident_eit"]) > home["rate"]:
                    cap = D(w.get("box18", 0)) * home["rate"]
                    if wh > cap:
                        r.flag("review", "eit_withholding_capped", f"{work} taxes nonresidents above the {home['name']} resident rate, so only ${whole(cap)} of the withheld tax counts on Line 10.", "CLGS-32-1 instructions Line 10 and worksheet")
                        wh = cap
                l10 += wh
            l10 = whole(l10)
            l11 = whole(f["payments"].get(f"local_estimated_{o}", 0))
            l13 = l10 + l11
            vals = {"1": l1, "2": l2, "3": l3, "4": l4, "5": l5, "6": l6, "7": l7, "8": l8, "9": l9, "10": l10, "11": l11, "12": 0, "13": l13}
            if l13 - l9 > self.yd.local["return"]["refund_minimum"]:
                vals["14"] = l13 - l9
            vals["16"] = max(l9 - l13, 0)
            for k, v in vals.items():
                r.set(p + k, v)
                totals[k] = totals.get(k, 0) + v
            r.cites[p + "9"] = f"{self.cite('return')}; rate {home['rate'] * 100}% for {home['name']}"
            if l6 and l4:
                r.flag("info", "eit_loss_not_offset", "A business loss does not reduce wages on the local return.", self.cite("return"))
            if l8 and not any(w.get("box19") for w in f["w2"] if w["owner"] == o) and l7:
                r.flag("review", "eit_estimates", "Self-employment income with no local withholding: quarterly local estimates (CLGS-32) are expected.", "CLGS-32-1 instructions Line 11")
            self.lst(o, l8, home)
        for k, v in totals.items():
            r.set("eit." + k, v)

    def lst(self, owner: str, earned: int, home: dict) -> None:
        """LST is levied by the place of work. The engine assumes all of the person's earned
        income came from one confirmed municipality across W-2 and business records."""
        r, f = self.r, self.f
        ws = [w for w in f["w2"] if w["owner"] == owner]
        withheld = whole(sum(D(w.get("lst_withheld", 0)) for w in ws))
        if not ws and earned == 0:
            return
        sources = ws or [b for b in f["businesses"] if b["owner"] == owner]
        work = sources[0]["work_municipality"]
        if work == home["name"]:
            lm, ls, liem, lies = home["lst_m"], home["lst_s"], home["lie_m"], home["lie_s"]
        else:
            row = self.yd.register.get(work)
            if not row:
                r.flag("review", "lst_unknown_work_place", f"Work place {work} is not in the saved register, so the LST was not checked.", self.cite("lst"))
                return
            lm, ls = int(D(row["municipal_lst"] or 0)), int(D(row["school_district_lst"] or 0))
            liem, lies = int(D(row["municipal_lst_lie"] or 0)), int(D(row["school_district_lst_lie"] or 0))
        owed = (lm if earned >= liem else 0) + (ls if earned >= lies else 0)
        owed = min(owed, self.yd.local["lst"]["annual_cap"])
        key = "lst_tp." if owner == "taxpayer" else "lst_sp."
        r.set(key + "withheld", withheld)
        r.set(key + "owed", owed, self.cite("lst"))
        r.set("lst.owed", r.get("lst.owed") + owed)
        if len({(w.get("work_municipality") or home["name"]).upper() for w in ws}) > 1:
            r.flag("review", "lst_multiple_work_places", "More than one work place: the LST low-income test applies per municipality and the $52 limit applies across employers.", self.cite("lst"))
        if withheld > owed:
            refund = withheld - owed
            r.set(key + "refund_claim", refund)
            r.flag("review", "lst_refund", f"The {owner} had ${withheld} of LST withheld but owes ${owed} under the {work} low-income exemption. File an LST refund application with the work municipality's collector (not on the EIT return) for ${refund}.", self.cite("lst"))
        elif withheld < owed:
            r.flag("info", "lst_short", f"LST withheld (${withheld}) is less than the ${owed} levied by {work}; the collector may bill the difference.", self.cite("lst"))
