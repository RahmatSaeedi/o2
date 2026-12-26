"""Appendix F: consistency of the lists.

    python companion/appF/appF_checks.py

problems(lists) returns every fault as one line. An empty answer proves agreement between the lists,
not that the plant is right.
"""
from __future__ import annotations

import collections
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from appF_calc import commands_without_panel  # noqa: E402
from appF_data import FULL, everything, expand, io_rows, items, load  # noqa: E402
from bookdata import write_output  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(HERE))
OUTSIDE = {"@raw", "@soft", "@sewer"}
OWNERS = ("09", "21", "22", "25", "26", "29", "37")
NEEDS_LINE = re.compile(r"(P|T|V|W|SG|STZ|SEP|DS|F-3)-?\d")          # devices that a line of the list must reach
PROTECTS = re.compile(r"PSV-(1\d0[12]|22[123]1)$")                      # relief valves of a pressure vessel
BY_HAND = {"T-3102", "T-3501"}                                       # salt and cleaning solution: filled by hand
OPEN_COMMANDS = {"H-2201", "P-3501", "H-3501", "P-4201", "H-4201", "XV-4203", "SC-4201", "H-5301", "XV-5302", "XV-5304"}   # open point
OLD = re.compile(r"\[([A-Z]{1,4}-\d{3}[A-C]?)\]\{\.ltr\}")


# [start: checks]
def problems(lists, trips, central, io):
    bad = []
    count = collections.Counter(r["tag"] for rows in lists.values() for r in rows)
    bad += [f"duplicate tag {t}" for t, n in count.items() if n > 1]
    bad += [f"bad pattern {t}" for t in count if not FULL.match(t)]
    known = set(count)
    signals = {t for r in io for t in r["tags"]}
    for r in lists["lines"]:
        bad += [f"line {r['tag']} ends at unknown {e}" for e in items(r["frm"]) + items(r["to"]) if e not in known | OUTSIDE]
    places = {r["tag"] for k in ("equipment", "lines") for r in lists[k]}
    bad += [f"valve {r['tag']} on unknown {t}" for r in lists["valves"] for t in items(r["line"]) if t not in places]
    places |= {r["tag"] for r in lists["valves"]}
    bad += [f"instrument {r['tag']} at unknown {t}" for r in lists["instruments"] for t in items(r["at"])
            if t not in places]
    bad += [f"no fail position for {r['tag']}" for r in lists["valves"]
            if r["tag"].startswith(("XV", "FCV")) and r["fail"] == "—"]
    for r in trips + central:
        bad += [f"cause without device: {t}" for t in items(r["tags"]) if t not in known | signals | {"PLC"}]
    wired = {r["tag"] for r in lists["instruments"] if r["panel"] == "cen"}
    bad += [f"central instrument {t} is not in the input/output list" for t in sorted(wired - signals)]
    bad += [f"signal {t} has no device" for t in sorted(signals - known) if not t.startswith(("YS", "YC", "YA", "YI"))
            and t != "HS-9001"]
    for r in io:
        if len(r["tags"]) != int(r["count"]):
            bad.append(f"{r['signal']}: {r['count']} channels, {len(r['tags'])} tags")
    fail = {r["tag"]: r["fail"] for r in lists["valves"]}
    safe = {"XV-1101": "بسته", "XV-1103": "بسته", "XV-1104": "باز", "XV-3301": "بسته", "XV-3306": "بسته",
            "XV-3307": "باز", "XV-5106": "بسته", "XV-5107": "باز", "XV-5311": "بسته",
            "XV-5108": "باز"}
    bad += [f"{t} fails {fail.get(t)}, the matrix needs {s}" for t, s in safe.items() if fail.get(t) != s]
    fed = {t for r in lists["lines"] for t in items(r["to"])}
    bad += [f"no line feeds {r['tag']}" for r in lists["equipment"] if NEEDS_LINE.match(r["tag"]) 
            and r["tag"] not in fed | BY_HAND]
    vessel = {r["tag"]: r["line"] for r in lists["valves"] if PROTECTS.match(r["tag"])}
    bad += [f"relief valve {t} stands on {at}, not on its vessel" for t, at in vessel.items()
            if not at.startswith(("STZ", "SG"))]
    caused = {t for r in trips + central for t in items(r["tags"])}
    bad += [f"{r['tag']} stops something but stands in no matrix" for r in lists["instruments"]
            if ("توقف" in r["role"] or "خاموش کردن" in r["role"]) and r["tag"] not in caused]
    bad += [f"command of {t} is counted in no panel" for t in commands_without_panel() if t not in OPEN_COMMANDS]
    return bad
# [end: checks]


def chapter_tags() -> set[tuple[str, str]]:
    found = set()
    for ch in OWNERS:
        for path in glob.glob(os.path.join(ROOT, "chapters", ch, "*.qmd")):
            with open(path, encoding="utf-8") as fh:
                found |= {(ch, t) for t in OLD.findall(fh.read())}
    return {(c, t) for c, t in found if not t.startswith(("A-", "D-", "U-", "PFD", "PID", "GA", "LL", "IL", "CS", "SL", "VND", "ISO"))}


def map_problems(rows, known, used):
    have = {(r["chapter"].zfill(2), r["old"]) for r in rows}
    bad = [f"chapter {c}: {t} has no project tag" for c, t in sorted(used - have)]
    return bad + [f"{r['old']} -> {r['new']} does not exist" for r in rows if r["new"] != "—" and r["new"] not in known]


def drawn_tags() -> set[tuple[str, str]]:
    """Every four-digit tag written in the figures appF-*.tex."""
    out = set()
    for path in glob.glob(os.path.join(ROOT, "diagrams", "appF-*.tex")):
        with open(path, encoding="utf-8") as fh:
            tex = fh.read()
        found = re.findall(r"\b([A-Z]{1,4})(?:-|\\\\|-\\\\)(\d{4}[A-C]?)\b(?!\\n\b)", tex)
        out |= {(os.path.basename(path), f"{a}-{b}") for a, b in found}
    return out


def ambiguous(rows):
    """Old names that stand for more than one project tag."""
    m = collections.defaultdict(set)
    for r in rows:
        if r["new"] != "—" and "-" in r["old"]:
            m[r["old"]].add(r["new"])
            old = r["old"].split("-")
            if r["chapter"] == "29" and old[1][0] == "3" and re.match(r"[A-Z]+-33", r["new"]):
                m[f"{old[0]}-4{old[1][1:]}"].add(r["new"].replace("-33", "-34"))     # chapter 29: train B is the 400 series
        if r["chapter"] == "22" and r["old"].split("-")[1].startswith("1"):
            for n in "2345":                            # rule of chapter 22: the first digit is the machine
                a, b = r["old"].split("-")
                m[f"{a}-{n}{b[1:]}"].add(r["new"].replace("-11", f"-1{n}"))
    return {k: sorted(v) for k, v in m.items() if len(v) > 1}


def main():
    lists, io, rows = everything(), io_rows(), load("tagmap")
    trips = expand([{**r, "rep": r["unit"], "tag": f"row{i}"} for i, r in enumerate(load("trips"))])
    known = {r["tag"] for v in lists.values() for r in v}
    bad = problems(lists, trips, load("central"), io) + map_problems(rows, known, chapter_tags())
    drawn = {x for x in drawn_tags() if not x[1].startswith("GA")}
    bad += [f"{f}: {t} is not in the lists" for f, t in sorted(drawn) if t not in known]
    out = ["items: " + ", ".join(f"{k} {len(v)}" for k, v in lists.items()),
           "printed rows: " + ", ".join(f"{k} {len(load(k))}" for k in lists),
           f"tags in all {len(known)}; tags of the chapters found {len(chapter_tags())}, mapped {len(rows)}",
           f"tags in the figures: {len(drawn)}",
           "problems: " + (str(len(bad)) if bad else "none")] + ["  " + b for b in bad[:60]]
    twice = ambiguous(rows)
    out += ["", f"old names with more than one meaning: {len(twice)}"]
    out += [f"  {k}: {', '.join(v)}" for k, v in sorted(twice.items())]
    write_output(__file__, "checks", out)


if __name__ == "__main__":
    main()
