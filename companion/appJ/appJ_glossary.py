"""Writes the printed lists of appendix J from glossary/terms-fa-en.csv. Run again whenever the glossary changes:

    python companion/appJ/appJ_glossary.py                       # writes appendices/J/_J-t-*.qmd
    python companion/appJ/appJ_glossary.py --check               # writes nothing; exit 1 if a list is out of date
    python companion/appJ/appJ_glossary.py --audit               # what a program can see wrong in the glossary
    python companion/appJ/appJ_glossary.py --verify-dari FOLDER  # finds every Dari word again in the downloaded PDFs

Hand-written inputs, all in this folder: corrections, extra, pairs, abbreviations, symbols and dari (.yml).
"""
from __future__ import annotations

import csv
import os
import re
import sys
import unicodedata
from collections import defaultdict

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CSV = os.path.join(ROOT, "glossary", "terms-fa-en.csv")
OUT = os.path.join(ROOT, "appendices", "J")
FIELDS = ["en", "fa", "abbr", "notes", "first_chapter"]
DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
MARK = "<!-- Written by companion/appJ/appJ_glossary.py; do not edit. -->\n\n"


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def load(name):
    return yaml.safe_load(read(os.path.join(HERE, name + ".yml")))


def glossary():
    """All rows of the glossary, with the empty chapters filled from corrections.yml, and the terms of extra.yml."""
    with open(CSV, encoding="utf-8", newline="") as fh:
        rows = [{k: (r.get(k) or "").strip() for k in FIELDS} for r in csv.DictReader(fh)]
    known = {r["en"].lower() for r in rows}
    rows += [{"en": x["en"], "fa": x["fa"], "abbr": x.get("abbr", ""), "notes": "", "first_chapter": str(x["c"])}
             for x in load("extra") if x["en"].lower() not in known]
    c = load("corrections")
    fix = {f["en"].lower(): str(f["new"]) for f in c["apply"]}
    for r in rows:
        r["hint"] = c["hints"].get(r["en"], "")
        r["first_chapter"] = r["first_chapter"] or fix.get(r["en"].lower(), "")
    return rows


# --- order --------------------------------------------------------------------

LETTERS = "آابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی"
SAME = str.maketrans("أإؤئيكةۀ", "ااوییکهه")


# [start: order]
def fa_key(text):
    """Word by word: a space comes before every letter; ZWNJ and vowel marks do not count; آ is a letter before ا."""
    text = re.sub("[\u200c\u0640\u064b-\u0655\u0670\u0621]", "", text.translate(SAME)).lower()
    text = re.sub(r"[^\w ]", " ", text)
    return [(0, 0) if c == " " else (1, LETTERS.index(c)) if c in LETTERS else (2, ord(c)) for c in text]
# [end: order]


def en_key(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]", " ", text.lower()).split()


# --- cells --------------------------------------------------------------------

def fa_num(value):
    return str(value).translate(DIGITS)


def ltr(text):
    return "[" + re.sub(r"([|\\`*<>^~$\[\]@])", r"\\\1", text) + "]{.ltr}"


def fa_cell(text):
    """Latin inside a Persian name goes into its own left-to-right span."""
    return re.sub(r"[A-Za-z][A-Za-z0-9/&+-]*(?: [A-Za-z][A-Za-z0-9/&+-]*)*", lambda m: ltr(m[0]), text)


def fa_name(r):
    """The Persian term as printed in a list, with its hint."""
    return fa_cell(r["fa"] + (f" ({r['hint']})" if r["hint"] else ""))


def chapter(c):
    c = str(c)
    return fa_num(c) if c.isdigit() else ltr(c) if c else "—"


def table(head, dashes, body):
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join(dashes) + "|"]
    return "\n".join(lines + ["| " + " | ".join(r) + " |" for r in body]) + "\n"


def by_letter(items, letter, title, slug, head, dashes):
    groups = defaultdict(list)
    for key, row in items:
        groups[letter(key)].append(row)
    return MARK + "\n".join(
        f"### {title(k)} {{#sec-app-j-{slug}-{i:02d} .unnumbered .unlisted}}\n\n" + table(head, dashes, g)
        for i, (k, g) in enumerate(groups.items(), 1))


# --- lists --------------------------------------------------------------------

def persian(rows):
    items = [(r["fa"], [fa_name(r), chapter(r["first_chapter"]), ltr(r["abbr"]) if r["abbr"] else "", ltr(r["en"])])
             for r in sorted(rows, key=lambda r: (fa_key(r["fa"]), en_key(r["en"])))]
    return by_letter(items, lambda t: t.translate(SAME)[0].upper(), lambda k: ltr(k) if k.isascii() else k, "fa",
                     ["فارسی", "فصل", "کوته‌نوشت", "انگلیسی"],
                     [":" + "-" * 30, ":" + "-" * 6 + ":", ":" + "-" * 10 + ":", "-" * 34 + ":"])


def english(rows):
    items = [(r["en"], [ltr(r["en"]), fa_name(r), chapter(r["first_chapter"])])
             for r in sorted(rows, key=lambda r: en_key(r["en"]))]
    return by_letter(items, lambda t: t[0].upper(), ltr, "en",
                     ["انگلیسی", "فارسی", "فصل"], ["-" * 38 + ":", ":" + "-" * 34, ":" + "-" * 6 + ":"])


def abbreviations(rows):
    items = [(r["abbr"], r["en"], fa_name(r), r["first_chapter"]) for r in rows if r["abbr"]]
    items += [(x["a"], x["en"], fa_cell(x["fa"]), x["c"]) for x in load("abbreviations")]
    items.sort(key=lambda x: (en_key(x[0]), en_key(x[1])))
    return MARK + table(["کوته‌نوشت", "انگلیسی", "فارسی", "فصل"],
                        ["-" * 10 + ":", "-" * 34 + ":", ":" + "-" * 30, ":" + "-" * 6 + ":"],
                        [[ltr(a), ltr(e), f, chapter(c)] for a, e, f, c in items]) \
        + "\n: کوته‌نوشت‌ها به ترتیب الفبای لاتین {#tbl-app-j-abbr}\n"


def symbols():
    data, parts = load("symbols"), []
    unit = lambda u: "یکای همان کمیت" if u == "same" else f"${u}$" if u else "بی‌بعد"          # noqa: E731
    for i, g in enumerate(data["groups"], 1):
        parts.append(table(["نماد", "معنا", "یکا", "فصل"],
                           [":" + "-" * 14 + ":", ":" + "-" * 40, ":" + "-" * 18 + ":", ":" + "-" * 6 + ":"],
                           [[f"${r['s']}$", r["fa"], unit(r["u"]), chapter(r["c"])] for r in g["rows"]])
                     + f"\n: نمادها: {g['title']} {{#tbl-app-j-symbols-{i}}}\n")
    parts.append(table(["زیرنویس", "معنا"], [":" + "-" * 14 + ":", ":" + "-" * 50],
                       [[f"${r['s']}$", r["fa"]] for r in data["subscripts"]])
                 + "\n: زیرنویس‌ها {#tbl-app-j-subscripts}\n")
    parts.append(table(["نماد", "معناها، با شماره فصل در پرانتز"], [":" + "-" * 12 + ":", ":" + "-" * 72],
                       [["، ".join(f"${x}$" for x in r["x"]), r["m"]] for r in data["second"]])
                 + "\n: نمادهایی که در کتاب بیش از یک معنا دارند {#tbl-app-j-second}\n")
    return MARK + "\n".join(parts)


def pairs(rows):
    by, parts = {r["en"]: r for r in rows}, []
    for g in load("pairs")["groups"]:
        body = []
        for p in g["rows"]:
            terms = [by[t] for t in p["t"]]
            chapters = "، ".join(chapter(t["first_chapter"]) for t in terms)
            body.append(["؛ ".join(f"**{t['fa']}** ({ltr(t['en'])})" for t in terms), p["ask"], p["say"], chapters])
        parts.append(table(["واژه‌ها", "پرسش", "تفاوت", "فصل"],
                           [":" + "-" * 26, ":" + "-" * 18, ":" + "-" * 46, ":" + "-" * 6 + ":"], body)
                     + f"\n: واژه‌های نزدیک: {g['title']} {{#tbl-app-j-pairs-{g['slug']}}}\n")
    return MARK + "\n".join(parts)


# --- Dari ---------------------------------------------------------------------

def source(r, names):
    return "؛ ".join(f"{names[x['src']]['short']}، ص\u00a0{fa_num(x['p'])}" for x in [r] + r.get("more", [])) \
        if "src" in r else "پیشنهاد"


def words(r):
    return [w.strip() for w in r["da"].split("؛")]


def star(word, trap):
    """A word of the traps table carries a star wherever else it is printed."""
    return word + "\\*" if word in trap else word


def dari():
    d, parts = load("dari"), []
    trap = {r["w"] for r in d["traps"]}
    for g in d["groups"]:
        body = [[r["ir"], "؛ ".join(star(w, trap) for w in words(r)) + (f" ({r['note']})" if "note" in r else ""),
                 ltr(r["en"]), source(r, d["sources"])]
                for r in sorted(g["rows"], key=lambda r: fa_key(r["ir"]))]
        parts.append(table(["فارسی ایران", "دری", "انگلیسی", "سند"],
                           [":" + "-" * 22, ":" + "-" * 24, "-" * 24 + ":", ":" + "-" * 22], body)
                     + f"\n: واژه‌های دری: {g['title']} {{#tbl-app-j-dari-{g['slug']}}}\n")
    return MARK + "\n".join(parts)


def dari_index():
    """The same pairs by the Dari word: a reader of an Afghan document meets that word first."""
    d = load("dari")
    trap = {r["w"]: r["ix"] for r in d["traps"]}
    pairs_ = {(w, r["ir"]) for g in d["groups"] for r in g["rows"] if "src" in r
              for w in words(r) if w != r["ir"] and w not in trap} | {(star(w, trap), ix) for w, ix in trap.items()}
    body = [list(p) for p in sorted(pairs_, key=lambda p: (fa_key(p[0]), fa_key(p[1])))]
    body += [["", ""]] * (len(body) % 2)                       # along the rows: the order survives a page break
    return MARK + table(["دری", "فارسی ایران", "دری", "فارسی ایران"], [":" + "-" * 24] * 4,
                        [a + b for a, b in zip(body[::2], body[1::2])]) \
        + "\n: از دری به فارسی ایران، فقط واژه‌های سنددار. ترتیب الفبا سطر به سطر است: نخست جفت راست، سپس جفت چپ همان سطر {#tbl-app-j-dari-index}\n"


def traps():
    d = load("dari")
    body = [[f"**{r['w']}**", r["ir"], r["da"], r["act"], source(r, d["sources"])]
            for r in sorted(d["traps"], key=lambda r: fa_key(r["w"]))]
    return MARK + table(["واژه", "معنای آشنا در ایران", "معنا در سند دری", "چه کنیم", "سند"],
                        [":" + "-" * 13, ":" + "-" * 20, ":" + "-" * 27, ":" + "-" * 21, ":" + "-" * 19], body) \
        + "\n: واژه‌هایی که معنای آن‌ها در سند دری با معنای آشنا در ایران فرق دارد {#tbl-app-j-traps}\n"


def sources():
    body = [[s["short"], f"{s['full']} [@{s['key']}]"] for s in load("dari")["sources"].values()]
    return MARK + table(["نام در جدول‌ها", "سند"], [":" + "-" * 18, ":" + "-" * 58], body) \
        + "\n: سندهای دری و نام کوتاه آن‌ها {#tbl-app-j-sources}\n"


def counts(rows):
    d = load("dari")
    pairs_ = [r for g in d["groups"] for r in g["rows"]]
    seen = sum("src" in r for r in pairs_)
    return MARK + (f"این چاپ {fa_num(len(rows))} اصطلاح دارد. جدول‌های دری {fa_num(len(pairs_))} ردیف دارند: "
                   f"{fa_num(seen)} ردیف با سند بازشده و {fa_num(len(pairs_) - seen)} ردیف پیشنهاد این کتاب. "
                   f"{fa_num(len(d['traps']))} واژه هم در جدول جداگانه‌ای آمده‌اند، چون در سند دری معنای دیگری دارند.\n")


def fragments():
    t = glossary()
    return {"persian": persian(t), "english": english(t), "abbreviations": abbreviations(t), "symbols": symbols(),
            "pairs": pairs(t), "dari": dari(), "dari-index": dari_index(), "traps": traps(), "sources": sources(),
            "counts": counts(t)}


# --- checks that a person starts ----------------------------------------------

def audit():
    with open(CSV, encoding="utf-8", newline="") as fh:
        raw = list(csv.DictReader(fh))
    fa, abbr = defaultdict(list), defaultdict(list)
    for r in raw:
        fa[re.sub(r"[\s\u200c]+", "", r["fa"])].append(r["en"])
        if r["abbr"]:
            abbr[r["abbr"]].append(r["en"])
    return [f"same Persian: {', '.join(v)}" for v in fa.values() if len(v) > 1] \
        + [f"same abbreviation {k}: {', '.join(v)}" for k, v in abbr.items() if len(v) > 1] \
        + [f"no chapter in the CSV: {r['en']}" for r in raw if not r["first_chapter"]]


def plain(text):
    """Letters only. PDF text often turns «لا» around, so both orders become one."""
    text = unicodedata.normalize("NFKC", text).translate(SAME).replace("ى", "ی").replace("آ", "ا").replace("لا", "ال")
    return re.sub(r"[^\w]|[\u0621\u0640\u064b-\u0655\u0670]", "", text)


def verify_dari(folder):
    """Every printed Dari word on its page, letter by letter; and no proposal anywhere in these documents."""
    import pymupdf
    d, texts, missing, seen, by_eye = load("dari"), {}, [], 0, 0
    for name, s in d["sources"].items():
        if not s.get("scan"):
            with pymupdf.open(os.path.join(folder, s["file"] + ".pdf")) as doc:
                texts[name] = [plain(page.get_text()) for page in doc]
    rows = [r for g in d["groups"] for r in g["rows"]]
    places = [(w, r) for r in rows if "src" in r for w in words(r)]
    places += [(x.get("w", r["w"]), x) for r in d["traps"] for x in [r] + r.get("more", [])]
    for word, x in places:
        if x["src"] not in texts:
            by_eye += 1
        elif plain(word) in texts[x["src"]][x["p"] - 1]:
            seen += 1
        else:
            missing.append(f"{word}: {x['src']} page {x['p']}")
    for r in rows:
        if "src" not in r:
            missing += [f"proposal {r['da']} stands in {k} page {i}" for k, pages in texts.items()
                        for i, page in enumerate(pages, 1) if plain(r["da"]) in page]
    print(f"places: {len(places)}; found on their page: {seen}; read by eye in the scan: {by_eye}; problems: {len(missing)}")
    print("\n".join(missing))
    return 1 if missing else 0


def main(args):
    sys.stdout.reconfigure(encoding="utf-8")
    if "--audit" in args:
        print("\n".join(audit()))
        return 0
    if "--verify-dari" in args:
        return verify_dari(args[args.index("--verify-dari") + 1])
    stale = []
    os.makedirs(OUT, exist_ok=True)
    for name, text in fragments().items():
        path = os.path.join(OUT, f"_J-t-{name}.qmd")
        if not os.path.exists(path) or read(path) != text:
            stale.append(name)
            if "--check" not in args:
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(text)
    if "--check" in args:
        print("out of date: " + ", ".join(stale) if stale else "appendix J is current")
        return 1 if stale else 0
    print(f"{len(glossary())} terms; written: {', '.join(stale) or 'nothing new'}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
