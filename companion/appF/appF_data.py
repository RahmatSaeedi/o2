"""Appendix F: the document set of the example hospital as data.

    from appF_data import load, expand, names

Every tag is written once, in data/*.csv, as a pattern: TT-1{n}01 with rep = stz means
TT-1101, TT-1201 ... TT-1501. {A-C}, {1-4} and {11-34} stand for running letters or numbers.
"""
from __future__ import annotations

import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
UNITS = {"": [""], "stz": "12345", "gen": "123", "train": "34", "pass2": "12", "tank": "12", "washer": "12",
         "power": "12"}
FULL = re.compile(r"^([A-Z]{1,4})-(\d{4})([A-C]?)$")


def load(name: str) -> list[dict]:
    with open(os.path.join(DATA, name + ".csv"), encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    for r in rows:
        if None in r or None in r.values():
            raise ValueError(f"{name}: wrong number of columns in {r}")
    return rows


def series(text: str) -> list[str]:
    """TT-1{n}0{1-2} with n already filled -> the single tags."""
    m = re.search(r"\{(\w+)-(\w+)\}", text)
    if not m:
        return [text]
    a, b = m.groups()
    run = range(int(a), int(b) + 1) if a.isdigit() else map(chr, range(ord(a), ord(b) + 1))
    return [t for x in run for t in series(text[:m.start()] + str(x) + text[m.end():])]


def names(pattern: str, rep: str) -> list[str]:
    return [t for n in UNITS[rep] for t in series(pattern.replace("{n}", n))]


def items(cell: str) -> list[str]:
    """All tags of one cell: 'V-3101{A-B} T-3101' -> V-3101A, V-3101B, T-3101."""
    return [t for p in cell.split() for t in series(p)]


def expand(rows: list[dict]) -> list[dict]:
    """One row per real item; {n} is filled in every column."""
    out = []
    for r in rows:
        for n in UNITS[r["rep"]]:
            filled = {k: v.replace("{n}", n) for k, v in r.items()}
            out += [{**filled, "tag": t} for t in series(filled["tag"])]
    return out


def everything() -> dict[str, list[dict]]:
    return {k: expand(load(k)) for k in ("equipment", "lines", "valves", "instruments")}


def io_rows() -> list[dict]:
    """The central list of chapter 32 (its own file), with the tags of this appendix."""
    path = os.path.join(os.path.dirname(HERE), "ch32", "io_list.csv")
    with open(path, encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    tags = {r["signal"]: r for r in load("io_tags")}
    fa = {r["signal"]: r for r in load("io_fa")}
    for r in rows:
        key = r["signal"] if r["signal"] in tags else f"{r['signal']}|{r['unit']}"
        t = tags[key]
        r["pattern"], r["rep"] = t["tag"], t["rep"]
        r["tags"] = [x for p in t["tag"].split() for x in names(p, t["rep"])]
        r["fa"], r["loss_fa"] = fa[key]["fa"], fa[key]["loss"]
    return rows
