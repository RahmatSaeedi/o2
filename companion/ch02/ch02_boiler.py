"""Chapter 2: how much steam does the small workshop generator make, and how sure is it?

An invented example, not the running project. Input = (value, standard uncertainty).
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bookdata import constant, publish, write_output   # noqa: E402
from steam import liquid, p_sat, saturated, t_sat      # noqa: E402

P_LABEL, V_LABEL = 12.0, 400.0            # heater label: kW at volt
GAUGE, BAROMETER = 200.0, 91.0            # kPa
NEED = 15.0                               # kg/h, what the test needs
WATER, STEEL, C_STEEL = 30.0, 25.0, 0.48  # kg, kg, kJ/(kg K) (assumed)
ROOM, T_HOT, T_AFTER = 20.0, 132.5, 121.0  # C: cooling test, one hour
INPUTS = {                                # name: (value, standard uncertainty, unit)
    "label": (P_LABEL, 0.03 * P_LABEL / math.sqrt(3), "kW"),   # +-3 % limits
    "volt": (390.0, 3.0, "V"),
    "loss": (0.47, 0.05, "kW"),
    "h_steam": (2723.4, 1.0, "kJ/kg"),
    "h_feed": (63.0, 8.4, "kJ/kg"),       # 15 C, +-2 C
}


def interpolate(x, x0, y0, x1, y1):
    return y0 + (y1 - y0) * (x - x0) / (x1 - x0)


# [start: steam]
def steam_flow(label, volt, loss, h_steam, h_feed):
    """kg/h from kW, V, kW, kJ/kg, kJ/kg."""
    power = label * (volt / V_LABEL) ** 2          # constant resistance
    return 3600.0 * (power - loss) / (h_steam - h_feed)
# [end: steam]


# [start: propagate]
def propagate(f, inputs):
    """Value, combined standard uncertainty and the part of each input."""
    x = {k: v[0] for k, v in inputs.items()}
    parts = {}
    for k, (value, u, *_) in inputs.items():
        up, down = dict(x), dict(x)
        up[k], down[k] = value + u, value - u
        parts[k] = (f(**up) - f(**down)) / 2       # slope times u
    return f(**x), math.sqrt(sum(p * p for p in parts.values())), parts
# [end: propagate]


def sample(f, inputs, n=100_000, seed=2):
    """The same question by drawing the inputs at random (label: rectangular)."""
    rnd = random.Random(seed)
    out = []
    for _ in range(n):
        x = {k: rnd.gauss(v[0], v[1]) for k, v in inputs.items() if k != "label"}
        v, u, _ = inputs["label"]
        a = u * math.sqrt(3)
        out.append(f(label=rnd.uniform(v - a, v + a), **x))
    return sorted(out)


def heat_capacity():
    c_w = (saturated(t=T_HOT).hf - saturated(t=T_AFTER).hf) / (T_HOT - T_AFTER)
    return c_w, WATER * c_w + STEEL * C_STEEL       # kJ/(kg K), kJ/K


def cooling():
    _, cap = heat_capacity()
    tau = 1.0 / math.log((T_HOT - ROOM) / (T_AFTER - ROOM))          # h
    loss = cap * (T_HOT - ROOM) / (tau * 3600)                       # kW
    line = cap * (T_HOT - T_AFTER) / 3600                            # kW, mean rate
    return tau, loss, line


def warm_up(power, t0=15.0, t1=T_HOT):
    """Minutes: without loss, with loss (first-order equation)."""
    cap = WATER * (saturated(t=t1).hf - liquid(101.325, t0).h) / (t1 - t0) + STEEL * C_STEEL
    tau, loss, _ = cooling()
    ua = loss / (T_HOT - ROOM)                       # kW/K
    ideal = cap * (t1 - t0) / power
    t_inf = ROOM + power / ua
    real = cap / ua * math.log((t_inf - t0) / (t_inf - t1))
    return cap, ua, t_inf, ideal / 60, real / 60


def hour_mean():
    """The same budget for the mean of an hour: the swing of the mains is averaged, the limits are not."""
    swing, meter = math.sqrt(24 / 4), 3 / math.sqrt(3)
    u_volt = math.hypot(swing / math.sqrt(5), meter)
    inp = dict(INPUTS, volt=(390.0, u_volt, "V"))
    m, u, _ = propagate(steam_flow, inp)
    s = sample(steam_flow, inp)
    return u_volt, u, 0.5 * math.erfc((NEED - m) / u / math.sqrt(2)), sum(x >= NEED for x in s) / len(s)


def share_of_moments(label):
    """Share of moments with at least NEED when only the mains swings (normal, 2.45 V)."""
    x = {k: v[0] for k, v in INPUTS.items()}
    x["label"] = label
    m = steam_flow(**x)
    volt = V_LABEL * math.sqrt((NEED * (x["h_steam"] - x["h_feed"]) / 3600 + x["loss"]) / label)
    return m, volt, 0.5 * math.erfc((volt - 390) / math.sqrt(6) / math.sqrt(2))


def input_uncertainties():
    """u of the heat loss (0.5 K in both differences, 3 kg water) and of h of steam (6 kPa)."""
    c_w, cap = heat_capacity()
    a, b = T_HOT - ROOM, T_AFTER - ROOM
    log_part = 0.5 * math.hypot(1 / a, 1 / b) / math.log(a / b)
    cap_part = 3 * c_w / cap
    slope = (saturated(p=300).hg - saturated(p=250).hg) / 50
    return log_part, cap_part, math.hypot(log_part, cap_part) * INPUTS["loss"][0], 6 * slope


def condensed():
    """Steam that condenses in the closed vessel (40 L, 30 kg water) during the cooling hour."""
    def steam_mass(t):
        s = saturated(t=t)
        return (0.040 - WATER * s.vf) / (s.vg - s.vf)
    drop = steam_mass(T_HOT) - steam_mass(T_AFTER)
    return drop, drop * saturated(t=127).hfg, heat_capacity()[1] * (T_HOT - T_AFTER)


def scenarios():
    h60 = liquid(101.325, 60.0).h
    rows = [("base", {}), ("V=380", {"volt": 380.0}), ("V=400", {"volt": 400.0}), ("feed 60 C", {"h_feed": h60}),
            ("feed 60 C, V=380", {"h_feed": h60, "volt": 380.0}), ("15 kW", {"label": 15.0}),
            ("15 kW, V=380", {"label": 15.0, "volt": 380.0})]
    out = []
    for name, ch in rows:
        inp = dict(INPUTS)
        for k, v in ch.items():
            u = 0.03 * v / math.sqrt(3) if k == "label" else INPUTS[k][1]
            inp[k] = (v, u)
        m, u, _ = propagate(steam_flow, inp)
        out.append((name, m, u))
    return out


def main():
    lo, hi = saturated(p=250), saturated(p=300)
    p = GAUGE + BAROMETER
    h_f, h_g = liquid(101.325, 15.0).h, interpolate(p, 250, lo.hg, 300, hi.hg)
    atm = saturated(p=101.325)
    lines = [f"absolute pressure {p:.0f} kPa; h_g table 250: {lo.hg:.1f}, 300: {hi.hg:.1f} -> {h_g:.2f}"
             f" (exact {saturated(p=p).hg:.2f})",
             f"h_f(15 C) = {h_f:.2f}; h_f(60 C) = {liquid(101.325, 60).h:.2f}",
             f"h_fg at 101.325 kPa = {atm.hfg:.1f} kJ/kg at {atm.t:.2f} C",
             f"leaflet, from and at 100 C: {3600 * P_LABEL / atm.hfg:.2f} kg/h; 15 kW: {3600 * 15 / atm.hfg:.2f}"]
    dh = INPUTS["h_steam"][0] - INPUTS["h_feed"][0]
    p_real = P_LABEL * (390 / 400) ** 2
    lines += [f"dh = {dh:.1f} kJ/kg", f"step 1, real feed and pressure {3600 * P_LABEL / dh:.2f} kg/h",
              f"step 2, real voltage: {p_real:.3f} kW, {3600 * p_real / dh:.2f} kg/h",
              f"step 3, heat loss: {p_real - 0.47:.3f} kW, {3600 * (p_real - 0.47) / dh:.2f} kg/h"]
    m, u, parts = propagate(steam_flow, INPUTS)
    lines += [f"m = {m:.3f}, u = {u:.3f} kg/h, U(k=2) = {2 * u:.3f}, relative u = {100 * u / m:.2f} %"]
    lines += [f"   part of {k:8s} {v:+.3f} kg/h  share of u^2 {100 * v * v / u / u:5.1f} %" for k, v in parts.items()]
    s = sample(steam_flow, INPUTS)
    n = len(s)
    mean = sum(s) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in s) / n)
    above = sum(x >= NEED for x in s) / n
    z = (NEED - m) / u
    lines += [f"random draws: mean {mean:.3f}, sd {sd:.3f}, 95 % from {s[int(.025 * n)]:.2f} to {s[int(.975 * n)]:.2f}",
              f"share of draws with at least {NEED:.0f} kg/h: {100 * above:.0f} %; normal curve, z = {z:.2f}:"
              f" {50 * math.erfc(z / math.sqrt(2)):.0f} %"]
    uv, um, pn, pd = hour_mean()
    lines += [f"mean of an hour: u(V) = {uv:.2f} V, u = {um:.3f} kg/h, at least 15: normal {100 * pn:.0f} %,"
              f" draws {100 * pd:.0f} %"]
    for lab in (11.64, 12.0, 12.36):
        mm, vv, sh = share_of_moments(lab)
        lines += [f"true heater {lab:.2f} kW: m at 390 V {mm:.2f} kg/h, 15 kg/h needs {vv:.1f} V,"
                  f" share of moments {100 * sh:.2f} %"]
    a1, a2, uq, uh = input_uncertainties()
    lines += [f"u of loss: logarithm {100 * a1:.1f} %, capacity {100 * a2:.1f} % -> {uq:.3f} kW; u of h steam {uh:.2f} kJ/kg"]
    cm, cq, ch = condensed()
    lines += [f"condensed in the hour: {1000 * cm:.1f} g, {cq:.1f} kJ, against {ch:.0f} kJ"]
    c_w, cap = heat_capacity()
    tau, loss, line = cooling()
    lines += [f"c water {c_w:.3f} kJ/(kg K), C = {cap:.1f} kJ/K, tau = {tau:.3f} h = {tau * 3600:.0f} s",
              f"loss at 132.5 C: {loss:.3f} kW; from the straight line {line:.3f} kW"]
    cap2, ua, t_inf, ideal, real = warm_up(p_real)
    lines += [f"warm-up: C = {cap2:.1f} kJ/K, UA = {1000 * ua:.2f} W/K, T_inf = {t_inf:.0f} C,"
              f" {ideal:.2f} min without loss, {real:.2f} min with loss"]
    lines += [f"scenario {name:18s} m = {a:5.2f}  U = {2 * b:.2f}  low {a - 2 * b:5.2f}" for name, a, b in scenarios()]
    r = V_LABEL ** 2 / (P_LABEL * 1000)
    lines += [f"R = {r:.3f} ohm; p_sat(132.5) = {p_sat(132.5):.1f} kPa; t_sat(291) = {t_sat(291):.2f} C"]
    write_output(__file__, "a_boiler", [w for s in lines for w in textwrap.wrap(s, 76, subsequent_indent="    ")])
    rec = lambda v, unit, note: dict(value=v, unit=unit, note=note, tag="computed",          # noqa: E731
                                     source="companion/ch02/ch02_boiler.py", retrieved="2026-12-25")
    publish("ch02", {"workshop_generator_steam_flow": rec(round(m, 2), "kg/h", "invented example of chapter 2"),
                     "workshop_generator_steam_flow_expanded_uncertainty":
                         rec(round(2 * u, 2), "kg/h", "coverage factor 2, same example")})


if __name__ == "__main__":
    constant("standard_gravity")
    main()
