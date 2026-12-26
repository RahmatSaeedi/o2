"""Appendix H: reads register.yml, finds which chapters and appendices use each row, writes the tables.

Run:  python companion/appH/appH_register.py
Out:  appendices/H/_H-t-*.qmd, expected/a_register.txt
With --bib FILE it also writes the new bibliography entries (for tools/add_shared.py).
"""
from __future__ import annotations

import glob
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import write_output  # noqa: E402

FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
BY = {"DIN": "DIN Media", "BSI": "BSI", "AFNOR": "AFNOR", "IEC": "IEC", "ASME": "ASME", "ASTM": "ASTM",
      "ISA": "ISA", "NAMUR": "NAMUR", "ASCE": "ASCE", "SN": "Standard Norge", "IHS": "IHS"}


def load() -> dict:
    with open(os.path.join(HERE, "register.yml"), encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def chapters() -> dict[int, str]:
    """Text of every chapter, without HTML comments and without the addresses of figures."""
    out: dict[int, str] = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "chapters", "**", "*.qmd"), recursive=True)):
        num = int(re.match(r"\d+", os.path.relpath(path, os.path.join(ROOT, "chapters"))).group())
        with open(path, encoding="utf-8") as fh:
            out[num] = out.get(num, "") + re.sub(r"<!--.*?-->", "", fh.read(), flags=re.S)
    return out


def appendices() -> dict[str, str]:
    """Text of appendices A to G (H is this one; I and J are generated from the others)."""
    out: dict[str, str] = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "appendices", "**", "*.qmd"), recursive=True)):
        letter = os.path.relpath(path, os.path.join(ROOT, "appendices"))[0]
        if letter in "ABCDEFG":
            with open(path, encoding="utf-8") as fh:
                out[letter] = out.get(letter, "") + re.sub(r"<!--.*?-->", "", fh.read(), flags=re.S)
    return out


def used_in(texts: dict, rx: str = "", keys=()) -> list:
    """Chapters (numbers) and appendices (letters) that write the designation (rx) or cite a key."""
    pats = ([rx] if rx else []) + [r"@" + re.escape(k) + r"(?![A-Za-z0-9_])" for k in keys]
    return sorted((n for n, t in texts.items() if any(re.search(p, t) for p in pats)),
                  key=lambda n: (isinstance(n, str), n))


def fa(numbers) -> str:
    return "، ".join(f"پیوست {ltr(n)}" if isinstance(n, str) else str(n).translate(FA)
                     for n in numbers) or "هیچ"


def ltr(text: str) -> str:
    return f"[{text}]{{.ltr}}"


def whole(name: str) -> str:
    """The first space does not break (EN 285, not EN / 285) where both words fit the column."""
    fits = len(" ".join(name.split(" ")[:2])) <= 17
    return name.replace(" ", "\u00a0", 1) if fits else name


def standards_table(rows, texts) -> list[str]:
    head = ["<!-- Written by companion/appH/appH_register.py. Do not edit. -->", "",
            "| نام و ویرایش | عنوان ناشر | موضوع | تاریخ ویرایش و فهرست | فصل‌ها و پیوست‌ها | وضع |",
            "|" + "|".join("-" * w for w in (28, 24, 20, 18, 14, 12)) + "|"]
    for r in rows:
        date = ltr(r["date"][:7]) if r["date"] else "بی‌تاریخ"
        cite = f"[-@{r['key']}]" + (f"؛ {ltr(r['also'][0])} [-@{r['also'][1]}]" if r.get("also") else "")
        head.append(f"| {ltr(whole(r['d']))} | {ltr(r['t'])} | {r['s']} | {date}، {ltr(BY[r['by']])} {cite} "
                    f"| {fa(used_in(texts, r['rx'], r.get('keys', ())))} "
                    f"| {'نیازمند تأیید' if r.get('nc') else 'ویرایش جاری'} |")
    return head


def guides_table(rows, texts) -> list[str]:
    out = ["<!-- Written by companion/appH/appH_register.py. Do not edit. -->", "",
           "| موضوع | متن رایگان | فصل‌ها و پیوست‌ها |", "|" + "|".join("-" * w for w in (38, 40, 28)) + "|"]
    for r in rows:
        cite = "; ".join("-@" + k for k in r["keys"])
        out.append(f"| {r['s']} | {ltr(r['d'])} [{cite}] | {fa(used_in(texts, '', r['keys']))} |")
    return out


def bib_entry(r: dict, opened) -> str:
    who = {"DIN": "DIN Media", "BSI": "British Standards Institution", "AFNOR": "AFNOR Editions",
           "IEC": "International Electrotechnical Commission",
           "ASME": "American Society of Mechanical Engineers", "ASTM": "ASTM International",
           "ISA": "International Society of Automation",
           "ASCE": "American Society of Civil Engineers", "SN": "Standard Norge",
           "SIS": "Swedish Institute for Standards", "IHS": "IHS Catalog of standards"}.get(r["by"], r["by"])
    title = r["t"] if "d" not in r else f"{r['d']}, {r['t']}: catalogue page"
    note = (r["note"] + ". " if r.get("note") else "") + f"Opened {opened}"
    year = str(r["date"])[:4] or "n.d."
    return (f"@misc{{{r['key']},\n  author = {{{{{who}}}}},\n  title  = {{{{{title}}}}},\n  year   = {{{year}}},\n"
            f"  url    = {{{r['url']}}},\n  note   = {{{note}}}\n}}\n")


def main() -> None:
    data, texts = load(), {**chapters(), **appendices()}
    out = os.path.join(ROOT, "appendices", "H")
    os.makedirs(out, exist_ok=True)

    def put(name, lines):
        with open(os.path.join(out, f"_H-t-{name}.qmd"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("\n".join(lines) + "\n")

    lines = [f"Register of appendix H, pages opened {data['opened']}",
             f"chapters read: {len(chapters())}; appendices read: {' '.join(appendices())}", "",
             f"{'designation':<30}{'seen at':<11}{'date':<12}chapters and appendices"]
    for g in data["groups"]:
        rows = [r for r in data["standards"] if r["g"] == g]
        put(g, standards_table(rows, texts))
        for r in rows:
            n = used_in(texts, r["rx"], r.get("keys", ()))
            where = " ".join(map(str, n)) or "none"
            if len(where) > 24:
                where = f"{len(n)} places"
            lines.append(f"{r['d']:<30}{r['by']:<11}{r['date'] or 'no date':<12}{where}")
    put("guides", guides_table(data["guides"], texts))
    lines += ["", f"rows: {len(data['standards'])}; free texts: {len(data['guides'])}"]
    write_output(__file__, "a_register", lines)
    if "--bib" in sys.argv:
        new = [r for r in data["standards"] if not r.get("have")] + data["bib"]
        with open(sys.argv[sys.argv.index("--bib") + 1], "w", encoding="utf-8", newline="\n") as fh:
            fh.write("".join(bib_entry(r, data["opened"]) for r in new))


if __name__ == "__main__":
    main()
