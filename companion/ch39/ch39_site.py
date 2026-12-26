"""Chapter 39, lessons g to s: schedule, room heat, slopes, supports, expansion, fault loop, signal, pressure test,
drying, oxygen, field change, completion.

    python companion/ch39/ch39_site.py
"""
from __future__ import annotations

import math
import os
import textwrap

from ch39_loads import D, constant, write_output, HERE  # noqa: F401  (sets the path)
from steam import liquid, saturated

E_S = constant("youngs_modulus_austenitic_steel") * 1e9          # Pa
ALPHA = constant("thermal_expansion_austenitic_steel")           # 1/K
RHO_S = D("steel_density")

# ---- lesson g: activities: duration in working days, predecessors (teaching values) ---------------------
ACTIVITIES = {
    "A": (5, ()), "B": (8, ("A",)), "C": (6, ("A",)), "D": (10, ("B",)), "E": (3, ("C",)),
    "F": (4, ("B", "E")), "G": (6, ("F",)), "H": (12, ("F",)), "I": (9, ("F",)), "J": (6, ("H",)),
    "K": (4, ("I",)), "L": (3, ("D", "G", "J", "K")),
}


def network(acts):
    """Earliest start and finish, latest start and finish, float of every activity; keys in an order that respects the links."""
    es, ef = {}, {}
    for k, (d, pre) in acts.items():
        es[k] = max((ef[p] for p in pre), default=0)
        ef[k] = es[k] + d
    end = max(ef.values())
    ls, lf = {}, {}
    for k in reversed(list(acts)):
        lf[k] = min((ls[n] for n, (_, pre) in acts.items() if k in pre), default=end)
        ls[k] = lf[k] - acts[k][0]
    return {k: (es[k], ef[k], ls[k], lf[k], ls[k] - es[k]) for k in acts}


# ---- lesson h: heat of the rooms --------------------------------------------------------------------------
UNLOAD_TEMPERATURE, ROOM_RISE, FITTING_FACTOR = 90.0, 8.0, 1.3


def room_heat():
    machines = D("sterilizers_total") * D("sterilizer_heat_loss")
    branches = D("sterilizers_total") * D("steam_branch_length") / FITTING_FACTOR * D("steam_branch_heat_loss_per_metre") / 1000
    per_hour = max(D("schedule_starts_per_hour"))
    loads = per_hour * D("load_heat_capacity") * (UNLOAD_TEMPERATURE - D("room_temperature")) / 3600
    return machines, branches, loads


def air_density():
    return D("atmospheric_pressure") * constant("molar_mass_dry_air") / (constant("gas_constant") * (D("room_temperature") + 273.15))


def air_flow(q_kw, rise):
    return q_kw / (air_density() * 1.006 * rise) * 3600            # m3/h


# ---- lessons i, j, k: pipes --------------------------------------------------------------------------------
PIPE_OD, PIPE_WALL, PIPE_SLOPE, STRESS_LIMIT = 26.67e-3, 2.11e-3, 0.01, 100e6      # as in chapter 25
INSULATION_DENSITY = 140.0                                         # kg/m3
RUN = 15.0                                                         # m, longest straight run of the main (route of chapter 25)


def main_pipe():
    di = PIPE_OD - 2 * PIPE_WALL
    area = math.pi / 4 * (PIPE_OD**2 - di**2)
    inertia = math.pi / 64 * (PIPE_OD**4 - di**4)
    thick = D("steam_pipe_insulation") / 1000
    wool = INSULATION_DENSITY * math.pi / 4 * ((PIPE_OD + 2 * thick)**2 - PIPE_OD**2)
    water = 998 * math.pi / 4 * di**2
    mass = area * RHO_S + wool + water
    return {"area": area, "inertia": inertia, "steel": area * RHO_S, "wool": wool, "water": water, "mass": mass,
            "w": mass * 9.80665, "outer": PIPE_OD + 2 * thick}


def sag_slope(w, span, ei):
    return w * span**3 / (24 * ei)


def sag(w, span, ei):
    return 5 * w * span**4 / (384 * ei)


def greatest_span(w, ei, slope):
    return (24 * ei * slope / w)**(1 / 3)


def support_error(w, span, ei, slope):
    """Greatest amount (m) by which a support may stand too low against the next one down the line."""
    return slope * span - w * span**4 / (24 * ei)


def level_tolerance(w, span, ei, slope, spans=6, points=40):
    """Continuous pipe on spans + 1 supports: greatest error (m), up or down at EVERY support at once and in the worst
    pattern, that leaves no rising part. Three-moment equations; the slope is linear in the errors."""
    n = spans

    def slopes(load, e):
        rows = []                                                        # unknown moments over supports 1 .. n - 1
        for i in range(1, n):
            row = [0.0] * n
            row[i - 1] = 4.0
            if i > 1:
                row[i - 2] = 1.0
            if i < n - 1:
                row[i] = 1.0
            row[-1] = -load * span**2 / 2 + 6 * ei / span**2 * (e[i - 1] - 2 * e[i] + e[i + 1])
            rows.append(row)
        for c in range(n - 1):
            for r in range(c + 1, n - 1):
                q = rows[r][c] / rows[c][c]
                rows[r] = [u - q * v for u, v in zip(rows[r], rows[c])]
        m = [0.0] * (n + 1)
        for r in reversed(range(n - 1)):
            m[r + 1] = (rows[r][-1] - sum(rows[r][j] * m[j + 1] for j in range(r + 1, n - 1))) / rows[r][r]
        out = []
        for i in range(n):
            start = (e[i + 1] - e[i]) / span - (m[i] * span / 3 + m[i + 1] * span / 6 + load * span**3 / 24) / ei
            for j in range(points + 1):
                x = span * j / points
                out.append(start + (m[i] * (x - x * x / 2 / span) + m[i + 1] * x * x / 2 / span
                                    + load * (span * x * x / 4 - x**3 / 6)) / ei)
        return out
    own = slopes(w, [0.0] * (n + 1))
    unit = [slopes(0.0, [float(i == j) for j in range(n + 1)]) for i in range(n + 1)]
    return min((slope - own[p]) / sum(abs(u[p]) for u in unit) for p in range(len(own)))


def best_span(w, ei, slope):
    return (6 * ei * slope / w)**(1 / 3)


def expansion(length, dt):
    return ALPHA * length * dt


def leg_length(od, delta, stress):
    return math.sqrt(3 * E_S * od * delta / stress)


# ---- lesson l: fault loop -------------------------------------------------------------------------------------
U0, CMIN, COPPER, HOT = 230.0, 0.95, 0.0175, 1.2                    # V, -, ohm mm2/m, -
CABLE, SECTION, SOURCE, BREAKER, MAGNETIC, BAD_JOINT = 45.0, 10.0, 0.15, 50.0, 10.0, 0.20


def fault(extra=0.0):
    core = COPPER * CABLE / SECTION * HOT                           # ohm, line core = protective core
    loop = SOURCE + 2 * core + extra
    current = CMIN * U0 / loop
    return {"core": core, "loop": loop, "current": current, "touch": current * (core + extra)}


# ---- lesson n: pressure of a closed pipe full of water --------------------------------------------------------
WALL = 1.6e-3
POISSON = 0.3


def water_beta_kappa(t, p=1000.0, dt=0.05, dp=50.0):
    v = liquid(p, t).v
    beta = (liquid(p, t + dt).v - liquid(p, t - dt).v) / (2 * dt * v)
    kappa = -(liquid(p + dp, t).v - liquid(p - dp, t).v) / (2 * dp * 1000 * v)
    return beta, kappa


def pipe_compliance(di, wall):
    return di / (wall * E_S) * (1.25 - POISSON)


def pressure_per_degree(t, di, wall, gas_fraction=0.0, p_abs=1.0e6):
    """kPa per K at constant mass; gas_fraction = air volume / water volume at p_abs (air at constant temperature)."""
    beta, kappa = water_beta_kappa(t)
    return (beta - 3 * ALPHA) / (kappa + pipe_compliance(di, wall) + gas_fraction / p_abs) / 1000


def pressure_after_cooling(p1, t1, t2, di, wall):
    """Second route: mass of water constant, IF97 volumes, no linear formula (kPa absolute)."""
    lo, hi = 1.0, p1 + 5000
    def lack(p):
        space = 1 + 3 * ALPHA * (t2 - t1) + pipe_compliance(di, wall) * (p - p1) * 1000
        return liquid(p, t2).v / liquid(p1, t1).v - space
    lo = 5.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if lack(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def water_energy(volume, p_gauge, compliance):
    return 0.5 * compliance * volume * p_gauge**2


def air_energy(volume, p_abs, p_atm, gamma=1.4):
    return p_abs * volume / (gamma - 1) * (1 - (p_atm / p_abs)**((gamma - 1) / gamma))


# ---- lessons o, p, q, r ---------------------------------------------------------------------------------------
def evaporated_share(c0, limit):
    return 1 - c0 / limit


def oxygen(y0, purge, volume, t):
    return y0 * math.exp(-purge * t / volume)


def time_to_oxygen(y0, y, purge, volume):
    return volume / purge * math.log(y0 / y)


def main():
    out = ["Chapter 39, site calculations.", "", "g network: ES EF LS LF float"]
    for k, v in network(ACTIVITIES).items():
        out.append(f"  {k} " + " ".join(f"{x:3d}" for x in v))
    m, b, l = room_heat()
    out += [f"h heat: machines {m:.2f}, branches {b:.2f}, loads {l:.2f}, sum {m + b + l:.2f} kW; air density {air_density():.3f} kg/m3; "
            f"air flow if all in one room {air_flow(m + b + l, ROOM_RISE):.0f} m3/h; service space {air_flow(m + b, ROOM_RISE):.0f}, "
            f"sterile side {air_flow(l, ROOM_RISE):.0f} m3/h; branch {D('steam_branch_length') / FITTING_FACTOR:.2f} m"]
    pitch, slope = 1.90, 0.02
    out += ["i drain sleeves, centre below the first (mm): " + " ".join(f"{1000 * slope * pitch * i:.0f}" for i in range(5))
            + f"; to the pit 6 m further {1000 * slope * (4 * pitch + 6):.0f}; error that removes the fall between neighbours {1000 * slope * pitch:.0f}"]
    p = main_pipe()
    ei = E_S * p["inertia"]
    out += [f"j pipe: steel {p['steel']:.2f}, wool {p['wool']:.2f}, water {p['water']:.2f}, all {p['mass']:.2f} kg/m, w {p['w']:.1f} N/m, "
            f"I {p['inertia'] * 1e12:.0f} mm4, EI {ei:.0f} N m2, outer {1000 * p['outer']:.1f} mm",
            f"  greatest span at slope 0.01: {greatest_span(p['w'], ei, PIPE_SLOPE):.2f} m; "
            + "; ".join(f"span {s}: end slope {sag_slope(p['w'], s, ei):.4f}, sag {1000 * sag(p['w'], s, ei):.1f} mm" for s in (2.0, 2.5, 4.0))]
    b_ = best_span(p["w"], ei, PIPE_SLOPE)
    out += ["  support error allowed (mm): " + ", ".join(f"span {s}: {1000 * support_error(p['w'], s, ei, PIPE_SLOPE):.1f}" for s in (1.0, 1.5, 2.0, 2.5))
            + f"; best span {b_:.2f} m: {1000 * support_error(p['w'], b_, ei, PIPE_SLOPE):.1f}"]
    out += ["  error of EVERY support, both ways, continuous pipe of 6 spans (mm): "
            + ", ".join(f"span {s}: {1000 * level_tolerance(p['w'], s, ei, PIPE_SLOPE):.1f}" for s in (1.0, 1.5, 2.0, 2.5))]
    length = RUN
    dt = D("generator_steam_temperature") - D("room_temperature")
    dl = expansion(length, dt)
    out += [f"k expansion: length {length:.2f} m, dT {dt:.2f} K, dL {1000 * dl:.1f} mm; held: stress {E_S * ALPHA * dt / 1e6:.0f} MPa, "
            f"force {E_S * ALPHA * dt * p['area'] / 1000:.1f} kN; force at 220 MPa {220e6 * p['area'] / 1000:.1f} kN; "
            f"leg for all {leg_length(PIPE_OD, dl, STRESS_LIMIT):.2f} m, for half {leg_length(PIPE_OD, dl / 2, STRESS_LIMIT):.2f} m"]
    power = D("generator_electric_power")
    line = power * 1000 / (math.sqrt(3) * 400)
    f0, f1 = fault(), fault(BAD_JOINT)
    core = f0["core"]
    out += [f"l cold: core {core / HOT:.4f} ohm, loop {SOURCE + 2 * core / HOT:.3f} ohm; accepted when measured cold "
            f"{0.8 * CMIN * U0 / (BREAKER * MAGNETIC):.3f} ohm; bad joint cold {SOURCE + 2 * core / HOT + BAD_JOINT:.3f} ohm"]
    out += [f"l current {line:.1f} A; core {core:.4f} ohm; loop {f0['loop']:.3f} ohm -> {f0['current']:.0f} A, touch {f0['touch']:.0f} V; "
            f"bad joint: loop {f1['loop']:.3f} -> {f1['current']:.0f} A, touch {f1['touch']:.0f} V; trip at {BREAKER * MAGNETIC:.0f} A; "
            f"greatest loop {CMIN * U0 / (BREAKER * MAGNETIC):.3f} ohm; voltage drop {math.sqrt(3) * line * core:.2f} V "
            f"({math.sqrt(3) * line * core / 4:.2f} %)"]
    ps = D("exposure_pressure")
    ma = 4 + 16 * ps / 400
    out += [f"m signal: {ps:.1f} kPa abs, range 0-400 -> {ma:.2f} mA; read with range 0-500: {500 * (ma - 4) / 16:.1f} kPa, "
            f"T_sat {saturated(p=500 * (ma - 4) / 16).t:.1f} C; true {saturated(p=ps).t:.1f} C; chamber held at 304.2 shown: true "
            f"{0.8 * ps:.1f} kPa = {saturated(p=0.8 * ps).t:.1f} C"]
    di = D("rinse_loop_inside_diameter") / 1000
    vol = D("rinse_loop_volume") / 1000
    night = 21.5                                                         # C, mean of 22 and 21
    beta, kappa = water_beta_kappa(night)
    comp = pipe_compliance(di, WALL)
    dpdt = pressure_per_degree(night, di, WALL)
    p1 = 1000 + D("atmospheric_pressure")
    p2 = pressure_after_cooling(p1, 22, 21, di, WALL)
    filled = 0.01 * D("atmospheric_pressure") / p1                       # 1 percent air at filling, squeezed to the test pressure
    out += [f"n beta {beta:.3e} 1/K, kappa {kappa:.3e} 1/Pa, pipe {comp:.3e} 1/Pa, dP/dT at 21.5 C {dpdt:.0f} kPa/K; "
            f"at 20 C {pressure_per_degree(20, di, WALL):.0f}, at 10 C {pressure_per_degree(10, di, WALL):.0f}, at 30 C {pressure_per_degree(30, di, WALL):.0f}",
            f"  from 22 to 21 C exact: {p1 - p2:.0f} kPa",
            f"  1 percent air at test pressure: {pressure_per_degree(night, di, WALL, 0.01, p1 * 1000):.1f} kPa/K, "
            f"compliance ratio {0.01 / (p1 * 1000) / (kappa + comp):.1f}, share at filling {0.01 * p1 / D('atmospheric_pressure'):.3f}; "
            f"1 percent at filling becomes {100 * filled:.3f} percent: {pressure_per_degree(night, di, WALL, filled, p1 * 1000):.0f} kPa/K",
            f"  leak that lowers the pressure by 100 kPa: {(kappa + comp) * 1e5 * vol * 1e6:.1f} mL; with 1 percent air "
            f"{(kappa + comp + 0.01 / (p1 * 1000)) * 1e5 * vol * 1e6:.0f} mL",
            f"  stored energy at 1 MPa gauge: water {water_energy(vol, 1e6, kappa + comp):.0f} J, air "
            f"{air_energy(vol, p1 * 1000, D('atmospheric_pressure') * 1000) / 1000:.0f} kJ, ratio "
            f"{air_energy(vol, p1 * 1000, D('atmospheric_pressure') * 1000) / water_energy(vol, 1e6, kappa + comp):.0f}"]
    c0 = D("raw_chloride")
    lo, hi = constant("chloride_conservative_316"), constant("chloride_guide_316_cold_water")
    out += [f"o chloride {c0:.0f} mg/L: evaporated share to {lo:.0f}: {evaporated_share(c0, lo):.3f}, to {hi:.0f}: {evaporated_share(c0, hi):.3f}; "
            f"permeate about 5 mg/L to {hi:.0f}: {evaporated_share(5, hi):.3f}"]
    v = D("chamber_volume")
    out += [f"p oxygen: time to 19.5 percent at 10 L/min: {time_to_oxygen(.209, .195, .010, v):.2f} min; after 30 min {100 * oxygen(.209, .010, v, 30):.1f} percent; "
            f"to 10 percent {time_to_oxygen(.209, .10, .010, v):.0f} min"]
    length = D("steam_main_length") / FITTING_FACTOR
    di_m, extra = D("steam_main_inside_diameter") / 1000, 3.0
    le = extra + 4 * 30 * di_m
    dp, lm = D("steam_main_pressure_drop"), D("steam_main_length")
    hfg = saturated(p=D("generator_pressure")).hfg
    cond = D("steam_main_heat_loss_per_metre") * length / 1000 / hfg * 3600
    rho_l = 1 / saturated(p=D("generator_pressure")).vf
    pocket = math.pi / 4 * di_m**2 * 1.0 * rho_l
    out += [f"q change: extra length {le:.2f} m, drop {dp:.1f} -> {dp * (1 + le / lm):.1f} kPa (+{dp * le / lm:.1f}); condensate {cond:.2f} kg/h; "
            f"pocket 1 m holds {pocket:.3f} kg, full after {pocket / cond * 60:.0f} min, "
            f"with half of the main upstream {2 * pocket / cond * 60:.0f} min; warm-up condensate {D('steam_main_warm_up_condensate'):.2f} kg = "
            f"{D('steam_main_warm_up_condensate') / pocket:.1f} pockets"]
    out += [f"r completion: 0.97^50 = {.97**50:.3f}; of 8 systems {8 * .97**50:.2f}; 0.97 needed per item for 0.9 per system: {.9**(1 / 50):.4f}"]
    out = [x for s in out for x in (textwrap.wrap(s, 76, subsequent_indent="    ", drop_whitespace=True) if len(s) > 76 else [s])]
    write_output(__file__, "b_site", out)
    data = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    with open(os.path.join(data, "ch39-oxygen.csv"), "w", newline="\n") as fh:
        fh.write("t,y\n" + "".join(f"{t},{100 * oxygen(.209, .010, v, t):.3f}\n" for t in range(0, 61, 2)))
    with open(os.path.join(data, "ch39-support.csv"), "w", newline="\n") as fh:
        fh.write("span,e,each\n0.00,0.000,0.000\n" + "".join(
            f"{x / 20:.2f},{1000 * support_error(p['w'], x / 20, ei, PIPE_SLOPE):.3f},{1000 * level_tolerance(p['w'], x / 20, ei, PIPE_SLOPE):.3f}\n"
            for x in range(4, 56)))
    with open(os.path.join(data, "ch39-dry.csv"), "w", newline="\n") as fh:
        fh.write("x,c\n" + "".join(f"{x:.1f},{c0 / (1 - x / 100):.1f}\n" for x in [i * 1.0 for i in range(0, 96)] + [95.5, 96, 96.5, 97]))
    with open(os.path.join(data, "ch39-pressure.csv"), "w", newline="\n") as fh:
        fh.write("t,full,air,little\n")
        for i in range(0, 31):
            t = 22 - i * 0.1
            full = pressure_after_cooling(p1, 22, t, di, WALL)
            with_air = []
            for share in (0.01, filled):
                air = p1
                for j in range(i):                                  # small steps, compliance of the air changes with pressure
                    tj = 22 - j * 0.1 - 0.05
                    air -= 0.1 * pressure_per_degree(tj, di, WALL, share * p1 / air, air * 1000)
                with_air.append(air - D("atmospheric_pressure"))
            fh.write(f"{t:.1f},{full - D('atmospheric_pressure'):.1f},{with_air[0]:.1f},{with_air[1]:.1f}\n")


if __name__ == "__main__":
    main()
