"""Run the project design again with some inputs changed. Nothing in companion/design is edited.

    b = run()                                       # Herat, equal to the published numbers
    b = run(change={"units_per_case": 3.0})         # one input changed, equipment sized again
    b = run(site="kabul", fixed=run())              # Herat equipment moved to Kabul
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve()
for p in (HERE.parents[1], HERE.parents[1] / "design"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import design_all                                            # noqa: E402
import design_base                                           # noqa: E402
import design_site                                           # noqa: E402

DEMAND = ("elective_cases_per_room", "units_per_case", "workload_growth_rate", "peak_day_factor",
          "emergency_cases_per_day", "load_steel_per_unit", "final_rinse_per_unit",
          "dialysis_stations", "dialysis_shifts_design")
SITE = ("raw_water_temperature_winter", "raw_water_temperature_summer")


def run(site="herat", change=None, water=None, elevation=None, fixed=None):
    """`water`: name of the other city, or a dictionary of ions, used in place of the site's water."""
    change = dict(change or {})
    used = set()

    class Varied(design_base.Book):
        def _add(self, key, value, *rest):
            if key in change:
                value = change[key]
                used.add(key)
            if key == "site_elevation" and elevation is not None:
                value = elevation
            return super()._add(key, value, *rest)

    keep, own = design_all.Book, design_site.WATER[site]
    design_all.Book = Varied
    if water is not None:
        design_site.WATER[site] = dict(design_site.WATER[water] if isinstance(water, str) else water)
    try:
        book = design_all.design(site, fixed=fixed)
    finally:
        design_all.Book, design_site.WATER[site] = keep, own
    if used != set(change):
        raise KeyError(f"not an input of the design: {set(change) - used}")
    return book


def harder(factor, site="herat"):
    """The same water with calcium and magnesium times `factor`; bicarbonate keeps the charges balanced."""
    w = dict(design_site.WATER[site])
    before = 2 * (w["calcium"] / 40.078 + w["magnesium"] / 24.305)
    w["calcium"], w["magnesium"] = w["calcium"] * factor, w["magnesium"] * factor
    w["bicarbonate"] += (factor - 1) * before * 61.017
    return w


def fold(lines, width=78):
    """Program output for the printed page: long lines continue, indented, on the next line."""
    import textwrap
    out = []
    for s in lines:
        out += textwrap.wrap(s, width, subsequent_indent="      ", drop_whitespace=True, replace_whitespace=False,
                             initial_indent=s[:len(s) - len(s.lstrip())]) if len(s) > width else [s]
    return out
