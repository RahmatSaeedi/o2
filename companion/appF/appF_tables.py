"""Appendix F: write the printed tables from data/*.csv.

    python companion/appF/appF_tables.py        ->  appendices/F/_F-gen-*.qmd

The tables are never edited by hand.
"""
from __future__ import annotations

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for sub in ("", "..", os.path.join("..", "ch32")):
    sys.path.insert(0, os.path.join(HERE, sub))
from appF_calc import UNITS as PANEL_UNITS  # noqa: E402
from appF_calc import central, channels, d, panels, streams, velocity  # noqa: E402
from appF_checks import ambiguous  # noqa: E402
from appF_data import UNITS, io_rows, load, series  # noqa: E402
from ch32_logic import MATRIX  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "appendices", "F")
FA = str.maketrans("0123456789.", "۰۱۲۳۴۵۶۷۸۹٫")
LATIN = re.compile(r"(?<![\w@{])(?:±)?[A-Za-zµ°][A-Za-z0-9µ°/³–\-]*(?: [A-Za-z][A-Za-z0-9\-]*)*")


def fa(x, digits=None):
    return (f"{x:.{digits}f}" if digits is not None else str(x)).translate(FA)


def ltr(t):
    return f"[{t}]{{.ltr}}"


def text(t):
    """Persian cell: every Latin run becomes a left-to-right span."""
    if t.startswith("@tbl"):
        return t
    t = t.replace("{n}", "n")
    return LATIN.sub(lambda m: ltr(m.group(0)), t) if t else "—"


def tag(pattern):
    """TT-1{n}0{1-2} -> TT-1n01–02; P-5{1-2}01 -> P-5101, P-5201 (no range, the numbers are not neighbours)."""
    groups = []
    for t in series(pattern.replace("{n}", "n")):
        last = groups[-1][-1] if groups else None
        letters = last and t[-1].isalpha() and t[:-1] == last[:-1] and ord(t[-1]) == ord(last[-1]) + 1
        numbers = last and t[-2:].isdigit() and t[:-2] == last[:-2] and int(t[-2:]) == int(last[-2:]) + 1
        if letters or numbers:
            groups[-1].append(t)
        else:
            groups.append([t])
    return "، ".join(ltr(g[0] if len(g) == 1 else f"{g[0]}–{g[-1][-1 if g[-1][-1].isalpha() else -2:]}") for g in groups)


def tags(cell):
    """Every pattern of a cell, joined by a Persian comma."""
    return "، ".join(ltr(t) if t == "PLC" else tag(t) for t in cell.split())


def end(t):
    return {"@raw": "آب خام", "@soft": "مصرف‌کننده‌های آب نرم", "@sewer": "فاضلاب"}.get(t) or tags(t)


def owner(t):
    return f"@sec-ch{int(t):02d}" if t.isdigit() else f"@sec-{t}" if t.startswith("app-") else t


def table(name, head, widths, rows, caption, label):
    lines = ["<!-- Written by companion/appF/appF_tables.py; do not edit. -->", "", "| " + " | ".join(head) + " |",
             "|" + "|".join("-" * w for w in widths) + "|"]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    lines += ["", f": {caption} {{#tbl-app-f-{label}}}", ""]
    with open(os.path.join(OUT, f"_F-gen-{name}.qmd"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(lines))


def area(pattern, digits):
    return re.match(rf"[A-Z]+-({digits})", pattern)


def rule(chapter, old):
    """The plain rule: which project tag the old name gets when nothing is special."""
    m = re.match(r"([A-Z]+)-(\d)(\d\d[A-C]?)$", old)
    if not m:
        return None
    a, first, rest = m.groups()
    return {"9": f"{a}-11{rest}", "21": f"{a}-11{rest}", "22": f"{a}-1{first}{rest}", "25": f"{a}-2{first}{rest}",
            "26": f"TRP-2{first}{rest}", "29": f"{a}-3{first}{rest}", "37": f"{a}-3{first}{rest}"}.get(chapter)


def runs(rows):
    """Join neighbours whose old and new numbers both grow by one: S1, S2 -> S1..S2."""
    out = []
    num = lambda t: int(re.search(r"(\d+)[A-C]?$", t).group(1)) if re.search(r"\d", t) else -9  # noqa: E731
    head = lambda t: re.sub(r"\d+[A-C]?$", "", t)                                            # noqa: E731
    for r in rows:
        p = out[-1] if out else None
        if p and all(p[k] == r[k] for k in ("chapter", "note")) and all(
                head(p[k].split()[-1]) == head(r[k]) and num(r[k]) == num(p[k].split()[-1]) + 1 for k in ("old", "new")):
            p["old"], p["new"] = p["old"].split()[0] + " " + r["old"], p["new"].split()[0] + " " + r["new"]
        else:
            out.append(dict(r))
    return out


def old_name(t):
    if t.split()[0].isdigit():
        return "نقطه " + fa(" تا ".join(t.split()))
    pair = [int(x) for x in re.findall(r"\d+", t)]
    return (" و " if len(pair) == 2 and pair[1] == pair[0] + 1 else " تا ").join(ltr(x) for x in t.split())


def conversion():
    rows = load("tagmap")
    special = [r for r in rows if r["new"] != rule(r["chapter"], r["old"])]
    special.sort(key=lambda r: int(r["chapter"]))
    special = runs([r for r in special if r["new"] != "—"])
    table("special", ["فصل", "نام در فصل", "شناسه پروژه", "یادداشت"], [10, 24, 26, 36],
          [[owner(r["chapter"]), old_name(r["old"]), old_name(r["new"]), text(r["note"]).replace("فصل ۲۱", "@sec-ch21")] for r in special],
          "نام‌هایی که از قاعده ساده پیروی نمی‌کنند", "special")
    two = ambiguous(rows)
    table("double", ["نام در فصل‌ها", "شناسه‌های ممکن", "بخش"], [18, 40, 24],
          [[ltr(k), "، ".join(ltr(x) for x in v), "؛ ".join(dict.fromkeys(
              {"1": "استریل‌کننده‌ها", "3": "تصفیه آب"}[x.split("-")[1][0]] for x in v))] for k, v in sorted(two.items())],
          "نام‌هایی که در فصل‌ها بیش از یک معنا دارند", "double")


STREAMS = {1: ("آب خام",), 2: ("پساب شست‌وشوی فیلتر",), 3: ("پساب احیای سختی‌گیر",), 4: ("کل آب نرم",),
           5: ("آب نرم فرایند",), 6: ("آب نرم به گذر نخست",), 7: ("شورابه گذر دوم به خوراک",),
           8: ("شورابه گذر نخست به فاضلاب",), 9: ("تراوه گذر نخست",), 10: ("آبکشی و شوینده‌ها، مصرف خالص",),
           11: ("آب جبرانی مولدها",), 12: ("نمونه و نشت",), 13: ("خوراک گذر دوم، خالص",), 14: ("آب دیالیز، مصرف خالص",),
           15: ("آب تغذیه مولدها",), 16: ("بخار",), 17: ("آب چگالیده برگشتی",), 18: ("آب زیرآب‌زنی مولدها",)}
LINES = {1: "RW-3101", 2: "DR-3103", 3: "DR-3103", 4: "SW-3103", 5: "SW-3104", 6: "SW-3105", 7: "CN-5109", 8: "DR-3n04",
         9: "PW-3n06", 10: "PW-4201", 11: "PW-4203", 13: "PW-4102", 14: "DW-5301", 15: "FW-22n1", 16: "ST-2251",
         17: "CD-2290", 18: "DR-22n1"}


def flows():
    s = streams()
    table("streams", ["شماره", "جریان", "دبی", "خط"], [8, 34, 14, 18],
          [[fa(k), STREAMS[k][0], fa(v, 2 if v >= 1 else 3), ltr(LINES[k]) if k in LINES else "—"] for k, v in s.items()],
          "جریان‌های @fig-app-f-pfd در روز طراحی، طرح نخست؛ متر مکعب آب در روز، بخار و آب چگالیده به تن در روز", "streams")


def equipment():
    table("equipment", ["شناسه", "نام", "عدد اصلی یا وظیفه", "تعداد", "فصل"], [16, 30, 36, 8, 10],
          [[tag(r["tag"]), r["name"], text(r["duty"]), fa(len(UNITS[r["rep"]]) * len(series(r["tag"]))), owner(r["owner"])]
           for r in load("equipment")], "فهرست تجهیزات", "equipment")


def classes():
    table("classes", ["رده", "کاربرد", "ساختمان", "فشار طراحی", "دما", "فشار آزمون", "منشأ"],
          [7, 24, 28, 10, 8, 10, 18],
          [[ltr(r["cls"]), text(r["service"]), text(r["material"]), fa(r["p_design"]) or "—", r["t_design"],
            fa(r["p_test"]) or "—", re.sub(r"فصل (\d+)", lambda m: "@sec-ch" + m.group(1), r["state"])]
           for r in load("classes")],
          "رده‌های لوله؛ فشارها نسبی و به مگاپاسکال، دما به درجه سلسیوس", "classes")


def lines():
    rows = []
    for r in load("lines"):
        q, unit, u = velocity(r)
        no = "-".join([r["tag"].replace("{n}", "n"), r["dn"].replace("T", "OD"), r["cls"], r["ins"]])
        no = no.replace("-VND-VND", "-VND")
        flow = "—" if q is None else fa(q, 0 if q >= 100 else 1 if q >= 10 else 2) + (" " + ltr("kg/h") if r["kpa"] else "")
        rows.append([ltr(no), text(r["service"]), end(r["frm"]), end(r["to"]), flow, "—" if u is None else fa(u, 1 if u >= 5 else 2)])
    table("lines", ["شماره خط", "سیال و کار", "از", "تا", "دبی", "سرعت"], [35, 20, 18, 18, 13, 8], rows,
          "فهرست خط‌ها؛ دبی به متر مکعب بر ساعت، مگر آنکه یکای دیگری آمده باشد؛ سرعت به متر بر ثانیه", "lines")


def valves():
    parts = [("sterilizer", "1", "شیرهای هر استریل‌کننده"), ("steam", "2", "شیرهای مولدها و خط بخار"),
             ("train", "3", "شیرهای پیش‌تصفیه و گذر نخست"), ("loops", "[45]", "شیرهای مخزن، حلقه‌ها و گذر دوم")]
    for name, a, cap in parts:
        table("valves-" + name, ["شناسه", "کار شیر", "روی", "وضع عادی", "هنگام خرابی", "منشأ"], [18, 29, 14, 14, 13, 13],
              [[tag(r["tag"]), text(r["name"]), tags(r["line"]), r["normal"], r["fail"], owner(r["basis"])]
               for r in load("valves") if area(r["tag"], a)], cap, "valves-" + name)


def instruments():
    parts = [("sterilizer", "1", "ابزارهای هر استریل‌کننده"), ("steam", "2", "ابزارهای مولدها و خط بخار"),
             ("pretreatment", "31", "ابزارهای پیش‌تصفیه"), ("train", "3n", "ابزارهای هر رشته گذر نخست"),
             ("loops", "[45]", "ابزارهای مخزن، حلقه‌ها و گذر دوم")]
    for name, a, cap in parts:
        table("inst-" + name, ["شناسه", "کمیت", "جا", "بازه", "حد", "کار", "منشأ"], [22, 21, 18, 14, 15, 16, 12],
              [[tag(r["tag"]), text(r["what"]), tags(r["at"]), text(r["range"]), text(r["setpoint"]), text(r["role"]),
                owner(r["owner"])] for r in load("instruments") if area(r["tag"].replace("{n}", "n"), a)],
              cap, "inst-" + name)


def io():
    unit = {"steam": "بخار", "tank": "مخزن", "pretreatment": "پیش‌تصفیه", "trains": "گذر نخست", "second pass": "گذر دوم",
            "loop": "حلقه دیالیز", "rinse": "آبکشی", "building": "ساختمان", "sterilizers": "استریل"}
    table("io", ["بخش", "سیگنال", "شناسه", "نوع", "تعداد", "اگر سیگنال نرسد"], [12, 28, 20, 7, 7, 30],
          [[unit[r["unit"]], text(r["fa"]), tags(r["pattern"]), ltr(r["type"]), fa(r["count"]),
            r["loss_fa"]] for r in io_rows()], "فهرست ورودی و خروجی کنترل مرکزی", "io")
    kinds = ("AI", "DI", "DO", "AO")
    names = {"stz": "استریل‌کننده", "gen": "مولد بخار", "pre": "پیش‌تصفیه", "ro1": "رشته گذر نخست", "ro2": "واحد گذر دوم"}
    c, _ = central()
    data = [("مرکزی", 1, {k: c[k] for k in kinds})] + [(names[p], PANEL_UNITS[p], n) for p, n in panels().items()]
    table("panels", ["تابلو", "تعداد تابلو"] + [ltr(k) for k in kinds], [22, 12, 12, 12, 12, 12],
          [[n, fa(m)] + [f"{fa(v[k])} ← {fa(channels(v[k]))}" if v[k] else "—" for k in kinds] for n, m, v in data],
          "کانال‌های هر تابلو: تعداد لازم ← تعداد با ۲۰ درصد جای آزاد", "panels")


def trips():
    head = {"stz": ["شیر بخار", "شیر خلأ", "تخلیه به جو", "فرمان باز شدن درها"], "train": ["پمپ", "شیر ورودی", "تراوه به", "بازنشانی"],
            "gen": ["گرم‌کن", "شیر اطمینان", "دیگر", "بازنشانی"], "pass2": ["پمپ", "آب به", "شیر حلقه", "بازنشانی"]}
    cap = {"stz": "علت و معلول هر استریل‌کننده در چرخه؛ در همه سطرها چرخه مردود است",
           "train": "علت و معلول هر رشته گذر نخست، بیرون از حالت شست‌وشوی شیمیایی؛ سطر کلر تا نصب پایشگر پیوسته خودکار نیست",
           "pass2": "علت و معلول هر واحد گذر دوم؛ سطر رسانایی و سطر برق از @sec-ch31 و @sec-ch32، بقیه پیشنهاد ما",
           "gen": "علت و معلول هر مولد بخار"}
    for u in ("stz", "train", "gen", "pass2"):
        table("trips-" + u, ["علت", "شناسه", "حد و تأخیر"] + head[u], [25, 19, 18, 10, 10, 10, 10],
              [[r["cause"], tags(r["tags"]), re.sub(r"فصل (\d+)", r"@sec-ch\1", r["limit"]) if "فصل" in r["limit"] else text(r["limit"])]
               + [r[k] for k in ("o1", "o2", "o3", "o4")] for r in load("trips") if r["unit"] == u], cap[u], "trips-" + u)
    names = {"start_permit": "آغاز چرخه", "washers": "شوینده", "second_pass": "گذر دوم", "stations": "ایستگاه‌ها",
             "shift_ok": "سیگنال آب نوبت", "to_tank": "تراوه به مخزن", "maintenance": "خروج مولد برای نگه‌داری"}
    rows = [[r["fa"].translate(FA), tags(r["tags"])]
            + ["●" if r["signal"] in MATRIX[o] else " " for o in names] for r in load("central")]
    table("central", ["شرط", "شناسه"] + list(names.values()), [24, 20] + [9] * 7, rows,
          "ماتریس کنترل مرکزی: هر خروجی فقط وقتی روشن است که همه شرط‌های نقطه‌دار ستون آن برقرار باشد", "central")


def drain():
    """Drain-flow settings of a first-pass train, chapter 29; the last rows return after a silica balance."""
    w = lambda k: fa(d("water:drain_flow_" + k))                                             # noqa: E731
    rows = [["زمستان نخست؛ گذر دوم روشن", "هرات", fa(d("water:drain_flow_first_winter"), 3), w("alarm_first_winter"), w("trip_first_winter")],
            ["زمستان نخست؛ گذر دوم خاموش", "هرات"] + [fa(d("water:drain_flow_" + k + "second_pass_off"), 2) for k in ("", "alarm_", "trip_")],
            ["زمستان نخست؛ گذر دوم روشن", "کابل", fa(d("water:drain_flow_first_winter_kabul"), 3), w("alarm_first_winter_kabul"), w("trip_first_winter_kabul")],
            ["زمستان نخست؛ گذر دوم خاموش", "کابل"] + [fa(d("water:drain_flow_" + k + "second_pass_off_kabul"), 2) for k in ("", "alarm_", "trip_")],
            ["پس از موازنه سیلیس؛ گذر دوم روشن", "هرات", fa(d("first_pass_concentrate_flow"), 3), fa(0.49), fa(0.47)]]
    table("drain", ["دوره و وضع گذر دوم", "شهر", "دبی دورریز", "هشدار", "توقف"], [36, 10, 14, 12, 12], rows,
          "حدهای دبی دورریز هر رشته، [FT-3n04]{.ltr}، به متر مکعب بر ساعت، از @sec-ch29؛ تأخیر توقف ۱۰ ثانیه", "drain")


REVISED = [("آب خام", "raw_water_design_day", "water", 1, 1, "m³/d"), ("تراوه گذر نخست", "permeate_design_day", "water", 1, 1, "m³/d"),
           ("شورابه گذر دوم", "second_pass_concentrate_design_day", "water", 1, 1, "m³/d"),
           ("بخار", "steam_design_day", "steam", 1, 0, "kg/d"), ("آب جبرانی مولدها", "makeup_water_design_day", "steam", 1, 0, "kg/d"),
           ("آب زیرآب‌زنی", "blowdown_design_day", "steam", 1, 0, "kg/d"),
           ("فشار خوراک رشته در زمستان", "first_pass_feed_pressure_winter", "water", 1, 2, "MPa"),
           ("آب شست‌وشوی معکوس", "filter_backwash_flow", "water", 1, 1, "m³/h")]


FIRST = {"filter_backwash_flow": 19.9}                                # m3/h, chapter 27: 0.85 m at 35 m/h


def revised():
    rows = [[n, fa(FIRST.get(k) or d(k), m) + " " + ltr(u), fa(d(f"{b}:{k}"), m) + " " + ltr(u)] for n, k, b, _, m, u in REVISED]
    table("revised", ["عدد", "طرح نخست", "طرح بازنگری‌شده"], [34, 22, 22], rows,
          "جمع‌های روز طراحی و دو عدد دیگر، پیش و پس از بازنگری", "revised")


def main():
    for f in (revised, conversion, flows, equipment, classes, lines, valves, instruments, drain, io, trips):
        f()
    print(len([f for f in os.listdir(OUT) if f.startswith("_F-gen-")]), "tables written")


if __name__ == "__main__":
    main()
