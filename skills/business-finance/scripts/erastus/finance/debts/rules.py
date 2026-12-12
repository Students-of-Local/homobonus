"""Load data/rules.toml and turn a table's src and at into a citation string."""

from __future__ import annotations

import tomllib
from pathlib import Path

PATH = Path(__file__).parent / "data" / "rules.toml"
RULES = tomllib.loads(PATH.read_text())


def cite(table: str, _key: str | None = None) -> str:
    """Citation for a top-level table, or for one entry of a table of tables (warnings)."""
    entry = RULES[table]
    if _key and isinstance(entry.get(_key), dict):
        entry = entry[_key]
    src = RULES["sources"][entry["src"]]
    return f"{src['title']}: {entry['at']} <{src['url']}>"
