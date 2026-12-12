"""Load one tax year's figures and give each a citation string."""

from __future__ import annotations

import csv
import tomllib
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"

# Erie County register columns (labels from the DCED report header, same order as the CSV).
REGISTER_COLUMNS = [
    "year", "county", "municipality_id", "municipality", "school_district_id", "school_district",
    "municipal_nonresident_eit", "municipal_nonresident_eit_effective", "municipal_resident_eit",
    "municipal_resident_eit_effective", "school_district_eit", "school_district_eit_effective",
    "school_district_pit", "total_resident_eit", "municipal_eit_lie", "school_district_eit_lie",
    "municipal_lst", "municipal_lst_effective", "school_district_lst", "school_district_lst_effective",
    "total_lst", "municipal_lst_lie", "school_district_lst_lie",
]


class Year:
    def __init__(self, year: int):
        folder = DATA / str(year)
        if not folder.is_dir():
            raise ValueError(f"tax year {year} is not supported; supported years: {supported_years()}")
        self.year = year
        self.federal = tomllib.loads((folder / "federal.toml").read_text())
        self.pa = tomllib.loads((folder / "pa.toml").read_text())
        self.local = tomllib.loads((folder / "local.toml").read_text())
        self.register = _register(folder / "dced_erie_county_register.csv")

    def cite(self, book: str, table: str) -> str:
        doc = getattr(self, book)
        entry = doc[table]
        src = doc["sources"][entry["src"]]
        return f"{src['title']}: {entry['at']} <{src['url']}>"


def _register(path: Path) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.reader(fh)
        next(reader)
        for raw in reader:
            if len(raw) < len(REGISTER_COLUMNS):
                continue
            row = dict(zip(REGISTER_COLUMNS, raw))
            psd = raw[-3] if len(raw) >= 3 else ""
            row["psd_code"] = psd
            row["eit_collector"] = raw[len(REGISTER_COLUMNS)]
            rows[row["municipality"].upper()] = row
    return rows


def supported_years() -> list[int]:
    return sorted(int(p.name) for p in DATA.iterdir() if p.is_dir() and p.name.isdigit())


@lru_cache(maxsize=4)
def load(year: int) -> Year:
    return Year(year)
