"""Appendix I: writes every table of the register.

Run:  python companion/appI/appI_tables.py           (after appI_first.py)
      python companion/appI/appI_tables.py --check   (writes nothing; names the tables that are out of date)
In:   data/constants.yml, companion/design, companion/revised_*, outline/ledger.yml, outline/revised-design.md,
      references.bib, chapters/ and the Persian texts *.txt of this folder
Out:  appendices/I/_I-t-*.qmd, expected/d_counts.txt, expected/index.csv
The program stops with a list when a text is missing, a label is wrong or a number is not in the original.
"""
from __future__ import annotations

import csv
import glob
import io
import json
import os
import re
import sys

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import load_constants, write_output  # noqa: E402

OUT = os.path.join(ROOT, "appendices", "I")
HEAD = "<!-- Written by companion/appI/appI_tables.py. Do not edit. -->\n\n"
FA = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
TAG = {"data": "داده", "document": "سند", "assumed": "فرض", "computed": "محاسبه"}
EQUATION = re.compile(r"\$\$((?:(?!\$\$).)*)\$\$\s*\{#(eq-[\w-]+)", re.S)
problems: list[str] = []


# --- reading -------------------------------------------------------------------------------------------------
def text(*parts) -> str:
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as fh:
        return fh.read()


def rows(name: str):
    """Fields of every line of a Persian text file; comments and empty lines are left out."""
    for line in text("companion", "appI", name).splitlines():
        if line.strip() and not line.startswith("#"):
            yield [f.strip() for f in line.split(";;")]


def handover(folder: str) -> dict:
    return json.loads(text("companion", folder, "expected", "handover.json"))


def parts_of_book() -> list[tuple[str, list[dict]]]:
    book = yaml.safe_load(text("outline", "chapters.yml"))
    return [(p["title_fa"], p["chapters"]) for p in book["parts"]]


def equations_of(chapter: int) -> dict[str, str]:
    out = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "chapters", f"{chapter:02d}", "*.qmd"))):
        for body, label in EQUATION.findall(text(os.path.relpath(path, ROOT))):
            out[label] = " ".join(body.split())
    return out


def ledger() -> list[dict]:
    data = yaml.safe_load(text("outline", "ledger.yml"))
    return data if isinstance(data, list) else data["entries"]


def owners() -> dict[str, int]:
    """Owner chapter of every value of companion/design, from the tables of its README."""
    out = {}
    for line in text("companion", "design", "README.md").splitlines():
        m = re.match(r"\| `(\w+)` \|.*\| (\d+) \| \w+ \|$", line.strip())
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


# --- writing numbers and words ---------------------------------------------------------------------------------
def fa(n) -> str:
    return str(n).translate(FA).replace(".", "٫")


LATIN = re.compile(r"(?<![\w.{])(?:\d+(?:\.\d+)?)?[A-Za-z](?:[A-Za-z0-9/.-]*[A-Za-z0-9])?")
NUMBER = re.compile(r"(?<![\w.])[+-]\d+(?:\.\d+)?|\d+(?:\.\d+)?")


def fmt(s: str) -> str:
    """Persian text with ASCII numbers and Latin names -> text of the book."""
    out = []
    for i, piece in enumerate(re.split(r"(\$[^$]*\$|@[a-z][\w-]*)", s)):       # mathematics and references stay as they are
        if i % 2:
            out.append(piece)
            continue
        pos = 0
        for m in LATIN.finditer(piece):
            out += [digits(piece[pos:m.start()]), f"[{m.group()}]{{.ltr}}"]
            pos = m.end()
        out.append(digits(piece[pos:]))
    return "".join(out)


def digits(s: str) -> str:
    return NUMBER.sub(lambda m: f"${m.group()}$" if m.group()[0] in "+-" else fa(m.group()), s)


SPECIAL = {"C": r"^\circ C", "1/C": r"1/^\circ C", "1/C2": r"1/(^\circ C)^2", "uS/cm": r"\mu S/cm", "%": r"\%",
           "%/min": r"\%/min", "min": "min", "a": "a", "mg/L as CaCO3": "mg/L", "kg CaCO3/d": "kg/d",
           "g CaCO3/L": "g/L", "MPa gauge": "MPa", "kPa gauge": "kPa", "kPa abs": "kPa",
           }
SUFFIX = {"MPa gauge": " نسبی", "kPa gauge": " نسبی", "kPa abs": " مطلق"}
COUNTS = {"", "beds", "rooms", "stations", "doors", "bars", "units", "housings", "swings", "cycles"}
WORDS = {"trays": "سینی", "trays/week": "سینی در هفته", "cycles/week": "چرخه در هفته", "shifts/d": "نوبت در روز",
         "cases/d": "عمل در روز", "cases/(room d)": "عمل در روز", "units/case": "واحد", "units/d": "واحد در روز",
         "units/(bed d)": "واحد در روز", "1/d": "در روز", "1/a": "در سال", "d/a": "روز در سال", "mL/(100 mL)": "میلی‌لیتر",
         "m3/case": "متر مکعب", "m3/(bed week)": "متر مکعب", "h/case": "ساعت", "h/(bed week)": "ساعت",
         "L/unit": "لیتر بر واحد", "kg/unit": "کیلوگرم بر واحد", "USD": "دلار", "USD/a": "دلار در سال",
         "USD/kWh": "دلار بر کیلووات‌ساعت", "USD/m3": "دلار بر متر مکعب", "USD/kg": "دلار بر کیلوگرم"}
MATERIAL = {"electric": "برقی"}


def plain(v, figures: int = 4) -> str:
    """ASCII number: four figures, or all digits before the decimal point; e for very small values."""
    if isinstance(v, int) or float(v).is_integer():
        return str(int(v))
    if abs(v) < 1e-3:
        return f"{v:.{figures}g}"
    return f"{v:.{figures}g}" if abs(v) < 1000 else str(round(v))


def tex_number(v, figures: int = 4) -> str:
    s = plain(v, figures)
    if "e" in s:
        a, b = s.split("e")
        return rf"{a}\times10^{{{int(b)}}}"
    return re.sub(r"(?<=\d)(?=(\d{3})+$)", r"\,", s) if re.fullmatch(r"-?\d{5,}", s) else s


def value(v, unit: str, figures: int = 4) -> str:
    if isinstance(v, str):
        return MATERIAL.get(v, f"[{v}]{{.ltr}}")
    if isinstance(v, list):
        if len(v) > 3:
            return "@sec-ch15"
        cells = [fa(plain(x)) for x in v]                # an array of housings has colons; any other list has words
        return ":".join(cells) if unit == "housings" else "، ".join(cells[:-1]) + " و " + cells[-1]
    if unit.startswith("atm"):                       # the long unit stands in the Persian name
        unit = ""
    if unit in COUNTS or unit in WORDS:
        s = plain(v, figures)
        number = f"${tex_number(v, figures)}$" if "e" in s or len(s) > 4 and "." not in s or s[0] == "-" else fa(s)
        return f"{number} {WORDS[unit]}" if unit in WORDS else number
    body = SPECIAL.get(unit) or re.sub(r"(?<=[a-zA-Z])(\d)", r"^\1", unit).replace(" ", r"\,")
    return rf"${tex_number(v, figures)}\ \mathrm{{{body}}}$" + SUFFIX.get(unit, "")


def table(head: list[str], widths: list[int], body: list[list[str]], caption: str, label: str) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "|".join(":" + "-" * w for w in widths) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in body]
    return "\n".join(lines) + f"\n\n: {caption} {{#tbl-app-i-{label}}}\n\n"


BREAK = r"`\newline{}`{=latex}`<br/>`{=html}"                     # a forced line break inside a cell


def code(key: str) -> str:
    """A long program name goes on two lines, broken after an underline."""
    if len(key) <= 30:
        return f"`{key}`"
    cut = key.rfind("_", 0, 30) + 1
    return f"`{key[:cut]}` {BREAK} `{key[cut:]}`"


def where(items) -> str:
    """'19 42 F' -> chapter numbers and appendix letters."""
    return "، ".join(f"پیوست [{x}]{{.ltr}}" if x.isalpha() else fa(int(x)) for x in items)


# --- checks of the Persian texts ---------------------------------------------------------------------------------
def numbers(s: str) -> set[float]:
    s = re.sub(r"\b[AUD]-\d+|\$[^$]*\$", " ", s)
    s = re.sub(r"(?<=\d)[, ](?=\d{3}\b)", "", s)
    found = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", s)}
    return found | {float(x) for x in re.findall(r"\d+(?:\.\d+)?e-?\d+", s)}


def not_in(persian: str, original: str) -> list[float]:
    known = numbers(original) | {9.0 for _ in re.findall(r"\bnine\b", original)}
    return sorted(numbers(persian) - known)


# --- the parts -----------------------------------------------------------------------------------------------------
def equation_rows() -> dict[int, list[list[str]]]:
    out: dict[int, list] = {}
    chapter = 0
    for r in rows("equations.txt"):
        if r[0].startswith("=="):
            chapter = int(r[0][2:])
            out[chapter] = []
        else:
            out[chapter].append(r)
    return out


def squeeze(s: str) -> str:
    return re.sub(r"\\[,;!:]|\\ |~|&|\s", "", s)


RELATION = re.compile(r"=|\\approx|\\l[et](?![a-z])|\\g[et](?![a-z])|\\equiv|[<>]")


def stands_in(formula: str, whole: str) -> bool:
    """Every piece of the printed form, in this order, is a part of the equation; ' ~~ ' marks what is left out."""
    rest = squeeze(whole)
    for piece in formula.replace(" // ", " ").split("~~"):
        at = rest.find(squeeze(piece))
        if at < 0:
            return False
        rest = rest[at + len(squeeze(piece)):]
    return True


def has_left_side(formula: str) -> bool:
    m = RELATION.search(formula.strip())
    return bool(m) and m.start() > 0


def equations() -> tuple[str, int]:
    chosen, out, count = equation_rows(), "", 0
    for part, (title, chapters) in enumerate(parts_of_book(), 1):
        page = []
        for ch in chapters:
            n, found, body = ch["n"], equations_of(ch["n"]), []
            for r in chosen.get(n, []):
                label = f"eq-ch{n:02d}-{r[0]}"
                if label not in found:
                    problems.append(f"equations.txt: no equation {label}")
                    continue
                whole = found[label]
                formula = r[3] if len(r) > 3 else whole
                if not stands_in(formula.removeprefix("small "), whole):
                    problems.append(f"equations.txt: {label}: the printed formula is not a part of the equation")
                if not has_left_side(formula.removeprefix("small ").replace("~~", "").replace("//", "")):
                    problems.append(f"equations.txt: {label}: the printed formula has no left side")
                if "|" in formula or "\\begin" in formula or "&" in formula:
                    problems.append(f"equations.txt: {label}: formula does not fit a table; give a part of it")
                style = "" if formula.startswith("small ") else r"\displaystyle "
                formula = BREAK.join(f"${style}{x.strip()}$" for x in
                                     formula.removeprefix("small ").replace("~~ ", "").strip().rstrip(",").split(" // "))
                body.append([f"{fmt(r[1])}، @{label}", formula, fmt(r[2])])
            if not body:
                problems.append(f"equations.txt: chapter {n} has no row")
            count += len(body)
            body[0][0] = f"**فصل {fa(n)}: {ch['title_fa']}**{BREAK}" + body[0][0]
            page += body
        out += table(["رابطه و محل آن", "صورت", "شرط درستی"], [28, 50, 24], page,
                     f"رابطه‌ها، {digits(title)}", f"eq{part}")
    return out, count


def revised_rows() -> dict[str, str]:
    """Rows of outline/revised-design.md by their number (steam-1 ...)."""
    out = {}
    for line in text("outline", "revised-design.md").splitlines():
        m = re.match(r"\| ((?:steam|water|vessel)-\d+) \|", line)
        if m:
            out[m.group(1)] = line
    return out


def revised() -> tuple[str, int]:
    originals = revised_rows()
    persian = {r[0]: r for r in rows("revised_fa.txt")}
    for key in sorted(set(originals) ^ set(persian)):
        problems.append(f"revised_fa.txt: row {key} stands in only one of the two files")
    out = ""
    names = {"steam": "چرخه، بخار و ناوگان", "water": "آب", "vessel": "محفظه، درها، لوله و حمل"}
    for group, title in names.items():
        body = []
        for key, r in persian.items():
            if not key.startswith(group + "-") or key not in originals:
                continue
            missing = not_in(" ".join(r[1:5]), originals[key].split("|", 2)[2])
            if missing:
                problems.append(f"revised_fa.txt: {key}: {missing} not in the row of revised-design.md")
            body.append([fmt(r[1]), fmt(r[2]), fmt(r[3]), fmt(r[4]), where(r[5].split())])
        out += table(["موضوع", "طرح نخست", "مقدار بازنگری‌شده", "دلیل", "فصل"], [20, 22, 26, 34, 8], body,
                     f"طرح نخست و مقدار بازنگری‌شده: {title}", f"rev-{group}")
    return out, len(persian)


def names() -> dict[str, list]:
    """constants, inputs, results: [(group title, [(key, Persian name, table of a revision under another name)])]."""
    kinds = {"@": "constants", "@@": "inputs", "@@@": "results"}
    out: dict[str, list] = {k: [] for k in kinds.values()}
    current: list = []
    for r in rows("names_fa.txt"):
        m = re.match(r"(@+) (.*)", r[0])
        if m:
            current = []
            out[kinds[m.group(1)]].append((m.group(2), current))
        else:
            current.append((r[0], r[1], r[2] if len(r) > 2 else ""))
    return out


def revised_values() -> dict:
    out = {}
    for f in ("steam", "water", "vessel"):
        out.update(handover("revised_" + f))
    return out


def derived() -> dict[str, str]:
    """Printed revised value of results whose inputs were revised but that have no key of their own."""
    d, s, w = (handover(f) for f in ("design", "revised_steam", "revised_water"))
    qp = d["first_pass_permeate_flow"]["value"]
    herat, kabul = (w["first_winter_recovery" + x]["value"] for x in ("", "_kabul"))
    jacket = (d["steam_per_cycle"]["value"] - d["steam_per_cycle_chamber"]["value"]) / d["sterilizer_occupied_time"]["value"]
    cycle = s["steam_per_cycle_chamber"]["value"] + jacket * s["sterilizer_occupied_time"]["value"]

    def flows(a, b):
        return f"زمستان نخست {value(a, 'm3/h')}؛{BREAK}کابل {value(b, 'm3/h')}"
    return {"steam_per_cycle": value(cycle, "kg"),
            "steam_peak_quarter_hour": value(s["steam_quarter_hour_queue_14"]["value"], "kg/h"),
            "first_pass_feed_flow": flows(qp / herat, qp / kabul),
            "first_pass_concentrate_flow": flows(qp / herat - qp, qp / kabul - qp),
            "running_cost_per_year": "محاسبه نشده", "life_cycle_cost": "محاسبه نشده"}


def design() -> tuple[str, str, list]:
    extra = derived()
    first, new, owner, index = handover("design"), revised_values(), owners(), []
    first_only = {k for k, v in first.items() if v["tag"] in ("data", "assumed", "document")
                  and not re.search(r"_(kabul|low|high)$", k)}
    known = {k for _, g in names()["inputs"] for k, *_ in g}
    for key in sorted(first_only ^ known):
        problems.append(f"names_fa.txt: input {key} stands in only one of the two lists")

    def line(key, name, other):
        if key not in first:
            problems.append(f"names_fa.txt: {key} is not in companion/design")
            return None
        rec = first[key]
        kabul = first.get(key + "_kabul")
        change = [new[k]["value"] if k in new else None for k in (key, key + "_kabul")]
        cells = [value(rec["value"], rec["unit"]), value(kabul["value"], kabul["unit"]) if kabul else ""]
        moved = []
        for c, old, unit in zip(change, (rec, kabul or rec), (rec["unit"],) * 2):
            differs = c is not None and (plain(c) != plain(old["value"]) if not isinstance(c, list) else c != old["value"])
            moved.append(value(c, unit) if differs else "")
        if moved[0] and not moved[1] and kabul and plain(kabul["value"]) != plain(rec["value"]):
            moved[0] = "هرات " + moved[0]                 # Kabul had its own value and has no revised one
        text_new = moved[0] + (("؛" + BREAK + "کابل " + moved[1]) if moved[1] else "")
        if other and text_new:
            problems.append(f"names_fa.txt: {key} has a revised value of its own; take the third field away")
        if key in extra:
            if text_new or other:
                problems.append(f"derived(): {key} has a revised value of its own")
            text_new = extra[key]
        text_new = text_new or (f"@tbl-app-i-rev-{other}" if other else "")
        chapter = owner.get(key)
        if chapter is None:
            problems.append(f"companion/design/README.md names no owner of {key}")
        index.append([key, name, rec["value"], rec["unit"], rec["tag"], chapter])
        return [f"{fmt(name)} {code(key)}", *cells, text_new, fa(chapter or 0)]

    texts = []
    for kind, base in (("inputs", "in"), ("results", "out")):
        out = ""
        for i, (title, group) in enumerate(names()[kind], 1):
            body = [x for x in (line(*g) for g in group) if x]
            # A column that is empty in the whole table is left out.
            head, width = ["کمیت و نام آن در برنامه", "هرات", "کابل", "بازنگری‌شده", "فصل"], [46, 18, 16, 21, 6]
            keep = [j for j in range(5) if any(r[j] for r in body)]
            cells = [[(r[j] or "—") if j == 3 else (r[j] or "همان") for j in keep] for r in body]
            word = "ورودی‌های طرح نخست" if kind == "inputs" else "نتیجه‌های اصلی طرح نخست"
            out += table([head[j] for j in keep], [width[j] for j in keep], cells, f"{word}: {title}", f"{base}{i}")
        texts.append(out)
    return texts[0], texts[1], index


SOURCES = [("SHPN 13", "shpn13"), ("Bos et al", "bos2026"), ("Spratt", "spratt2018"), ("Heslin", "heslin2024")]


def constants(bib: set[str]) -> tuple[str, list]:
    data, out, index = load_constants(), "", []
    known = {k for _, g in names()["constants"] for k, *_ in g}
    for key in sorted(set(data) ^ known):
        problems.append(f"names_fa.txt: constant {key} stands in only one of the two lists")
    for i, (title, group) in enumerate(names()["constants"], 1):
        body = []
        for key, name, _ in group:
            if key not in data:
                continue
            rec = data[key]
            keys = [k for k in re.findall(r"\b([a-z][a-z0-9_]*\d*\w*)\)", rec["source"]) if k in bib]
            keys += [k for word, k in SOURCES if word in rec["source"]]
            if keys:
                source = f"[[@{keys[0]}]]{{.ltr}}"
            elif rec["tag"] == "computed":
                source = "تعریف یکاها"
            elif rec["tag"] == "assumed":
                source = "از حافظه یا انتخاب"
            else:
                source = "ویکی‌پدیا، منبع دست دوم" if "Wikipedia" in rec["source"] else ""
            if not source:
                problems.append(f"constants: no source to print for {key}")
            body.append([f"{fmt(name)} {code(key)}", value(rec["value"], rec["unit"], 6), TAG[rec["tag"]], source])
            index.append([key, name, rec["value"], rec["unit"], rec["tag"], ""])
        out += table(["کمیت و نام آن در برنامه", "مقدار", "برچسب", "منبع"], [37, 33, 8, 22], body,
                     f"ثابت‌ها: {title}", f"const{i}")
    return out, index


def ledger_rows() -> list[dict]:
    persian = {}
    for name in ("ledger_a.txt", "ledger_du.txt"):
        for r in rows(name):
            persian[r[0]] = r
    entries, answers = ledger(), revised_rows()
    ids = {e["id"] for e in entries}
    for key in sorted(ids ^ set(persian)):
        problems.append(f"ledger: {key} has no Persian text, or the text has no entry")
    replaced = {}
    for e in entries:
        for verb, rest in re.findall(r"\b([Rr]eplaces|corrects) ((?:(?!\. )[^;:(])*)", e["text"]):
            for old in re.findall(r"\b[ADU]-\d{3}", rest):
                if old != e["id"]:
                    replaced.setdefault(old, []).append(e["id"])
    out = []
    for e in entries:
        r = persian.get(e["id"])
        if not r:
            continue
        status = r[2] if len(r) > 2 else ""
        if ("[STATUS:" in e["text"] or e["id"] in replaced) and not status:
            problems.append(f"ledger: {e['id']} was changed ({replaced.get(e['id'], 'STATUS')}), the Persian text has no mark")
        answered = r[3].split() if len(r) > 3 else []       # rows of the revised design that changed this entry
        for key in answered:
            if key not in answers:
                problems.append(f"ledger: {e['id']} names {key}, which is not a row of revised-design.md")
        missing = not_in(" ".join(r[1:3]).translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789")),
                         " ".join([e["text"]] + [answers.get(k, "") for k in answered]))
        if missing:
            problems.append(f"ledger: {e['id']}: {missing} not in the entry")
        for other in re.findall(r"\b[ADU]-\d{3}", " ".join(r[1:3])):
            if other not in ids:
                problems.append(f"ledger: {e['id']} names {other}, which does not exist")
        out.append({"id": e["id"], "chapter": e["chapter"], "text": r[1], "status": status,
                    "table": "، ".join(dict.fromkeys(f"@tbl-app-i-rev-{k.split('-')[0]}" for k in answered))})
    return sorted(out, key=lambda x: (str(x["chapter"]).isalpha(), str(x["chapter"]).zfill(2), x["id"]))


def number_index(entries: list[dict], pairs: int = 4) -> str:
    """Ledger number -> chapter; numbers in a row with the same chapter are one cell."""
    out = []
    for letter in "AU":
        runs: list[list] = []
        for n, ch in sorted((int(e["id"][2:]), str(e["chapter"])) for e in entries if e["id"][0] == letter):
            if runs and runs[-1][2] == ch and runs[-1][1] == n - 1:
                runs[-1][1] = n
            else:
                runs.append([n, n, ch])
        cells = [[f"[{letter}-{a:03d}]{{.ltr}}" + (f" تا [{b:03d}]{{.ltr}}" if b > a else ""), where([ch])] for a, b, ch in runs]
        high = -(-len(cells) // pairs)
        cells += [["", ""]] * (high * pairs - len(cells))
        out += [sum((cells[i + high * j] for j in range(pairs)), []) for i in range(high)]
    return table(["شماره", "فصل"] * pairs, [17, 8] * pairs, out,
                 "از شماره دفتر به فصل؛ در هر گروه، ستون‌ها را از بالا به پایین بخوانید", "number")


def ledger_tables(entries: list[dict]) -> str:
    def body(part, still):
        return [[where([str(e["chapter"])]), f"[{e['id']}]{{.ltr}}", fmt(e["text"]),
                 f"**{fmt(e['status'])}**" + (f"؛ {e['table']}" if e["table"] else "") if e["status"] else still] for e in part]
    out = ""
    head, width = ["فصل", "شماره", "متن کوتاه", "وضع"], [5, 8, 65, 24]
    for i, (title, chapters) in enumerate(parts_of_book(), 1):
        numbers_ = {c["n"] for c in chapters}
        part = [e for e in entries if e["id"][0] == "A" and e["chapter"] in numbers_]
        out += table(head, width, body(part, "به کار می‌رود"), f"فرض‌ها، {digits(title)}", f"assume{i}")
    part = [e for e in entries if e["id"][0] == "A" and str(e["chapter"]).isalpha()]
    if part:
        out += table(head, width, body(part, "به کار می‌رود"), "فرض‌ها، پیوست‌ها", "assume9")
    out += "### تصمیم‌ها {#sec-app-i-decisions}\n\n"
    out += table(head, width, body([e for e in entries if e["id"][0] == "D"], "به کار می‌رود"),
                 "تصمیم‌های طرح", "decide")
    out += "### پرسش‌های باز {#sec-app-i-open}\n\n"
    out += table(head, width, body([e for e in entries if e["id"][0] == "U"], "باز"),
                 "پرسش‌هایی که پاسخ آن‌ها باید از محل، سازنده یا متن رسمی بیاید", "open")
    return out


def first_questions(entries: list[dict]) -> str:
    status = {e["id"]: e["status"] for e in entries}
    body, last = [], ""
    for stage, ids, question, who, proof in rows("first.txt"):
        for i in ids.split():
            if status.get(i, "missing"):
                problems.append(f"first.txt: {i} is not an open entry of the ledger")
        body.append([f"**{stage}**" if stage != last else "", question, who, proof,
                     " ".join(f"[{i}]{{.ltr}}" for i in ids.split())])
        last = stage
    return table(["مرحله", "پرسش", "چه کسی پاسخ می‌دهد", "آنچه نگه می‌دارید", "دفتر"], [15, 34, 22, 24, 11], body,
                 "پرسش‌هایی که در یک بیمارستان واقعی باید نخست پاسخ بگیرند", "stages")


def bibliography() -> dict[str, dict]:
    out = {}
    for kind, key, body in re.findall(r"^@(\w+)\{([^,\s]+),(.*?)^\}", text("references.bib"), re.S | re.M):
        title = re.search(r"title\s*=\s*\{(.*?)\},?\s*$", body, re.M)
        out[key] = {"kind": kind, "title": re.sub(r"[{}]", "", title.group(1)) if title else "",
                    "doi": bool(re.search(r"^\s*doi\s*=", body, re.M)), "url": bool(re.search(r"^\s*url\s*=", body, re.M))}
    return out


KINDS = {"article": "مقاله علمی", "techreport": "گزارش فنی یا راهنما", "manual": "دفترچه سازنده", "misc": "صفحه، برگه مشخصات یا مدرک دیگر",
         "inproceedings": "مقاله همایش", "mastersthesis": "پایان‌نامه", "phdthesis": "پایان‌نامه", "book": "کتاب"}


def sources(bib: dict) -> tuple[str, dict]:
    used: dict[str, set] = {}
    for path in glob.glob(os.path.join(ROOT, "chapters", "**", "*.qmd"), recursive=True):
        chapter = int(re.match(r"\d+", os.path.relpath(path, os.path.join(ROOT, "chapters"))).group())
        for key in re.findall(r"@([A-Za-z][\w]*)", text(os.path.relpath(path, ROOT))):
            if key in bib:
                used.setdefault(key, set()).add(chapter)
    order: dict[str, list] = {}
    for key, rec in bib.items():
        order.setdefault(KINDS.get(rec["kind"], rec["kind"]), []).append(rec)
    body = [[k, fa(len(v)), fa(sum(r["doi"] for r in v)), fa(sum(r["url"] and not r["doi"] for r in v)),
             fa(sum(not r["url"] and not r["doi"] for r in v))] for k, v in sorted(order.items(), key=lambda x: -len(x[1]))]
    total = [sum(int(r[j].translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))) for r in body) for j in range(1, 5)]
    body.append(["**جمع**"] + [f"**{fa(x)}**" for x in total])
    out = table(["نوع مدرک", "تعداد", "با شناسه دیجیتال", "فقط با نشانی اینترنتی", "بدون نشانی"], [40, 10, 18, 22, 14], body,
                "منابع کتاب بر اساس نوع", "kinds")
    many = sorted((k for k in used if len(used[k]) >= 4), key=lambda k: (-len(used[k]), k))
    body = [[f"[[@{k}]]{{.ltr}}", f"[{bib[k]['title']}]{{.ltr}}", "، ".join(fa(c) for c in sorted(used[k]))] for k in many]
    out += table(["منبع", "عنوان", "فصل‌ها"], [26, 50, 28], body, "منابعی که دست‌کم چهار فصل به آن‌ها استناد می‌کنند", "sources")
    return out, {"cited": len(used), "many": len(many), "total": total}


def build() -> tuple[dict[str, str], list[str]]:
    problems.clear()
    bib = bibliography()
    eq, n_eq = equations()
    rev, n_rev = revised()
    inputs, results, index = design()
    const, index2 = constants(set(bib))
    entries = ledger_rows()
    src, stat = sources(bib)
    pages = {"equations": eq, "revised": rev, "inputs": inputs, "results": results, "constants": const,
             "ledger": ledger_tables(entries), "first": first_questions(entries), "sources": src,
             "number": number_index(entries)}
    count = {k: sum(e["id"][0] == k for e in entries) for k in "ADU"}
    done = {k: sum(e["id"][0] == k and bool(e["status"]) for e in entries) for k in "ADU"}
    tags = {t: sum(v["tag"] == t for v in load_constants().values()) for t in TAG}
    lines = [f"equations in the register          {n_eq}, chapters {len(equation_rows())}",
             f"rows first / revised               {n_rev}",
             f"inputs of the design               {sum(len(g) for _, g in names()['inputs'])}",
             f"main results printed               {sum(len(g) for _, g in names()['results'])}",
             f"constants                          {len(load_constants())}",
             "  " + ", ".join(f"{k} {v}" for k, v in tags.items()),
             f"assumptions                        {count['A']}, changed later {done['A']}",
             f"decisions                          {count['D']}, with a later note {done['D']}",
             f"open questions                     {count['U']}, answered or replaced {done['U']}",
             f"sources in references.bib          {stat['total'][0]}, cited in chapters {stat['cited']}",
             f"  with DOI / only URL / neither    {stat['total'][1]} / {stat['total'][2]} / {stat['total'][3]}",
             f"sources cited in 4 or more         {stat['many']}"]
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(["key", "name_fa", "value", "unit", "tag", "owner_chapter"])
    writer.writerows(index + index2)
    pages["index.csv"] = buffer.getvalue()
    return pages, lines


def target(name: str) -> str:
    return os.path.join(HERE, "expected", name) if name.endswith(".csv") else os.path.join(OUT, f"_I-t-{name}.qmd")


def main() -> int:
    pages, lines = build()
    if problems:
        print(f"{len(problems)} problem(s), nothing written:\n  " + "\n  ".join(problems))
        return 1
    full = {target(n): (body if n.endswith(".csv") else HEAD + body.rstrip() + "\n") for n, body in pages.items()}
    if "--check" in sys.argv:
        old = [p for p, body in full.items() if not os.path.exists(p) or open(p, encoding="utf-8").read() != body]
        print("out of date:\n  " + "\n  ".join(os.path.basename(p) for p in old) if old else "all tables are up to date")
        return int(bool(old))
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(HERE, "expected"), exist_ok=True)
    for path, body in full.items():
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(body)
    write_output(__file__, "d_counts", lines)
    return 0


if __name__ == "__main__":
    sys.exit(main())
