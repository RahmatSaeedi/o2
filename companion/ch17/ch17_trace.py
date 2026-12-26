"""Chapter 17: is the chain requirement - calculation - equipment - control - drawing - test - criterion whole?"""
import csv
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from bookdata import read, write_output                      # noqa: E402

EQUIPMENT = ["sterilizer", "steam generator", "feed tank", "steam main", "RO train", "second pass", "permeate tank",
             "softener", "carbon bed", "filter", "vacuum pump", "air handling"]
LINKS = ["source", "value_key", "calculation", "equipment", "control", "drawing", "verification", "acceptance"]
METHODS = {"test", "analysis", "inspection", "demonstration"}


def rows(draft=3):
    with open(HERE / "ch17_requirements.csv", encoding="utf-8") as fh:
        return [r for r in csv.DictReader(fh) if int(r["since"]) <= draft]


def broken(table):
    """(id, column) of every link that is empty or still open."""
    return [(r["id"], k) for r in table for k in LINKS if r[k] in ("", "open")]


def without_requirement(table):
    return [e for e in EQUIPMENT if e not in {r["equipment"] for r in table}]


def problems(table):
    ids = [r["id"] for r in table]
    out = [f"{i} twice" for i in set(ids) if ids.count(i) > 1]
    out += [f"{r['id']}: method {r['verification']}" for r in table if r["verification"] not in METHODS]
    for r in table:
        if r["value_key"] != "open" and not r["value_key"][0].isdigit():      # a digit: the limit itself, from a text
            read("design", r["value_key"])                   # KeyError if the project has no such value
    return out


def lines():
    out = []
    for n in (1, 2, 3):
        t = rows(n)
        out += [f"draft {n}: {len(t)} requirements; formal problems {problems(t)}",
                f"  open links: {broken(t)}", f"  equipment without requirement: {without_requirement(t)}"]
    return out


if __name__ == "__main__":
    write_output(__file__, "ch17_trace", [p for s in lines() for p in ([s] if len(s) <= 78 else [s[:77], "    " + s[77:]])])
