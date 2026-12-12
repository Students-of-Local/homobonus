"""Tax tools for a model: one tool per source document, then compute and explain.

The model passes original documents into these tools. Code reads the boxes and computes each line. Each
add-tool validates its own arguments against facts.py and answers with what to do next, so a
small model can walk the interview one step at a time. There is no tool that files, submits or
transmits a return (SPEC case 13).
"""

from __future__ import annotations

import collections
import copy
import dataclasses
from decimal import Decimal
import re

from erastus.core.registry import Tool, boolean, integer, num, text

from . import extract as X
from . import facts as F
from .engine import compute

KEY_LINES = [
    "f1040.1z", "f1040.2b", "f1040.3b", "f1040.8", "f1040.9", "f1040.10", "f1040.11a", "f1040.12e",
    "f1040.13a", "f1040.13b", "f1040.15", "f1040.16", "f1040.19", "f1040.22", "f1040.23", "f1040.24",
    "f1040.25d", "f1040.27a", "f1040.28", "f1040.29", "f1040.33", "f1040.34", "f1040.37",
    "eit_tp.14", "eit_tp.16", "eit_sp.14", "eit_sp.16",
    "pa40.9", "pa40.11", "pa40.12", "pa40.21", "pa40.26", "pa40.29", "eit.8", "eit.9", "eit.14", "eit.16", "lst.owed",
]

# The intake questions a VITA preparer must ask (Form 13614-C) that change this return.
INTERVIEW = [
    ("filing_status", "Marital status on Dec 31, 2025, and who lived with you? (decides filing status)"),
    ("taxpayer.dob", "Your date of birth? (65+ and age tests)"),
    ("taxpayer.can_be_claimed", "Can anyone claim you as a dependent?"),
    ("eligibility", "Confirm taxpayer_ssn_valid=yes/no, main_home_us=yes/no and, if joint, spouse_ssn_valid=yes/no. Never send identifiers."),
    ("dependents", "Who lived with you, birth dates, relationship, months at home and whether each has a valid SSN? Omit all numbers identifying people."),
    ("documents", "Every W-2, 1099, 1098-T and other tax form you received?"),
    ("unsupported_documents", "Any Social Security, pension, stock sale, 1099-K, marketplace (1095-A), rental or K-1 forms?"),
    ("businesses", "Did you work for yourself, and what did it cost you (supplies, miles, phone)?"),
    ("deductions", "Mortgage interest, property tax, medical bills, gifts to charity, student loan interest?"),
    ("payments", "Estimated tax payments to the IRS, PA or the local collector in 2025?"),
    ("pa", "Contributions to a 529, ABLE or HSA account? Online purchases with no PA sales tax?"),
    ("local", "Which municipality did you live in, and where did you work?"),
]


def _params(spec: dict, skip: tuple = ()) -> dict:
    out = {}
    for k, v in spec.items():
        if k in skip:
            continue
        if v == F.NUM:
            out[k] = num(k.replace("_", " "))
        elif v == F.INT:
            out[k] = integer(k.replace("_", " "))
        elif v == F.BOOL:
            out[k] = boolean(k.replace("_", " "))
        elif v == F.DATE:
            out[k] = text("date YYYY-MM-DD")
        elif isinstance(v, tuple):
            out[k] = text(k, list(v))
        elif v == F.STR:
            out[k] = text(k.replace("_", " "))
    return out


def _facts(session: dict) -> dict:
    return session.setdefault("tax_facts", {"filing_status": None, "taxpayer": {}})


def _next(session: dict) -> str:
    f = _facts(session)
    if not f.get("filing_status") or not f["taxpayer"].get("dob"):
        return "Call tax_start with filing_status and taxpayer_dob."
    if not any(f.get(k) for k in ("w2", "f1099int", "f1099div", "f1099nec", "f1099g", "businesses", "f1098t")):
        return "Read each tax form with tax_read_document; add self-employment with tax_add_business."
    return "Add any remaining documents, deductions (tax_set_deductions) and payments (tax_set_payments), then call tax_compute."


def _ok(session: dict, what: str) -> dict:
    out = {"ok": True, "saved": what}
    if session.get("guide", True):
        out["next"] = _next(session)
    return out


def _add(kind: str, spec: dict):
    def handler(args: dict, session: dict) -> dict:
        item = {k: v for k, v in args.items() if v is not None}
        errors: list[str] = []
        F._check(item, spec, kind, errors)
        if errors:
            return {"error": "; ".join(errors)}
        _facts(session).setdefault(kind, []).append(item)
        return _ok(session, f"{kind} #{len(_facts(session)[kind])}")
    return handler


_STATUS_NAMES = {"head_of_household": "hoh", "married_filing_jointly": "mfj", "married_filing_separately": "mfs",
                 "qualifying_surviving_spouse": "qss", "qualifying_widow": "qss", "qualifying_widower": "qss"}


def status_key(value) -> str | None:
    """Rule 40: a spelled-out filing status is its short key (the words still decide it, rule 34)."""
    v = re.sub(r"[\s-]+", "_", str(value or "").strip().lower())
    return _STATUS_NAMES.get(v, v or None)


def start(args: dict, session: dict) -> dict:
    status = args.get("filing_status")
    if status not in F.STATUSES:
        return {"error": f"filing_status must be one of {list(F.STATUSES)}"}
    f = {"filing_status": status, "taxpayer": {"dob": args.get("taxpayer_dob")}}
    for src, dst in (("taxpayer_blind", "blind"), ("taxpayer_can_be_claimed", "can_be_claimed")):
        if args.get(src) is not None:
            f["taxpayer"][dst] = args[src]
    if args.get("spouse_dob"):
        f["spouse"] = {"dob": args["spouse_dob"]}
        if args.get("spouse_blind") is not None:
            f["spouse"]["blind"] = args["spouse_blind"]
    f["main_home_us"] = args.get("main_home_us")
    for who in ("taxpayer", "spouse"):
        if who in f:
            f[who]["ssn_valid"] = args.get(who + "_ssn_valid")
    if args.get("municipality"):
        f["local"] = {"municipality": args["municipality"]}
    errors = F.validate({k: v for k, v in f.items()})
    if errors:
        return {"error": "; ".join(errors)}
    if _fold(session["person_words"][0]) != _fold(args["text"]):
        return {"error": "Start a fresh host session with this return's profile first."}
    session["tax_facts"] = f
    return _ok(session, "profile")


def add_dependent(args: dict, session: dict) -> dict:
    d = {"name": args.get("name"), "dob": args.get("dob")}
    rename = {"relationship": "relationship", "months_lived_with_you": "months_lived", "has_ssn": "ssn_valid",
              "full_time_student": "full_time_student", "permanently_disabled": "disabled", "kind": "kind"}
    for a, k in rename.items():
        if args.get(a) is not None:
            d[k] = args[a]
    errors: list[str] = []
    F._check(d, F.DEPENDENT, "dependent", errors)
    if errors:
        return {"error": "; ".join(errors)}
    # docs/SPEC-extract.md rule 17: the same checks rule 16 makes on free text.
    f = _facts(session)
    mine = {f.get(p, {}).get("dob") for p in ("taxpayer", "spouse")} - {None}
    if X._SELF_NAMES.search(str(d["name"] or "")) or d["dob"] in mine:
        return {"error": "That is you or your spouse. A dependent is a child or relative you support; "
                         "your own and your spouse's birth dates go in tax_start."}
    kind = X._kind_from(str(d.get("relationship") or ""))
    if kind:
        d["kind"] = kind
    identity = " ".join(d["name"].casefold().split())
    if not identity:
        return {"error": "Supply the dependent's name."}
    for old in f.get("dependents", []):
        if " ".join(old["name"].casefold().split()) == identity:
            if dict(d, name=old["name"]) != old:
                return {"error": "Conflicting dependent details. Reconcile names and dates before continuing."}
            return _ok(session, "dependent already entered")
    f.setdefault("dependents", []).append(d)
    return _ok(session, f"dependent {d['name']}")


def set_dict(kind: str, spec: dict):
    def handler(args: dict, session: dict) -> dict:
        item = {k: v for k, v in args.items() if v is not None}
        errors: list[str] = []
        F._check(item, spec, kind, errors)
        if errors:
            return {"error": "; ".join(errors)}
        target = _facts(session).setdefault(kind, {})
        if any(k in target and target[k] != v for k, v in item.items()):
            return {"error": "Conflicting annual amounts. Reconcile the total and restart with the corrected source."}
        target.update(item)
        return _ok(session, kind)
    return handler


def set_payments(args: dict, session: dict) -> dict:
    pay = {k: v for k, v in args.items() if k not in _PA_KEYS and v is not None}
    pa = {_PA_KEYS[k]: v for k, v in args.items() if k in _PA_KEYS and v is not None}
    r = set_dict("payments", F.PAYMENTS)(pay, session)
    if "error" in r:
        return r
    return set_dict("pa", F.PA)(pa, session)


def add_529(args: dict, session: dict) -> dict:
    item = {"owner": args.get("owner", "taxpayer"), "beneficiary": args["beneficiary"], "amount": args["amount"]}
    _facts(session).setdefault("pa", {}).setdefault("contributions_529", []).append(item)
    return _ok(session, f"529 contribution for {item['beneficiary']}")


_PA_KEYS = {"pa_able_taxpayer": "able_taxpayer", "pa_able_spouse": "able_spouse",
            "pa_student_loan_interest_taxpayer": "student_loan_interest_taxpayer",
            "pa_student_loan_interest_spouse": "student_loan_interest_spouse",
            "pa_ue_expenses_taxpayer": "ue_expenses_taxpayer", "pa_ue_expenses_spouse": "ue_expenses_spouse",
            "pa_use_tax": "use_tax", "pa_other_eligibility_income": "other_eligibility_income",
            "pa_hsa_taxpayer": "hsa_taxpayer", "pa_hsa_spouse": "hsa_spouse"}


def _pieces(tool: str, args: dict) -> list[tuple[str, dict]]:
    vals = {k: v for k, v in args.items() if v is not None}
    if tool == "deductions":
        return [("deductions", vals)]
    if tool == "business":
        return [("business", vals)]
    if tool == "529":
        return [("pa", {"contributions_529": [vals]})]
    return [("payments", {k: v for k, v in vals.items() if k not in _PA_KEYS}),
            ("pa", {_PA_KEYS[k]: v for k, v in vals.items() if k in _PA_KEYS})]


def _code_hint(source: str) -> str:
    """docs/SPEC-extract.md rule 37: the reading the labels alone give, offered and never recorded."""
    reading = X.code_reading(source)
    if not reading:
        return ""
    kind, obj = reading
    if kind == "pa":
        back = {v: k for k, v in _PA_KEYS.items()}
        if not all(k in back for k in obj):
            return ""
        obj = {back[k]: v for k, v in obj.items()}
    tool = {"deductions": "tax_set_deductions", "payments": "tax_set_payments", "pa": "tax_set_payments", "business": "tax_add_business"}[kind]
    return " By its labels the text reads as " + tool + " " + ", ".join(f"{k}={v:g}" for k, v in obj.items()) + "."


def _location(words, verb, value):
    stated = re.findall(rf"\bI {verb} in ([^.;,]+)", _fold(words), re.I)
    return [s.split(" and work in ")[0] for s in stated] == [_fold(value or "")]


def _from_text(tool: str, handler):
    """docs/SPEC-extract.md rule 22: amounts a model enters come with the text they come from, and
    are checked against it as v3 checks them (rules 9 and 20). Coverage (rule 10) runs at tax_compute."""
    def checked(args: dict, session: dict) -> dict:
        a = dict(args)
        source = " ".join(X.split_documents(str(a.pop("text", "") or "")))
        if not source:
            return {"error": "text is required: the person's words or the document text these amounts come from, exactly as given."}
        if tool == "business" and not _location(source, "work", a.get("work_municipality")):
            return {"error": "Confirm the business work municipality with 'I work in MUNICIPALITY.'"}
        if tool == "529":
            owner = "my spouse" if a.get("owner") == "spouse" else "I"
            match = re.fullmatch(rf"{owner} contributed \$((?:\d{{1,3}}(?:,\d{{3}})+|\d+)(?:\.\d{{1,2}})?) "
                                 r"to ([\w -]+)['’]s 529 plan\.?", source, re.I)
            if (not match or _fold(match[2]) != _fold(a["beneficiary"])
                    or Decimal(match[1].replace(",", "")) != Decimal(str(a["amount"]))):
                return {"error": "Confirm the 529 contribution, owner, amount and beneficiary together."}
        for entry in session.get("tax_texts", []):
            if _fold(entry["text"]) == _fold(source) and {tool, entry["tool"]} & {"business", "529"}:
                if entry["tool"] == tool and entry["used"] == [obj for _, obj in _pieces(tool, a)]:
                    return _ok(session, f"{tool} already entered")
                return {"error": "Use a distinct message per business or 529 contribution."}
        problems, used = [], []
        for kind, obj in _pieces(tool, a):
            if not obj:
                continue
            seen, p1 = X.verify(kind, obj, source)
            kept, p2 = X.label_problems(kind, seen, source)
            p3 = [f"{v:g} belongs under {k}, not {next((j for j, w in seen.items() if w == v), '?')}"
                  for k, v in kept.items() if seen.get(k) != v]  # rule 27 moves are errors here: the call is recorded as given
            p4 = X.owner_problems(kind, kept, source)[1]  # rule 33
            problems += p1 + p2 + p3 + p4
            used.append(kept)
        if problems:
            return {"error": "; ".join(problems) + ". Pass only amounts the text states, each under the field its label names." + _code_hint(source)}
        if tool in ("payments", "deductions"):
            previous = session.setdefault(f"tax_{tool}_sources", {})
            if any(k in previous and previous[k] != _fold(source) for k in a):
                return {"error": "Multiple sources for one annual amount. Provide a reconciled annual total in a new return."}
            previous.update(dict.fromkeys(a, _fold(source)))
        out = handler(a, session)
        if "error" not in out:
            entry = {"text": source, "used": used, "tool": tool}
            if entry not in session.get("tax_texts", []):
                session.setdefault("tax_texts", []).append(entry)
        return out
    return checked


def text_coverage(session: dict) -> list[str]:
    """Rule 22: every amount in each text given to the checked tools was entered somewhere."""
    by: dict[str, list] = {}
    for t in session.get("tax_texts", []):
        by.setdefault(t["text"], []).extend(t["used"])
    out = []
    for source, objs in by.items():
        out += [X.unreadable(f"{p}: {source}") for p in X.line_coverage(objs, source) + X.amount_use_problems([("deductions", o) for o in objs], source)]
    return out


def note_document(args: dict, session: dict) -> dict:
    _facts(session).setdefault("unsupported_documents", []).append(args["document"])
    known = F.UNSUPPORTED.get(args["document"].lower())
    return {"ok": True, "saved": args["document"], "note": (known[0] + ": a person must prepare this part.") if known else "Recorded for the human reviewer."}


def _words(args: dict) -> str:
    return " ".join(X.split_documents(str(args.get("text") or "")))


def _start_checked(args: dict, session: dict) -> dict:
    """docs/SPEC-extract.md rule 34: the filing status and birth dates must be the ones the person's
    words state, read the way rules 16, 23 and 28 read them."""
    words = _words(args)
    if not words:
        return {"error": "text is required: the person's own words about filing status, birth dates and who lives with them, exactly as given."}
    problems = []
    args = {**args, "filing_status": status_key(args.get("filing_status"))}
    said = X.status_from_words(words)
    if said is None:
        problems.append("the text does not state a filing status; ask the person and pass their answer")
    elif said != args.get("filing_status"):
        problems.append(f"the text says {said}, not {args.get('filing_status')}")
    roles = X.date_roles(words, False, False)
    if roles["me"] != args.get("taxpayer_dob"):
        problems.append(f"taxpayer_dob {args.get('taxpayer_dob')} is not the person's birth date in the text"
                        + (f" ({roles['me']} is)" if roles["me"] else "; the text gives none"))
    if (args.get("spouse_dob") or roles["spouse_me"]) and roles["spouse_me"] != args.get("spouse_dob"):
        problems.append(f"spouse_dob {args.get('spouse_dob')} is not the spouse's birth date in the text"
                        + (f" ({roles['spouse_me']} is)" if roles["spouse_me"] else "; the text gives none"))
    fields = ["main_home_us", "taxpayer_ssn_valid"]
    if said == "mfj":
        fields.append("spouse_ssn_valid")
    for field in fields:
        answer = re.findall(rf"\b{field}\s*=\s*(yes|no)\b", words, re.I)
        if len(answer) != 1 or args.get(field) is not (answer[0].lower() == "yes"):
            problems.append(f"Confirm {field}=yes or {field}=no in the profile, without identifiers")
    if not _location(words, "live", args.get("municipality")):
        problems.append("Confirm the residence with 'I live in MUNICIPALITY.'")
    problems += [p for p in X.about_me_coverage(words, 1)]  # rule 28; rule 29 is checked at tax_compute
    if problems:
        return {"error": "; ".join(problems) + "."}
    args = {**args, **{a: None for a, key in (("taxpayer_blind", "blind"), ("taxpayer_can_be_claimed", "can_be_claimed"),
                                               ("spouse_blind", "blind")) if args.get(a) is True and not X.states_true(key, words)}}  # rule 41
    out = start(args, session)
    if "error" not in out:
        session["tax_about"] = [_about(words, roles)]
    return out


def _about(words: str, roles: dict) -> dict:
    return {"text": words, "dependent_dobs": [d["dob"] for d in roles["dependents"]],
            "names_someone": not X._NO_DEPENDENTS.search(words) and bool(X._CHILD_WORDS.search(words) or X._RELATIVE_WORDS.search(words))}


def _dependent_checked(args: dict, session: dict) -> dict:
    """Rule 34: a dependent's birth date is one the person's words give for someone other than them
    or their spouse, and the name is in those words."""
    words = _words(args)
    about = session.setdefault("tax_about", [])
    if words and words not in [a["text"] for a in about]:
        f = _facts(session)
        mine = {f.get(p, {}).get("dob") for p in ("taxpayer", "spouse")} - {None}
        roles = X.date_roles(words, True, True)
        roles["dependents"] = [d for d in roles["dependents"] if d["dob"] not in mine]
        about.append(_about(words, roles))
    dobs = [d for a in about for d in a["dependent_dobs"]]
    if args.get("dob") not in dobs:
        return {"error": f"dob {args.get('dob')} is not a dependent's birth date in the person's words"
                         + (f" (those are {', '.join(dobs)})" if dobs else "") + ". Pass their words about this person as text."}
    if not any(str(args.get("name") or "").strip().lower() in a["text"].lower() for a in about):
        return {"error": f"name {args.get('name')!r} is not in the person's words. Use the name they gave."}
    said = " ".join(a["text"] for a in about)
    args = {**args, **{a: None for a, key in (("full_time_student", "full_time_student"), ("permanently_disabled", "disabled"))
                       if args.get(a) is True and not X.states_true(key, said)}}  # rule 41
    name = re.escape(args["name"].strip())
    confirmed = re.findall(rf"(?<!\w){name} born {args['dob']} has an? (valid|invalid) SSN "
                           r"and lived with me (\d+) months?\b", _fold(said), re.I)
    if confirmed != [("valid" if args["has_ssn"] else "invalid", str(args["months_lived_with_you"]))]:
        return {"error": "Confirm the dependent's SSN validity and months in the home together, without identifiers."}
    return add_dependent(args, session)


def about_coverage(session: dict) -> list[str]:
    """Rule 34 at tax_compute: every dependent the words give was added (rule 29 for the tools)."""
    about = session.get("tax_about", [])
    want = collections.Counter(d for a in about for d in a["dependent_dobs"])
    have = collections.Counter(d.get("dob") for d in _facts(session).get("dependents", []))
    out = [X.unreadable(f"dependents in the text were not added: born {', '.join(sorted((want - have).elements()))}")] if want - have else []
    if have - want:
        out.append(X.unreadable("Extra dependents without matching source dates"))
    if not want and not have and any(a["names_someone"] for a in about):
        out.append(X.unreadable("the text names a child or relative but no dependent was added"))
    return out


def read_document(args: dict, session: dict) -> dict:
    """docs/SPEC-extract.md rule 12: code reads a form's labeled boxes, so the model copies no numbers."""
    text = " ".join(X.split_documents(args["text"]))
    year = _facts(session).get("year", F.DEFAULT_YEAR)
    if any(int(stated) != year for stated in X._BARE_YEAR.findall(text)):
        return {"error": "A document year conflicts with the return. Confirm the original before proceeding."}
    r = X.read_form(text)
    kind = r["kind"]
    if not kind:
        return {"error": "No form title at the start (W-2, 1099-INT, 1099-DIV, 1099-NEC, 1099-G, 1098-T, 1098-E, 1098). "
                         "For other answers use tax_start, tax_add_dependent, tax_set_deductions, tax_set_payments or tax_add_business."}
    if kind.startswith("unsupported:"):
        return note_document({"document": kind.split(":", 1)[1].upper()}, session)
    if X.form_count(args["text"]) > 1:  # rule 43
        return {"error": "This text holds more than one form. Read each form by itself: one tax_read_document call per form."}
    seen = session.setdefault("tax_forms_read", {})  # rule 39: folded form text -> its place in the facts
    text_key = _fold(text)
    given = {k: args[k] for k in ("aotc_years_claimed", "completed_four_years", "felony_drug") if args.get(k) is not None} if kind == "f1098t" else {}
    if text_key in seen and not given:  # one form read twice is still one form
        return {"ok": True, "saved": "nothing", "note": "This form was already read and is not added again. Read the next form."}
    f = _facts(session)
    facts = dict(r["facts"])
    if kind == "f1098t":
        if given:
            student = facts.get("student")
            yes_no = lambda key: "yes" if given.get(key) else "no"
            expected = (f"{student}: aotc_years_claimed={given.get('aotc_years_claimed')}; "
                        f"completed_four_years={yes_no('completed_four_years')}; felony_drug={yes_no('felony_drug')}")
            records = [_fold(m) for m in session["person_words"] if _fold(m).startswith(f"{student}: aotc_years_claimed=")]
            if not student or len(given) != 3 or records != [expected] or _fold(args.get("answers", "")) != expected:
                return {"error": "Confirm all three education answers in a separate message for this student."}
            facts.update(given)
        if seen.get(text_key) is not None:  # the answers for a 1098-T already read go on that form, not on a second one
            f["f1098t"][seen[text_key]].update(given)
            out = _ok(session, "f1098t answers")
            out["read"] = f["f1098t"][seen[text_key]]
            return out
    if kind == "deductions":
        if "student_loan_interest" in facts:
            title = text.partition(":")[0]
            owners = re.findall(r"\b(taxpayer|spouse)\b", title, re.I)
            if len(owners) != 1:
                return {"error": "Confirm the 1098-E borrower in the source title (taxpayer or spouse)."}
            pa = f.setdefault("pa", {})
            key = "student_loan_interest_" + owners[0].lower()
            pa[key] = pa.get(key, 0) + facts["student_loan_interest"]
        ded = f.setdefault("deductions", {})
        for k, v in facts.items():
            ded[k] = ded.get(k, 0) + v
    elif facts:
        f.setdefault(X.LIST_KINDS[kind], []).append(facts)
    seen[text_key] = len(f[X.LIST_KINDS[kind]]) - 1 if kind != "deductions" and facts else None
    stop = [X.unreadable(u) for u in r["unread"]] + [X.unreadable(f"{p}: {text}") for p in r["problems"]]
    if stop:
        f.setdefault("unsupported_documents", []).extend(stop)
    out = _ok(session, kind)
    out["read"] = facts
    if stop:
        out["not_read"] = r["unread"] + r["problems"]
        out["note"] = "Some boxes could not be read reliably. The return will stop for a person to enter them."
    if r["rest"]:
        out["also_says"] = r["rest"]
        out["note_rest"] = ("Enter the amounts in also_says with tax_set_deductions." if kind == "deductions"
                            else "Ask whether an education credit was claimed for this student before, whether they finished four years of college, and about drug felonies; pass the answers to tax_read_document.")
    return out


def do_compute(args: dict, session: dict) -> dict:
    facts = copy.deepcopy(_facts(session))
    missed = text_coverage(session) + about_coverage(session) + words_coverage(session)
    if missed:
        return {"error": "Reconcile uncovered amounts, dates or dependents with the original messages before computing."}
    if facts.get("unsupported_documents"):
        return {"error": "Some forms or boxes are unsupported or ambiguous. A person must review them first."}
    out = compute(facts)
    if out["outcome"] == "invalid":
        return out
    session["tax_result"] = out
    lines = {k: out["lines"][k] for k in KEY_LINES if k in out["lines"]}
    flags = [f"{f['level'].upper()}: {f['message']}" for f in out["flags"] if f["code"] != "human_review"]
    return {"outcome": out["outcome"], "status": out["status"], "key_lines": lines, "flags": flags,
            "say": "Report both local columns separately, including any simultaneous refund and amount due. Show every flag. A person must review, sign and file."}


def explain(args: dict, session: dict) -> dict:
    res = session.get("tax_result")
    if not res:
        return {"error": "Call tax_compute first."}
    line = args["line"]
    if line not in res["lines"]:
        near = [k for k in res["lines"] if k.startswith(line.split(".")[0])][:20]
        return {"error": f"no line {line}; lines on that form: {near}"}
    return {"line": line, "value": res["lines"][line], "source": res["cites"].get(line, "arithmetic from the lines above on the same form")}


def show_facts(args: dict, session: dict) -> dict:
    return {"facts": _facts(session), "errors": F.validate(_facts(session))}


def interview(args: dict, session: dict) -> dict:
    return {"ask_each": [q for _, q in INTERVIEW], "rule": "Ask every question even if the answer seems obvious (Form 13614-C intake)."}


_owner = {"owner": text("whose form", list(F.OWNERS))}
_TOOL_DEFS = [
    Tool("tax_interview", "List the intake questions to ask before preparing a return.", {}, interview, "erastus-taxes"),
    Tool("tax_start", "Start a 2025 return. Call first.", {
        "filing_status": text("filing status", list(F.STATUSES)), "taxpayer_dob": text("YYYY-MM-DD"),
        "taxpayer_ssn_valid": boolean("valid SSN, never the number"), "main_home_us": boolean("main home in the US"),
        "spouse_ssn_valid": boolean("spouse has a valid SSN, never the number"),
        "taxpayer_blind": boolean("blind"), "taxpayer_can_be_claimed": boolean("someone can claim the taxpayer as a dependent"),
        "spouse_dob": text("YYYY-MM-DD, joint returns"), "spouse_blind": boolean("spouse blind"),
        "municipality": text("PA municipality of residence, e.g. ERIE CITY"),
        "text": text("the person's own words about filing status, birth dates and who lives with them, exactly as given"),
    }, _start_checked, "erastus-taxes", ["filing_status", "taxpayer_dob", "text", "taxpayer_ssn_valid", "main_home_us", "municipality"]),
    Tool("tax_add_dependent", "Add one dependent.", {
        "name": text("first name"), "dob": text("YYYY-MM-DD"), "relationship": text("son, daughter, niece..."),
        "months_lived_with_you": integer("months in your home in 2025"), "has_ssn": boolean("has a valid SSN"),
        "full_time_student": boolean("full-time student"), "permanently_disabled": boolean("permanently disabled"),
        "kind": text("dependent type", ["qualifying_child", "qualifying_relative"]),
        "text": text("the person's words about this dependent, when not already in tax_start's text"),
    }, _dependent_checked, "erastus-taxes", ["name", "dob", "has_ssn", "months_lived_with_you"]),
    Tool("tax_read_document", "Read one tax form from its text (W-2, 1099, 1098-T, 1098-E, 1098). Code reads the boxes; pass the text exactly as written.", {
        "text": text("the form's text, every box"), "aotc_years_claimed": integer("1098-T only: earlier years an education credit was claimed"),
        "completed_four_years": boolean("1098-T only: finished four years of college before 2025"), "felony_drug": boolean("1098-T only: felony drug conviction"),
        "answers": text("1098-T only: the person's words answering those questions, exactly as given"),
    }, read_document, "erastus-taxes", ["text"]),
    Tool("tax_add_business", "Add one self-employment business (Schedule C) with its income and costs, and the text they come from.", {**_params(F.BUSINESS), "text": text("the person's words or document text these amounts come from, exactly as given")}, _from_text("business", _add("businesses", F.BUSINESS)), "erastus-taxes", ["gross_receipts", "text", "work_municipality"]),
    Tool("tax_set_deductions", "Set itemized deductions and adjustments for the year, with the text they come from.", {**_params(F.DEDUCTIONS), "text": text("the person's words or document text these amounts come from, exactly as given")}, _from_text("deductions", set_dict("deductions", F.DEDUCTIONS)), "erastus-taxes", ["text"]),
    Tool("tax_set_payments", "Set estimated payments and PA extras.", {
        **_params(F.PAYMENTS), "pa_ue_expenses_taxpayer": num("PA Schedule UE total"), "pa_ue_expenses_spouse": num("PA Schedule UE total, spouse"),
        "pa_use_tax": num("PA use tax owed"), "pa_other_eligibility_income": num("Schedule SP lines 3-10 nontaxable income"),
        "pa_able_taxpayer": num("ABLE contributions"), "pa_able_spouse": num("spouse ABLE contributions"),
        "pa_student_loan_interest_taxpayer": num("borrower interest"), "pa_student_loan_interest_spouse": num("spouse interest"),
        "pa_hsa_taxpayer": num("HSA contributions"), "pa_hsa_spouse": num("HSA contributions, spouse"),
        "text": text("the person's words or document text these amounts come from, exactly as given"),
    }, _from_text("payments", set_payments), "erastus-taxes", ["text"]),
    Tool("tax_add_529", "Add a 529 college savings contribution (PA deduction).", {
        **_owner, "beneficiary": text("child's name"), "amount": num("dollars contributed in 2025"),
        "text": text("the person's words or document text these amounts come from, exactly as given"),
    }, _from_text("529", add_529), "erastus-taxes", ["beneficiary", "amount", "text"]),
    Tool("tax_note_document", "Record a tax document this skill does not cover (SSA-1099, 1099-R, 1099-B, 1099-K, 1095-A, K-1...).", {
        "document": text("form name, e.g. SSA-1099"),
    }, note_document, "erastus-taxes", ["document"]),
    Tool("tax_compute", "Compute the federal, PA-40 and local returns from everything added.", {}, do_compute, "erastus-taxes"),
    Tool("tax_explain", "Explain one line, e.g. f1040.16 or pa40.12, with its official source.", {"line": text("line key")}, explain, "erastus-taxes", ["line"]),
    Tool("tax_show_facts", "Show everything entered so far.", {}, show_facts, "erastus-taxes"),
]


def _fold(s: str) -> str:
    s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\u201c", '"').replace("\u201d", '"')
    return re.sub(r"\s+", " ", s).strip().lower()


def session_from_user(messages):
    """Host boundary. Use only independently captured user messages, never model arguments."""
    if not isinstance(messages, (list, tuple)) or not messages or not all(isinstance(m, str) and m.strip() for m in messages):
        raise ValueError("Provide the original user messages separately from tool calls.")
    return {"person_words": tuple(messages)}


def _own_words(t: Tool) -> Tool:
    """Commit only successful calls. A failed operation cannot mark a source as covered."""
    def handler(args: dict, session: dict) -> dict:
        types = {"string": (str,), "integer": (int,), "number": (int, float), "boolean": (bool,)}
        for key, value in args.items():
            if type(value) not in types[t.parameters[key]["type"]]:
                return {"error": f"Check the type of {key}."}
        if t.name == "tax_interview":
            return t.handler(args, session)
        words = session.get("person_words")
        if not isinstance(words, tuple) or not words:
            return {"error": "The host must capture original user messages separately before tax intake."}
        if t.name != "tax_start" and not session.get("tax_about"):
            return {"error": "Start this return with the captured profile first."}
        given = {k: args[k] for k in ("text", "answers") if k in args}
        if any(not v.strip() or not any(_fold(v) == _fold(w) for w in words) for v in given.values()):
            return {"error": "Copy one complete original message. Do not include identifiers."}
        if t.name == "tax_start" and "tax_profile" in session:
            if args != session["tax_profile"]:
                return {"error": "A different profile requires a new host session."}
            return _ok(session, "profile already entered")
        updated = {k: copy.deepcopy(v) if k.startswith("tax_") else v for k, v in session.items()}
        if t.name not in ("tax_show_facts", "tax_explain"):
            updated.pop("tax_result", None)
        out = t.handler(args, updated)
        if "error" in out:
            return out
        if t.name == "tax_start":
            updated["tax_profile"] = dict(args)
        for k, v in given.items():
            entry = {"text": v, "amounts": k == "text" and t.name in AMOUNT_TOOLS,
                     "holes": [out["also_says"]] if k == "text" and out.get("also_says") else []}
            if entry not in updated.setdefault("tax_passed", []):
                updated["tax_passed"].append(entry)
        for key in session.keys() - updated.keys():
            del session[key]
        session.update(updated)
        return copy.deepcopy(out)
    return dataclasses.replace(t, handler=handler)


AMOUNT_TOOLS = ("tax_read_document", "tax_add_business", "tax_set_deductions", "tax_set_payments", "tax_add_529")
_DATE_ANY_CASE = re.compile(X._ANY_DATE.pattern, re.I)


def words_coverage(session: dict) -> list[str]:
    """SPEC-extract rule 42: every amount and date in the person's words lies inside a text a shipped tool
    accepted (amounts only inside the tools that take amounts, never in a form's also_says part)."""
    words = session.get("person_words")
    if not words:
        return []
    w = _fold("\n".join(words))
    dates, money = bytearray(len(w)), bytearray(len(w))
    for p in session.get("tax_passed", []):
        t = _fold(p["text"])
        i = w.find(t)
        if i < 0 or not t:
            continue
        dates[i:i + len(t)] = b"\1" * len(t)
        if p["amounts"]:
            money[i:i + len(t)] = b"\1" * len(t)
            for h in p["holes"]:
                j = w.find(_fold(h), i, i + len(t))
                if j >= 0 and h.strip():
                    money[j:j + len(_fold(h))] = b"\0" * len(_fold(h))
    blank = lambda m: " " * len(m.group())
    plain = X._BARE_YEAR.sub(blank, _DATE_ANY_CASE.sub(blank, w))
    missed = [w[a:b] for a, b, _ in X._amount_spots(plain) if not all(money[a:b])]
    missed += [m.group() for m in _DATE_ANY_CASE.finditer(w) if not all(dates[m.start():m.end()])]
    if not missed:
        return []
    return [X.unreadable(f"not entered: {', '.join(dict.fromkeys(missed))} in what the person wrote")]


TOOLS = [_own_words(t) for t in _TOOL_DEFS]
SCHEMAS = [t.schema()["function"] for t in TOOLS]
