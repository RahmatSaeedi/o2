"""Chapter 19: tests of the assumed inputs and comparison with published consumption.

    python companion/ch19/ch19_checks.py
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ch19_cycle import D, cycle, jacket, saturated, wet, write_output          # noqa: E402
from ch19_profile import series, moving_mean, utilities                          # noqa: E402

CW = 4.2                                        # kJ/(kg K), liquid water between 46 and 134 C
from bookdata import constant                                                    # noqa: E402
from steam import liquid, vapour                                                 # noqa: E402


def door_share(seconds, film=None, thick=None, n=60):
    """Share of the temperature gap closed by the mean of a steel plate heated on one face (explicit steps)."""
    k, rho, cp = constant("stainless_304_conductivity"), D("steel_density"), D("steel_heat_capacity") * 1000
    thick = (thick or D("door_thickness_nominal")) / 1000
    a, dx = k / rho / cp, thick / n
    dt = 0.2 * dx * dx / a
    if film:
        dt = min(dt, 0.2 * rho * cp * dx / (2 * k / dx))
    steps = math.ceil(seconds / dt)
    dt, t = seconds / steps, [0.0] * n
    face = 1 / (dx / 2 / k + (1 / film if film else 0))            # half a cell plus the film
    for _ in range(steps):
        q = [face * (1 - t[0])] + [k * (t[i] - t[i + 1]) / dx for i in range(n - 1)] + [0.0]
        t = [t[i] + (q[i] - q[i + 1]) * dt / (rho * cp * dx) for i in range(n)]
    return sum(t) / n


def door_series(seconds, thick=None, terms=60):
    """The same with a perfect contact, from the Fourier series: second route."""
    k, rho, cp = constant("stainless_304_conductivity"), D("steel_density"), D("steel_heat_capacity") * 1000
    thick = (thick or D("door_thickness_nominal")) / 1000
    fo = k / rho / cp * seconds / thick ** 2
    return 1 - sum(8 / ((2 * i + 1) * math.pi) ** 2 * math.exp(-((2 * i + 1) * math.pi / 2) ** 2 * fo) for i in range(terms))


def door_share_pulse(film=None, n=40, seconds=90.0):
    """Door share when the pressure rises evenly from 10 to 150 kPa: no heat while the steam is colder than the door."""
    k, rho, cp = constant("stainless_304_conductivity"), D("steel_density"), D("steel_heat_capacity") * 1000
    dx = D("door_thickness_nominal") / 1000 / n
    steps = math.ceil(seconds / (0.1 * dx * dx * rho * cp / k))
    dt, start, low, high = seconds / steps, D("door_start_temperature"), D("pulse_low_pressure"), D("pulse_high_pressure")
    face, t = 1 / (dx / 2 / k + (1 / film if film else 0)), [start] * n
    for i in range(steps):
        ts = saturated(p=low + (high - low) * (i + .5) / steps).t
        q = [max(0.0, face * (ts - t[0]))] + [k * (t[m] - t[m + 1]) / dx for m in range(n - 1)] + [0.0]
        t = [t[m] + (q[m] - q[m + 1]) * dt / (rho * cp * dx) for m in range(n)]
    return (sum(t) / n - start) / (saturated(p=high).t - start)


def door_after_cycle(film, open_minutes=10):
    """Mean door temperature (C) when the next cycle starts: retained water boils, 20 min drying, then the door is open."""
    c = cycle()
    t = D("exposure_temperature")
    t -= D("retained_condensate_fraction") * c["rows"][-1]["cond"] * saturated(t=t).hfg / (c["c_load"] + c["c_door"])
    boiled, area, out, room = t, jacket()["area"], D("door_loss_coefficient"), D("room_temperature")
    for h, minutes in ((out, D("drying_time")), (out + film, open_minutes)):
        t = room + (t - room) * math.exp(-h * area * minutes * 60 / (c["c_door"] * 1000))
    return boiled, t


def dried(heat_capacity, water, p_low, t_exp=None, n=2000):
    """Water (kg) evaporated by an object (kJ/K) and by the water on it while both cool. Stops when no water is left."""
    t_exp = t_exp or D("exposure_temperature")
    dt, left = (t_exp - saturated(p=p_low).t) / n, water
    for i in range(n):
        left -= (heat_capacity + left * CW) * dt / saturated(t=t_exp - (i + .5) * dt).hfg
    return water - left


def ratio(p_low, t_exp=None, t0=None):
    """Evaporated / condensed for one object that keeps its water, the heat of the water included. Mass cancels."""
    condensed = dryable(p_low, t_exp, t0)[2]                              # kg per kJ/K
    return dried(1.0, condensed, p_low, t_exp) / condensed


def ratio_formula(p_low, t_exp=None, t0=None):
    """The same with one mean latent heat, as printed in the lesson."""
    t_exp, t0 = t_exp or D("exposure_temperature"), t0 or D("room_temperature")
    e, c, t_low = dryable(p_low, t_exp, t0)[1:]
    mean = (t_exp - t_low) / e
    return (1 + 1 / (c * CW)) * (1 - math.exp(-CW * (t_exp - t_low) / mean))


def dryable(p_low, t_exp=None, t0=None):
    """The heat of the metal alone: ratio, water evaporated and water condensed (kg per kJ/K), boiling temperature."""
    t_exp, t0 = t_exp or D("exposure_temperature"), t0 or D("room_temperature")
    s = saturated(t=t_exp)
    t_low = saturated(p=p_low).t
    h_in = wet(D("sterilizer_supply_pressure"), D("supply_dryness")).h
    condensed = (t_exp - t0) / (h_in - s.hf)
    n, evaporated = 400, 0.0
    for i in range(n):
        evaporated += (t_exp - t_low) / n / saturated(t=t_low + (i + .5) * (t_exp - t_low) / n).hfg
    return evaporated / condensed, evaporated, condensed, t_low


def entropy_h(p, s):
    q = saturated(p=p)
    x = (s - q.sf) / (q.sg - q.sf)
    return q.hf + x * (q.hg - q.hf), q.vf + x * (q.vg - q.vf)


def critical_flow(p1, chi):
    """Largest flow per area (kg/(m2 s)) through a perfect nozzle, and the pressure ratio at the throat."""
    w = wet(p1, chi)
    best = (0, 0)
    for i in range(400, 1000):
        r = i / 1000
        h2, v2 = entropy_h(r * p1, w.s)
        best = max(best, (math.sqrt(2000 * (w.h - h2)) / v2, r))
    return best


def flow_through(area, p1, p2, chi):
    w = wet(p1, chi)
    g, r = critical_flow(p1, chi)
    if p2 <= r * p1:
        return g * area
    h2, v2 = entropy_h(p2, w.s)
    return math.sqrt(2000 * (w.h - h2)) / v2 * area


def main():
    lines = ["DOOR: share of the gap closed by the mean temperature of a 30 mm plate"]
    k, a = constant("stainless_304_conductivity"), 0
    a = k / D("steel_density") / (D("steel_heat_capacity") * 1000)
    lines.append(f"k {k} W/(m K), a {a:.3e} m2/s, time 4L2/(pi2 a) {4 * .03 ** 2 / math.pi ** 2 / a:.1f} s")
    for sec in (90, 300):
        lines.append(f"  {sec} s: series {door_series(sec):.3f}, steps {door_share(sec):.3f}, with film 5000: "
                     f"{door_share(sec, 5000):.3f}, one term {1 - 8 / math.pi ** 2 * math.exp(-math.pi ** 2 / 4 * a * sec / .03 ** 2):.3f}")
    lines.append(f"  pressure rises evenly in the pulse: {door_share_pulse():.3f}, with film 5000: {door_share_pulse(5000):.3f}")
    lines.append("  door C: " + "; ".join(
        f"film {f}: boiled {door_after_cycle(f)[0]:.1f}, next start {door_after_cycle(f)[1]:.1f}" for f in (10, 25)))
    lines += ["", "DRYING: evaporated / condensed for one object that keeps its water"]
    for p in (3, 5, 10, 20):
        f, e, c, tl = dryable(p)
        lines.append(f"  {p:3d} kPa: t {tl:.1f} C, ratio {ratio(p):.3f} (formula {ratio_formula(p):.3f}; metal alone {f:.3f})")
    lines.append(f"  10 kPa, 121 C: {ratio(10, 121):.3f} ({ratio_formula(10, 121):.3f}); start 35 C: {ratio(10, None, 35):.3f} "
                 f"({ratio_formula(10, None, 35):.3f})")
    s = saturated(t=134)
    lines.append(f"  1 kg steel from 22 to 134 C: water {0.5 * dryable(10)[2] * 1000:.1f} g; dries {0.5 * dryable(10)[1] * 1000:.1f} g")
    f = cycle()["rows"][-1]
    lines.append(f"  mean hfg {(134 - dryable(10)[3]) / dryable(10)[1] / 1000 * 1000:.0f} kJ/kg; hfg(134) {s.hfg:.1f}")
    lines.append(f"  load can evaporate {cycle()['c_load'] * dryable(10)[1]:.2f} kg; retained after heating {0.2 * f['cond']:.2f} kg")
    lines += ["", "VALVE: perfect nozzle, 400 kPa, dryness 0.97"]
    g, r = critical_flow(400, .97)
    need = series()[round(12.6 / .1)] - jacket()["flow"]
    area = need / 3600 / g
    lines += [f"  largest flow {g:.1f} kg/(m2 s) at pressure ratio {r:.3f} ({r * 400:.0f} kPa)",
              f"  area for {need:.1f} kg/h: {area * 1e6:.1f} mm2, diameter {math.sqrt(4 * area / math.pi) * 1000:.1f} mm"]
    for m in [x["steam"] for x in cycle()["rows"]]:
        lines.append(f"  {m:.3f} kg at {need:.1f} kg/h: {m / need * 60:.2f} min")
    for p in (10, 150, 231, 270, 304):
        lines.append(f"  chamber {p} kPa: {flow_through(area, 400, p, .97) * 3600:.1f} kg/h")
    lines.append("  ratio, p2 kPa, h2 kJ/kg, v2 m3/kg, u m/s, u/v2 kg/(m2 s)")
    w = wet(400, .97)
    for r in (.9, .8, .7, .577, .45, .3):
        h2, v2 = entropy_h(r * 400, w.s)
        u = math.sqrt(2000 * (w.h - h2))
        lines.append(f"  {r:.3f} {r * 400:6.0f} {h2:8.1f} {v2:7.4f} {u:6.0f} {u / v2:6.0f}")
    lines += ["", "LIQUID at 121 C, pressure let down to the site atmosphere"]
    b = saturated(p=D("atmospheric_pressure"))
    lines.append(f"  boils at {b.t:.1f} C; share evaporated {(liquid(300, 121).h - b.hf) / b.hfg:.4f}")
    lines += ["", "FIRST HEATING IN THE MORNING"]
    hs = wet(400, .97).h - s.hf
    shell = D("chamber_shell_mass") + D("jacket_shell_mass")
    for name, m in (("shells", shell), ("doors", 2 * D("door_mass"))):
        lines.append(f"  {name}: {m:.0f} kg, {m * .5 * 112:.0f} kJ, {m * .5 * 112 / hs:.2f} kg steam")
    lines = [x for t in lines for x in ([t] if len(t) < 79 else [t[:t.rfind(" ", 0, 78)], "     " + t[t.rfind(" ", 0, 78):]])]
    write_output(__file__, "d_checks", lines)

    c, j = cycle(), jacket()
    v = 0.66 * 1.55 * 1.245
    big = cycle(volume=v, units=0, carriage=165)
    st = saturated(t=134)
    feed = 60.0
    q = lambda m: m * (saturated(p=400).hg - 4.186 * feed)                       # noqa: E731
    one = moving_mean(series(), 15)
    total = c["steam"] + j["flow"] * 56 / 60
    lines = ["COMPARISON WITH PUBLISHED NUMBERS",
             f"maker, 26 x 61 x 49 in: volume {v:.3f} m3, 32 kg/cycle, peak 115 kg/h, 844 L/cycle",
             f"  per m3: {32 / v:.1f} kg and {844 / v:.0f} L; this book {total / D('chamber_volume'):.1f} kg, "
             f"{utilities()['water'] / D('chamber_volume'):.0f} L",
             f"  this model with that volume, 165 kg steel, our doors: {big['steam']:.1f} kg in the chamber",
             f"  the same, doors from 60 C: {cycle(volume=v, units=0, carriage=165, td0=60)['steam']:.1f} kg",
             f"  mean flow of the maker, 60 min: 32 kg/h, peak/mean {115 / 32:.1f}",
             f"NHS: 125 kW for 15 min = {125 * 900 / 3600:.1f} kWh, steam {125 * 900 / q(1):.0f} kg; as a flow {125 * 3600 / q(1):.0f} kg/h",
             f"  this book: peak {143.07 * q(1) / 3600:.0f} kW, 15 min {one:.1f} kg/h = {one * q(1) / 3600:.0f} kW",
             f"  heat of the steam of one cycle {total * q(1) / 3600:.2f} kWh, with pump {total * q(1) / 3600 + 1.908:.2f} kWh",
             f"McGain: {32652 / 2173:.1f} kWh and {1243495 / 2173:.0f} L per active cycle; standby "
             f"{21457 / (21457 + 32652) * 100:.0f} %",
             f"  15.7 + 0.14 x 21.2 = {15.7 + .14 * 21.2:.1f} kWh; at 40 kg {15.7 + .14 * 40:.1f}",
             f"  heat to warm 1 kg steel by 112 K: {.5 * 112 / 3600:.4f} kWh/kg",
             f"standby here: {j['loss']:.2f} kW, {j['loss'] * 24:.0f} kWh a day",
             f"st {st.hfg:.0f}"]
    lines[-1:] = []
    # a load of 21.2 kg in our chamber (steel only)
    small = cycle(units=0, carriage=21.2)
    sm = small["steam"] + j["flow"] * 56 / 60
    lines.append(f"  this model with 21.2 kg steel: {sm:.2f} kg, {sm * q(1) / 3600 + 1.908:.1f} kWh with pump")
    lines = [x for t in lines for x in ([t] if len(t) < 79 else [t[:t.rfind(" ", 0, 78)], "     " + t[t.rfind(" ", 0, 78):]])]
    write_output(__file__, "e_comparison", lines)


if __name__ == "__main__":
    main()
