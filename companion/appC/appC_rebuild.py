"""Appendix C: build every number of the book again from nothing, in a copy, and compare.

    python companion/appC/appC_rebuild.py             # some minutes, one program at a time

The copy holds the programs and data/constants.yml, but no expected/ folder and no plot data. A program
that needs a file of another program fails at first; it waits for the next round. At the end every
file that the copy produced is compared with the file that the book had at the START (a second copy),
so that a chapter corrected meanwhile does not disturb the comparison. The book itself is only read.
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402
from appC_catalogue import SCOPE, programs, published  # noqa: E402

TRACE = '''

_plain_read, _plain_constant, _noted = read, constant, set()


def _note(owner, name):
    """In the copy only: note which program asked for which value."""
    import sys
    if (owner, name) not in _noted:
        _noted.add((owner, name))
        with open(os.path.join(HERE, "trace.txt"), "a", encoding="utf-8") as fh:
            fh.write(os.path.basename(os.path.dirname(os.path.abspath(sys.argv[0]))) + " " + owner + " " + name + "\\n")


def read(chapter, name):
    _note(chapter, name)
    return _plain_read(chapter, name)


def constant(name):
    _note("constants", name)
    return _plain_constant(name)
'''
NUMBER = re.compile(r"[-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def copy_sources(target):
    skip = shutil.ignore_patterns("expected", "__pycache__", ".pytest_cache", "app[B-Z]")
    shutil.copytree(os.path.join(ROOT, "companion"), os.path.join(target, "companion"), ignore=skip)
    shutil.copytree(os.path.join(ROOT, "data"), os.path.join(target, "data"))
    os.makedirs(os.path.join(target, "diagrams", "data"))
    with open(os.path.join(target, "companion", "bookdata.py"), "a", encoding="utf-8", newline="\n") as fh:
        fh.write(TRACE)


def copy_results(target):
    """The files to compare with, as they stand now."""
    for n in files_of(ROOT):
        os.makedirs(os.path.dirname(os.path.join(target, n)), exist_ok=True)
        shutil.copyfile(os.path.join(ROOT, n), os.path.join(target, n))


def readers(target):
    """{(owner, key): set of folders that read it}, from the notes of the copy."""
    out = {}
    with open(os.path.join(target, "companion", "trace.txt"), encoding="utf-8") as fh:
        for reader, owner, key in {tuple(s.split()) for s in fh}:
            out.setdefault((owner, key), set()).add(reader)
    return {k: v - {k[0]} for k, v in out.items() if v - {k[0]}}


def trace_report(use):
    """Which published values are read by which chapters."""
    own, every = {}, 0
    for f in sorted({p.folder for p in programs()}):
        n = len(published(f))
        every += n
        if n:
            own[f] = n
    pub = {k: v for k, v in use.items() if k[0] != "constants"}
    out = [f"published values {every}, read by another folder {len(pub)}", "", "owner           published   read   by folders"]
    for f, n in own.items():
        keys = [k for k in use if k[0] == f]
        who = sorted(set().union(*(use[k] for k in keys))) if keys else []
        out += textwrap.wrap(f"{f:15s}{n:9d}{len(keys):8d}   " + (" ".join(who) or "-"), 78, subsequent_indent=" " * 35, drop_whitespace=False)
    chapters = {k: {x for x in v if x.startswith("ch")} for k, v in use.items()}
    rank = lambda who: sorted(((len(v), k[1], v) for k, v in chapters.items() if k[0] == who and v), key=lambda r: (-r[0], r[1]))  # noqa: E731
    out += ["", f"design values read by at least one chapter: {len(rank('design'))}; the most read:"]
    top = rank("design")[:15]
    with open(os.path.join(ROOT, "diagrams", "data", "appC-readers.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("i,n\n" + "".join(f"{i},{n}\n" for i, (n, _, _) in enumerate(top[:10])))
    for n, key, who in top:
        out += textwrap.wrap(f"  {key:32s}{n:3d}  " + " ".join(sorted(who)), 78, subsequent_indent=" " * 39)
    out += ["", f"constants (data/constants.yml) that a chapter uses: {len(rank('constants'))}; the most used:"]
    for n, key, who in rank("constants")[:5]:
        out += textwrap.wrap(f"  {key:32s}{n:3d}  " + " ".join(sorted(who)), 78, subsequent_indent=" " * 39)
    return [s.rstrip() for s in out]


def every_reader(use):
    """One entry for each value that another folder reads: owner, name, folders of the readers."""
    out = ["# owner name: folders whose programs asked for it (appC_rebuild.py)"]
    for (owner, key), who in sorted(use.items()):
        out += textwrap.wrap(f"{owner} {key}: " + " ".join(sorted(who)), 78, subsequent_indent="    ")
    return out


def run_rounds(target, names, limit=600):
    """Run until no program is left or a whole round brings nothing new. Returns {name: (round, seconds)}, failures."""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONDONTWRITEBYTECODE="1")
    done, waiting, message, turn = {}, list(names), {}, 0
    while waiting:
        turn += 1
        left = []
        for name in waiting:
            t0 = time.time()
            try:
                p = subprocess.run([sys.executable, name], cwd=target, env=env, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=limit)
                bad, text = p.returncode, p.stderr
            except subprocess.TimeoutExpired:
                bad, text = 1, f"longer than {limit} s"
            if bad:
                left.append(name)
                message[name] = (text.strip().splitlines() or ["?"])[-1]
            else:
                done[name] = (turn, time.time() - t0)
                print(f"  round {turn}  {time.time() - t0:6.1f} s  {name}", flush=True)
        if len(left) == len(waiting):
            break
        waiting = left
    return done, {n: message[n] for n in waiting}


def compare(new, old):
    """'same', 'spaces', 'digits' (same words; numbers within 1 in 1000), 'other'."""
    if new == old:
        return "same"
    if new.split() == old.split():
        return "spaces"
    if NUMBER.sub("#", new).split() == NUMBER.sub("#", old).split():
        a, b = (list(map(float, NUMBER.findall(s))) for s in (new, old))
        if all(abs(x - y) <= 1e-3 * max(abs(x), abs(y)) + 1e-12 for x, y in zip(a, b)):
            return "digits"
    return "other"


def files_of(root):
    """Every expected/ file and plot table of the programs in scope under root, as relative paths."""
    out = []
    for top, pick in (("companion", "expected"), (os.path.join("diagrams", "data"), "")):
        for folder, _, names in os.walk(os.path.join(root, top)):
            if pick in folder.replace("\\", "/").split("/") or not pick:
                out += [os.path.relpath(os.path.join(folder, n), root).replace("\\", "/") for n in names]
    return sorted(n for n in out if SCOPE.match(n.split("/")[1] if n.startswith("companion") else n.split("/")[-1].split("-")[0]))


def text_of(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read().replace("\r\n", "\n")


def main():
    target, kept = tempfile.mkdtemp(prefix="book-rebuild-"), tempfile.mkdtemp(prefix="book-kept-")
    try:
        copy_results(kept)
        copy_sources(target)
        names = [p.path for p in programs() if p.runs]
        names.sort(key=lambda n: ("/design/" not in n, "/revised_" in n))      # the project numbers first, revised values last
        t0 = time.time()
        done, failed = run_rounds(target, names)
        minutes = (time.time() - t0) / 60
        mine, book = files_of(target), files_of(kept)
        verdict = {n: compare(text_of(os.path.join(target, n)), text_of(os.path.join(kept, n))) for n in mine if n in book}
        use = readers(target)
        lone = [n for n in book if n not in mine]
    finally:
        shutil.rmtree(target, ignore_errors=True)
        shutil.rmtree(kept, ignore_errors=True)
    kind = lambda n: "plot data" if n.startswith("diagrams") else "expected"           # noqa: E731
    out = [f"programs run {len(names)}, finished {len(done)}, failed {len(failed)}, rounds {max(r for r, _ in done.values())}"]
    out += [f"  needed a second or later round: {sum(r > 1 for r, _ in done.values())}"]
    out += [f"  FAILED {n}\n      {m[:70]}" for n, m in failed.items()]
    out += ["", f"{'files of the book':20s}{'all':>6s}{'rebuilt':>9s}{'same':>7s}{'spaces':>8s}{'digits':>8s}{'other':>7s}"]
    for k in ("expected", "plot data"):
        v = [x for n, x in verdict.items() if kind(n) == k]
        out.append(f"{k:20s}{sum(kind(n) == k for n in book):6d}{len(v):9d}" + f"{v.count('same'):7d}{v.count('spaces'):8d}{v.count('digits'):8d}{v.count('other'):7d}")
    for title, items in (("differs in the digits:", [n for n, x in verdict.items() if x == "digits"]),
                         ("differs otherwise:", [n for n, x in verdict.items() if x == "other"]),
                         ("in the book, but made by no program:", lone),
                         ("made by a program, but not in the book:", [n for n in mine if n not in book])):
        out += ["", title + (" none" if not items else "")] + ["  " + n[:74] for n in items]
    slow = sorted(((s, n) for n, (_, s) in done.items()), reverse=True)
    print(f"{minutes:.1f} minutes; slowest:", *[f"{s:.0f} s {n}" for s, n in slow[:8]], sep="\n  ")
    print("under 2 s:", sum(s < 2 for s, _ in slow), " 2 to 10 s:", sum(2 <= s < 10 for s, _ in slow), " longer:", sum(s >= 10 for s, _ in slow))
    write_output(__file__, "c_rebuild", "\n".join(out).split("\n"))
    write_output(__file__, "d_readers", trace_report(use))
    write_output(__file__, "j_all_readers", every_reader(use))


if __name__ == "__main__":
    main()
