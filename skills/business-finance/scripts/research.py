"""Check one month against two redacted records. No network, no stored statements."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile

from finance import FIELDS, reconcile


def save(path, data):
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as temp:
        json.dump(data, temp, indent=2)
        temp.flush()
        os.fsync(temp.fileno())
    os.replace(temp.name, path)


def read_source(path, month, fields):
    import io
    raw = path.read_bytes()
    rows = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""), strict=True)
    if rows.fieldnames != ["month", "field", "amount", "reference"]:
        raise ValueError(f"{path.name}: expected month,field,amount,reference")
    values, refs = {}, {}
    for row in rows:
        key = row["field"]
        if (None in row or row["month"] != month or key not in fields or key in values
                or not (row["reference"] or "").strip() or not row["amount"]):
            raise ValueError(f"{path.name} line {rows.line_num}: check period, field, amount and locator")
        values[key] = row["amount"]
        refs[key] = [rows.line_num, row["reference"]]
    if set(values) != set(fields):
        raise ValueError(f"{path.name}: missing {', '.join(sorted(set(fields) - values.keys()))}")
    return values, {"sha256": hashlib.sha256(raw).hexdigest(), "rows": refs}


def check(job, state):
    before = state.get("accepted")
    sources, totals = {}, {}
    for filename, fields in (("business.csv", FIELDS[:3]), ("home.csv", FIELDS[3:])):
        path = job / filename
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Supply {filename} with {', '.join(fields)}")
        values, sources[filename] = read_source(path, state["month"], fields)
        totals.update(values)
    if (job / "business.csv").samefile(job / "home.csv"):
        raise ValueError("Use two independent records")
    result = reconcile(totals)
    if before and before != sources:
        raise ValueError("Sources changed. Review both revisions and start a new job for the revised month.")
    state["accepted"] = sources
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("job", type=Path)
    parser.add_argument("--month", help="YYYY-MM when starting a new job")
    args = parser.parse_args()
    job = args.job.resolve()
    path = job / "reconcile.json"
    if args.month:
        if not re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", args.month):
            parser.error("Use YYYY-MM")
        job.mkdir(mode=0o700, parents=True, exist_ok=True)
        with open(path, "x", opener=lambda p, f: os.open(p, f, 0o600)) as new:
            json.dump({"month": args.month, "attempts": []}, new)
    if not path.is_file() or path.is_symlink():
        parser.error("Start a new job with --month YYYY-MM")
    state = json.loads(path.read_text())
    report = {"goal": f"Reconcile the two records for {state['month']}", "job": str(job)}
    try:
        report["cash_change"] = check(job, state)
        report.update(status="matched", sources=state["accepted"],
                      next="Review the cited original lines and report any omissions.")
    except (ValueError, OSError, csv.Error) as exc:
        report.update(status="unresolved", next=str(exc))
    attempt = [report["status"], report["next"]]
    if not state["attempts"] or state["attempts"][-1] != attempt:
        state["attempts"].append(attempt)
        save(path, state)
    report["history"] = state["attempts"][-3:]
    print(json.dumps(report))
    return int(report["status"] != "matched")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Cannot read this job: {exc}")
