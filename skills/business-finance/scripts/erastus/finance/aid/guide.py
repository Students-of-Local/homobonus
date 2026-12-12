"""College aid guidance: PA State Grant facts, FAFSA checklist and dates, scholarship search terms,
and the FTC scam warning signs. Rule numbers refer to docs/SPEC-aid.md.
"""

from __future__ import annotations

import re

from .sai import cite, data, source

NO_SUBMIT = "This tool prepares and explains. The person applies; no tool here sends or submits anything."


def pa_grant(award_year: str, first_time: bool, program_type: str, pa_resident_12_months: bool | None,
             diploma: bool | None) -> dict:
    """Rule 40: PA State Grant requirements, deadline and published maximum. The award formula is not public."""
    c = data("college")
    g, f = c["pa_grant"], c["fafsa"][award_year]
    aug = first_time and program_type in g["aug1_programs"]
    deadline = f["pa_deadline_aug1"] if aug else f["pa_deadline_may1"]
    checks = [
        {"requirement": g["residency"], "met": pa_resident_12_months},
        {"requirement": g["diploma"], "met": diploma},
        {"requirement": g["progress"], "met": None},
        {"requirement": "File the FAFSA by the PA State Grant deadline.", "met": None},
    ]
    if first_time:
        checks.append({"requirement": g["grantus"], "met": None})
    mx = g["max"][award_year]
    flags = [{"level": "review", "message": g["formula"] + " Only PHEAA can say what the award will be.", "cite": cite(g["src"], g["at"])}]
    if mx.get("unverified"):
        maximum = None
        flags.append({"level": "review", "message": f"No {award_year} maximum PA State Grant was found in an official source.", "cite": cite(mx["src"], mx["at"])})
    else:
        maximum = mx["amount"]
    return {"award_year": award_year, "deadline": deadline, "deadline_rule": g["pa_deadline_text"],
            "deadline_cite": cite(f["src"], f["at"]), "requirements": checks, "published_maximum": maximum,
            "maximum_cite": cite(mx["src"], mx["at"]), "flags": flags, "apply": source("pheaa_grant"), "say": NO_SUBMIT}


def checklist(award_year: str, today: str) -> dict:
    """Rule 41: FAFSA steps, documents and confirmed dates. Dates come only from the data file."""
    f = data("college")["fafsa"][award_year]
    y = data("sai")["year"][award_year]
    flags = []
    dates = [
        {"what": "FAFSA opens", "date": f["opens"], "cite": cite(f["src"], f["at"])},
        {"what": "Federal FAFSA deadline (must be received)", "date": f["federal_deadline"], "cite": cite(f["src"], f["at"])},
        {"what": "PA State Grant deadline: first-time students at community colleges, open-admission, business/trade/technical, hospital nursing or two-year nontransferable programs",
         "date": f["pa_deadline_aug1"], "cite": cite(f["src"], f["at"])},
        {"what": "PA State Grant deadline: all other applicants", "date": f["pa_deadline_may1"], "cite": cite(f["src"], f["at"])},
    ]
    if f.get("corrections_deadline"):
        dates.append({"what": "Last day for FAFSA corrections", "date": f["corrections_deadline"], "cite": cite(f["corrections_src"], "91 FR 37096-37100, deadline table")})
    else:
        flags.append({"level": "review", "message": f"The {award_year} corrections deadline is not published yet in a source read.", "cite": cite(f["src"], f["at"])})
    if f.get("opens_note"):
        dates[0]["note"] = f["opens_note"]
        dates[0]["note_cite"] = cite(f["opens_note_src"], "Sept. 23, 2026 update")
    for d in dates:
        d["passed"] = d["date"] < today
    steps = [
        "Each person who must give information (student, and parents or spouse if asked) creates their own StudentAid.gov account (FSA ID). Never share it.",
        f"Gather {y['tax_year']} federal tax returns or tax facts for every contributor, plus records of untaxed income.",
        "Gather current balances: cash, savings and checking; net worth of investments (not the home you live in or retirement accounts); and businesses or farms.",
        "Each contributor gives consent and approval to get federal tax information from the IRS. The FAFSA says this consent is required for eligibility.",
        "List the colleges to receive the FAFSA. The FAFSA says most of its information, including the list of colleges, is sent to the state grant agency (PHEAA in Pennsylvania).",
        "The person fills out the FAFSA at studentaid.gov. It is free. Do not pay anyone to do it.",
        "First-time PA State Grant applicants complete the PA State Grant Form in GrantUs.",
        "Read the FAFSA Submission Summary when it arrives and fix mistakes before the corrections deadline.",
        "Answer every request from the school's financial aid office (verification documents).",
    ]
    return {"award_year": award_year, "tax_year": y["tax_year"], "dates": dates, "steps": steps,
            "links": [source("fsa_id"), source("fafsa_online"), source("pheaa_grant")],
            "cites": [cite(f["src"], "consent and approval to retrieve federal tax information"), cite("ftc_scholarship", "FSA ID and the free FAFSA")],
            "flags": flags, "say": NO_SUBMIT}


TRAITS = {
    "first_generation": "first-generation college student",
    "veteran": "veteran or military family",
    "single_parent": "single parent student",
    "adult_learner": "adult learner returning to school",
    "disability": "students with disabilities",
    "foster_care": "foster care youth",
    "community_service": "community service volunteer",
    "work_part_time": "working student",
}


def search_terms(profile: dict) -> dict:
    """Rule 42: turn a profile into search phrases and a checklist. It never names a scholarship or an amount."""
    terms = []
    field = (profile.get("field_of_study") or "").strip()
    level = (profile.get("level") or "").strip()
    county = (profile.get("county") or "").strip()
    state = (profile.get("state") or "Pennsylvania").strip()
    school = (profile.get("school") or "").strip()
    if field:
        terms.append(f"{field} scholarship {level}".strip())
        terms.append(f"{field} scholarship {state}")
    if county:
        terms.append(f"{county} County {state} community foundation scholarship")
        terms.append(f"{county} County scholarship high school seniors" if level in ("", "undergraduate") else f"{county} County scholarship {level}")
    if school:
        terms.append(f"{school} financial aid office scholarships")
    for t in profile.get("traits") or []:
        if t in TRAITS:
            terms.append(f"{TRAITS[t]} scholarship {state}")
    for org in profile.get("affiliations") or []:
        org = str(org).strip()
        if org:
            terms.append(f"{org} scholarship")
    if profile.get("employer"):
        terms.append(f"{profile['employer']} employee dependent scholarship")
    terms.append(f"{state} state grant")
    seen, uniq = set(), []
    for t in terms:
        k = " ".join(t.split()).lower()
        if k not in seen:
            seen.add(k)
            uniq.append(" ".join(t.split()))
    checklist = [
        "Ask the school's financial aid office for its scholarship list and deadlines.",
        "Search the Scholarship Finder and studentaid.gov with the terms above.",
        "Ask employers, unions, churches and clubs your family belongs to.",
        "Keep a list: name, sponsor, deadline, what it asks for, and where you found it.",
        "Never pay to apply or to get a list. Run anything odd through aid_scam_check.",
        "Write down every deadline and apply early.",
    ]
    pointers = []
    for p in data("college")["scholarship_pointers"]:
        s = source(p["src"])
        entry = {"title": s["title"], "url": s["url"], "what": p["what"]}
        if p.get("unverified"):
            entry["unverified"] = True
            entry["note"] = p["note"]
        pointers.append(entry)
    return {"search_terms": uniq, "checklist": checklist, "pointers": pointers,
            "say": "These are search phrases, not scholarships. Only list scholarships the person finds from a real sponsor."}


def scam_check(text: str) -> dict:
    """Rule 43: match a message or offer against the FTC warning signs. Matching is by whole words."""
    c = data("college")
    low = " " + " ".join((text or "").lower().split()) + " "
    matched, signs = [], []
    for s in c["scam_signs"]:
        entry = {"id": s["id"], "quote": s["quote"], "cite": cite(s["src"], "warning signs"), "url": source(s["src"])["url"]}
        if s.get("context"):
            entry["context"] = s["context"]
        if s.get("edited"):
            entry["edited"] = "A dash in the original was replaced with a comma."
        hits = [w for w in s["words"] if re.search(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", low)]
        if hits:
            matched.append({**entry, "words_found": hits})
        signs.append(entry)
    r = c["scam_report"]
    verdict = ("warning_signs_found" if matched else "no_listed_signs_found")
    msg = ("This matches FTC scam warning signs. Do not pay, do not share account numbers or your FSA ID, and check with the school's financial aid office."
           if matched else "No listed warning sign was found in this text. That does not prove it is safe; check with the school's financial aid office.")
    return {"verdict": verdict, "message": msg, "matched": matched, "all_signs": signs,
            "report": {"text": r["text"], "url": source(r["src"])["url"]},
            "fafsa_is_free": {"text": r["fafsa_free"], "edited": "A dash in the original was replaced with a comma.", "cite": cite(r["fafsa_free_src"], "FAFSA")}}
