"""Appendix I: one measured silica value followed through the design, and the ratio r that says which
unknown must be measured first.

Run:  python companion/appI/appI_first.py
Out:  expected/a_silica.txt, b_first.txt, c_precision.txt, diagrams/data/appI-first.csv
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(ROOT, "companion"), os.path.join(ROOT, "companion", "revised_steam"),
                os.path.join(ROOT, "companion", "revised_water")]
from scipy.stats import t as student  # noqa: E402
from bookdata import read, write_output  # noqa: E402
import revised_water as W  # noqa: E402
from ch14.ch14_film import beta_film  # noqa: E402


def D(name):
    return read("design", name)


def RW(name):
    return read("revised_water", name)


def solubility(t):
    """mg/L of silica in saturated water at t degrees Celsius (@eq-ch28-silica)."""
    return 10 ** (4.52 - 731 / (t + 273.15))


def y_max(c, t, beta):
    """Highest recovery of @eq-ch28-ymax."""
    return 1 - beta * c / solubility(t)


def c_star(y, t, beta):
    """The same equation solved for the silica of the feed."""
    return (1 - y) * solubility(t) / beta


def wall_ratio(c, y, returned, permeate=1.2):
    """(film factor, silica at the wall / solubility): the film model of the revised design with silica c."""
    beta, wall, sat = W.silica_at_wall("", returned, permeate, y)
    return beta, wall * c / D("raw_silica") / sat


def last_element(y, permeate=1.2):
    """(flux, mass transfer coefficient, factor beta) of the last element in winter; flux and k in L/(m2 h)."""
    e = W.line_of_nine("", permeate, y)["run"][-1][1]
    beta, more = beta_film((e["q"] + e["qc"]) / 2 * 37 / W.M.AREA, e["j"], D("raw_water_temperature_winter"))
    return e["j"], more["k"], beta


def film_c_star(y, returned):
    """Feed silica at which the wall reaches the solubility; the ratio is proportional to the silica."""
    return 22 / wall_ratio(22, y, returned)[1]


def ratio_at_temperature(t, y=0.65, c=22):
    """(beta, wall ratio) with factor AND solubility at t; second pass on, flows of the winter point."""
    beta = W.film_factor(W.line_of_nine("", 1.2, y)["run"][-1][1], t)
    return beta, beta * c * (1 - W.second_concentrate() / (1.2 / y)) / (1 - y) / solubility(t)


def film_t_star(y=0.65, c=22):
    """Water temperature at which the wall reaches the solubility (bisection)."""
    lo, hi = 0.1, 20.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if ratio_at_temperature(mid, y, c)[1] > 1 else (lo, mid)
    return hi


def recovery_at_saturation(c, returned):
    lo, hi = 0.50, 0.75
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (lo, mid) if wall_ratio(c, mid, returned)[1] > 1 else (mid, hi)
    return lo


def ratio_with_passage(c, y, permeate=1.2, rejection=0.98):
    """Wall ratio when the first pass rejects 98 percent of the silica (A-154) and the second pass returns the rest."""
    beta, share = last_element(y, permeate)[2], W.second_concentrate() / (permeate / y)
    concentrate_factor = 1 / (1 - D("second_pass_recovery"))
    feed = c * (1 - share)
    for _ in range(50):
        conc = feed / (1 - y)
        permeate_c = (1 - rejection) * (feed + conc) / 2
        conc = (feed - y * permeate_c) / (1 - y)
        feed = c * (1 - share) + share * permeate_c * concentrate_factor
    return beta * conc / solubility(D("raw_water_temperature_winter")), permeate_c * concentrate_factor


def kabul_ratio(c, y, returned, permeate):
    wall, sat = W.silica_at_wall("_kabul", returned, permeate, y)[1:]
    return wall * c / D("raw_silica_kabul") / sat


def contact(volume_l, permeate, y):
    """Minutes of empty-bed contact; all of the feed passes the carbon (second pass off)."""
    return volume_l / 1000 / (permeate / y) * 60


def largest_u(limit, mean):
    """Largest standard uncertainty that still lets the mean pass a limit from below, risk 5 percent."""
    return (limit - mean) / 1.645


def samples(s, u_lab, u_max):
    """Samples needed when u^2 = u_lab^2 + s^2/n must not exceed u_max^2; None when the laboratory alone is too coarse."""
    room = u_max ** 2 - u_lab ** 2
    return None if room <= 0 else math.ceil(s ** 2 / room - 1e-9)


def samples_unknown_scatter(s, u_lab, distance):
    """Samples when s comes from the same samples: Student's factor on that share only (approximate)."""
    for n in range(2, 1000):
        if (1.645 * u_lab) ** 2 + (student.ppf(0.95, n - 1) * s) ** 2 / n <= distance ** 2:
            return n
    return None


def ratio(x0, x_star, x_bad):
    return (x_star - x0) / (x_bad - x0)


def silica():
    t, beta = D("raw_water_temperature_winter"), D("design_polarisation_factor")
    qp, carbon, aim = D("first_pass_permeate_flow"), RW("carbon_volume_total"), D("carbon_contact_time")
    lines = [f"solubility at {t:g} C                {solubility(t):8.2f} mg/L",
             f"first design, factor {beta:g}",
             f"  Y_max with 22 mg/L                {y_max(22, t, beta):8.4f}",
             f"  Y_max with 26 mg/L                {y_max(26, t, beta):8.4f}",
             f"  threshold for recovery 0.70       {c_star(0.70, t, beta):8.2f} mg/L",
             "", "film model: silica at the wall / solubility, permeate 1.2 m3/h",
             "  c   second pass  recovery  beta   ratio  feed  contact 340 L"]
    for c in (22, 26):
        for on in (True, False):
            for y in (0.70, 0.65, 0.60, 0.55, 0.50):
                b, r = wall_ratio(c, y, on)
                tail = "" if on else f"  {contact(carbon, qp, y):6.2f} min"
                lines.append(f"  {c}  {'on ' if on else 'off'}          {y:.2f}    {b:.3f}  {r:.3f}  {qp / y:.3f}{tail}")
    y, feed = 0.55, qp / 0.55
    reduced = carbon / 1000 * 60 / aim * y
    lines += ["", f"26 mg/L, second pass off, recovery {y}:",
              f"  feed                              {feed:8.3f} m3/h",
              f"  carbon for {aim:g} min                 {feed * aim / 60 * 1000:8.1f} L",
              f"  permeate that {carbon:g} L allows       {reduced:8.3f} m3/h",
              f"  wall ratio at that flow           {wall_ratio(26, y, False, reduced)[1]:8.3f}"]
    for y in (0.70, 0.65, 0.60, 0.55):
        lines.append(f"  recovery {y:.2f}: feed {qp / y:.3f}, drain {qp * (1 / y - 1):.3f} m3/h")
    lines += ["", "last element: flux and k in L/(m2 h), beta = exp(flux/k), channel in m3/h"]
    for y in (0.70, 0.65, 0.60, 0.55):
        j, k, b = last_element(y)
        lines.append(f"  recovery {y:.2f}: {j:.2f}  {k:.2f}  {b:.3f}   channel "
                     f"{sum(W.line_of_nine('', 1.2, y)['run'][-1][1][x] for x in ('q', 'qc')) / 2:.3f}")
    lines += ["", "recovery and drain at which the wall reaches the solubility"]
    for c in (22, 26):
        for on in (True, False):
            y = recovery_at_saturation(c, on)
            lines.append(f"  {c} mg/L, second pass {'on ' if on else 'off'}: {y:.3f}, drain {qp * (1 / y - 1):.3f} m3/h")
    lines += ["", "largest standard uncertainty of the 26 mg/L (limit: wall ratio 1)"]
    for y, on in ((0.60, True), (0.55, False)):
        lim = film_c_star(y, on)
        lines.append(f"  recovery {y}, 2nd pass {'on' if on else 'off'}: limit {lim:.2f}, u <= {largest_u(lim, 26):.2f}")
    r98, back = ratio_with_passage(26, 0.60)
    lines += ["", f"26 mg/L, 0.60, silica rejection 0.98: ratio {r98:.3f}, returned {back:.1f} mg/L"]
    write_output(__file__, "a_silica", lines)


def first_rows():
    """(key, unit, value of the book, threshold, unfavourable end of the band, what changes), Herat."""
    y = RW("first_winter_recovery")
    t = D("raw_water_temperature_winter")
    loads, units, per_load = D("cycles_design_day"), D("units_design_day"), D("units_per_cycle")
    surgery = D("units_surgery_per_day") / D("units_per_day") * units
    soft, regen = RW("softened_water_design_day"), RW("softener_regenerations_design_day")
    spare = soft / regen - soft                                   # m3/d until one regeneration a day
    pump_min = read("revised_steam", "vacuum_pump_time_per_cycle") * loads
    flow1 = D("dialysis_station_flow_total") / D("dialysis_stations")
    return [
        ("units_per_case", "units", D("units_per_case"),
         D("units_per_case") * (1 + (loads * per_load - units) / surgery), D("units_per_case_high"), "loads"),
        ("load_fill_fraction", "", D("load_fill_fraction"), units / (loads * D("chamber_units")), 0.75, "loads"),
        ("dialysis_stations", "stations", D("dialysis_stations"),
         (D("second_pass_permeate_flow") - D("dialysis_loop_return_flow")) / flow1, D("dialysis_stations_high"), "second pass"),
        ("raw_silica", "mg/L", D("raw_silica"), film_c_star(y, True), 34, "recovery"),
        ("raw_hardness", "mg/L", D("raw_hardness"), D("raw_hardness") / regen, 1.3 * D("raw_hardness"), "resin"),
        ("raw_water_temperature_winter", "C", t, film_t_star(y), 6, "recovery"),
        ("vacuum_pump_fresh_water", "L/min", D("vacuum_pump_fresh_water"),
         D("vacuum_pump_fresh_water") + spare * 1000 / pump_min, 8, "resin"),
        ("washer_soft_water_per_unit", "L/unit", D("washer_soft_water_per_unit"),
         D("washer_soft_water_per_unit") + spare * 1000 / units, 35, "resin"),
    ]


def first():
    rows = sorted(first_rows(), key=lambda r: ratio(r[2], r[3], r[4]))
    lines = [f"{'input':30s}{'book':>8s}{'threshold':>11s}{'band end':>10s}{'r':>8s}"]
    csv = ["i,r"]
    for i, (key, _, x0, xs, bad, _) in enumerate(rows, 1):
        lines.append(f"{key:30s}{x0:8.4g}{xs:11.4f}{bad:10.4g}{ratio(x0, xs, bad):8.3f}")
        csv.append(f"{i},{ratio(x0, xs, bad):.4f}")
    lines += ["", "band ends: ledger A-120 (assumed);",
              "units and stations: high case of the design",
              f"loads allowed on the design day    {D('cycles_design_day')}",
              f"softened water, revised            {RW('softened_water_design_day'):.2f} m3/d",
              f"regenerations, revised             {RW('softener_regenerations_design_day'):.3f} 1/d"]
    path, new = os.path.join(ROOT, "diagrams", "data", "appI-first.csv"), "\n".join(csv) + "\n"
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != new:      # an equal file keeps its date
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(new)
    write_output(__file__, "b_first", lines)


def precision():
    t, beta = D("raw_water_temperature_winter"), D("design_polarisation_factor")
    limit = film_c_star(0.65, True)
    lines = [f"first design, factor {beta:g}, recovery 0.70: threshold {c_star(0.70, t, beta):.2f} mg/L (not used)",
             f"revised model, recovery 0.65, second pass on:  limit {limit:.2f} mg/L",
             f"               recovery 0.60, second pass off: limit {film_c_star(0.60, False):.2f} mg/L"]
    for mean in (22, 21, 23):
        lines.append(f"mean {mean}: largest u = ({limit:.2f} - {mean})/1.645 = {largest_u(limit, mean):.3f} mg/L")
    lines.append(f"mean 26 with u = 0.8 and 2.0: upper bounds {26 + 1.645 * 0.8:.2f} and {26 + 1.645 * 2.0:.2f} mg/L")
    own = film_c_star(0.60, True)
    for mean in (26, 27.5):
        lines.append(f"recovery 0.60, second pass on, limit {own:.2f}: mean {mean}, largest u {largest_u(own, mean):.2f}")
    lines.append(f"mean 26, scatter 3.0, laboratory 0.6: samples {samples(3.0, 0.6, largest_u(own, 26))}; "
                 f"s from these samples: {samples_unknown_scatter(3.0, 0.6, own - 26)}")
    for mean, s, lab in ((22, 4.0, 0.6), (22, 4.0, 1.8), (21, 4.0, 1.8)):
        u = largest_u(limit, mean)
        lines.append(f"mean {mean}, scatter {s}, laboratory {lab}: samples {samples(s, lab, u)}; "
                     f"s from these samples: {samples_unknown_scatter(s, lab, limit - mean)}")
    lines += ["", "exercise: hardness, mean 285, limit 298.8, scatter 12, laboratory 5 mg/L",
              f"largest u {largest_u(298.8, 285):.2f}; samples {samples(12, 5, largest_u(298.8, 285))}, "
              f"s from these samples: {samples_unknown_scatter(12, 5, 13.8)}",
              "", "example: Kabul silica 24 instead of 28, 8 C, first-design factor",
              f"solubility {solubility(8):.2f}; Y_max(28) {y_max(28, 8, beta):.4f}; Y_max(24) {y_max(24, 8, beta):.4f}",
              f"threshold for 0.60: {c_star(0.60, 8, beta):.2f}; for 0.65: {c_star(0.65, 8, beta):.2f} mg/L",
              *(f"film model, 24 mg/L, recovery {y}, second pass {'on' if on else 'off'}, permeate {q}: "
                f"{kabul_ratio(24, y, on, q):.3f}" for y, on, q in ((0.60, True, 1.2), (0.60, False, 1.0), (0.55, False, 1.0))),
              "", "exercise: Herat, silica 22, coldest water 8 C",
              f"solubility at 8 C {solubility(8):.2f} mg/L",
              *(f"recovery {y}: beta {b:.3f}, ratio {q:.3f}, threshold {22 / q:.2f} mg/L"
                for y in (0.65, 0.60) for b, q in [ratio_at_temperature(8, y)]),
              f"recovery 0.65: ratio 1 at {film_t_star():.2f} C, beta there {ratio_at_temperature(film_t_star())[0]:.3f}",
              "", "exercise: units per operation 2.7 instead of 2.5",
              f"units of the design day {(66 * 2.7 + 34 + 20) / 219 * D('units_design_day'):.1f}; "
              f"loads {(66 * 2.7 + 34 + 20) / 219 * D('units_design_day') / 6.8:.2f}"]
    write_output(__file__, "c_precision", lines)


if __name__ == "__main__":
    silica()
    first()
    precision()
