"""Chapter 9: cross-check of a small document set (ch09_docset.yml).

Each check compares two documents. It finds disagreement, not a value that is wrong in both.
"""
from __future__ import annotations

import os
import sys
from collections import Counter

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402


def load(issue):
    with open(os.path.join(HERE, "ch09_docset.yml"), encoding="utf-8") as fh:
        return yaml.safe_load(fh)[issue]


# [start: drain]
def undrained(path, drains):
    """Points where a pipe comes down and then runs level or up: water collects there."""
    points = zip(path, path[1:], path[2:])
    low = [b for a, b, c in points if b[2] < a[2] and a[:2] == b[:2] and c[2] >= b[2]]
    return [p for p in low if p not in drains]
# [end: drain]


def check(d):
    found = []
    for n in d["nodes"]:
        r = sum(d["streams"][s] for s in n["in"]) - sum(d["streams"][s] for s in n["out"])
        if abs(r) > 0.5:
            found.append(("balance", f"{n['name']}: in minus out = {r} kg/h"))
    for line in d["lines"]:
        nozzle = d["nozzles"][line["nozzle"]]
        if line["end_dn"] != nozzle["dn"]:
            found.append(("size", f"{line['tag']} ends DN {line['end_dn']}, "
                                  f"{line['nozzle']} is DN {nozzle['dn']}"))
        if line["end_at"] != nozzle["at"]:
            found.append(("place", f"{line['tag']} ends {line['end_at']}, "
                                   f"{line['nozzle']} at {nozzle['at']}"))
        for p in undrained(line["path"], line["drains_at"]) if line.get("steam") else []:
            found.append(("drain", f"{line['tag']}: low point {p} without drip leg"))
    low, high = d["reach"]
    for v in d["valves"]:
        if not low <= v["at"][2] <= high:
            found.append(("access", f"{v['tag']} at EL {v['at'][2]}"))
    for tag, n in Counter(i["tag"] for i in d["instruments"]).items():
        if n > 1:
            found.append(("tag", f"{tag} names {n} instruments"))
    for s in d["signals"]:
        if not (s["from"] and s["source_terminal"] and s["target_terminal"]):
            found.append(("interface", f"signal '{s['name']}' has no source terminal"))
    for b in d["based_on"]:
        if d["register"][b["uses"]] != b["rev"]:
            found.append(("issue", f"{b['doc']} uses {b['uses']} rev {b['rev']}, "
                                   f"current {d['register'][b['uses']]}"))
    return found


def untapped(d):
    """Asked after a person compared the P&ID with the isometric: where does each instrument join the pipe?"""
    return [("tapping", f"{i['tag']} has no place on the isometric of {i['line']}")
            for i in d["instruments"] if i.get("line") and i["tag"] not in d["tappings"]]


def main():
    out = []
    for issue in "AB":
        found = check(load(issue))
        out.append(f"set {issue}: {len(found)} finding(s)")
        out += [f"  {k:9s} {t}" for k, t in found]
    b = load("B")
    out.append(f"set B, tappings written on the isometric: {len(untapped(b))} finding(s)")
    found = untapped({**b, "tappings": {}})
    out.append(f"set B, first print without tappings: {len(found)} finding(s)")
    out += [f"  {k:9s} {t}" for k, t in found]
    write_output(__file__, "ch09_docset", out)


if __name__ == "__main__":
    main()
