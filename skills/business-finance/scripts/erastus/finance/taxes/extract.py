"""Turn document text into tax facts one document at a time (docs/SPEC-extract.md).

The code splits the text, reads each form title, parses numbers and dates, and merges. A model
only fills a small schema for one document, so it cannot split a W-2 or drop a form, and a
number grammar cannot cut "31,250.00" off at the comma. Rule numbers refer to the spec.
"""

from __future__ import annotations

import collections
import copy
import functools
import itertools
import re
from datetime import datetime

from . import facts as F

LIST_KINDS = {"w2": "w2", "f1099int": "f1099int", "f1099div": "f1099div", "f1099nec": "f1099nec",
              "f1099g": "f1099g", "f1098t": "f1098t", "business": "businesses"}
LINE_KINDS = ("about_me", "business", "deductions", "payments", "pa", "none")
ABOUT_ME = {"filing_status": F.STATUSES, "taxpayer": F.PERSON, "spouse": F.PERSON, "dependents": [F.DEPENDENT],
            "local": F.LOCAL, "main_home_us": F.BOOL}
SPECS = {"w2": F.W2, "f1099int": F.F1099INT, "f1099div": F.F1099DIV, "f1099nec": F.F1099NEC, "f1099g": F.F1099G,
         "f1098t": F.F1098T, "business": F.BUSINESS, "deductions": F.DEDUCTIONS, "payments": F.PAYMENTS,
         "pa": F.PA, "about_me": ABOUT_ME,
         "f1098t_notes": {k: F.F1098T[k] for k in ("half_time", "graduate", "aotc_years_claimed", "completed_four_years", "felony_drug")},
         # Rule 12: about-me questions, each small and required.
         "status": {"filing_status": F.STATUSES},
         "me": {"dob": F.DATE, "blind": F.BOOL, "can_be_claimed": F.BOOL},
         "spouse_me": {"dob": F.DATE, "blind": F.BOOL},
         "dependents": {"dependents": [{k: F.DEPENDENT[k] for k in ("name", "dob", "relationship", "kind", "months_lived", "ssn_valid", "full_time_student", "disabled")}]}}
REQUIRED = {"status": ["filing_status"], "me": ["dob"], "spouse_me": ["dob"], "dependents": ["dependents"]}
BOX12 = [{"code": F.STR, "amount": F.NUM}]

# Rule 2, most specific first. "1098" alone is the mortgage interest statement.
_TITLES = [
    (r"W-?2G", "unsupported:w-2g"), (r"W-?2", "w2"),
    (r"SSA-?1099", "unsupported:ssa-1099"),
    (r"1099-?INT", "f1099int"), (r"1099-?DIV", "f1099div"), (r"1099-?NEC", "f1099nec"),
    (r"1099-?MISC", "unsupported:1099-misc"), (r"1099-?R", "unsupported:1099-r"),
    (r"1099-?B", "unsupported:1099-b"), (r"1099-?K", "unsupported:1099-k"), (r"1099-?G", "f1099g"),
    (r"1098-?T", "f1098t"), (r"1098-?E", "deductions"), (r"1098", "deductions"),
    (r"1095-?A", "unsupported:1095-a"), (r"K-?1", "unsupported:k-1"),
]
_TITLE_RE = [(re.compile(r"\s*" + p.replace("-?", r"(?:\s*-\s*|\s+)?") + r"\b", re.I), k) for p, k in _TITLES]
_NUMBER = re.compile(r"-?\d+(\.\d+)?")
_DATE_FORMATS = ("%Y-%m-%d", "%B %d, %Y", "%b %d, %Y", "%m/%d/%Y", "%B %d %Y", "%b %d %Y")

HINTS = {
    "w2": "One Form W-2. Copy each box exactly as written. owner is spouse only for the spouse's W-2. "
          "Box 14 LST goes in lst_withheld. Box 20 locality name goes in box20.",
    "f1099int": "One Form 1099-INT. Copy each box exactly as written.",
    "f1099div": "One Form 1099-DIV. Copy each box exactly as written.",
    "f1099nec": "One Form 1099-NEC. Copy each box exactly as written.",
    "f1099g": "One Form 1099-G. Box 1 is unemployment compensation. Copy each box exactly as written.",
    "f1098t": "One Form 1098-T. student is taxpayer for me, spouse for my spouse, or the dependent's name. "
              "graduate is true for a graduate student. half_time is true for at least half time.",
    "f1098t_notes": "Notes about one student on Form 1098-T. aotc_years_claimed is how many earlier years an "
                    "education credit was claimed for this student (0 if never). Leave out anything not stated.",
    "status": "The filing status the text states: single, mfj (married filing jointly), mfs (married filing separately), "
              "hoh (head of household) or qss (qualifying surviving spouse).",
    "me": "The birth date of the person speaking (I, me). blind is true only if the text says so. can_be_claimed "
          "is true only if the text says someone can claim them.",
    "spouse_me": "The birth date of the speaker's spouse (husband or wife). blind is true only if the text says so.",
    "dependents": "Each child or relative named in the text with their birth date, never me or my spouse. kind is qualifying_relative for a "
                  "parent or other adult relative, else qualifying_child. months_lived is months in the home (12 for all year).",
    "business": "One self-employment business: gross_receipts and each expense by name. business_miles is miles "
                "driven for business. home_office_sqft is the home office size in square feet.",
    "deductions": "Deductions only: mortgage_interest, real_estate_tax (property tax), charity_cash, medical, "
                  "student_loan_interest (Form 1098-E box 1), educator_expenses_taxpayer (classroom supplies).",
    "payments": "Estimated tax payments only, as yearly totals. When the text gives each quarter and a total, use the total.",
    "pa": "Pennsylvania items only. Each 529 contribution goes in contributions_529 with owner and beneficiary.",
    "about_me": "Filing status code: single, mfj (married filing jointly), mfs, hoh (head of household) or qss. "
                "taxpayer is me and spouse is my spouse. Each child or relative I support is one dependent with "
                "name and dob; kind is qualifying_relative for a parent or other adult relative. blind is true "
                "only if stated. can_be_claimed is true only if someone can claim me.",
}


def split_documents(text: str) -> list[str]:
    """Rule 1."""
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def form_kind(line: str) -> str | None:
    """Rule 2."""
    for rx, kind in _TITLE_RE:
        if rx.match(line):
            return kind
    return None


def form_count(text: str) -> int:
    """Rule 43: form titles that start a line or follow a sentence end."""
    starts = [m.end() for m in re.finditer(r"(?:^|\n|[.;]\s)", text)]
    return sum(1 for i in starts if form_kind(text[i:]))


def classifier_schema() -> dict:
    """Rule 3."""
    return {"type": "object", "properties": {"kinds": {"type": "array", "items": {"type": "string", "enum": list(LINE_KINDS)},
            "minItems": 1, "maxItems": 3}}, "required": ["kinds"], "additionalProperties": False}


def _json_schema(spec):
    if isinstance(spec, dict):
        return {"type": "object", "properties": {k: _json_schema(v) for k, v in spec.items()}, "additionalProperties": False}
    if isinstance(spec, list):
        return {"type": "array", "items": _json_schema(spec[0])}
    if isinstance(spec, tuple):
        return {"type": "string", "enum": list(spec)}
    if spec == F.BOOL:
        return {"type": "boolean"}
    if spec in (F.NUM, F.INT, F.DATE, F.STR):
        return {"type": "string"}
    return _json_schema(BOX12)  # W-2 box 12: "list of {code, amount}"


def schema_for(kind: str, n: int | None = None) -> dict:
    """Rule 4, with rule 12's required fields and exact dependent count."""
    sch = _json_schema(SPECS[kind])
    if kind in REQUIRED:
        sch["required"] = REQUIRED[kind]
    if kind == "dependents":
        items = sch["properties"]["dependents"]
        items["items"]["required"] = ["name", "dob"]
        if n:
            items["minItems"] = items["maxItems"] = n
    return sch


def _num(v, whole: bool):
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return int(v) if whole and float(v).is_integer() else (None if whole else v)
    unit = re.fullmatch(r"\s*(\$?[\d,]+(?:\.\d+)?)\s+[A-Za-z][A-Za-z ]{0,20}", str(v))  # rule 25: "12 months"
    s = re.sub(r"[\s$,]", "", unit.group(1) if unit else str(v))
    if not _NUMBER.fullmatch(s):
        return None
    if whole:
        return int(s) if "." not in s else (int(float(s)) if float(s).is_integer() else None)
    return float(s)


def _date(v):
    s = re.sub(r"\s+", " ", str(v).strip())
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    inside = _ANY_DATE.findall(s)  # rule 5: one clear date inside other words ("spouse_me.dob: 1991-06-11")
    return _date(inside[0]) if len(inside) == 1 and inside[0] != s else None


def _coerce(v, spec, path, problems):
    if isinstance(spec, dict):
        if not isinstance(v, dict):
            problems.append(f"{path}: expected an object")
            return None
        out = {}
        for k, x in v.items():
            if k in spec:
                c = _coerce(x, spec[k], f"{path}.{k}", problems)
                if c not in (None, "", [], {}):
                    out[k] = c
        return out
    if isinstance(spec, list):
        if not isinstance(v, list):
            return None
        items = [_coerce(x, spec[0], f"{path}[{i}]", problems) for i, x in enumerate(v)]
        return [x for x in items if x not in (None, "", [], {})]
    if v in (None, ""):
        return None
    if isinstance(spec, tuple):
        return v if v in spec else problems.append(f"{path}: {v!r} is not one of {list(spec)}")
    if spec == F.BOOL:
        return v if isinstance(v, bool) else None
    if spec in (F.NUM, F.INT):
        if not re.search(r"\d", str(v)):
            return None  # rule 13: no digit claims nothing
        n = _num(v, spec == F.INT)
        if n is None:
            problems.append(f"{path}: {v!r} is not a number")
        return n
    if spec == F.DATE:
        d = _date(v)
        if d is None:
            problems.append(f"{path}: {v!r} is not a date")
        return d
    if spec == F.STR:
        return str(v).strip()
    return _coerce(v, BOX12, path, problems)


def coerce(kind: str, obj) -> tuple[dict, list[str]]:
    """Rule 5. Returns the facts for this kind and the problems found."""
    problems: list[str] = []
    out = _coerce(obj, SPECS[kind], kind, problems) or {}
    return out, problems


def _add_numbers(dst: dict, src: dict) -> None:
    for k, v in src.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(dst.get(k), (int, float)):
            dst[k] = dst[k] + v
        elif isinstance(v, list):
            dst.setdefault(k, []).extend(copy.deepcopy(v))
        else:
            dst.setdefault(k, v)


def merge(pieces: list[tuple[str, dict]]) -> dict:
    """Rule 6."""
    f: dict = {}
    names: set[tuple] = set()
    for kind, obj in pieces:
        if kind.startswith("unsupported:"):
            form = kind.split(":", 1)[1]
            if form not in f.setdefault("unsupported_documents", []):
                f["unsupported_documents"].append(form)
        elif kind in LIST_KINDS:
            if obj:
                f.setdefault(LIST_KINDS[kind], []).append(copy.deepcopy(obj))
        elif kind in ("deductions", "payments", "pa"):
            _add_numbers(f.setdefault(kind, {}), obj)
        elif kind == "about_me":
            for k, v in obj.items():
                if k == "dependents":
                    for d in v:
                        name = str(d.get("name", "")).strip().lower()
                        key = (name, d.get("dob"))
                        if key in names or (not d.get("dob") and any(n == name for n, _ in names)):
                            continue  # the same child restated, or named again without a birth date
                        names.add(key)
                        f.setdefault("dependents", []).append(copy.deepcopy(d))
                elif isinstance(v, dict):
                    tgt = f.setdefault(k, {})
                    for kk, vv in v.items():
                        tgt.setdefault(kk, vv)
                else:
                    f.setdefault(k, v)
    for k in ("deductions", "payments", "pa"):
        if f.get(k) == {}:
            del f[k]
    return f


# ---------------------------------------------------------------- reliability (rules 8 to 11)

_MONEY = re.compile(r"\$?\d[\d,]*(?:\.\d+)?")
_BOX = re.compile(r"\bbox\s+(\d+[a-z]?)\b(.*?)(?=;|\.(?:\s|$)|\bbox\s+\d+[a-z]?\b|$)", re.I | re.S)
_MONEY_SHAPED = re.compile(r"\$\d|\b\d{1,3}(?:,\d{3})+\b|\b\d+\.\d{2}\b")
_MONEY_SHAPED_TOKEN = re.compile(r"\$\d[\d,]*(?:\.\d{2})?|\b\d{1,3}(?:,\d{3})+(?:\.\d{2})?\b|\b\d+\.\d{2}\b")
_ANY_DATE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2},? \d{4}\b|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b")
_PER_PERIOD = re.compile(r"^\W{0,3}(?:each|per|every|a (?:month|week|quarter)|monthly|weekly|quarterly|biweekly)\b", re.I)
_EXPLAINED = re.compile(r"(\$?\d[\d,]*(?:\.\d{2})?)\s*\(((?:the|including|includes|of which)\b[^)]*)\)", re.I)
_BARE_YEAR = re.compile(r"(?<![\d$,.])(?:19|20)\d\d(?![\d,]|\.\d)")
_PLAIN_AMOUNT = re.compile(r"(?<![\w$.,-])\d{3,}(?![\w-]|,\d|\.\d)(?!\s*(?:months?|years?|days?|hours?|%|percent)\b)", re.I)
_FORM_NUMBERS = {"1040", "1098", "1099", "8812", "8863", "8867", "709", "529"}


def _form_number(plain: str, m: re.Match) -> bool:
    """Rule 32: 1098 or 529 names a form or plan only beside a form word (`1098 mortgage interest`,
    `a 529 plan`, `PA 529`); `supplies 529;` and `I gave 529 to church` are amounts."""
    if m.group() not in _FORM_NUMBERS:
        return False
    after = re.match(r"\s*(?:-|s\b|plans?\b|accounts?\b|savings\b|college\b|statements?\b|forms?\b|mortgage\b|interest\b|tuition\b|returns?\b|es\b|from\b|shows?\b|says\b|lists?\b|reports?\b)", plain[m.end():], re.I)
    before = re.search(r"\b(?:form|forms|pa|irs|schedule|the|a|an|my|our|his|her|their|one|two|three|this|that)\s+$", plain[max(0, m.start() - 12):m.start()], re.I)
    return bool(after or before)


_NO_SSN = re.compile(r"\bno ssn|without an? ssn|\bitin\b|(?:does not|doesn't|don't|do not) have an? ssn")
_STATUS_WORDS = re.compile(r"\b(single|married|head of household|widow|surviving spouse|unmarried|not married|filing status|jointly|joint return|separately)\b", re.I)
_PLACE = re.compile(r"\b(?:live|lives|living|work|works|working)(?: and work| and live)?(?: from home)? in (?:the )?([A-Z][\w .'-]*?)(?=[,.;]|\s+(?:and|all|for|since|but)\b|$)")
_SPOUSE = re.compile(r"\b(spouse|husband|wife)", re.I)
_FULL_DATE = re.compile(r"\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.? \d{1,2}, \d{4}\b|\b\d{4}-\d{2}-\d{2}\b|\b\d{1,2}/\d{1,2}/\d{4}\b")
BOXES = {
    "w2": {**{str(i): f"box{i}" for i in (1, 2, 3, 4, 5, 6, 7, 16, 17, 18, 19)}},
    "f1099int": {str(i): f"box{i}" for i in (1, 2, 3, 4, 8)},
    "f1099div": {b: f"box{b}" for b in ("1a", "1b", "2a", "4", "12")},
    "f1099nec": {"1": "box1", "4": "box4"},
    "f1099g": {"1": "box1", "2": "box2", "4": "box4"},
    "f1098t": {"1": "box1", "5": "box5"},
}
KEY_BOX = {"w2": ("box1",), "f1099int": ("box1",), "f1099div": ("box1a",), "f1099nec": ("box1",),
           "f1099g": ("box1", "box2"), "f1098t": ("box1", "box5")}
NAME_FIELDS = ("name", "beneficiary", "employer", "payer", "school")
COUNT_WORDS = {"months_lived": r"month|year", "aotc_years_claimed": r"claim|credit"}
ITEM_NEEDS = {"contributions_529": ("beneficiary", "amount"), "dependents": ("dob",)}
TRUE_WORDS = {"blind": r"blind", "full_time_student": r"student", "disabled": r"disab",
              "can_be_claimed": r"claims? me\b|claimed me\b|claimed as (?:a|their|his|her) dependent|(?:my|our) (?:parents?|mom|dad|mother|father) claims?\b",
              "graduate": r"(?<!under)graduate", "half_time": r"half", "felony_drug": r"felony"}
_NEGATION = re.compile(r"\b(?:no|not|nobody|never|none|cannot|without)\b|n't\b|\bno one\b", re.I)


def states_true(key: str, text: str) -> bool:
    """Rule 41: the text states this flag, with no negation among the four words before its word."""
    for m in re.finditer(TRUE_WORDS[key], text, re.I):
        before = " ".join(re.findall(r"[\w']+", text[:m.start()])[-4:])
        if not _NEGATION.search(before):
            return True
    return False


def money_amounts(text: str) -> list[float]:
    out = []
    for m in _MONEY.finditer(text):
        s = m.group().replace("$", "").replace(",", "")
        try:
            out.append(float(s))
        except ValueError:
            continue
    return out


def _amount(seg: str):
    seg = re.sub(r"\b(?:id|identifier|ein)\s*[:#]?\s*[A-Z0-9-]+\b", "", seg, flags=re.I)
    seg = re.sub(r"\bfor\s+(?:tax year\s+)?(?:19|20)\d{2}\b|\((?:19|20)\d{2}\)", "", seg, flags=re.I)
    found = money_amounts(seg)
    if len(found) != 1 or _BARE_YEAR.search(seg) or re.search(r"[-(]\s*\$?\d", seg):
        return None
    return found[0]


def read_form(line: str) -> dict:
    """Rule 8. Returns kind, facts (the piece for merge), unread boxes, problems and rest."""
    kind = form_kind(line) or ""
    out = {"kind": kind, "facts": {}, "unread": [], "problems": [], "rest": ""}
    if not kind or kind.startswith("unsupported:"):
        return out
    title = line.split(":", 1)[0]
    m = re.search(r"\bfrom\s+(.+?)\s*(?:\(|:|$)", title, re.I)
    form = "1098-E" if re.match(r"\s*1098\s*-?\s*E", line, re.I) else ("1098" if kind == "deductions" else kind)
    label = {"w2": "W-2", "f1099int": "1099-INT", "f1099div": "1099-DIV", "f1099nec": "1099-NEC", "f1099g": "1099-G", "f1098t": "1098-T"}.get(form, form)
    facts: dict = {}
    if kind in ("w2", "f1099int", "f1099div", "f1099nec", "f1099g"):
        facts["owner"] = "spouse" if _SPOUSE.search(title) else "taxpayer"
        if m:
            facts["employer" if kind == "w2" else "payer"] = m.group(1).strip()
    elif kind == "f1098t":
        student = re.findall(r"\b(taxpayer|spouse)\b", title, re.I)
        if len(student) == 1:
            facts["student"] = student[0].lower()
        if m:
            facts["school"] = m.group(1).strip()
    rest = _BOX.sub(" ", line)
    given: set[str] = set()
    for b in _BOX.finditer(line):
        box, seg = b.group(1).lower(), b.group(2).strip(" ;.,")
        if box in given and not re.fullmatch(r"1[24][a-d]?", box):  # rule 43: one form gives each box once
            out["problems"].append(f"{label} box {box} given twice")
        given.add(box)
        amt = _amount(re.sub(r"\bcode\s+[A-Z]{1,2}\b", "", seg, flags=re.I))
        checked = bool(re.fullmatch(r"checked", seg, re.I))
        where = f"{label} box {box}" + (f" ({facts.get('employer') or facts.get('payer') or facts.get('school')})" if m else "")
        if kind == "w2" and box in {"13", "15"} and _MONEY.search(seg):
            out["unread"].append(where)
        if kind == "deductions":
            if box == "1" and amt is not None:
                facts["student_loan_interest" if form == "1098-E" else "mortgage_interest"] = amt
            elif box == "1" or _MONEY.search(seg) or checked:
                out["unread"].append(where)
            continue
        if box in BOXES[kind]:
            if amt is not None:
                facts[BOXES[kind][box]] = amt
            else:
                out["unread"].append(where)
            continue
        if kind == "w2" and re.fullmatch(r"12[a-d]?", box):
            code = re.search(r"\bcode\s+([A-Z]{1,2})\b", seg, re.I)
            if code and amt is not None:
                facts.setdefault("box12", []).append({"code": code.group(1).upper(), "amount": amt})
            else:
                out["unread"].append(f"{where}: {seg}")
        elif kind == "w2" and box == "14":
            if re.search(r"\bLST\b|local services", seg, re.I) and amt is not None:
                facts["lst_withheld"] = amt
            elif _MONEY.search(seg) or checked:
                out["unread"].append(f"{where}: {seg}")
        elif kind == "w2" and box == "15":
            if not re.fullmatch(r"(state\s+)?PA\b.*", seg, re.I):
                out["unread"].append(f"{where}: {seg}")
        elif kind == "w2" and box == "20":
            facts["box20"] = re.sub(r"^locality\s+name\s+", "", seg, flags=re.I).strip()
        elif kind == "w2" and box == "13":
            if re.search(r"statutory", seg, re.I):
                facts["statutory_employee"] = True
        elif kind == "f1098t" and box in ("8", "9"):
            if checked or re.fullmatch(r"not\s+checked|unchecked", seg, re.I):
                facts["half_time" if box == "8" else "graduate"] = checked
            else:
                out["unread"].append(where)
        elif _MONEY.search(seg) or checked:
            out["unread"].append(f"{where}: {seg}")
    heading = next(rx.match(rest) for rx, k in _TITLE_RE if k == kind and rx.match(rest))
    if _MONEY.search(rest[heading.end():]):
        out["unread"].append("Amount outside a recognized box")
    need = KEY_BOX.get(kind, ())
    if kind == "deductions":
        if not facts:
            out["problems"].append(f"{label} box 1 missing")
    elif need and not any(k in facts for k in need):
        out["problems"].append(f"{label} box {need[0][3:]} missing")
    out["facts"] = facts
    rest = re.sub(r"\s+", " ", rest)
    if kind == "deductions":
        out["rest"] = re.sub(r"^[^:]*:\s*", "", rest).strip(" ;.")
    elif kind == "f1098t":
        out["rest"] = re.sub(r"\s*:\s*[;., ]*", ": ", rest, count=1).strip(" ;.")
    return out


def _sums(amounts: list[float], limit: int = 4) -> set[float]:
    """Every sum of one to `limit` amounts, to the cent."""
    found: set[float] = set()
    vals = amounts[:16]

    def walk(i, k, total):
        if k:
            found.add(round(total, 2))
        if k == limit:
            return
        for j in range(i, len(vals)):
            walk(j + 1, k + 1, total + vals[j])
    walk(0, 0, 0.0)
    return found


_BAD = object()


_COUNT_NAMES = {0: r"zero|none|no", 1: r"one|once|a single", 2: r"two|twice", 3: r"three|thrice", 4: r"four",
                12: r"twelve|all (?:the )?year|(?:the )?(?:whole|full|entire) year"}
_NEVER = re.compile(r"\bnever\b|\bnot (?:yet )?claimed\b|\bhave(?:n't| not)\b.{0,30}\bclaimed\b|\bno (?:earlier |prior )?(?:education )?credits?\b|\bfirst year\b")


def count_stated(key: str, v, low: str) -> bool:
    """Rule 30: a count is kept only when the text states that number (digits or words); 0 AOTC
    years also when the text says it was never claimed."""
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return False
    if n != float(v):
        return False
    if key == "aotc_years_claimed" and n == 0 and _NEVER.search(low):
        return True
    words = _COUNT_NAMES.get(n)
    plain = _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", low))  # "December 2, 2019" is not a count of 2
    unit = r"(?:full\s+)?months?" if key == "months_lived" else r"(?:years?|times?|before|earlier)"
    return bool(re.search(rf"(?<![\d.,])\b{n}\s+{unit}\b", plain) or (words and re.search(rf"\b(?:{words})\b", plain)))


def verify(kind: str, obj: dict, line: str) -> tuple[dict, list[str]]:
    """Rule 9. Returns the object with unsupported values removed, and the problems."""
    problems: list[str] = []
    plain = _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", line))  # digits inside a date or a bare year are never amounts (rule 25)
    tokens = [m.group() for m in _MONEY_SHAPED_TOKEN.finditer(plain)]
    tokens += [m.group() for m in _PLAIN_AMOUNT.finditer(plain) if not _form_number(plain, m) and not _MONEY_SHAPED_TOKEN.match(plain, m.start())]
    allowed = set(round(a, 2) for a in money_amounts(plain)) | _sums(money_amounts(" ".join(tokens)))
    low = line.lower()

    def check(v, spec, path, item=False):
        if isinstance(spec, dict):
            out = {}
            for k, x in v.items():
                if k not in spec:
                    continue  # a key the kind does not hold is never passed on
                c = check(x, spec[k], f"{path}.{k}")
                if c is _BAD and item:
                    return _BAD  # a list item never survives without one of its values
                if c is _BAD:
                    continue
                if c not in (None, "", [], {}):
                    out[k] = c
            return out
        if isinstance(spec, list):
            items = [check(i, spec[0], f"{path}[{n}]", item=True) for n, i in enumerate(v)]
            items = [x for x in items if x is not _BAD and x not in (None, "", [], {})]
            need = ITEM_NEEDS.get(path.rsplit(".", 1)[-1], ())
            for x in [x for x in items if isinstance(x, dict) and any(k not in x for k in need)]:
                problems.append(f"{path}: an item without {' and '.join(k for k in need if k not in x)}")
                items.remove(x)  # rule 18: never kept half read
            return items
        key = path.rsplit(".", 1)[-1]
        if spec in (F.NUM, F.INT) and not isinstance(v, bool):
            if key in COUNT_WORDS:  # rule 24: a count the line never mentions is left to the engine
                if re.search(COUNT_WORDS[key], low):
                    if count_stated(key, v, low):  # rule 30
                        return v
                    problems.append(f"{path}: {v} is not in the text")
                    return _BAD
                if float(v) == 0 or key != "months_lived":
                    return None
                problems.append(f"{path}: {v} months is not in the text")
                return _BAD
            if float(v) == 0:
                return None  # rule 24: a 0 for an unstated amount is the engine's own default
            if round(float(v), 2) not in allowed:
                problems.append(f"{path}: {v} is not in the text")
                return _BAD
            return v
        if spec == F.DATE:
            if str(v)[:4] not in line:
                problems.append(f"{path}: {v} is not in the text")
                return _BAD
            return v
        if spec == F.BOOL:
            if v is True and key in TRUE_WORDS and not states_true(key, low):
                return None
            if v is False and key == "ssn_valid" and not _NO_SSN.search(low):
                return None  # rule 13: an SSN problem must be stated
            return v
        if spec == F.STR:
            if key in NAME_FIELDS and kind != "business" and ".dependents[" not in path and str(v).lower() not in low:
                problems.append(f"{path}: {v!r} is not in the text")
                return _BAD  # a misnamed item is dropped whole, never kept without its name
            return v if re.search(r"[A-Za-z0-9]", str(v)) else None
        return v
    out = check(obj, SPECS[kind], kind)
    return ({} if out is _BAD or not out else out), problems


def _numbers(v) -> set[float]:
    if isinstance(v, dict):
        return set().union(*(_numbers(x) for x in v.values())) if v else set()
    if isinstance(v, list):
        return set().union(*(_numbers(x) for x in v)) if v else set()
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return {round(float(v), 2)}
    return set()


def _number_list(v) -> list[float]:
    """Every number value, repeats kept (rule 32: two equal amounts need two values)."""
    if isinstance(v, dict):
        return [x for y in v.values() for x in _number_list(y)]
    if isinstance(v, list):
        return [x for y in v for x in _number_list(y)]
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return [round(float(v), 2)]
    return []


def coverage(kind: str, obj: dict, line: str) -> list[str]:
    """Rule 10, the per-piece part: birth dates in an about_me line."""
    if kind != "about_me":
        return []
    want = len(_FULL_DATE.findall(line))
    got = sum(1 for p in ("taxpayer", "spouse") if obj.get(p, {}).get("dob")) + sum(1 for d in obj.get("dependents", []) if d.get("dob"))
    return [f"about_me: the text has {want} birth dates and {got} were read"] if got < want else []


def unread_amounts(objs: list[dict], line: str) -> list[float]:
    """Rule 10: the money-shaped amounts in a free-text line that no checked value accounts for. An
    amount is accounted for when a value equals it, when it is a per-period amount ("1,500.00 each
    quarter"), or when it is one of two to four amounts whose sum a value equals."""
    plain = _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", line))
    used = set().union(*(_numbers(o) for o in objs)) if objs else set()
    toks = sorted(list(_MONEY_SHAPED_TOKEN.finditer(plain)) + [m for m in _PLAIN_AMOUNT.finditer(plain)
                  if not _form_number(plain, m) and not _MONEY_SHAPED_TOKEN.match(plain, m.start())], key=lambda m: m.start())
    shaped = [round(float(m.group().replace("$", "").replace(",", "")), 2) for m in toks] + small_amounts(line)
    per = {a for a, m in zip(shaped, toks) if _PER_PERIOD.search(plain[m.end():m.end() + 20])}
    want = collections.Counter(x for o in objs for x in _number_list(o))
    left = []
    for a in shaped:  # each written amount needs its own value: "supplies 133.00, advertising 133.00" is two
        if want[a] > 0:
            want[a] -= 1
        elif a not in per:
            left.append(a)
    for m in _EXPLAINED.finditer(plain):  # "41,800.00 (the two 1099-NECs plus 800.00 ...)" explains a used total
        if round(float(m.group(1).replace("$", "").replace(",", "")), 2) in used:
            inner = [round(float(t.group().replace("$", "").replace(",", "")), 2) for t in _MONEY_SHAPED_TOKEN.finditer(m.group(2))]
            left = [a for a in left if a not in inner]
    distinct = sorted(shaped)[:16]  # repeats count: four quarterly 1,479.00 add up to 5,916.00
    for target in used:
        for k in (2, 3, 4):
            for combo in itertools.combinations(distinct, k):
                if round(sum(combo), 2) == target:
                    left = [a for a in left if a not in combo]
    return left


_SMALL = r"(\d{1,2})(?!\d|,\d|\.\d|\s*(?:months?|years?|days?|hours?|weeks?|%|percent|kids?|children|times)\b)"


@functools.lru_cache(maxsize=1)
def _labeled_small() -> re.Pattern:
    labels = "|".join(f"(?:{v})" for v in dict.fromkeys(_L.values()))
    return re.compile(rf"(?:{labels})[\w-]*\s*:?\s*(?:of\s+|was\s+|were\s+|is\s+|totaled\s+)?(?<![\w.,$]){_SMALL}"
                      rf"|(?<![\w.,$]){_SMALL}\s+(?:on|for|of|in|toward)\s+(?:[\w'-]+\s+){{0,5}}(?:{labels})", re.I)


def small_amounts(line: str) -> list[float]:
    """Rule 32: a plain one or two digit number next to a money label ("advertising 70", "70 of
    classroom supplies") is an amount too."""
    plain = _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", line))
    return [round(float((m.group(1) or m.group(2)).replace("$", "")), 2) for m in _labeled_small().finditer(plain)]


def owner_problems(kind: str, obj: dict, line: str) -> tuple[dict, list[str]]:
    """Rule 33: whose amount it is, from the words just before it. A 529 contribution belongs to
    the spouse when a spouse word stands between the amount before it (or the sentence start) and
    it; else to me. A spouse's business needs a spouse word in the line."""
    problems = []
    if kind == "pa" and obj.get("contributions_529"):
        keep = []
        for i, c in enumerate(obj["contributions_529"]):
            at = _amount_at(line, c.get("amount"))
            if at is None:
                keep.append(c)
                continue
            s0 = max([m.end() for m in _MONEY_SHAPED_TOKEN.finditer(line, 0, at)] + [m.end() for m in _SENTENCE_END.finditer(line, 0, at)], default=0)
            want = "spouse" if _SPOUSE_WORD.search(line[s0:at]) else "taxpayer"
            if c.get("owner", "taxpayer") != want:
                problems.append(f"pa.contributions_529[{i}]: {c.get('amount')} was given by {'my spouse' if want == 'spouse' else 'me'} in the text, not {c.get('owner')}")
                continue
            keep.append(c)
        obj = {**obj, "contributions_529": keep}
        if not keep:
            obj.pop("contributions_529")
    if kind in ("deductions", "payments", "pa"):
        for k in [k for k in obj if k.endswith(("_spouse", "_taxpayer")) and isinstance(obj[k], (int, float)) and not isinstance(obj[k], bool)]:
            at = _amount_at(line, obj[k])
            if at is None:
                continue
            s0 = max([m.end() for m in _MONEY_SHAPED_TOKEN.finditer(line, 0, at)] + [m.end() for m in _SENTENCE_END.finditer(line, 0, at)], default=0)
            want = "spouse" if _SPOUSE_WORD.search(line[s0:at]) else "taxpayer"
            if not k.endswith("_" + want):
                problems.append(f"{kind}.{k}: {obj[k]:g} is {'my spouse' if want == 'spouse' else 'mine'} in the text, not {k.rsplit('_', 1)[1]}'s")
                obj = {x: y for x, y in obj.items() if x != k}
    if kind == "business" and obj.get("owner") == "spouse" and not _SPOUSE_WORD.search(line):
        problems.append("business.owner: spouse is not in the text")
        obj = {k: v for k, v in obj.items() if k != "owner"}
    return obj, problems


def _amount_at(line: str, v) -> int | None:
    try:
        x = round(float(v), 2)
    except (TypeError, ValueError):
        return None
    for m in _MONEY_SHAPED_TOKEN.finditer(line):
        if round(float(m.group().replace("$", "").replace(",", "")), 2) == x:
            return m.start()
    for m in _PLAIN_AMOUNT.finditer(line):
        if float(m.group()) == x:
            return m.start()
    return None


_BUSINESS_WORDS = re.compile(r"business|self-?employ|freelanc|side (?:job|gig|work|hustle)|\bgigs?\b|consult|contract(?:or|ing)|"
                             r"schedule c|sole propriet|1099-?nec|gross receipts|revenue|my (?:shop|store|company|practice)|"
                             r"customers?|clients?|\bsell|\bsold\b|\bsales\b", re.I)
_SUMMABLE_FREE = ("deductions", "payments", "pa", "business")


def _written(line: str) -> tuple[list[float], list[float]]:
    """The amounts rule 10 counts in a line, and those a sum may use: not a per-period amount
    (`1,500.00 each quarter`) and not one inside the parenthesis that explains a total."""
    plain = _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", line))
    spots = _amount_spots(plain)
    inner = [(m.start(2), m.end(2)) for m in _EXPLAINED.finditer(plain)]
    summable = [v for a, b, v in spots if not _PER_PERIOD.search(plain[b:b + 20]) and not any(x <= a < y for x, y in inner)]
    return [v for _, _, v in spots], summable


def amount_use_problems(found: list[tuple[str, dict]], line: str) -> list[str]:
    """Rule 38: across every kind read from one line, each written amount is used at most as often
    as the line writes it, and every value is a written amount or a sum of summable ones (rule 9)."""
    written, summable = _written(line)
    left = collections.Counter(written)
    sums = _sums(summable)
    problems = []
    for kind, obj in found:
        if kind not in _SUMMABLE_FREE:
            continue
        for v in _number_list(obj):
            if left[v] > 0:
                left[v] -= 1
            elif v in written:
                problems.append(f"{kind}: {v:,.2f} is used more often than the text writes it")
            elif v not in sums:
                problems.append(f"{kind}: {v:,.2f} is not an amount the text writes, or a sum of them")
    return problems


def line_coverage(objs: list[dict], line: str) -> list[str]:
    """Rule 10, the per-line part: every money-shaped amount in a free-text line must be read."""
    left = unread_amounts(objs, line)
    return [f"amounts in the text were not read: {', '.join(f'{a:,.2f}' for a in left)}"] if left else []


_NUMBER_WORDS = re.compile(r"\b(?:hundred|thousand|million|dollars?|bucks)\b", re.I)  # an amount in words; "two children" is not one
_INVENTED = re.compile(r" is not in the text$| is not a number$")


def fully_read(objs: list[dict], line: str) -> bool:
    """Rule 19: every money-shaped amount in a free-text line is accounted for (rule 10), and no
    amount is written in words. Then a value that failed its check was an invention, not a miss."""
    if _NUMBER_WORDS.search(line):
        return False
    return not unread_amounts(objs, line)  # rule 26: a line with no amounts has nothing to miss


def inventions(problems: list[str]) -> list[str]:
    """Rule 19: the problems that are one invented value each (a number or name not in the text)."""
    return [p for p in problems if _INVENTED.search(p)]


def keep(kind: str, obj: dict) -> bool:
    """Rule 11: an object that is empty after checks, or a business with no numbers, is dropped."""
    return bool(obj) and (kind != "business" or bool(_numbers(obj)))

def unreadable(text: str) -> str:
    """Rule 11: the unsupported_documents entry that makes the engine stop for a person."""
    return "could not read: " + re.sub(r"\s+", " ", text).strip()[:160]


_SPOUSE_WORD = re.compile(r"\b(?<!surviving )(spouse|husband|wife)\b", re.I)
_CHILD_WORDS = re.compile(r"\b(sons?|daughters?|child|children|kids?|step(?:son|daughter)s?|grand(?:son|daughter|child)(?:ren|s)?|nieces?|nephews?|baby)\b", re.I)
_RELATIVE_WORDS = re.compile(r"\b(?<!single )(mother|father|mom|dad|parents?|grand(?:mother|father|ma|pa)|aunt|uncle|[a-z]+-in-law|relative)\b", re.I)
_SELF_NAMES = re.compile(r"^\W*(?:i|me|my|you|myself|self|parent|spouse|husband|wife|mom|dad|mother|father)\b", re.I)


_SELF_WORD = re.compile(r"\b(?:I|me|my (?:date of birth|birthday|dob))\b", re.I)


def _last_person(words: str) -> str | None:
    """Who the last person word in a stretch of text names: spouse, self or other (a child or relative)."""
    hits = [(m.start(), "spouse") for m in _SPOUSE_WORD.finditer(words)] + [(m.start(), "self") for m in _SELF_WORD.finditer(words)]
    hits += [(m.start(), "other") for m in _CHILD_WORDS.finditer(words)] + [(m.start(), "other") for m in _RELATIVE_WORDS.finditer(words)]
    return max(hits)[1] if hits else None


def date_roles(line: str, have_taxpayer: bool, have_spouse: bool) -> dict:
    """Rule 16: whose birth date each full date in an about-me line is, read by position.

    The spouse's is the first date after the word spouse, husband or wife; mine is the first other
    date; every remaining date is a dependent's, each with the words since the date before it."""
    found = [(m.start(), m.end(), _date(m.group())) for m in _FULL_DATE.finditer(line)]
    roles = {"me": None, "spouse_me": None, "dependents": []}
    spouse_at, rest = _SPOUSE_WORD.search(line), list(found)
    owned = [d for i, d in enumerate(found) if _last_person(line[found[i - 1][1] if i else 0:d[0]]) == "spouse"]
    if not have_spouse and owned:  # rule 16: the date whose nearest person word is spouse, husband or wife
        roles["spouse_me"] = owned[0][2]
        rest.remove(owned[0])
    elif not have_spouse and spouse_at:
        after = [d for d in found if d[0] > spouse_at.end()]
        if after:
            roles["spouse_me"] = after[0][2]
            rest.remove(after[0])
    if not have_taxpayer and rest:
        roles["me"] = rest[0][2]
        rest = rest[1:]
    taken = [d for d in found if d not in rest]
    roles["after_self"] = max((d[1] for d in taken), default=0)
    starts = [0] + [d[1] for d in found]
    for d in rest:
        i = found.index(d)
        roles["dependents"].append({"dob": d[2], "before": line[starts[i]:d[0]], "at": d[0]})
    return roles


def _kind_from(words: str) -> str | None:
    child, rel = bool(_CHILD_WORDS.search(words)), bool(_RELATIVE_WORDS.search(words))
    return "qualifying_child" if child and not rel else "qualifying_relative" if rel and not child else None


def dependent_kind(roles: dict, n: int) -> str | None:
    """Rule 16: the kind the words before a dependent's date say, looking back past bare names
    ("Theo born ..., and Max born ...") to the nearest words that say how they are related."""
    for d in reversed(roles["dependents"][:n + 1]):
        kind = _kind_from(d["before"])
        if kind or _CHILD_WORDS.search(d["before"]) or _RELATIVE_WORDS.search(d["before"]):
            return kind
    return None


def about_me_problems(kind: str, obj: dict, line: str, roles: dict) -> list[str]:
    """Rule 16: a birth date the model gives must be the one the line gives that person, and each
    dependent's kind is the one the line's words say. Fixes the kind in place."""
    if kind in ("me", "spouse_me"):
        want, got = roles[kind], obj.get("dob")
        if want and got and got != want:
            who = "the speaker" if kind == "me" else "the spouse"
            obj.pop("dob")
            return [f"{kind}.dob: {got} is not {who}'s birth date in the text ({want} is)"]
        return []
    if kind != "dependents":
        return []
    problems, want = [], [d["dob"] for d in roles["dependents"]]
    deps = obj.get("dependents", [])
    if sorted(d.get("dob") or "" for d in deps) != sorted(want):
        problems.append(f"dependents: the birth dates must be exactly {', '.join(want)} (one each), not "
                        f"{', '.join(str(d.get('dob')) for d in deps) or 'none'}")
    low = line.lower()
    for d in deps:
        name = str(d.get("name", ""))
        if _SELF_NAMES.search(name):
            problems.append(f"dependents: {name!r} is the speaker or the spouse, not a dependent")
        m = re.search(r"\b" + re.escape(name.lower()) + r"\b", low) if name.strip() else None
        at = m.start() if m else -1
        if at >= 0:
            nxt = next((r["dob"] for r in roles["dependents"] if r["at"] > at), None)
            if nxt and d.get("dob") and d["dob"] != nxt:
                problems.append(f"dependents: {name} was born {nxt}, not {d['dob']}")
        if d.get("dob") in want:
            k = dependent_kind(roles, want.index(d["dob"]))
            if k:
                d["kind"] = k
            else:
                problems.append(f"dependents: the text does not say how {name or d['dob']} is related to me")
    return problems


_STATUS_READ = [("qss", r"surviving spouse|widow|\bqss\b"), ("hoh", r"head of household|\bhoh\b"),
                ("mfs", r"filing separately|\bseparately\b|\bmfs\b"), ("mfj", r"jointly|joint return|\bmfj\b"),
                ("single", r"\bsingle\b|unmarried|not married")]


def status_from_words(line: str) -> str | None:
    """Rule 23: the filing status a line names, most specific first ("single parent, head of
    household" is hoh)."""
    for status, words in _STATUS_READ:
        if re.search(words, line, re.I):
            return status
    return None


def status_problems(kind: str, obj: dict, line: str) -> list[str]:
    """Rule 23: a model's filing status must be the one the words name. Drops it in place if not."""
    if kind != "status" or "filing_status" not in obj:
        return []
    want = status_from_words(line)
    if want and obj["filing_status"] != want:
        got = obj.pop("filing_status")
        return [f"status.filing_status: {got} is not what the text says ({want})"]
    if not want:
        obj.pop("filing_status")
        return ["status.filing_status: the text does not name a filing status"]
    return []


_ANY_YEAR = re.compile(r"(?<![\d/-])(?:19|20)\d\d(?![\d/-])")
_NO_DEPENDENTS = re.compile(r"\bno (?:dependents?|kids?|children|child)\b|\b(?:nobody|no one) (?:else )?can claim\b|\bnot (?:a|anyone's) dependent\b", re.I)


def about_me_line(line: str) -> bool:
    """Rule 28: a line that says who is in the household (a status, a birth or a date)."""
    return bool(_STATUS_WORDS.search(line) or re.search(r"\bborn\b|\bdependents?\b", line, re.I) or _FULL_DATE.search(line))


def about_me_coverage(line: str, dependents_read: int) -> list[str]:
    """Rules 28 and 29: every year in an about-me line belongs to a full date (or repeats the year
    of one), and a line that names a child or relative gives at least one dependent."""
    problems = []
    dated = [(m.start(), m.end()) for m in _FULL_DATE.finditer(line)]
    years = {str(_date(m.group()))[:4] for m in _FULL_DATE.finditer(line)} | {"2025", "2026"}
    loose = [m.group() for m in _ANY_YEAR.finditer(line)
             if not any(a <= m.start() < b for a, b in dated) and m.group() not in years]
    if loose:
        problems.append(f"a date in the text was not read: {', '.join(loose)} is not part of a full birth date")
    if dependents_read == 0 and (_CHILD_WORDS.search(line) or _RELATIVE_WORDS.search(line)) and not _NO_DEPENDENTS.search(line):
        problems.append("the text names a child or relative but no dependent was read")
    return problems


def about_me_plan(line: str, have_taxpayer: bool, have_spouse: bool) -> list[tuple[str, int | None]]:
    """Rule 12: which about-me questions to ask for this line, and how many dependents."""
    plan: list[tuple[str, int | None]] = []
    if _STATUS_WORDS.search(line):
        plan.append(("status", None))
    roles = date_roles(line, have_taxpayer, have_spouse)
    if roles["me"]:
        plan.append(("me", None))
    if roles["spouse_me"]:
        plan.append(("spouse_me", None))
    if roles["dependents"]:
        plan.append(("dependents", len(roles["dependents"])))
    return plan


def to_about_me(kind: str, obj: dict) -> dict:
    """Rule 12: put a question's answer where the facts keep it."""
    if kind == "me":
        return {"taxpayer": obj}
    if kind == "spouse_me":
        return {"spouse": obj}
    return obj


def residence_problem(line: str) -> str | None:
    """Rule 14."""
    for m in _PLACE.finditer(line):
        if "erie" not in m.group(1).lower():
            return f"residence or work place {m.group(1).strip()!r} is not Erie: {line}"
    return None


def has_amounts(line: str) -> bool:
    """A line with a digit outside its dates and bare years may hold an amount for a model to read."""
    return bool(re.search(r"\d", _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", line))))


# ---------------------------------------------------------------- rule 20: labels

_L = {
    "mortgage_interest": r"mortgage", "real_estate_tax": r"property tax|real estate|school tax|county tax|city tax|township tax",
    "personal_property_tax": r"personal property|car tax|vehicle tax", "medical": r"medical|doctor|dental|hospital|prescription",
    "charity_cash": r"charit|donat|church|tithe|gifts? to", "charity_noncash": r"non-?cash|clothing|goods|furniture|household items",
    "student_loan_interest": r"student loan", "educator_expenses_taxpayer": r"classroom|teacher|educator",
    "educator_expenses_spouse": r"classroom|teacher|educator", "state_local_tax_paid_other": r"sales tax|state (?:and|or) local|state income tax",
    "federal_estimated": r"(?:federal|\birs\b)[\w ]{0,20}?(?:estimat|payment|quarter)|estimated federal|1040-?es", "federal_prior_overpayment": r"overpayment|applied from",
    "pa_estimated": r"(?:\bpa\b|pennsylvania|state)[\w ]{0,20}?(?:estimat|payment|quarter)|estimated (?:pa|pennsylvania|state)|pa-40 ?es", "pa_prior_credit": r"overpayment|applied from|carried (?:over|forward)", "pa_extension": r"extension",
    "local_estimated_taxpayer": r"(?:local|\beit\b|berkheimer|earned income tax)[\w ]{0,20}?(?:estimat|payment|quarter)|estimated local", "local_estimated_spouse": r"(?:local|\beit\b|berkheimer|earned income tax)[\w ]{0,20}?(?:estimat|payment|quarter)|estimated local",
    "gross_receipts": r"gross receipts|receipts|sales|revenue|took in", "returns": r"returns|refunds|allowances",
    "cogs": r"cost of goods|inventory|materials for resale", "business_miles": r"miles?\b|drove|mileage",
    "parking_tolls": r"parking|tolls?\b", "home_office_sqft": r"home office|square feet|sq\.? ?ft",
    "advertising": r"advertis|marketing|\bads?\b", "car_actual": r"car expenses|vehicle expenses|gas\b|fuel",
    "commissions": r"commission", "contract_labor": r"contract", "depreciation": r"depreciation|section 179",
    "insurance": r"insurance", "interest_mortgage": r"mortgage", "interest_other": r"(?<!mortgage )interest",
    "legal_professional": r"legal|lawyer|attorney|accountant|accounting|professional", "office": r"office",
    "rent_vehicles": r"lease|rent", "rent_other": r"(?<!vehicle )(?<!equipment )rent", "repairs": r"repair|maintenance", "supplies": r"suppl",
    "taxes_licenses": r"license|permit", "travel": r"travel|airfare|hotel|lodging", "meals": r"meals?\b|food|dinner|lunch",
    "utilities": r"utilit|phone|internet|electric", "wages": r"wages|payroll", "other": r"\bother\b|software|subscription|dues",
    "hsa_taxpayer": r"\bhsa\b|health savings", "hsa_spouse": r"\bhsa\b|health savings", "able_taxpayer": r"\bable\b",
    "able_spouse": r"\bable\b", "ue_expenses_taxpayer": r"unreimbursed", "ue_expenses_spouse": r"unreimbursed",
    "use_tax": r"use tax", "out_of_state_muni_interest": r"municipal|\bmuni\b",
    "student_loan_interest_taxpayer": r"student loan", "student_loan_interest_spouse": r"student loan",
}
LABELS = {k: re.compile(v, re.I) for k, v in _L.items()}
_KIND_LABELS = {kind: re.compile("|".join(f"(?:{_L[k]})" for k in dict.fromkeys(SPECS[kind]) if k in _L), re.I)
                for kind in ("deductions", "payments", "pa", "business")}
_SENTENCE_END = re.compile(r"[.;](?=\s|$)")


def _label_at(line: str, start: int, end: int, labels: re.Pattern) -> str:
    """The label word nearest an amount in its sentence: before it, else after it. Only the labels of
    the kind's own fields compete."""
    s0 = max([m.end() for m in _SENTENCE_END.finditer(line, 0, start)], default=0)
    m1 = _SENTENCE_END.search(line, end)
    before = list(labels.finditer(line, s0, start))
    after = labels.search(line, end, m1.start() if m1 else len(line))
    if after and re.fullmatch(r"\s*(?:on|for|in|toward|towards)\s+(?:[\w'-]+\s+){0,2}", line[end:after.start()], re.I):
        return after.group()  # rule 31: "337 on advertising" names its own field
    if before:
        last = max(m.end() for m in before)
        return " ".join(m.group() for m in before if m.end() == last)
    return after.group() if after else ""


def _summands(spots: list, v: float) -> list[tuple[int, int]]:
    """The first two to four amounts in the line that add up to v, as spans."""
    for n in (2, 3, 4):
        for combo in itertools.combinations(spots[:16], n):
            if round(sum(x for _, _, x in combo), 2) == round(v, 2):
                return [(a, b) for a, b, _ in combo]
    return []


def label_problems(kind: str, obj: dict, line: str) -> tuple[dict, list[str]]:
    """Rule 20: an amount a model files under a field must carry that field's label in the text, and a
    per-period amount ("1,500.00 each quarter") is never a total. Sums of amounts are not checked here."""
    if kind not in ("deductions", "payments", "pa", "business"):
        return obj, []
    problems: list[str] = []
    dates = [m.span() for m in _ANY_DATE.finditer(line)]
    spots = [(m.start(), m.end(), float(m.group().replace("$", "").replace(",", "")))
             for m in _MONEY.finditer(line) if not any(a <= m.start() < b for a, b in dates)]

    def check(o: dict, path: str) -> dict:
        out: dict = {}
        placed: dict = {}
        for k, v in o.items():
            if k not in LABELS or isinstance(v, bool) or not isinstance(v, (int, float)):
                out[k] = v
                continue
            at = [(a, b) for a, b, x in spots if round(x, 2) == round(float(v), 2)]
            if not at:
                parts = _summands(spots, float(v))  # rule 35: a sum is labeled by the amounts that make it
                labels = [_label_at(line, a, b, _KIND_LABELS[kind]) for a, b in parts] if parts else []
                if parts and not all(LABELS[k].search(lb) for lb in labels):
                    problems.append(f"{path}.{k}: {v:g} adds up amounts labeled {sorted(set(labels))!r} in the text, not {k}")
                    continue
                dest = k
            elif all(_PER_PERIOD.search(line[b:b + 20]) for a, b in at):
                problems.append(f"{path}.{k}: {v:g} is an amount per period in the text, not a yearly total")
                continue
            elif any(LABELS[k].search(_label_at(line, a, b, _KIND_LABELS[kind])) for a, b in at):
                dest = k
            else:
                label = _label_at(line, *at[0], _KIND_LABELS[kind])
                to = [f for f in SPECS[kind] if f in LABELS and label and LABELS[f].search(label)]
                if kind in ("deductions", "payments") and len(to) == 1:
                    dest = to[0]  # rule 27: the one field its label names
                else:
                    problems.append(f"{path}.{k}: {v:g} is labeled {label!r} in the text, not {k}")
                    continue
            if dest in placed and placed[dest] != v:
                problems.append(f"{path}.{dest}: two amounts ({placed[dest]:g} and {v:g}) for one field")
                out.pop(dest, None)
                continue
            placed[dest] = v
            out[dest] = v
        return out
    if kind == "business":
        if obj and not _BUSINESS_WORDS.search(line):  # rule 38: a business needs business words
            return {}, ["business: a business is not in the text"]
        return check(obj, "business"), problems
    return check(obj, kind), problems


# ---------------------------------------------------------------- rule 37: code reads a plainly labeled line

_GUARD = re.compile(r"[()?]|n't\b|\b(?:not|no|never|without|but|except|instead|if|unless|would|might|maybe|plan\w*|"
                    r"expect\w*|next|last|about|around|roughly|approximately|reimburs\w*|refund\w*|total\w*|of which|"
                    r"including|includes|plus|minus|less|combined|altogether|in all|each|per|every|a (?:month|week|quarter)|"
                    r"monthly|weekly|quarterly)\b", re.I)
_NEVER_CODE = {"contributions_529", "business_miles", "home_office_sqft", "owner"}
_PAIR = re.compile(r"_(?:taxpayer|spouse)$")


def _amount_spots(plain: str) -> list[tuple[int, int, float]]:
    """Every amount rule 10 counts, with its span: money-shaped, plain three digit and small labeled."""
    toks = [m for m in _MONEY_SHAPED_TOKEN.finditer(plain)] + [m for m in _PLAIN_AMOUNT.finditer(plain)
            if not _form_number(plain, m) and not _MONEY_SHAPED_TOKEN.match(plain, m.start())]
    spots = [(m.start(), m.end(), round(float(m.group().replace("$", "").replace(",", "")), 2)) for m in toks]
    for m in _labeled_small().finditer(plain):
        g = 1 if m.group(1) else 2
        spots.append((m.start(g), m.end(g), round(float(m.group(g)), 2)))
    return sorted(set(spots))


def _sentences(line: str) -> list[str]:
    cuts = [0] + [m.end() for m in _SENTENCE_END.finditer(line)] + [len(line)]
    return [line[a:b] for a, b in zip(cuts, cuts[1:]) if line[a:b].strip()]


def code_reading(line: str) -> tuple[str, dict] | None:
    """Rule 37: the reading the labels alone give a free-text line, or None when any amount is not
    plainly labeled, the words hedge, or the reading fails a check a model reading must pass."""
    if about_me_line(line) or _NUMBER_WORDS.search(line):
        return None
    for s in _sentences(line):
        if has_amounts(s) or small_amounts(s):
            if _GUARD.search(s) or any(y != "2025" for y in _BARE_YEAR.findall(s)):
                return None
    plain = _BARE_YEAR.sub(" ", _ANY_DATE.sub(" ", line))
    spots = _amount_spots(plain)
    if not spots:
        return None
    found = []
    for kind in ("deductions", "payments", "pa", "business"):
        if kind == "business" and _SPOUSE_WORD.search(line):
            continue
        obj: dict = {}
        for a, b, v in spots:
            label = _label_at(plain, a, b, _KIND_LABELS[kind])
            to = [f for f in SPECS[kind] if f in LABELS and label and LABELS[f].search(label)]
            if not to or _NEVER_CODE & set(to) or len({_PAIR.sub("", f) for f in to}) != 1:
                break
            if len(to) > 1:  # rule 33: the words before the amount pick the person
                s0 = max([m.end() for m in _MONEY_SHAPED_TOKEN.finditer(plain, 0, a)] + [m.end() for m in _SENTENCE_END.finditer(plain, 0, a)], default=0)
                who = "spouse" if _SPOUSE_WORD.search(plain[s0:a]) else "taxpayer"
                to = [f for f in to if f.endswith("_" + who)]
            if len(to) != 1 or to[0] in obj:
                break
            obj[to[0]] = v
        else:
            if kind != "business" or "gross_receipts" in obj:
                found.append((kind, obj))
    if len(found) != 1:
        return None
    kind, obj = found[0]
    checked, p1 = verify(kind, dict(obj), line)
    checked, p2 = label_problems(kind, checked, line)
    checked, p3 = owner_problems(kind, checked, line)
    if p1 or p2 or p3 or checked != obj or line_coverage([obj], line) or not fully_read([obj], line):
        return None
    return kind, obj


def agrees(reading: tuple[str, dict], found: list[tuple[str, dict]]) -> bool:
    """Rule 37.6: every value the model kept for the line equals the code's, under the same kind and field."""
    kind, obj = reading
    for k, o in found:
        nums = {f: v for f, v in o.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
        if k != kind and o:
            return False
        if any(f not in obj or round(float(v), 2) != obj[f] for f, v in nums.items()):
            return False
        if k == kind and any(isinstance(v, (list, dict)) or (isinstance(v, bool) and v) for v in o.values()):
            return False
    return True
