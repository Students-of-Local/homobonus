"""Shared checks for callers of the return engine."""


def tax_error(result):
    refused = [f["message"] for f in result.get("flags", []) if f["level"] == "refuse"]
    if refused or result.get("outcome") not in ("prepared", "prepared_with_flags"):
        return "; ".join(result.get("errors", []) + refused) or "Tax computation needs human review."
