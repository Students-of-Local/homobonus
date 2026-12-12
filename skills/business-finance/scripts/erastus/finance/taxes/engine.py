"""compute(facts): validate, then prepare the federal, PA and local returns in one pass."""

from __future__ import annotations

from . import yeardata
from .facts import normalize, validate
from .federal import Federal
from .local import Local
from .pa import PA
from .ret import Return


def compute(facts: dict) -> dict:
    errors = validate(facts)
    if errors:
        return {"outcome": "invalid", "errors": errors, "status": "Nothing was computed. Fix the facts and try again."}
    f = normalize(facts)
    try:
        yd = yeardata.load(f["year"])
    except ValueError as e:
        return {"outcome": "invalid", "errors": [str(e)], "status": "Nothing was computed."}
    for w in f["w2"]:
        locations = {w[k].strip().upper() for k in ("work_municipality", "box20") if w.get(k)}
        if len(locations) != 1 or not locations.issubset(yd.register) or (w.get("box19") and "box18" not in w):
            return {"outcome": "invalid", "errors": ["Verify the work municipality and local wages for each W-2."],
                    "status": "Nothing was computed."}
        w["work_municipality"] = locations.pop()
    ret = Return(yd.year)
    fed = Federal(f, yd, ret)
    fed.run()
    pa = PA(f, yd, ret, fed.people)
    pa.run()
    Local(f, yd, ret, fed.people, pa.compensation).run()
    ret.flag("info", "human_review", "A person must review every line, sign and file. This tool never files or submits anything.", "Circular 230 section 10.22 (diligence); IRS Pub 4012 Quality Review")
    out = ret.as_dict()
    out["notes"] = ret.notes
    return out
