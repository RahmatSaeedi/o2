import math
import os
import re
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import appJ_examples as x  # noqa: E402
import appJ_glossary as g  # noqa: E402

ROWS = g.glossary()


def test_printed_lists_are_current():
    """Fails after a change of the glossary until appJ_glossary.py is run again."""
    for name, text in g.fragments().items():
        assert g.read(os.path.join(g.OUT, f"_J-t-{name}.qmd")) == text, name


def test_persian_alphabet():
    words = ["آب", "آب‌بند", "آهنگ نشت", "ابزار", "بخار", "پاک‌سازی", "تله بخار", "چگالی", "رسوب", "زبری", "ژل", "کنترل", "گرما",
             "لوله", "مولد", "نشت", "واشر", "هوا", "یون"]
    assert sorted(reversed(words), key=g.fa_key) == words
    assert g.fa_key("پاک‌سازی") == g.fa_key("پاکسازی")
    assert g.fa_key("بخار مرطوب") < g.fa_key("بخارات")              # word by word: the space comes first
    for r in ROWS:                                                  # no letter outside the alphabet
        assert not re.search(r"[يكىۀة]", r["fa"]), r["fa"]


def test_every_term_is_in_both_lists_once():
    fa, en = g.persian(ROWS), g.english(ROWS)
    assert len(re.findall(r"^\| .* \| .* \| .* \| \[.*\]\{\.ltr\} \|$", fa, re.M)) == len(ROWS)
    assert len(re.findall(r"^\| \[", en, re.M)) == len(ROWS)
    for r in ROWS:
        assert re.search(rf"^\| {re.escape(g.fa_name(r))} \|.*\| {re.escape(g.ltr(r['en']))} \|$", fa, re.M), r["en"]
        assert f"| {g.ltr(r['en'])} | {g.fa_name(r)} |" in en
    for text in (fa, en):
        heads = re.findall(r"^### (.*?) \{#", text, re.M)
        assert len(heads) == len(set(heads))


def test_every_term_has_a_chapter_that_exists():
    for r in ROWS:
        c = r["first_chapter"]
        assert c, r["en"]
        assert (1 <= int(c) <= 45) if c.isdigit() else re.fullmatch("[A-I]", c), r


def test_corrections_name_rows_that_exist_and_never_overwrite():
    by = {r["en"].lower(): r for r in ROWS}
    for f in g.load("corrections")["apply"]:
        assert f["do"] == "chapter" and f["en"].lower() in by
    assert set(g.load("corrections")["hints"]) == {r["en"] for r in ROWS if r["hint"]}


def test_extra_terms_stand_in_their_chapter_and_never_double_the_glossary():
    import glob
    en = [r["en"].lower() for r in ROWS]
    assert len(en) == len(set(en))
    for e in g.load("extra"):
        c = str(e["c"])
        base, name = ("chapters", c.zfill(2)) if c.isdigit() else ("appendices", c)
        files = glob.glob(os.path.join(g.ROOT, base, name + "*.qmd")) + glob.glob(os.path.join(g.ROOT, base, name, "*.qmd"))
        assert e["fa"] in "".join(g.read(f) for f in files), e["en"]


def test_hand_written_terms_agree_with_the_glossary():
    by = {r["en"].lower(): r["fa"] for r in ROWS}
    for r in [r for gr in g.load("dari")["groups"] for r in gr["rows"]]:
        assert by.get(r["en"].lower(), r["ir"]) == r["ir"], r["en"]
    for gr in g.load("pairs")["groups"]:
        for p in gr["rows"]:
            assert len(p["t"]) > 1 and all(t in {r["en"] for r in ROWS} for t in p["t"]), p["t"]


def test_abbreviations_do_not_repeat_the_glossary():
    mine = [a["a"] for a in g.load("abbreviations")]
    assert len(mine) == len(set(mine))
    assert set(mine) & {r["abbr"] for r in ROWS} == {"PT"}          # a weld test and a tag code


def test_chapters_of_symbols_agree_with_the_long_lists():
    by = {r["fa"]: r["first_chapter"] for r in ROWS}
    same = [r for gr in g.load("symbols")["groups"] for r in gr["rows"] if r["fa"] in by]
    assert len(same) > 30
    for r in same:
        assert str(r["c"]) == by[r["fa"]], r["fa"]


def test_words_the_book_does_not_use():
    """The condensation of this book is «چگالش»; the other name stands once beside it and in no other cell."""
    text = "".join(g.fragments().values())
    assert text.count("میعان") == 2 == text.count("چگالش (میعان)")          # Dari table and index
    for w in ("سیرشده", "حل‌پذیری |", "ثابت آهنگ", "آب‌سازی"):
        assert w.replace("حل‌پذیری", "| حل‌پذیری") not in text, w


def test_index_warns_of_every_trap():
    d, index = g.load("dari"), g.dari_index()
    for r in d["traps"]:
        assert index.count(f"| {r['w']}\\* | {r['ix']} |") == 1, r["w"]
        assert f"\n| {r['w']} |" not in index


def test_symbols_of_the_contract_are_all_here():
    text = g.read(os.path.join(g.ROOT, "outline", "contract.md")).split("## 2. Symbols")[1].split("\n## 3")[0]
    first, second = text.split("Added after the chapters were written")
    data = g.load("symbols")
    flat = lambda s: re.sub(r"\\mathrm|[\s{}]", "", s)                                     # noqa: E731
    have = {flat(r["s"]) for gr in data["groups"] for r in gr["rows"]}
    cells = [c for line in first.splitlines() if line.startswith("| $") for c in line.strip("| ").split(" | ")[::2]]
    want = {flat(s).split("=")[0] for c in cells for m in re.findall(r"\$([^$]+)\$", c)
            for s in (re.findall(r"[A-Z][a-z]", m) if "Re,Nu" in m else [m])}
    assert len(want) > 60 and want <= have, want - have
    double = {flat(s) for r in data["second"] for s in r["x"]}
    want = {flat(s) for line in second.splitlines() if line.startswith("| $")
            for s in re.findall(r"\$([^$]+)\$", line.split(" | ")[0])}
    assert len(want) > 20 and want <= double, want - double


def test_dari_rows_have_an_opened_source_or_are_proposals():
    d, bib = g.load("dari"), g.read(os.path.join(g.ROOT, "references.bib"))
    for s in d["sources"].values():
        assert "{" + s["key"] + "," in bib, s["key"]
    rows = [(gr["slug"], r) for gr in d["groups"] for r in gr["rows"]] + [("trap", r) for r in d["traps"]]
    for slug, r in rows:
        assert ("src" in r) == (slug != "proposed"), r
        if "src" in r:
            assert r["src"] in d["sources"] and r["p"] > 0
    for gr in d["groups"]:
        assert len({r["ir"] for r in gr["rows"]}) == len(gr["rows"])
    assert "«پیشنهاد»" not in g.dari() and g.dari().count("| پیشنهاد |") == sum(s == "proposed" for s, _ in rows)


def test_count_of_checked_places_in_the_text():
    d = g.load("dari")
    src = [r["src"] for gr in d["groups"] for r in gr["rows"] if "src" in r for _ in g.words(r)]
    src += [x["src"] for r in d["traps"] for x in [r] + r.get("more", [])]
    assert (len(src), src.count("hemo"), len(d["sources"])) == (137, 14, 13)      # printed in _J-z-closing.qmd


def test_pounds_of_pressure():
    """Second route: psi by the table value of appendix A, saturation by a straight line in ln P against 1/T."""
    assert x.PSI == pytest.approx(6.89476, abs=1e-5)
    p, t = x.reading(15, x.SEA)
    p0, t0, p1, t1 = 198.67, 120.0, 232.24, 125.0                   # IAPWS steam table points
    a = (math.log(p) - math.log(p0)) / (math.log(p1) - math.log(p0))
    t2 = 1 / ((1 - a) / (t0 + 273.15) + a / (t1 + 273.15)) - 273.15
    assert t == pytest.approx(t2, abs=0.05)
    assert x.reading(15, x.SEA, gauge=False)[1] < 101 < 117 < x.reading(15, x.KABUL)[1] < x.reading(15, x.HERAT)[1] < t
    assert x.lethal_rate(121.1) == 1 and x.lethal_rate(131.1) == pytest.approx(10)
    assert x.t_sat(x.gauge_needed(121, x.KABUL) + x.KABUL) == pytest.approx(121, abs=1e-6)
