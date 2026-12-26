"""Chapter 4: pressure, altitude, saturation, wet steam, throttling, steam with air.

    python companion/ch04/ch04_states.py

Properties: companion/steam (IAPWS-IF97). Every pressure is absolute, kPa, unless
its name says gauge; temperatures in C, energies in kJ/kg.
"""
from __future__ import annotations

import csv
import io
import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import ROOT, constant, publish, write_output  # noqa: E402
from steam import liquid, p_sat, saturated, t_sat, throttle, vapour, wet  # noqa: E402

R = constant("gas_constant")
G = constant("standard_gravity")
P0 = constant("standard_atmosphere_pressure")
T0 = constant("standard_atmosphere_temperature")
LAPSE = constant("standard_atmosphere_lapse_rate")
M_AIR = constant("molar_mass_dry_air") / 1000
M_W = constant("molar_mass_water") / 1000
HERAT, KABUL = constant("elevation_herat"), constant("elevation_kabul")
K = 273.15

# numbers of the invented trial sterilizer (teaching assumptions)
GAUGE, THERMO, DOOR = 203.0, 128.0, 0.36      # kPa gauge, C, m2
SOURCE, INLET, CHAMBER_T, CHI = 500.0, 320.0, 134.0, 0.97


# [start: states]
def atmosphere(z):
    """Pressure of the standard atmosphere (kPa) at elevation z (m)."""
    return P0 * (1 - LAPSE * z / T0) ** (M_AIR * G / (R * LAPSE))


def steam_temperature(gauge, p_atm, y_air=0.0):
    """Temperature (C) at which steam mixed with air is saturated."""
    return t_sat((1 - y_air) * (gauge + p_atm))


def air_fraction(gauge, p_atm, t):
    """Mole fraction of air when saturated steam and air are at t (C)."""
    return 1 - p_sat(t) / (gauge + p_atm)


def slope(t):
    """dP_sat/dT (kPa/K) from Clausius-Clapeyron."""
    s = saturated(t=t)
    return s.hfg / ((t + K) * (s.vg - s.vf))
# [end: states]


def isothermal_atmosphere(z):
    return P0 * math.exp(-M_AIR * G * z / (R * T0))


def compressibility(t):
    s = saturated(t=t)
    return 1000 * s.p * s.vg * M_W / (R * (t + K))


def dryness_from_throttling(p1, p2, t2):
    """Dryness at p1 from the temperature measured after throttling to p2."""
    s = saturated(p=p1)
    return (vapour(p2, t2).h - s.hf) / s.hfg


def air_mole_fraction(w):
    """Mole fraction of air when the mass fraction of air is w."""
    return (w / M_AIR) / (w / M_AIR + (1 - w) / M_W)


def air_fraction_real_steam(gauge, p_atm, t):
    """Mole fraction of air with the steam moles from the IF97 density, not from the gas law."""
    n_s = 1 / saturated(t=t).vg / M_W
    n_a = (gauge + p_atm - p_sat(t)) * 1000 / (R * (t + K))
    return n_a / (n_a + n_s)


def plot(name, header, rows):
    folder = os.path.join(ROOT, "diagrams", "data")
    os.makedirs(folder, exist_ok=True)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows([[f"{x:.6g}" for x in r] for r in rows])
    path = os.path.join(folder, name + ".csv")
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != buf.getvalue():
        with open(path, "w", encoding="utf-8", newline="\n") as fh:      # unchanged data keep their date
            fh.write(buf.getvalue())


def main():
    pH, pK = atmosphere(HERAT), atmosphere(KABUL)

    def out(name, lines):
        print("---", name)
        write_output(__file__, name, [
            part for s_ in lines for part in (textwrap.wrap(s_, 78, subsequent_indent="   ") if len(s_) > 78 else [s_])])

    out("a_pressure", [
        f"P_atm (kPa): sea {P0:.3f}, Herat {pH:.2f}, Kabul {pK:.2f}",
        f"gauge {GAUGE}: absolute sea {GAUGE + P0:.2f}, Herat {GAUGE + pH:.2f}, Kabul {GAUGE + pK:.2f}",
        f"door {DOOR} m2: at {GAUGE} kPa gauge {GAUGE * DOOR:.2f} kN = {GAUGE * DOOR / G:.2f} t",
        f"door at 5 kPa absolute, Herat: gauge {5 - pH:.2f} kPa, force {(5 - pH) * DOOR:.2f} kN",
        f"door at 5 kPa absolute, Kabul: gauge {5 - pK:.2f} kPa",
        f"gauge -70 kPa: absolute Herat {pH - 70:.2f}, Kabul {pK - 70:.2f} kPa",
        f"ratio of those two {(pH - 70) / (pK - 70):.3f}",
        f"water column 1 m: {1000 * G / 1000:.3f} kPa",
        f"steam at 134 C, 1 m high: {G / saturated(t=134).vg:.1f} Pa",
    ])

    ex = M_AIR * G / (R * LAPSE)
    rho0 = P0 * 1000 * M_AIR / (R * T0)
    warm = lambda z, d: P0 * (1 - LAPSE * z / (T0 + d)) ** (M_AIR * G / (R * LAPSE))  # noqa: E731
    out("b_altitude", [
        f"exponent {ex:.4f}; scale height {R * T0 / (M_AIR * G):.0f} m; rho at sea level {rho0:.4f} kg/m3",
        f"straight line, Herat: {rho0 * G * HERAT / 1000:.2f} kPa lost -> {P0 - rho0 * G * HERAT / 1000:.2f}",
        "z (m)  1-Gz/T0   ratio    P (kPa)   isothermal",
        *[f"{z:6.0f} {1 - LAPSE * z / T0:.5f} {atmosphere(z) / P0:.4f} {atmosphere(z):8.2f}"
          f" {isothermal_atmosphere(z):8.2f}" for z in (0, HERAT, KABUL)],
        f"sea level 15 K warmer: Herat {warm(HERAT, 15):.2f}, Kabul {warm(KABUL, 15):.2f} kPa",
    ])
    plot("ch04-atmosphere", ["z", "p", "iso"],
         [(z, atmosphere(z), isothermal_atmosphere(z)) for z in range(0, 3001, 100)])

    out("c_saturation", [
        "P (kPa)   T_sat (C)",
        *[f"{p:8.3f} {t_sat(p):9.3f}" for p in (5, 20, pK, pH, P0, 200, GAUGE + pK, GAUGE + pH, GAUGE + P0, 500)],
        "gauge pressure (kPa) for a chosen saturation temperature: sea, Herat, Kabul",
        *[f"{t:6.1f} C, P_sat {p_sat(t):.2f}: {p_sat(t) - P0:.2f} {p_sat(t) - pH:.2f} {p_sat(t) - pK:.2f}"
          for t in (121.1, 134)],
        f"P_sat at 20, 60, 100 C: {p_sat(20):.3f}, {p_sat(60):.2f}, {p_sat(100):.2f}",
        f"mean slope 133..135 C: {(p_sat(135) - p_sat(133)) / 2:.3f} kPa/K; Herat {P0 - pH:.2f} kPa / 8.9 = "
        f"{(P0 - pH) / 8.9:.2f} K; P_sat(133) {p_sat(133):.2f}, P_sat(135) {p_sat(135):.2f}",
        f"air pressure Kabul/sea {pK / P0:.3f}, sea/Kabul {P0 / pK:.3f}",
        f"P_sat(100)/P_sat(20) = {p_sat(100) / p_sat(20):.1f}; (373.15/293.15) = {373.15 / 293.15:.3f}",
    ])
    plot("ch04-saturation", ["t", "p"], [(t, p_sat(t)) for t in range(0, 161, 2)])

    rows = [saturated(t=t) for t in (20, 60, 100, 120, 121.1, 130, 134, 135, 140, 150)]
    a, b = saturated(t=130), saturated(t=140)
    lin = (a.p + b.p * 1) / 2 + (134 - 135) / 10 * (b.p - a.p)
    xf = lambda t: 1 / (t + K)  # noqa: E731
    w = (xf(134) - xf(130)) / (xf(140) - xf(130))
    log = math.exp(math.log(a.p) + w * math.log(b.p / a.p))
    curv = (slope(134.01) - slope(133.99)) / 0.02
    out("d_pressure_table", [
        "   p        t        vg       hf       hfg       hg      sf     sg",
        *[f"{q.p:7.2f} {q.t:7.2f} {q.vg:9.4f} {q.hf:7.2f} {q.hfg:8.2f} {q.hg:8.2f} {q.sf:.4f} {q.sg:.4f}"
          for q in (saturated(p=x) for x in (5, pK, pH, P0, 200, 300, 320, 500, 800))],
        f"chord 120..150 at 134 C: {p_sat(120) + 14 / 30 * (p_sat(150) - p_sat(120)):.2f}, "
        f"error {p_sat(120) + 14 / 30 * (p_sat(150) - p_sat(120)) - p_sat(134):.2f}",
        f"release tests: P_sat(300 K) {p_sat(300 - K):.8f} kPa; T_sat(100 kPa) {t_sat(100) + K:.6f} K",
    ])
    out("d_table", [
        "   t       p        vf         vg       hf       hg      hfg      sf      sg",
        *[f"{s.t:5.1f} {s.p:8.3f} {s.vf:.7f} {s.vg:9.5f} {s.hf:7.2f} {s.hg:8.2f} {s.hfg:8.2f}"
          f" {s.sf:.4f} {s.sg:.4f}" for s in rows],
        f"P_sat(134) from 130 and 140: linear {lin:.2f}, log {log:.3f}, IF97 {p_sat(134):.3f}",
        f"error linear {100 * (lin / p_sat(134) - 1):.2f} %, log {100 * (log / p_sat(134) - 1):.3f} %",
        f"weight w = {w:.4f}; second derivative {curv:.4f} kPa/K2; estimate {4 * 6 / 2 * curv:.2f} kPa",
        f"hfg(134) linear {a.hfg + .4 * (b.hfg - a.hfg):.2f}, IF97 {saturated(t=134).hfg:.2f}",
        f"vg/vf at 100 C {saturated(t=100).vg / saturated(t=100).vf:.0f}",
        f"T from gauge {GAUGE} in Herat, linear in 130..140: "
        f"{130 + 10 * (GAUGE + pH - a.p) / (b.p - a.p):.2f}, IF97 {t_sat(GAUGE + pH):.2f}",
        f"density of steam 134 C {1 / saturated(t=134).vg:.3f}, water {1 / saturated(t=134).vf:.1f} kg/m3",
    ])

    s = saturated(t=134)
    cold = liquid(s.p, 20)
    hot = vapour(s.p, 144)
    m, c = 10.0, 0.5
    q = m * c * (134 - 20)
    out("e_enthalpy", [
        f"at {s.p:.2f} kPa: h(20) {cold.h:.2f}, hl {s.hf:.2f}, hv {s.hg:.2f}, hfg {s.hfg:.2f}",
        f"heating 20 to 134: {s.hf - cold.h:.2f} kJ/kg; ratio latent/sensible {s.hfg / (s.hf - cold.h):.2f}",
        f"superheat 10 K: {hot.h - s.hg:.2f} kJ/kg = {100 * (hot.h - s.hg) / s.hfg:.2f} % of hfg",
        f"P(vv-vl) = {s.p * (s.vg - s.vf):.1f} kJ/kg = {100 * s.p * (s.vg - s.vf) / s.hfg:.1f} % of hfg",
        f"steel {m} kg, c {c}: Q = {q:.0f} kJ, steam {q / s.hfg:.4f} kg",
        f"same with steam cooling from 144 to 134 as gas only: {q / (hot.h - s.hg):.1f} kg",
        f"volume condensed {q / s.hfg * s.vg * 1000:.0f} L",
    ])
    out("e_states", [
        "   t        p        vf         vg       hf      hfg       hg      sf      sg",
        *[f"{q.t:6.2f} {q.p:7.2f} {q.vf:.7f} {q.vg:8.4f} {q.hf:7.2f} {q.hfg:8.2f} {q.hg:8.2f} {q.sf:.4f} {q.sg:.4f}"
          for q in (saturated(t=20), saturated(t=121.1), saturated(t=128), s,
                    saturated(p=INLET), saturated(p=SOURCE))],
        "one phase:  p        t         v         h        s",
        *[f"{n:10s} {p:7.2f} {q_t:7.2f} {q.v:.7f} {q.h:8.2f} {q.s:.4f}" for n, p, q_t, q in (
            ("liquid", s.p, 20, cold), ("superheat", s.p, 144, hot),
            ("superheat", INLET, throttle(SOURCE, INLET, chi1=1).t, vapour(INLET, throttle(SOURCE, INLET, chi1=1).t)),
            ("superheat", pH, throttle(s.p, pH, chi1=1).t, vapour(pH, throttle(s.p, pH, chi1=1).t)))],
        f"cp at saturation: 320 kPa {vapour(INLET, t_sat(INLET)).cp:.3f}, 304.2 {vapour(s.p, 134.0001).cp:.3f}, "
        f"300 {vapour(300, t_sat(300)).cp:.3f}, Herat {vapour(pH, t_sat(pH)).cp:.3f}; mean 134..144 "
        f"{(hot.h - s.hg) / 10:.3f}, Herat 97..106 {(vapour(pH, 106).h - saturated(p=pH).hg) / (106 - t_sat(pH)):.3f}, "
        f"97..124 {(s.hg - saturated(p=pH).hg) / (throttle(s.p, pH, chi1=1).t - t_sat(pH)):.3f}",
    ])
    pts = [(0, 20), (s.hf - cold.h, 134), (s.hg - cold.h, 134), (vapour(s.p, 200).h - cold.h, 200)]
    plot("ch04-heating", ["q", "t"], pts)

    x = wet(s.p, CHI)
    out("f_wet", [
        f"chi {CHI} at 134 C: v {x.v:.4f}, h {x.h:.2f}, s {x.s:.4f}",
        f"heat to saturated liquid chi*hfg = {CHI * s.hfg:.2f} kJ/kg",
        f"volume share of water {(1 - CHI) * s.vf / x.v:.3e}; per m3 {1e6 * (1 - CHI) * s.vf / x.v:.0f} mL",
        f"steam for {q:.0f} kJ: {q / (CHI * s.hfg):.4f} kg against {q / s.hfg:.4f}",
        f"liquid carried in {(1 - CHI) * q / (CHI * s.hfg):.4f} kg",
        f"dryness at which half the volume is water: {s.vf / (s.vf + s.vg):.5f}",
    ])

    h1 = 0.001
    num = (p_sat(134 + h1) - p_sat(134 - h1)) / (2 * h1)
    lnp = p_sat(100) * math.exp(s.hfg * M_W * 1000 / R * (1 / 373.15 - 1 / 407.15))
    out("g_entropy", [
        f"hfg/T = {s.hfg / 407.15:.4f}; sv - sl = {s.sg - s.sf:.4f} kJ/(kg K)",
        f"slope at 134 C: Clausius-Clapeyron {slope(134):.4f}, saturation equation {num:.4f} kPa/K",
        f"slope at 128 C {slope(128):.4f}; at 100 C {slope(100):.4f} kPa/K",
        f"with ideal gas and vl = 0: {s.hfg * s.p * M_W * 1000 / (R * 407.15 ** 2):.4f} kPa/K",
        f"altitude Herat: {P0 - pH:.2f} kPa / slope = {(P0 - pH) / slope(134):.2f} K",
        f"direct: {t_sat(GAUGE + P0) - t_sat(GAUGE + pH):.2f} K",
        f"heat 1 kJ from 134 C to 100 C: entropy {1000 / 373.15 - 1000 / 407.15:.4f} J/K",
        f"P_sat(134) from P_sat(100), constant hfg of 134: {lnp:.1f} kPa",
    ])

    plot("ch04-ts", ["t", "sl", "sv"],
         [(t, saturated(t=t).sf, saturated(t=t).sg) for t in range(20, 201, 5)])

    cases = [(SOURCE, INLET, z) for z in (0.95, 0.97, 0.98, 0.99, 1.0)] + [(p_sat(134), pH, 1.0)]
    lines = []
    for p1, p2, z in cases:
        r = throttle(p1, p2, chi1=z)
        lines.append(f"{p1:6.1f} -> {p2:6.2f}, chi1 {z:.3f}: h {r.h:.2f}, t {r.t:.2f}, "
                     + (f"chi2 {r.chi:.4f}" if r.chi else f"superheat {r.superheat:.2f} K"))
    q1, q2 = saturated(p=SOURCE), saturated(p=INLET)
    c1 = throttle(SOURCE, INLET, chi1=1)
    cp = vapour(INLET, c1.t).cp
    out("h_throttling", [
        *lines,
        *[f"P {q.p:.0f}: t {q.t:.2f} hl {q.hf:.2f} hfg {q.hfg:.2f} hv {q.hg:.2f} sl {q.sf:.4f} sv {q.sg:.4f}"
          for q in (q1, q2)],
        f"chi1 for dry saturated outlet: {(q2.hg - q1.hf) / q1.hfg:.4f}",
        f"why drier, per kg: vapour {CHI * (q1.hg - q2.hg):.2f} + drops {(1 - CHI) * (q1.hf - q2.hf):.2f} = "
        f"{CHI * (q1.hg - q2.hg) + (1 - CHI) * (q1.hf - q2.hf):.2f} kJ; / hfg2 = "
        f"{(CHI * (q1.hg - q2.hg) + (1 - CHI) * (q1.hf - q2.hf)) / q2.hfg:.4f}",
        f"cp at saturation {INLET:.0f}: {vapour(INLET, q2.t).cp:.3f}; estimate "
        f"{(q1.hg - q2.hg) / vapour(INLET, q2.t).cp:.2f} K; cp at outlet {cp:.3f}",
        f"s in {wet(SOURCE, CHI).s:.4f}, out {wet(INLET, throttle(SOURCE, INLET, chi1=CHI).chi).s:.4f}",
        f"kinetic energy at 30 m/s: {30 ** 2 / 2000:.2f} kJ/kg; at 200 m/s {200 ** 2 / 2000:.0f}",
        f"lowest dryness the test sees, Herat: {(saturated(p=pH).hg - q1.hf) / q1.hfg:.4f}",
        f"Herat: hl {saturated(p=pH).hf:.2f} hfg {saturated(p=pH).hfg:.2f} hv {saturated(p=pH).hg:.2f}",
    ])
    plot("ch04-dome", ["p", "hl", "hv", "x97"],
         [(p, saturated(p=p).hf, saturated(p=p).hg, wet(p, .97).h)
          for p in range(50, 1001, 10)])
    plot("ch04-t140", ["p", "h"], [(p, vapour(p, 140).h) for p in (50, 100, 150, 200, 250, 300, 350, p_sat(140))])

    out("i_ideal", [
        "t (C)   Z of saturated steam",
        *[f"{t:6.1f}  {compressibility(t):.4f}" for t in (20, 60, 100, 121.1, 134, 150, 180)],
        f"134 C: v ideal {R * 407.15 / (M_W * 1000) / s.p:.4f}, IF97 {s.vg:.4f} m3/kg",
        f"at 134 C and 50 kPa: Z = {50 * vapour(50, 134).v * M_W * 1000 / (R * 407.15):.4f}",
        f"Z({SOURCE:.0f} kPa sat) = {compressibility(t_sat(SOURCE)):.4f}",
    ])
    plot("ch04-z", ["t", "z"], [(t, compressibility(t)) for t in range(20, 201, 5)])

    P = GAUGE + pH
    y = air_fraction(GAUGE, pH, THERMO)
    pa = y * P
    left = pH * (THERMO + K) / (20 + K)
    dyT, dyP = slope(THERMO) / P, p_sat(THERMO) / P ** 2
    out("j_air", [
        f"P = {P:.2f}; card {t_sat(GAUGE + P0):.2f}, no air {t_sat(P):.2f}, thermometer {THERMO}",
        f"P_sat({THERMO:.0f}) = {p_sat(THERMO):.2f}; y_a = {y:.4f}; p_a = {pa:.2f} kPa",
        f"air never removed, heated 20 -> 128 C: {left:.1f} kPa; share left {pa / left:.3f}",
        f"air density in chamber {pa * 1000 * M_AIR / (R * (THERMO + K)):.3f}, "
        f"before {pH * 1000 * M_AIR / (R * 293.15):.3f} kg/m3",
        "y_a    p_s (kPa)   T Herat    fall (K)",
        *[f"{v:.2f}  {(1 - v) * P:8.2f} {steam_temperature(GAUGE, pH, v):9.2f}"
          f" {t_sat(P) - steam_temperature(GAUGE, pH, v):8.2f}" for v in (0, .01, .05, .1, .15, .2, .3)],
        f"small-air rule, 1 %: {.01 * P / slope(t_sat(P)):.2f} K, slope {slope(t_sat(P)):.3f} kPa/K",
        f"dy/dT = {dyT:.4f} 1/K, dy/dP = {dyP:.5f} 1/kPa; for 0.5 K and 3 kPa: "
        f"{dyT * .5:.4f}, {dyP * 3:.4f}, together {math.hypot(dyT * .5, dyP * 3):.4f}",
        f"raise pressure until 134 C with the same air: p_a {pa * 407.15 / 401.15:.2f}, total "
        f"{pa * 407.15 / 401.15 + p_sat(134):.1f}, gauge {pa * 407.15 / 401.15 + p_sat(134) - pH:.1f}",
        f"0.5 % air: fall {t_sat(P) - steam_temperature(GAUGE, pH, .005):.2f} K",
        f"0.5 % of the MASS is air: mole fraction {air_mole_fraction(.005):.5f}, fall "
        f"{t_sat(P) - steam_temperature(GAUGE, pH, air_mole_fraction(.005)):.2f} K",
        f"near zero air: u(y) = {math.hypot(slope(t_sat(P)) / P * .5, 3 / P):.4f}, twice {2 * math.hypot(slope(t_sat(P)) / P * .5, 3 / P):.3f}",
        f"steam moles from the IF97 density: {1 / saturated(t=THERMO).vg / M_W:.2f}, air {pa * 1000 / (R * (THERMO + K)):.2f} "
        f"mol/m3: y_a {air_fraction_real_steam(GAUGE, pH, THERMO):.4f}",
        f"1 kPa of weather at 134 C: {1 / slope(134):.3f} K",
        f"if no air: thermometer off by {t_sat(P) - THERMO:.2f} K, or gauge {P - p_sat(THERMO):.1f} kPa",
    ])
    plot("ch04-air", ["y", "sea", "herat", "kabul"],
         [(100 * v, *(steam_temperature(GAUGE, z, v) for z in (P0, pH, pK))) for v in
          [i / 100 for i in range(0, 31)]])

    r2 = throttle(SOURCE, INLET, chi1=CHI)
    r3 = throttle(SOURCE, s.p, chi1=CHI)
    ex4 = throttle(s.p, pH, chi1=1)
    fl = (s.hf - saturated(p=pH).hf) / saturated(p=pH).hfg
    st = [("source", SOURCE, wet(SOURCE, CHI)), ("inlet", INLET, wet(INLET, r2.chi)),
          ("chamber in", s.p, wet(s.p, r3.chi)), ("condensate", s.p, wet(s.p, 0)),
          ("chamber steam", s.p, wet(s.p, 1))]
    e = vapour(pH, ex4.t)
    out("k_points", [
        "point            P    gauge      t     chi        v        h       s",
        *[f"{n:14s} {p:6.1f} {p - pH:7.1f} {w_.t:7.2f} {w_.chi:.4f} {w_.v:9.5f} {w_.h:8.2f} {w_.s:.4f}"
          for n, p, w_ in st],
        f"exhaust        {pH:6.1f} {0:7.1f} {ex4.t:7.2f} superh {e.v:9.5f} {e.h:8.2f} {e.s:.4f}",
        f"superheat of exhaust {ex4.superheat:.2f} K",
        f"heat given per kg entering: {r3.h - s.hf:.2f} kJ; steel needs {q / (r3.h - s.hf):.4f} kg",
        f"condensate let down to Herat atmosphere: vapour share {fl:.4f}",
    ])

    # worked examples and exercises
    pk = 80 + pK
    out("m_examples", [
        "Example 1, Kabul: " + ", ".join(f"{t} C -> {p_sat(t) - pK:.1f} kPa gauge" for t in (121.1, 134)),
        f"  5 kPa absolute -> {5 - pK:.1f}; sea-level card 5 kPa -> {5 - P0:.1f} (absolute {pK + 5 - P0:.1f})",
        f"  switch left at 104.4 gauge: T = {t_sat(104.4 + pK):.2f}; at 202.9: {t_sat(202.9 + pK):.2f}",
        f"  force on the door {DOOR} m2 at 202.9 gauge {202.9 * DOOR:.1f} kN, at 222.6 {222.6 * DOOR:.1f} kN",
        f"Example 2: outlet 106 C at Herat: h {vapour(pH, 106).h:.2f}, chi "
        f"{dryness_from_throttling(500, pH, 106):.4f}",
        f"  outlet 105 C: h {vapour(pH, 105).h:.2f}, chi {dryness_from_throttling(500, pH, 105):.4f}; "
        f"cp near there {vapour(pH, 106).cp:.3f}",
        f"Example 3, pressure cooker Kabul 80 gauge: P {pk:.2f}, T {t_sat(pk):.2f}, "
        f"open {t_sat(pK):.2f}",
        f"  thermometer 110: P_sat {p_sat(110):.2f}, y_a {1 - p_sat(110) / pk:.4f}",
    ])
    z3 = 2500
    p3 = atmosphere(z3)
    s200 = saturated(p=200)
    mixV = 0.5
    ma = 0.1 * 200 * 1000 * mixV * M_AIR / (R * (t_sat(180) + K))
    out("n_exercises", [
        f"1: -60 gauge Herat {pH - 60:.2f}, Kabul {pK - 60:.2f}; T_sat {t_sat(pH - 60):.2f}, {t_sat(pK - 60):.2f}",
        f"2: z 2500: ratio {p3 / P0:.4f} P {p3:.2f} T {t_sat(p3):.2f}",
        f"3: v(125) linear from 120,130: {(saturated(t=120).vg + saturated(t=130).vg) / 2:.4f}, "
        f"IF97 {saturated(t=125).vg:.4f}, geometric "
        f"{math.sqrt(saturated(t=120).vg * saturated(t=130).vg):.4f}",
        f"4: 250 kPa, 135 C: T_sat {t_sat(250):.2f}; h {vapour(250, 135).h:.1f}; "
        f"350 kPa, 135 C: T_sat {t_sat(350):.2f}",
        f"5: 25 kg steel 25 -> 121.1: Q {25 * .5 * 96.1:.1f} kJ, dry {25 * .5 * 96.1 / saturated(t=121.1).hfg:.3f}, "
        f"chi .95 {25 * .5 * 96.1 / (.95 * saturated(t=121.1).hfg):.3f} kg",
        f"6: 0.5 m3 with 1 kg at 200 kPa: chi {(0.5 - s200.vf) / (s200.vg - s200.vf):.4f}, "
        f"vv {s200.vg:.4f}, h {wet(200, (0.5 - s200.vf) / (s200.vg - s200.vf)).h:.1f}",
        f"7: 800 -> 300, chi .97: h {wet(800, .97).h:.2f}, chi2 {throttle(800, 300, chi1=.97).chi:.4f}; "
        f"dry: {throttle(800, 300, chi1=1).superheat:.2f} K, t {throttle(800, 300, chi1=1).t:.2f}",
        f"   800: hl {saturated(p=800).hf:.2f} hfg {saturated(p=800).hfg:.2f}; 300: hl {saturated(p=300).hf:.2f}"
        f" hfg {saturated(p=300).hfg:.2f} hv {saturated(p=300).hg:.2f} cp {vapour(300, t_sat(300)).cp:.3f}",
        f"8: 200 kPa, y_a .1: T {t_sat(180):.2f}; pure {t_sat(200):.2f}; air in 0.5 m3 {ma * 1000:.1f} g",
        f"9: air at 25 C compressed to 134: Herat all air left, y_a at total: p_a "
        f"{pH * 407.15 / 298.15:.2f}, total for 134 {pH * 407.15 / 298.15 + p_sat(134):.1f}, "
        f"gauge {pH * 407.15 / 298.15 + p_sat(134) - pH:.1f}",
        f"10: slope at 121.1 {slope(121.1):.3f} kPa/K; Kabul-sea {(P0 - pK) / slope(121.1):.2f} K, "
        f"direct {121.1 - t_sat(p_sat(121.1) - P0 + pK):.2f} K",
    ])

    rec = lambda v, u, n: {"value": round(v, 4), "unit": u, "note": n, "tag": "computed",  # noqa: E731
                           "source": "companion/ch04/ch04_states.py", "retrieved": "2026-12-25"}
    publish("ch04", {
        "atmospheric_pressure_herat": rec(pH, "kPa", "standard atmosphere at the elevation of Herat, absolute"),
        "atmospheric_pressure_kabul": rec(pK, "kPa", "standard atmosphere at the elevation of Kabul, absolute"),
        "boiling_temperature_herat": rec(t_sat(pH), "C", "saturation temperature at the standard pressure of Herat"),
        "boiling_temperature_kabul": rec(t_sat(pK), "C", "saturation temperature at the standard pressure of Kabul"),
    })


if __name__ == "__main__":
    main()
