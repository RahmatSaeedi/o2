"""Appendix C: list the programs of companion/ by reading their source, without running them.

    python companion/appC/appC_catalogue.py

Counts programs, tests, output files and published values, and finds who reads whose values.
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
from typing import NamedTuple

HERE = os.path.dirname(os.path.abspath(__file__))
COMPANION = os.path.dirname(HERE)
ROOT = os.path.dirname(COMPANION)
sys.path.insert(0, COMPANION)
from bookdata import write_output  # noqa: E402

SCOPE = re.compile(r"^(ch\d\d|appA|design|steam|revised_\w+|)$")    # appendices B to H carry their own list of programs
STANDARD = set(sys.stdlib_module_names)


class Program(NamedTuple):
    path: str               # from the project root, with /
    folder: str             # ch04, design, steam, appA ...
    name: str
    runs: bool              # has  if __name__ == "__main__"
    test: bool
    tests: int              # number of test functions
    lines: int
    imports: frozenset      # modules named in import lines
    doc: str
    text: str


def programs():
    """Every .py file of companion/, sorted, without caches."""
    out = []
    for folder, sub, names in os.walk(COMPANION):
        sub[:] = sorted(s for s in sub if not s.startswith((".", "__")) and s != "expected")
        where = os.path.relpath(folder, COMPANION).replace("\\", "/")
        where = "" if where == "." else where
        if not SCOPE.match(where):
            continue
        for n in sorted(names):
            if not n.endswith(".py") or n == "__init__.py":
                continue
            path = os.path.join(folder, n)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            tree = ast.parse(text)
            mods = set()
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    mods |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.module:
                    mods.add(node.module.split(".")[0])
            out.append(Program(os.path.relpath(path, ROOT).replace("\\", "/"), where, n,
                               'if __name__ == "__main__"' in text, n.startswith("test_"),
                               sum(isinstance(x, ast.FunctionDef) and x.name.startswith("test") for x in ast.walk(tree)),
                               text.count("\n"), frozenset(mods), ast.get_docstring(tree) or "", text))
    return out


def packages(progs):
    """Modules that are neither standard Python nor part of the book."""
    own = {p.name[:-3] for p in progs} | {p.folder for p in progs}
    count = {}
    for p in progs:
        for m in p.imports - STANDARD - own - {"__future__"}:
            count.setdefault(m, []).append(p)
    return count




def reads(progs):
    """{(owner, reader)}: folder `reader` reads published values of `owner`, directly or through an import."""
    out = set()
    for p in progs:
        if p.test:
            continue
        for owner in set(re.findall(r"""read\(\s*["'](ch\d\d|design|revised_\w+)["']""", p.text)):
            out.add((owner, p.folder))
        for m in p.imports:
            hit = re.match(r"(ch\d\d|design|revised_[a-z]+)(_|$)", m)
            if hit:
                out.add((hit[1], p.folder))
    return {(a, b) for a, b in out if a != b}


def published(folder):
    path = os.path.join(COMPANION, folder, "expected", "handover.json")
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def outputs(folder):
    path = os.path.join(COMPANION, folder, "expected")
    return sorted(n for n in os.listdir(path) if n.endswith(".txt")) if os.path.isdir(path) else []


def table(progs):
    """One row per folder: programs, lines, tests, output files, published values."""
    out = []
    for f in sorted({p.folder for p in progs if p.folder}):
        mine = [p for p in progs if p.folder == f]
        out.append((f, sum(not p.test for p in mine), sum(p.lines for p in mine if not p.test), sum(p.tests for p in mine),
                    len(outputs(f)), len(published(f))))
    return out


def main():
    progs = programs()
    rows = table(progs)
    out = [f"{'folder':15s}{'programs':>9s}{'lines':>7s}{'tests':>7s}{'outputs':>9s}{'published':>11s}"]
    out += [f"{f:15s}{a:9d}{b:7d}{c:7d}{d:9d}{e:11d}" for f, a, b, c, d, e in rows]
    out += [f"{'sum':15s}" + "".join(f"{sum(r[i] for r in rows):{w}d}" for i, w in ((1, 9), (2, 7), (3, 7), (4, 9), (5, 11)))]
    write_output(__file__, "a_catalogue", out)

    book = progs
    out = ["packages outside standard Python (programs + tests):"]
    for m, users in sorted(packages(book).items()):
        out.append(f"  {m:8s} programs {sum(not p.test for p in users):3d}  tests {sum(p.test for p in users):3d}  "
                   + ", ".join(sorted({p.folder or '(top)' for p in users if not p.test}))[:40])
    link = reads(book)
    own = sorted({a for a, _ in link})
    out += ["", "owner -> folders whose programs read its values or use its functions"]
    for a in own:
        who = sorted(b for x, b in link if x == a)
        line = f"  {a:14s}{len(who):3d}  "
        for w in who:
            if len(line) + len(w) > 76:
                out.append(line)
                line = " " * 21
            line += w + " "
        out.append(line.rstrip())
    tags = {}
    for r in published("design").values():
        tags[r["tag"]] = tags.get(r["tag"], 0) + 1
    out += ["", "tags of the design values: " + ", ".join(f"{k} {v}" for k, v in sorted(tags.items()))]
    out += ["steam used by: " + str(len({p.folder for p in book if "steam" in p.imports and not p.test and p.folder not in ("steam",)})) + " folders",
            "design used by: " + str(len({b for a, b in link if a == "design"})) + " folders",
            f"programs {sum(not p.test for p in book if p.folder)}, of which "
            f"{sum(not p.test and not p.runs for p in book if p.folder)} only hold functions for others"]
    write_output(__file__, "b_links", out)


if __name__ == "__main__":
    main()
