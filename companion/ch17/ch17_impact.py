"""Chapter 17: which design values move when one site value changes.

The complete project calculation (companion/design) is repeated with ONE input replaced and
every piece of equipment sized again. Nothing in companion/design is changed.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
for folder in ("design", "", "ch17"):
    sys.path.insert(0, str(HERE.parent / folder))
import design_all                                            # noqa: E402
import design_base                                           # noqa: E402
import design_site                                           # noqa: E402
from bookdata import write_output                            # noqa: E402

WATCH = {"exposure_pressure_gauge": "gauge at 134 C", "vacuum_pump_capacity_needed": "vacuum pump",
         "sterilizers_duty": "sterilizers duty", "generator_capacity": "one generator",
         "permeate_design_day": "permeate", "first_pass_recovery": "recovery",
         "first_pass_feed_pressure_winter": "feed pressure", "permeate_tank_volume": "permeate tank",
         "softener_resin_volume": "resin", "softener_salt_design_day": "salt",
         "first_pass_concentrate_design_day": "concentrate", "raw_water_design_day": "raw water"}
CASES = [("elevation 920 -> 977 m", {"site_elevation": 977.0}, 1),
         ("silica 22 -> 32 mg/L", {"raw_silica": 32.0}, 1),
         ("winter water 10 -> 5 C", {"raw_water_temperature_winter": 5.0}, 1),
         ("Ca and Mg +50 %", {}, 1.5),
         ("stations 24 -> 30", {"dialysis_stations": 30}, 1),
         ("units per case 2.5 -> 3", {"units_per_case": 3.0}, 1)]


def run(change=None, hard=1.0):
    change = change or {}
    old_a, old_d, old_w = design_base.Book.assume, design_base.Book.document, dict(design_site.WATER["herat"])

    def assume(self, key, value, *rest):
        return old_a(self, key, change.get(key, value), *rest)

    def document(self, key, value, *rest):
        return old_d(self, key, change.get(key, value), *rest)

    try:
        design_base.Book.assume, design_base.Book.document = assume, document
        w = design_site.WATER["herat"]
        extra = sum(2 * w[i] * (hard - 1) / design_site.IONS[i][0] for i in ("calcium", "magnesium"))
        for i in ("calcium", "magnesium"):
            w[i] = w[i] * hard
        w["bicarbonate"] = w["bicarbonate"] + extra * 61.017        # charges stay balanced
        b = design_all.design()
        return {k: b[k] for k in WATCH}
    finally:
        design_base.Book.assume, design_base.Book.document = old_a, old_d
        design_site.WATER["herat"].clear()
        design_site.WATER["herat"].update(old_w)


def table():
    return run(), [(name, run(c, h)) for name, c, h in CASES]


def lines():
    base, rows = table()
    out = [f"{WATCH[k]:18s} {v:.5g}" for k, v in base.items()]
    for name, r in rows:
        moved = {k: r[k] for k in WATCH if abs(r[k] - base[k]) > 0.01 * abs(base[k])}
        out.append(f"{name}: {len(moved)} of {len(WATCH)} change")
        out += [f"    {WATCH[k]:18s} {base[k]:.5g} -> {v:.5g} ({100 * (v / base[k] - 1):+.0f} %)" for k, v in moved.items()]
    return out


if __name__ == "__main__":
    write_output(__file__, "ch17_impact", lines())
