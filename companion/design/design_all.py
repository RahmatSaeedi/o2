"""Run the whole design and publish it: Herat, its low and high demand, then Kabul.

    python companion/design/design_all.py

No suffix = Herat, expected. _low / _high = Herat with every demand input at its low or high
value and equipment sized again. _kabul = the Herat equipment moved to Kabul.
"""
import os

from design_base import Book, HERE, tidy
import design_cycle
import design_fleet
import design_service
import design_site
import design_steam
import design_vessel
import design_water
import design_workload
import steam
from bookdata import publish

BANDS = """elective_cases_per_room units_per_case units_per_day units_design_day load_steel_per_unit steam_per_cycle
cycles_design_day sterilizers_duty sterilizers_total steam_peak_quarter_hour generator_capacity steam_design_day
dialysis_stations dialysis_water_design_day permeate_design_day first_pass_permeate_flow first_pass_elements permeate_tank_volume
raw_water_design_day electric_energy_design_day""".split()


def design(site="herat", scenario="expected", fixed=None):
    b = Book(site, scenario)
    design_site.site(b)
    design_workload.workload(b)
    design_workload.dialysis(b)
    t = b.assume("exposure_temperature", 134.0, "C", "temperature of the sterilizing phase", "usual cycle for wrapped instruments", 19)
    p = b.compute("exposure_pressure", steam.p_sat(t), "kPa abs", "saturation pressure at 134 C", "steam tables", 19)
    b.compute("exposure_pressure_gauge", p - b["atmospheric_pressure"], "kPa gauge", "what a gauge shows at 134 C at the site",
              "saturation pressure - atmospheric pressure", 19)
    design_vessel.vessel(b)
    design_cycle.cycle(b)
    flow = design_fleet.fleet(b)
    design_vessel.fatigue(b)
    b.minutes = flow
    design_water.needs(b)
    common = dict(b.rows)
    tds, b.second_concentrate = 10.0, 50.0
    for _ in range(30):                          # permeate salinity <-> blowdown
        b.rows = dict(common)
        hourly = design_steam.generation(b, flow, tds)
        make = b["makeup_water_design_day"] / 1000
        shares = [q / sum(hourly) * make for q in hourly]
        new = design_water.membranes(b, shares, fixed)
        steady = abs(new - tds) < 1e-5
        tds = new
        if steady:
            break
    else:
        raise ValueError("the salt balance did not settle")
    design_water.tank_and_pretreatment(b, fixed)
    design_service.service(b)
    return b


def changed(new, old):
    """More than 1 percent apart (lists: any item)."""
    if isinstance(new, list):
        return any(changed(x, y) for x, y in zip(new, old))
    if isinstance(new, str):
        return new != old
    return abs(new - old) > 0.01 * abs(old)


def collect():
    base = design()
    rows = {k: dict(r) for k, r in base.rows.items()}
    for name in ("low", "high"):
        other = design(scenario=name)
        for k in BANDS:
            r = dict(other.rows[k])
            r["note"] += f" ({name} demand case)"
            rows[f"{k}_{name}"] = r
    kabul = design("kabul", fixed=base)
    for k, r in kabul.rows.items():
        if changed(r["value"], base[k]):
            r = dict(r)
            r["note"] += " (Kabul)"
            rows[k + "_kabul"] = r
    for r in rows.values():
        r["value"] = tidy(r["value"])
    return rows


def show(v):
    if isinstance(v, list):
        text = ", ".join(show(x) for x in v)
        return text if len(v) <= 6 else f"list of {len(v)}: " + ", ".join(show(x) for x in v[:24]) + (" ..." if len(v) > 24 else "")
    return f"{v:g}" if isinstance(v, float) and abs(v) < 1e5 else str(v)


def readme(rows):
    with open(os.path.join(HERE, "notes.txt"), encoding="utf-8") as fh:
        head = fh.read()
    out = [head]
    for ch in sorted({r["owner"] for r in rows.values()}):
        out += ["", f"## Owner: chapter {ch}", "",
                "| key | value | unit | meaning | formula in words | owner chapter | tag |", "|---|---|---|---|---|---|---|"]
        for k, r in rows.items():
            if r["owner"] == ch:
                cells = [f"`{k}`", show(r["value"]), r["unit"], r["note"], r["formula"], str(ch), r["tag"]]
                out.append("| " + " | ".join(x.replace("|", "/") for x in cells) + " |")
    with open(os.path.join(HERE, "README.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n")


def main():
    rows = collect()
    publish("design", {k: {f: r[f] for f in ("value", "unit", "note", "tag", "source", "retrieved")} for k, r in rows.items()})
    if os.path.exists(os.path.join(HERE, "notes.txt")):
        readme(rows)
    return rows


if __name__ == "__main__":
    for key, row in main().items():
        print(f"{key:48s} {show(row['value'])[:60]:60s} {row['unit']}")
