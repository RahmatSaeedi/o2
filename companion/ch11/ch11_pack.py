"""Chapter 11, lessons e, f, g: a pack or an instrument that condenses steam.

Condensing steam draws gas in and keeps the air. With a uniform sink s (1/s) in a porous
sphere the inward velocity is s r/3, and the air spreads as a Gaussian of variance w2:
    d(w2)/dt = 2 D - (2/3) s w2       -> 3 D/s while steam condenses, + 2 D t afterwards

    python companion/ch11/ch11_pack.py
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from bookdata import constant, write_output       # noqa: E402
from steam import p_sat, saturated, t_sat         # noqa: E402
from ch11_mixture import (P_EXP, P_STEAM, P_VAC, T_EXP, V_CH, air_after_pulses,  # noqa: E402
                          air_for_depression, air_from_leak, diffusivity, gas_in_steam,
                          mixture_temperature)

M, V_PACK = constant("test_pack_mass"), constant("test_pack_volume")
CP = constant("cotton_heat_capacity") / 1000               # kJ/(kg K)
EPS = 1 - M / V_PACK / constant("density_cotton_fibre")    # porosity
TAU = 1.3                                                  # tortuosity, assumed
T0, T_RAMP = 20.0, 240.0                                   # C, s: assumed
T_EQ = constant("equilibration_time_small_chamber")
S = saturated(t=T_EXP)


def condensate(m, cp, t0, t1=T_EXP, hfg=S.hfg):
    """kg of steam that condenses to heat m kg from t0 to t1."""
    return m * cp * (t1 - t0) / hfg


# [start: pack]
def captured(y, V_b, V=V_CH):
    """m3 of air (at exposure pressure) carried into the load. V: chamber volume,
    y: mean air fraction in it, V_b: volume of the steam that condenses."""
    return y * V * (1 - math.exp(-V_b / V))


def centre_fraction(V_air, sink, D, eps, t=0.0):
    """Air fraction at the centre of the pack, t seconds after condensation ends."""
    w2 = 3 * D / sink + 2 * D * t
    return min(1.0, V_air / (eps * (2 * math.pi * w2) ** 1.5))
# [end: pack]


def time_to_clear(V_air, sink, D, eps, y_max):
    """Seconds after condensation until the centre is at y_max."""
    w2 = (V_air / (eps * y_max)) ** (2 / 3) / (2 * math.pi)
    return max(0.0, (w2 - 3 * D / sink) / (2 * D))


CW = 4.2                                                   # liquid water, kJ/(kg K), rounded


def ramp_pressure(mode, t_h, n=2400):
    """Pressure record (kPa) of the last heating: pressure ("P") or load temperature ("T") linear."""
    lo = t_sat(P_VAC)
    if mode == "P":
        return [P_VAC + (P_EXP - P_VAC) * i / n for i in range(n + 1)], t_h / n
    return [P_VAC] + [p_sat(lo + (T_EXP - lo) * i / n) for i in range(1, n + 1)], t_h / n


def heat_with_rising_pressure(P, dt, load, y, tau=TAU, mass=M, t_wait=T_EQ, V=V_CH):
    """Centre of the pack when the pressure changes during the heating.
    P: pressures (kPa) at equal steps dt (s); load: temperatures (C) of the cloth at the same
    times; y: air fraction the chamber would have at P[-1] without a pack.
    In every step: steam dM = C dT/hfg takes the volume dV = vg dM; the chamber keeps the share
    exp(-dV/V) of its air; the gas moves inwards by condensation AND by compression;
    diffusion adds 2 D dt. Returns share of the air taken, steam L, w (m), y at the centre."""
    eps = 1 - mass / V_PACK / constant("density_cotton_fibre")
    pores, w2, drawn = eps * V_PACK, .09 ** 2, 0.0
    for i in range(1, len(P)):
        mid = saturated(p=(P[i] + P[i - 1]) / 2)
        dV = mass * CP * (load[i] - load[i - 1]) / mid.hfg * mid.vg
        squeeze = math.log(P[i] / P[i - 1] * (t_sat(P[i - 1]) + 273.15) / (t_sat(P[i]) + 273.15))
        w2 = w2 * math.exp(-2 / 3 * (dV / pores + squeeze)) + 2 * diffusivity(mid.t, mid.p) / tau * dt
        drawn += dV
    share = 1 - math.exp(-drawn / V)
    w2 += 2 * diffusivity(t_sat(P[-1]), P[-1]) / tau * t_wait
    return share, drawn, w2 ** .5, min(1.0, y * V * share / (eps * (2 * math.pi * w2) ** 1.5))


def rising(mode, n, tau=TAU, t_h=T_RAMP, mass=M):
    P, dt = ramp_pressure(mode, t_h)
    return heat_with_rising_pressure(P, dt, [t_sat(p) for p in P],
                                     air_after_pulses(n, P_VAC, P_STEAM, P_EXP), tau, mass)


def water_left(P_dry, t0=T0):
    """Share of the condensate that the load cannot evaporate by its own heat, if all the water
    stays beside it: closed form with the mean latent heat. Returns share, x, lam, mean hfg."""
    Tv = t_sat(P_dry)
    mean = sum(saturated(t=Tv + (T_EXP - Tv) * (i + .5) / 200).hfg for i in range(200)) / 200
    x, lam = CW * (T_EXP - Tv) / mean, S.hfg / (CW * (T_EXP - t0))
    return max(0.0, (1 + lam) * math.exp(-x) - lam), x, lam, mean


def swept_volume(P1=P_STEAM, P2=P_VAC, n=2000):
    """m3 of vapour that leaves the pack while the pressure falls from P1 to P2 (kPa)."""
    T, out = t_sat(P1), 0.0
    for i in range(1, n + 1):
        P = P1 + (P2 - P1) * i / n
        s = saturated(p=P - (P2 - P1) / n / 2)
        out += M * CP * (T - t_sat(P)) / s.hfg * s.vg
        T = t_sat(P)
    return out


def main() -> None:
    Mc = condensate(M, CP, T0)
    Vb = Mc * S.vg
    pores = EPS * V_PACK
    sink = Vb / pores / T_RAMP
    D = diffusivity(T_EXP, P_EXP) / TAU
    lim = air_for_depression(P_EXP, constant("test_pack_temperature_limit"))
    lines = [f"bulk density {M / V_PACK:.0f} kg/m3, porosity {EPS:.3f}, pores {pores * 1000:.1f} L",
             f"condensate {Mc:.3f} kg = {Vb * 1000:.0f} L steam = {Vb / pores:.1f} pore volumes",
             f"captured share of chamber air {1 - math.exp(-Vb / V_CH):.3f}",
             f"sink s = {sink:.4f} 1/s; D/tau = {D:.3e} m2/s; sigma = {1000 * (3 * D / sink) ** .5:.1f} mm",
             f"after {T_EQ:.0f} s sigma = {1000 * (3 * D / sink + 2 * D * T_EQ) ** .5:.1f} mm; limit y = {lim:.4f}",
             "pulses  air in pack mL  y centre  y after 15 s  T then  seconds to limit"]

    def row(name, y):
        V = captured(y, Vb)
        a, b = centre_fraction(V, sink, D, EPS), centre_fraction(V, sink, D, EPS, T_EQ)
        T = f"{mixture_temperature(P_EXP, b):7.2f}" if b < .99 else "   none"
        return (f"{name:14s} {V * 1e6:9.1f} {a:9.3f} {b:9.3f} {T}"
                f" {time_to_clear(V, sink, D, EPS, lim):8.0f}"), V
    for n in range(1, 6):
        lines.append(row(str(n), air_after_pulses(n, P_VAC, P_STEAM, P_EXP))[0])
    leak = air_from_leak(constant("leak_test_limit_10min") / 10, 1, P_EXP)
    y4 = air_after_pulses(4, P_VAC, P_STEAM, P_EXP)
    lines.append(row("4, leak limit", y4 + leak)[0])
    lines.append(row("4, tenth leak", y4 + leak / 10)[0])
    # largest air fraction in the chamber that the pack tolerates after 15 s
    w2 = 3 * D / sink + 2 * D * T_EQ
    V_ok = lim * EPS * (2 * math.pi * w2) ** 1.5
    y_ok = V_ok / (V_CH * (1 - math.exp(-Vb / V_CH)))
    lines += [f"tolerated: {V_ok * 1e6:.1f} mL in the pack, chamber fraction {y_ok:.3e},",
              f"  leak at most {(y_ok - y4) * P_EXP:.4f} kPa in 1 min after pulse 4"]
    yg, ng = gas_in_steam(constant("steam_ncg_limit_ml_per_100ml"))
    Vg = yg * Vb
    lines.append(f"gas brought by the condensing steam at 3.5 mL/100 mL: {Vg * 1e6:.1f} mL at exposure")
    lines.append(f"  4 pulses + this gas: y after 15 s = "
                 f"{centre_fraction(captured(y4, Vb) + Vg, sink, D, EPS, T_EQ):.3f}")
    # sensitivity of the 4-pulse and 3-pulse verdicts
    lines.append("y after 15 s for 3 and 4 pulses, other assumptions:")
    for name, tau, ramp, mass in (("base", TAU, T_RAMP, M), ("tau 2", 2, T_RAMP, M), ("tau 1", 1, T_RAMP, M),
                                  ("ramp 120 s", TAU, 120, M), ("ramp 480 s", TAU, 480, M),
                                  ("half mass, same volume", TAU, T_RAMP, M / 2),
                                  ("1.3 times denser", TAU, T_RAMP, 1.3 * M)):
        e = 1 - mass / V_PACK / constant("density_cotton_fibre")
        vb = condensate(mass, CP, T0) * S.vg
        s, d = vb / (e * V_PACK) / ramp, diffusivity(T_EXP, P_EXP) / tau
        ys = [centre_fraction(captured(air_after_pulses(n, P_VAC, P_STEAM, P_EXP), vb), s, d, e, T_EQ)
              for n in (3, 4)]
        lines.append(f"  {name:24s} {ys[0]:.3f} {ys[1]:.3f}")
    lines.append("two changes together, 4 pulses:")
    for name, tau, ramp, mass in (("tau 2, ramp 120 s", 2, 120, M), ("tau 2, 1.3 times denser", 2, T_RAMP, 1.3 * M)):
        e = 1 - mass / V_PACK / constant("density_cotton_fibre")
        vb = condensate(mass, CP, T0) * S.vg
        z = centre_fraction(captured(y4, vb), vb / (e * V_PACK) / ramp, diffusivity(T_EXP, P_EXP) / tau, e, T_EQ)
        lines.append(f"  {name:24s} {z:.3f}")
    vb = condensate(M, CP, t_sat(P_VAC)) * S.vg
    z = [centre_fraction(captured(air_after_pulses(n, P_VAC, P_STEAM, P_EXP), vb), vb / pores / T_RAMP, D, EPS, T_EQ)
         for n in (3, 4)]
    lines.append(f"pack at {t_sat(P_VAC):.1f} C before last steam: 3 pulses {z[0]:.3f} "
                 f"{mixture_temperature(P_EXP, z[0]):.1f} C, 4: {z[1]:.3f} {mixture_temperature(P_EXP, z[1]):.1f} C")
    y5 = air_after_pulses(5, P_VAC, P_STEAM, P_EXP)
    y6 = air_after_pulses(6, P_VAC, P_STEAM, P_EXP)
    lines.append(f"leak tolerated in 1 min: 5 pulses {(y_ok - y5) * P_EXP:.4f}, 6 pulses {(y_ok - y6) * P_EXP:.4f} kPa")
    lines.append("pressure rising during the heating (P or cloth T linear in time):")
    lines.append("  share of the air taken, w, then y and T after 15 s for 3, 4, 5 pulses")
    for name, kw in (("base", {}), ("tau 2", {"tau": 2}), ("ramp 120 s", {"t_h": 120}), ("ramp 480 s", {"t_h": 480}),
                     ("half mass, same volume", {"mass": M / 2}), ("1.3 times denser", {"mass": 1.3 * M})):
        for mode in "PT":
            r = rising(mode, 4, **kw)
            zs = [z if n == 4 else min(1, z * 10 ** (4 - n)) for n, z in ((3, r[3]), (4, r[3]), (5, r[3]))]
            lines.append(f"  {name[:16]:16s} {mode} {r[0]:.3f} {r[2] * 1000:4.1f} mm "
                         + " ".join(f"{z:.4f}" for z in zs)
                         + " T " + " ".join(f"{mixture_temperature(P_EXP, z):.1f}" for z in zs))
    for mode in "PT":
        z = rising(mode, 4)[3]
        lines.append(f"  leak tolerated, {mode}: 4 pulses {(lim / z - 1) * y4 * P_EXP:.4f},"
                     f" 5 pulses {(lim / z - .1) * y4 * P_EXP:.4f} kPa in 1 min")
    r = rising("P", 4)
    lines.append(f"  steam drawn {r[1] * 1000:.0f} L; vg at 10 kPa {saturated(p=P_VAC).vg:.2f} m3/kg")
    lines.append("4 and 5 pulses, y after 15 s under other conditions:")
    warm = [(373.15 / 319.0) ** (n - 1) * 407.15 / 319.0 for n in (4, 5)]
    extra = {"base": [captured(y, Vb) for y in (y4, y5)],
             "warm gas": [captured(y * k, Vb) for y, k in zip((y4, y5), warm)],
             "gas in steam at limit": [captured(y, Vb) + Vg for y in (y4, y5)],
             "leak at limit": [captured(y + leak, Vb) for y in (y4, y5)]}
    for name, v in extra.items():
        lines.append(f"  {name:22s} " + " ".join(f"{centre_fraction(q, sink, D, EPS, T_EQ):.4f}" for q in v))
    # evaporation during a vacuum: steam that sweeps the pores
    lo = saturated(p=P_VAC)
    dT = t_sat(P_STEAM) - lo.t
    Me = condensate(M, CP, 0, dT, lo.hfg)
    Vs = swept_volume()
    lines += [f"vacuum {P_STEAM:.0f} to {P_VAC:.0f} kPa: {t_sat(P_STEAM):.1f} to {lo.t:.1f} C, evaporated {Me:.3f} kg",
              f"  volume at the pressure of the moment: {Vs * 1000:.0f} L = {Vs / pores:.0f} pore volumes"]
    write_output(__file__, "pack", lines)
    with open(os.path.join(ROOT, "diagrams", "data", "ch11-pack.csv"), "w", newline="\n", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["r", "t2", "t3", "t4"])
        Vs = [captured(air_after_pulses(n, P_VAC, P_STEAM, P_EXP), Vb) for n in (2, 3, 4)]
        for i in range(0, 101):
            r = i * .0011
            w.writerow([f"{1000 * r:.1f}"] + [
                f"{mixture_temperature(P_EXP, min(.985, v / (EPS * (2 * math.pi * w2) ** 1.5) * math.exp(-r * r / 2 / w2))):.3f}"
                for v in Vs])

    # lesson f: gas flow through the wrapping
    mu_ratio = 1.8e-5 / 1.35e-5                            # air at 20 C / steam at 134 C, assumed
    perm = 3.4e-6                                          # m/(Pa s) for air, assumed
    lines = [f"permeance for steam {perm * mu_ratio:.2e} m/(Pa s)"]
    steel, area, vol = constant("stainless_304_heat_capacity") / 1000, .02, .030
    for name, m in (("empty box", 0), ("box, 7.5 kg steel", 7.5), ("box, 15 kg steel", 15)):
        mc = condensate(m, steel, T0)
        q1, q2 = mc * S.vg / T_RAMP, vol * (P_EXP - P_VAC) / P_EXP / T_RAMP
        dp = (q1 + q2) / (perm * mu_ratio * area) / 1000
        lines.append(f"{name}: condensate {mc:.3f} kg, flow {q1 * 1e6:.0f} + {q2 * 1e6:.0f} mL/s")
        lines.append(f"  dp {dp:.2f} kPa, T inside {t_sat(P_EXP - dp):.2f} C;"
                     f" quarter of the area: {4 * dp:.1f} kPa, {t_sat(P_EXP - 4 * dp):.2f} C")
    lines.append("7.5 kg steel following T_sat of a linear pressure rise, full filter:")
    rate = (P_EXP - P_VAC) / T_RAMP
    for P in (84.0, 157.0, P_EXP):
        s = saturated(p=P)
        q = 7.5 * steel * (t_sat(P + .05) - t_sat(P - .05)) / .1 * rate / s.hfg * s.vg + vol / P * rate
        lines.append(f"  at {P:.0f} kPa: dp {q / (perm * mu_ratio * area) / 1000:.1f} kPa")
    write_output(__file__, "wrap", lines)

    # lesson g: metal, conduction time, drying
    rho, k = constant("stainless_304_density"), constant("stainless_304_conductivity")
    al = k / rho / (steel * 1000)
    lines = [f"steel: diffusivity {al:.2e} m2/s", "slab mm, film time s, conduction time s, Bi (h = 10 kW/m2K)"]
    for th in (1, 5, 20, 60):
        half = th / 2000
        lines.append(f"{th:4d} {rho * steel * 1000 * half / 1e4:8.2f} {half ** 2 / al:8.2f} {1e4 * half / k:8.2f}")
    lines.append("drying by the heat of load and its own water: left, x, lambda, mean hfg")
    for Pd, t0 in ((7, T0), (4, T0), (7, 40.0)):
        f, x, lam, mean = water_left(Pd, t0)
        lines.append(f"  {Pd} kPa, load from {t0:.0f} C: T_v {t_sat(Pd):.2f}, left {f:.3f},"
                     f" {x:.4f}, {lam:.3f}, {mean:.0f} kJ/kg")
    a, f = condensate(10, steel, T0), water_left(7)[0]
    lines.append(f"steel 10 kg: condensate {a:.3f} kg, left {a * f:.3f} kg,"
                 f" heat still needed {a * f * saturated(p=7).hfg:.0f} kJ")
    write_output(__file__, "metal", lines)


if __name__ == "__main__":
    main()
