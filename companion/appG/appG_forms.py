"""Appendix G: every form from one text file: printed tables (QMD) and empty CSV files.

    python companion/appG/appG_forms.py

Input: forms.txt. Output: appendices/G/_G-form-*.qmd and companion/appG/forms/*.csv (UTF-8 with BOM).
"""
from __future__ import annotations

import csv
import io
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402

FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
DOTS = "…" * 6      # a place to write, in print only
PARTS = {"card": 3, "check": 2, "ask": 3}
HEADS = {
    "card": ("خانه: چه بنویسید", "مثال پرشده", "برگه شما"),
    "check": ("شماره", "وارسی", "معیار یا مدرک", "نتیجه، با یکا", "نام و تاریخ"),
    "ask": ("داده", "راه تأیید", "مهلت: پیش از", "مقدار و یکا", "منشأ و تاریخ"),
}
RULES = {"card": "|----------------------------|------------------------|--------------------|",
         "check": "|:----:|------------------------|-----------------|------------|------------|",
         "ask": "|--------------------|-----------------|--------------|------------|------------|"}
TAIL = {"card": "مثال پرشده آموزشی است", "check": "برگه وارسی", "ask": "برگه درخواست"}


def load(path=os.path.join(HERE, "forms.txt")):
    """Read forms.txt into a list of forms; stop on a line with the wrong number of parts."""
    forms = []
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("=="):
            code, kind, group, title = (s.strip() for s in line[2:].split("|"))
            forms.append(dict(code=code, kind=kind, group=group, title=title, intro="", after="", rows=[]))
        elif line[0] in "><":
            forms[-1]["intro" if line[0] == ">" else "after"] = line[1:].strip()
        else:
            row = [s.strip() for s in line.split(";;")]
            if len(row) != PARTS[forms[-1]["kind"]] or not all(row):
                raise ValueError(f"forms.txt line {n}: {len(row)} parts")
            forms[-1]["rows"].append(row)
    return forms


def slug(form):
    return "app-g-" + form["code"].lower()


def table(form):
    kind = form["kind"]
    out = ["| " + " | ".join(HEADS[kind]) + " |", RULES[kind]]
    for n, row in enumerate(form["rows"], 1):
        if kind == "card":
            name = row[0].replace("**", "")
            cells = [f"**{name}{'' if name.endswith('؟') else ':'}** {row[1]}", row[2], DOTS * 2]
        elif kind == "check":
            cells = [str(n).translate(FA), row[0], row[1], DOTS, DOTS]
        else:
            cells = row + [DOTS, DOTS]
        out.append("| " + " | ".join(cells) + " |")
    return out + ["", f": {form['title']}، [{form['code']}]{{.ltr}}. {TAIL[kind]} {{#tbl-{slug(form)}}}"]


def section(form, first=False):
    # title, text and first rows on one page; the first form of a group follows its group heading (G-forms.qmd)
    out = [] if first else ["```{=latex}", r"\bookneedspace{17\baselineskip}", "```", ""]
    out += [f"### {form['title']} ([{form['code']}]{{.ltr}}) {{#sec-{slug(form)}}}", ""]
    out += [form["intro"], ""] if form["intro"] else []
    out += table(form) + [""]
    return out + ([form["after"], ""] if form["after"] else [])


def plain(text):
    """The same cell without Quarto markup, for a spreadsheet."""
    text = re.sub(r"\[([^\]]*)\]\{\.ltr\}", r"\1", text)
    text = re.sub(r"\s*\[@[^\]]*\]", "", text).replace("**", "")
    text = re.sub(r"\\mathrm\{([^{}]*(?:\{\}[^{}]*)?)\}", r"\1", text)
    text = re.sub(r"\\sqrt", "√", text)
    text = re.sub(r"\\times", "×", text).replace(r"\pm", "±").replace(r"\Delta ", "Δ").replace(r"\dot ", "")
    text = re.sub(r"\\[ ,]", " ", text)
    text = text.replace("^3", "³").replace("^2", "²")
    return re.sub(r"[${}\\]", "", text).strip()


def sheet(form):
    """Rows of the empty CSV file: the sample column is kept, the columns to fill are empty."""
    kind = form["kind"]
    if kind == "card":
        return [["خانه", "چه بنویسید", "مثال", "برگه شما"]] + [[plain(c) for c in r] + [""] for r in form["rows"]]
    if kind == "check":
        return [list(HEADS[kind])] + [[str(n), *map(plain, r), "", ""] for n, r in enumerate(form["rows"], 1)]
    return [list(HEADS[kind])] + [[plain(c) for c in r] + ["", ""] for r in form["rows"]]


def files(forms):
    """All output files as {path: text}, so that a test can compare them with the disk."""
    out = {}
    for group in dict.fromkeys(f["group"] for f in forms):
        lines = ["<!-- made by companion/appG/appG_forms.py from forms.txt; do not edit -->", ""]
        for f in forms:
            if f["group"] == group:
                lines += section(f, first=len(lines) == 2)
        out[os.path.join(ROOT, "appendices", "G", f"_G-form-{group}.qmd")] = "\n".join(lines)
    for f in forms:
        buf = io.StringIO()
        csv.writer(buf, lineterminator="\n").writerows(sheet(f))
        out[os.path.join(HERE, "forms", f["code"] + ".csv")] = "\ufeff" + buf.getvalue()
    return out


def main():
    forms = load()
    for path, text in files(forms).items():
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    write_output(__file__, "forms", [f"{len(forms)} forms"] + [
        f"{f['group']:11s} {f['code']:5s} {f['kind']:6s} {len(f['rows']):3d} rows" for f in forms])


if __name__ == "__main__":
    main()
