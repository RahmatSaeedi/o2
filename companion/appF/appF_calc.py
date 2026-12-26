"""Appendix F: stream balance, velocities, channels and centre of mass.

    python companion/appF/appF_calc.py
"""
from __future__ import annotations

import collections
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from appF_data import expand, io_rows, load  # noqa: E402
from bookdata import read, write_output  # noqa: E402
from steam.if97 import saturated  # noqa: E402

BORE = {"DN15": 21.3 - 2 * 2.11, "DN20": 26.7 - 2 * 2.11, "DN25": 33.4 - 2 * 2.77, "DN32": 42.2 - 2 * 2.77,
        "DN40": 48.3 - 2 * 2.77, "DN50": 60.3 - 2 * 2.77, "DN80": 88.9 - 2 * 3.05,
        "T38": 34.8, "T25": 22.1}                       # mm: 10S pipe; tube 38.1 and 25.4 with 1.65 wall


def d(key):
    """A value of the first design; steam:key and water:key are the revised ones."""
    book, _, name = key.rpartition(":")
    return read({"": "design", "steam": "revised_steam", "water": "revised_water"}[book], name)


# [start: streams]
def streams():
    """Design day, m3 of water per day; steam and condensate in tonnes = m3 of water."""
    steam = d("steam_design_day") / 1000
    back = steam * d("condensate_return_fraction")
    s = {1: d("raw_water_design_day"), 2: d("filter_backwash_design_day"), 3: d("softener_waste_design_day"),
         4: d("softened_water_design_day"), 5: d("softened_water_process_design_day"),
         6: d("softened_water_to_ro_design_day"), 7: d("second_pass_concentrate_design_day"),
         8: d("first_pass_concentrate_design_day"), 9: d("permeate_design_day"), 10: d("rinse_water_design_day"),
         11: d("makeup_water_design_day") / 1000, 14: d("dialysis_water_design_day"),
         15: d("feed_water_design_day") / 1000, 16: steam, 17: back, 18: d("blowdown_design_day") / 1000}
    s[13] = s[14] + s[7]                                # feed of the second pass
    s[12] = s[9] - s[10] - s[11] - s[13]                # samples and leakage: found by difference
    return dict(sorted(s.items()))


NODES = {"pretreatment": ([1], [2, 3, 4]), "branch of soft water": ([4], [5, 6]), "first pass": ([6, 7], [8, 9]),
         "second pass": ([13], [7, 14]), "feed tank": ([11, 17], [15]), "generators": ([15], [16, 18])}


def residuals(s, rel=0.02):
    """node -> (sum in - sum out, twice the standard uncertainty) when every meter has the relative u `rel`."""
    out = {}
    for name, (a, b) in NODES.items():
        r = sum(s[i] for i in a) - sum(s[i] for i in b)
        out[name] = r, 2 * math.sqrt(sum((rel * s[i]) ** 2 for i in a + b))
    return out
# [end: streams]


def housing(k):
    """m3/h of concentrate that leaves housing k of three in line, each with three elements (winter, Herat)."""
    folder = os.path.join(os.path.dirname(HERE), "revised_water")
    if folder not in sys.path:
        sys.path.append(folder)
    from revised_water import line_of_nine             # the file itself, as its own test imports it
    return line_of_nine("")["run"][3 * k - 1][1]["qc"]


def flow(text):
    """'a+b', 'a*0.001', '1.2-c' with design keys -> number."""
    if not text:
        return None
    if text.startswith("housing"):
        return housing(int(text[-1]))
    if text == "branch":                                # one admission without the jackets of the other machines
        return d("steam:steam_peak_one_admission") - (DEVICES - 1) * d("jacket_steam_flow")
    parts = re.split(r"([+*-])", text)
    val = [float(p) if re.match(r"^[\d.]+$", p) else d(p) for p in parts[::2]]
    x = val[0]
    for op, v in zip(parts[1::2], val[1:]):
        x = x + v if op == "+" else x - v if op == "-" else x * v
    return x


def velocity(row):
    """(flow, unit, velocity m/s) of one line; steam in kg/h, water in m3/h."""
    q = flow(row["flow"])
    if q is None or row["dn"] not in BORE:
        return q, "", None
    area = math.pi / 4 * (BORE[row["dn"]] / 1000) ** 2
    if row["kpa"]:
        return q, "kg/h", q / 3600 * saturated(p=float(row["kpa"])).vg / area
    return q, "m³/h", q / 3600 / area


def channels(n, spare=0.2):
    return math.ceil(round((1 + spare) * n, 9))


DEVICES = 5                                             # sterilizers
DOORS = 2                                               # commands to the two doors of one sterilizer
AREA = {"stz": "1", "gen": "22[123]", "pre": "31", "ro1": "3[34]", "ro2": "5[12]"}
UNITS = {"stz": 5, "gen": 3, "pre": 1, "ro1": 2, "ro2": 2}


def motors():
    return [r for r in expand(load("equipment")) if r["tag"].startswith(("P-", "H-"))]


def commands_without_panel():
    """Automatic valves, pumps, heaters and speed controls that no local panel and no central output drives."""
    local = "|".join(AREA.values())
    tags = [r["tag"] for r in expand(load("valves")) + motors() if r["tag"].startswith(("XV", "FCV", "P-", "H-"))]
    tags += [r["tag"] for r in expand(load("instruments")) if r["sig"] == "AO"]
    # the station valves share one central output, YC-5301
    return sorted(t for t in tags if not re.match(rf"[A-Z]+-({local})", t) and not re.match(r"XV-53[1-3]", t))


def panels():
    """Channels of one local panel, counted from the lists."""
    out = {}
    inst, valves = expand(load("instruments")), expand(load("valves"))
    for p, area in AREA.items():
        c = collections.Counter(r["sig"] for r in inst if r["panel"] == p and r["sig"] != "—")
        mine = [r["tag"] for r in valves + motors() if re.match(rf"[A-Z]+-{area}", r["tag"])]
        c["AO"] += sum(t.startswith("FCV") or bool(re.match(r"XV-1\d01$", t)) for t in mine)   # XV-1n01 is modulating
        c["DO"] += sum(t.startswith(("XV", "P-", "H-")) for t in mine)
        if any(v % UNITS[p] for v in c.values()):
            raise ValueError(f"panel {p}: {dict(c)} cannot be shared by {UNITS[p]} panels")
        n = {k: v // UNITS[p] for k, v in c.items()}
        n["DO"] += DOORS if p == "stz" else 1 if p == "gen" else 0            # the heater of a generator
        out[p] = {k: n.get(k, 0) for k in ("AI", "DI", "DO", "AO")}
    return out


def central():
    c = collections.Counter()
    for r in io_rows():
        c[r["type"]] += int(r["count"])
    extra = collections.Counter(r["sig"] for r in expand(load("instruments")) if r["panel"] == "cen+")
    return c, extra


SKID = [("frame", 150, 1.7, .8), ("pump and motor", 35, .45, .35), ("cartridge filter", 20, .95, .7),
        ("three housings", 30, 1.7, 1.25), ("steel pipe and valves", 45, 1.5, .95), ("plastic pipe", 10, 2.0, .9),
        ("panel", 40, .3, 1.35), ("instruments", 10, .9, 1.2)]              # kg, m, m (chapter 37)


def centre(parts=SKID):
    m = sum(p[1] for p in parts)
    return m, sum(p[1] * p[2] for p in parts) / m, sum(p[1] * p[3] for p in parts) / m


def examples():
    """The numbers of the worked examples and the exercises."""
    def res(into, gone, rel=0.02):
        return sum(into) - sum(gone), 2 * rel * math.sqrt(sum(x * x for x in into + gone))
    def u(q, dn):
        return q / 3600 / (math.pi / 4 * (BORE[dn] / 1000) ** 2)
    vg = saturated(p=800).vg
    steam, one = d("steam:steam_peak_instant_machines"), d("steam:steam_peak_one_admission")
    run = d("first_pass_permeate_flow")
    hours = d("second_pass_concentrate_design_day") / (d("second_pass_feed_flow") - d("second_pass_permeate_flow"))
    moved = [(*p[:2], 3.1, p[3]) if p[0] == "panel" else p for p in SKID]
    return {"soft-water meter reads 44.0: residual, limit": res([52.24], [3.31, 1.77, 44.0]),
            "first pass, meters 24.3 5.1 / 8.8 19.0: residual, limit": res([24.3, 5.1], [8.8, 19.0]),
            "specific volume at 800 kPa": (vg,),
            "main 148 kg/h: DN20, DN25 m/s": (u(148 * vg, "DN20"), u(148 * vg, "DN25")),
            "main, peak of two machines kg/h: DN20, DN25 m/s": (steam, u(steam * vg, "DN20"), u(steam * vg, "DN25")),
            "main, one admission kg/h: DN25 m/s": (one, u(one * vg, "DN25")),
            "second pass, first design: hours per day": (hours,),
            "  meter PW-4102, DW-5301, return DW-5302 m3/d": (d("second_pass_feed_flow") * hours,
                d("second_pass_permeate_flow") * hours, d("second_pass_permeate_flow") * hours - d("dialysis_water_design_day")),
            "permeate that reaches the tank in 30 s, L": (run / 3600 * 30 * 1000,),
            "second pass 2.25 m3/h: DN15, DN20 m/s": (u(2.25, "DN15"), u(2.25, "DN20")),
            "main, feed line of a train with the second pass off: m3/h, DN15 m/s": (
                d("water:drain_flow_second_pass_off") + run, u(d("water:drain_flow_second_pass_off") + run, "DN15")),
            "channels for 18, 19, 20, 14, 25 signals": tuple(channels(n) for n in (18, 19, 20, 14, 25)),
            "centre of mass with the panel at 3.1 m": (centre(moved)[1],)}


def main():
    s = streams()
    out = ["stream  m3/d"] + [f"{k:6d} {v:8.3f}" for k, v in s.items()]
    out += ["", "node                    residual   limit (2 u), 2 % meters"]
    out += [f"{k:22s} {r:9.4f} {u:8.3f}" for k, (r, u) in residuals(s).items()]
    out += ["", "line        size  flow            velocity m/s"]
    for r in load("lines"):
        q, unit, u = velocity(r)
        if u is not None:
            unit = unit.replace("³", "3")
            out.append(f"{r['tag'].replace('{n}', 'n'):10s} {r['dn']:5s} {q:7.3f} {unit:5s} {u:7.2f}")
    c, extra = central()
    more = c["AI"] + extra["AI"]
    out += ["", "channels           AI  DI  DO  AO    with 20 % spare"]
    for p, n in [("central", {k: c[k] for k in ("AI", "DI", "DO", "AO")})] + list(panels().items()):
        out.append(f"{p:16s}" + "".join(f"{v:4d}" for v in n.values()) + "    "
                   + "".join(f"{channels(v):4d}" for v in n.values()))
    out += [f"central network (COM): {c['COM']}",
            f"further central signals proposed: AI {extra['AI']}, AO {extra['AO']}; AI then {more} -> {channels(more)}"]
    out += ["commands in no panel:", "  " + " ".join(commands_without_panel())]
    out += ["", "skid: mass %.0f kg, x %.3f m, z %.3f m" % centre()]
    out += [""] + [f"{k}: " + ", ".join(f"{x:.4g}" for x in v) for k, v in examples().items()]
    write_output(__file__, "calc", out)


if __name__ == "__main__":
    main()
