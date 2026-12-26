"""Appendix C, worked use: one input of the project is changed and the whole design is made again.

    python companion/appC/appC_change.py
    python companion/appC/appC_change.py peak_day_factor 1.4     (your own change: printed only, no file written)

Question: 3.0 units per operation instead of 2.5. Uses ch45_model.run; nothing in companion/design changes.
Every number belongs to the FIRST design, except the block "revised design" (companion/revised_steam).
"""
from __future__ import annotations

import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ch45"))
sys.path.insert(0, HERE)
from bookdata import read, write_output  # noqa: E402
import ch45_model as M  # noqa: E402
from appC_catalogue import programs  # noqa: E402
import design_all  # noqa: E402  (ch45_model puts companion/design on the path)
import design_base  # noqa: E402

KEYS = ("units_design_day", "cycles_design_day", "sterilizers_duty", "sterilizers_total", "steam_peak_quarter_hour",
        "generator_capacity", "permeate_design_day", "raw_water_design_day")


def by_hand(units_per_case):
    """Units of the design day: U = [n_c u + U_w + U_o] g f_p (1 + r); see chapter 15."""
    d = lambda k: read("design", k)                                                        # noqa: E731
    today = d("cases_per_day") * units_per_case + d("units_wards_per_day") + d("other_units_per_day")
    return today * d("workload_growth_factor") * d("peak_day_factor") * (1 + d("emergency_reserve_fraction"))


def published(change=None):
    """All values that design_all.py would publish, with inputs of the expected case changed. Writes nothing."""
    change = change or {}

    class Varied(design_base.Book):
        def _add(self, key, value, *rest):
            if key in change and self.scenario == "expected":
                value = change[key]
            return super()._add(key, value, *rest)

    keep = design_all.Book
    design_all.Book = Varied
    try:
        return {k: r["value"] for k, r in design_all.collect().items()}
    finally:
        design_all.Book = keep


def moved(change, part=1e-3):
    """Names of the published values that differ by more than 1 in 1000 after the change (a lost or new name counts)."""
    old, new = published(), published(change)

    def far(a, b):
        if isinstance(a, list):
            return len(a) != len(b) or any(far(x, y) for x, y in zip(a, b))
        return a != b if isinstance(a, str) else abs(a - b) > part * max(abs(a), abs(b))
    return {k for k in old if k not in new or far(old[k], new[k])} | (set(new) - set(old))


def reader_list():
    """{name of a design value: folders that read it}, from the list that appC_rebuild.py wrote."""
    out = {}
    with open(os.path.join(HERE, "expected", "j_all_readers.txt"), encoding="utf-8") as fh:
        text = re.sub(r"\n +", " ", fh.read())
    for line in text.splitlines():
        if line.startswith("design "):
            key, who = line[7:].split(":")
            out[key] = who.split()
    return out


def makers():
    """Folders with a program that runs a part of the design itself (imports design_* or ch45_model): a change
    reaches them without read(), so the list of readers does not show them."""
    return {p.folder for p in programs() if p.folder != "design" and not p.test
            and any(re.match(r"design_|ch45_model$", m) for m in p.imports)}


def users(name):
    """Folders whose programs name the value `name`, in read() or in any other way."""
    return sorted({p.folder for p in programs() if p.folder != "design" and not p.test and re.search(rf"\b{name}\b", p.text)})


def must_run(names):
    """Folders that read at least one of the values `names`, or run the design themselves."""
    table = reader_list()
    return sorted(set().union(makers(), *(table.get(k, []) for k in names)))


def chapters(folders):
    return [f for f in folders if f.startswith("ch")]


def ask(name, value):
    """Print the design with one other input, and what must run again; writes nothing."""
    base, new = M.run(), M.run(change={name: value})
    print(f"{'value':28s}{'before':>10s}{'after':>10s}")
    for k in KEYS:
        print(f"{k:28s}{base[k]:10.2f}{new[k]:10.2f}")
    hit = moved({name: value})
    print(f"\npublished values that change by more than 0.1 %: {len(hit)}\nrun again: " + " ".join(must_run(hit)))


def revised():
    """The same question for the revised design: hand calculation with the values of revised_steam."""
    d = lambda k: read("design", k)                                                        # noqa: E731
    r = lambda k: read("revised_steam", k)                                                 # noqa: E731
    hours = d("sterilizer_day_end") - d("sterilizer_day_start") - d("daily_test_time")
    per_day = 60 * hours * d("sterilizer_time_efficiency") / r("sterilizer_occupied_time")
    most = 60 * hours / r("start_interval")
    old, new = (math.ceil(by_hand(u) / d("units_per_cycle")) for u in (2.5, 3.0))
    s, c_b = r("steam_design_day"), r("generator_water_tds_limit")
    x = r("blowdown_design_day") / s
    return [f"revised design: occupied {r('sterilizer_occupied_time')} min, one machine {per_day:.2f} loads a day",
            f"  {old}/{per_day:.2f} = {old / per_day:.2f} -> {math.ceil(old / per_day)}, "
            f"{new}/{per_day:.2f} = {new / per_day:.2f} -> {math.ceil(new / per_day)}; published {r('sterilizers_working_design_day')}",
            f"  starts: {most:.1f} a day at {r('start_interval'):.0f} min, {most * d('sterilizer_time_efficiency'):.1f} if 15 % is lost",
            f"  steam {s:.1f} kg/d, limit {c_b:.0f}, feed {x * c_b / (1 + x):.2f} mg/L, blowdown {r('blowdown_design_day'):.1f} kg/d"]


def main():
    # [start: change]
    base = M.run()                                   # Herat, as published
    more = M.run(change={"units_per_case": 3.0})     # one input changed
    rows = [(k, base[k], more[k]) for k in KEYS]
    # [end: change]
    out = [f"{'value':28s}{'2.5':>10s}{'3.0':>10s}{'ratio':>8s}"]
    out += [f"{k:28s}{a:10.2f}{b:10.2f}{b / a:8.3f}" for k, a, b in rows]
    out += ["", f"by hand, units of the design day: {by_hand(2.5):.1f} and {by_hand(3.0):.1f}",
            f"cycles: {by_hand(2.5) / read('design', 'units_per_cycle'):.2f}, {by_hand(3.0) / read('design', 'units_per_cycle'):.2f} loads of {read('design', 'units_per_cycle')} units",
            f"machines: 54/{read('design', 'cycles_per_sterilizer_day')} = {54 / read('design', 'cycles_per_sterilizer_day'):.2f}, "
            f"63/{read('design', 'cycles_per_sterilizer_day')} = {63 / read('design', 'cycles_per_sterilizer_day'):.2f}"]
    d = lambda k: read("design", k)                                                        # noqa: E731
    hours = d("sterilizer_day_end") - d("sterilizer_day_start") - d("daily_test_time")
    full = 60 * hours / d("sterilizer_occupied_time")
    out += [f"one machine: 60 x {hours} x {d('sterilizer_time_efficiency')} / {d('sterilizer_occupied_time')} = "
            f"{full * d('sterilizer_time_efficiency'):.2f} loads a day",
            f"  without lost time {full:.2f}, 63/{full:.2f} = {63 / full:.2f}"]
    loads = math.floor(4 * d("cycles_per_sterilizer_day"))
    room = loads * d("units_per_cycle")
    edge = (room / (by_hand(1) / (d("cases_per_day") + d("units_wards_per_day") + d("other_units_per_day")))
            - d("units_wards_per_day") - d("other_units_per_day")) / d("cases_per_day")
    out += [f"limit of four machines: {loads} loads = {room:.1f} units: {edge:.3f} units per operation"]
    out += [f"generator: 1.2 x {b_ / 1.0:.1f} / 2 = {1.2 * b_ / 2:.1f} kg/h, rounded up to 10" for b_ in (base["steam_peak_quarter_hour"], more["steam_peak_quarter_hour"])]
    hit = moved({"units_per_case": 3.0})
    out += ["", f"published values that change by more than 0.1 %: {len(hit)} of {len(published())}",
            f"  chapters that use the input itself: {len(chapters(users('units_per_case')))}",
            f"  chapters that read a changed value or run the design: {len(chapters(must_run(hit)))}"]
    out += [""] + revised()
    write_output(__file__, "h_change", out)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        ask(sys.argv[1], float(sys.argv[2]))
    else:
        main()
