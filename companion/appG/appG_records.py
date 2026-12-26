"""Appendix G: follow the links between filled forms and look for gaps in them.

    python companion/appG/appG_records.py

records.csv is a small teaching set: one line for each filled form. Three gaps were planted on purpose.
"""
from __future__ import annotations

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read, write_output  # noqa: E402

TODAY = 52       # day of the project, teaching assumption


def load(path=os.path.join(HERE, "records.csv")):
    with open(path, encoding="utf-8") as fh:
        rows = {r["id"]: r for r in csv.DictReader(fh)}
    for r in rows.values():
        r["needs"] = r["needs"].split()
        missing = [n for n in r["needs"] if n not in rows]
        if missing:
            raise ValueError(f"{r['id']} needs unknown form {missing}")
    return rows


# [start: basic]
def affected(rows, start):
    """Forms that use `start`, directly or through others."""
    distance, front, step = {start: 0}, {start}, 0
    while front:
        step += 1
        front = {r for r in rows if r not in distance
                 and front & set(rows[r]["needs"])}
        distance |= {r: step for r in rows if r in front}
    return distance


def split(rows, start, old, new):
    """Sort the affected forms by the work they need."""
    hit = affected(rows, start)
    value = {r: rows[r]["value"] for r in hit}
    return {"rewrite": [r for r in hit if value[r] == old],
            "confirm": [r for r in hit if value[r] == new],
            "read": [r for r in hit if value[r] not in (old, new)],
            "no evidence": [r for r in hit if r.startswith(("REQ", "TR"))
                            and not rows[r]["evidence"]]}
# [end: basic]


def gaps(rows, today=TODAY):
    """Points to look at. Two different numbers are a question, not yet a violation: 14 meets "at least 10"."""
    out = []
    for i, r in rows.items():
        if not r["maker"]:
            out.append(f"{i}: no responsible name")
        if r["maker"] and r["maker"] == r["checker"]:
            out.append(f"{i}: maker and checker are the same person")
        if r["state"] == "open" and r["due"] and int(r["due"]) < today:
            out.append(f"{i}: open, {today - int(r['due'])} days late")
        if i.startswith(("REQ", "TR")) and not r["evidence"]:
            out.append(f"{i}: no evidence")
        for n in r["needs"]:
            if r["value"] and rows[n]["value"] and r["unit"] == rows[n]["unit"] and r["value"] != rows[n]["value"]:
                out.append(f"{i} says {r['value']}, {n} says {rows[n]['value']} {r['unit']}")
    return out


def compatible(supply, accept):
    """The supplied range must lie inside the accepted range."""
    return accept[0] <= supply[0] and supply[1] <= accept[1]


def main():
    rows = load()
    hit = affected(rows, "DEC-01")
    out = [f"{len(rows)} records; design value start_interval = {read('design', 'start_interval')} min",
           "forms that depend on DEC-01, by distance:"]
    for d in range(max(hit.values()) + 1):
        out.append(f"  {d}: " + " ".join(r for r in hit if hit[r] == d))
    parts = split(rows, "DEC-01", "10", "14")
    out += [f"{k} ({len(v)}): " + " ".join(v) for k, v in parts.items()]
    out += ["gaps in all records:"] + ["  " + g for g in gaps(rows)]
    out += [f"interface 5: supply 628-800 inside 530-1000: {compatible((628, 800), (530, 1000))};"
            f" inside 729-1000: {compatible((628, 800), (729, 1000))}",
            f"starts every 10 min: supply 537-800 inside the promised 628-800: {compatible((537, 800), (628, 800))}",
            f"soft water: supply 250-450 inside 300-600: {compatible((250, 450), (300, 600))}"]
    write_output(__file__, "records", out)


if __name__ == "__main__":
    main()
