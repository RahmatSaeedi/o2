"""Appendix B: interpolation in steam tables and its error.

    python companion/appB/appB_interp.py      (seconds)

Pressures kPa absolute, temperatures C, unless a name says gauge. "Table" values are first
rounded as printed, so that a reader with the page and a pencil gets the same number.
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
from bookdata import ROOT, constant, read, write_output  # noqa: E402
from ch04.ch04_states import atmosphere, slope  # noqa: E402
from steam import liquid, p_sat, saturated, t_sat, throttle, vapour, wet  # noqa: E402

K = 273.15
P_HERAT, P_KABUL = read("design", "atmospheric_pressure"), read("design", "atmospheric_pressure_kabul")

# numbers of the invented opening case (teaching assumptions)
GAUGE, T_STEAM, FLOW, BORE, LIMIT = 300.0, 146.0, 380.0, 0.0525, 25.0   # kPa gauge, C, kg/h, m, m/s


# [start: interp]
def same(x):
    return x


def inverse(x):
    return 1 / x


def inverse_kelvin(t):
    return 1 / (t + K)


def between(x, x1, x2, y1, y2, fx=same, fy=same, back=same):
    """Straight line between two rows, drawn in the coordinates fx(x), fy(y)."""
    w = (fx(x) - fx(x1)) / (fx(x2) - fx(x1))
    return back(fy(y1) + w * (fy(y2) - fy(y1)))
# [end: interp]


def worst(f, rows, fx=same, fy=same, back=same, steps=40, relative=True):
    """Largest error between neighbouring rows: (size, x). Table values not rounded."""
    best = (0.0, None)
    for a, b in zip(rows, rows[1:]):
        for i in range(1, steps):
            x = a + (b - a) * i / steps
            y = f(x)
            e = between(x, a, b, f(a), f(b), fx, fy, back) - y
            e = 100 * e / y if relative else e
            if abs(e) > abs(best[0]):
                best = (e, x)
    return best


def gas_error(p, p1, p2):
    """Relative error of the straight line in P when v is proportional to 1/P."""
    return (p - p1) * (p2 - p) / (p1 * p2)


def ratio(e):
    """P2/P1 at which the largest gas-law error, at the middle, is e: (q - 1)^2 / (4 q) = e."""
    b = 2 + 4 * e
    return (b + math.sqrt(b * b - 4)) / 2


def speed(flow, v, bore=BORE):
    """m/s for flow in kg/h and v in m3/kg."""
    return flow / 3600 * v / (math.pi * bore ** 2 / 4)


def p_limit():
    """Absolute pressure at which the opening case reaches the limit speed (bisection), kPa."""
    lo, hi = 300.0, GAUGE + P_KABUL
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if speed(FLOW, vapour(mid, T_STEAM).v) > LIMIT else (lo, mid)
    return hi


def chi_dry(p1, p2):
    """Inlet dryness at which the outlet of a valve is exactly dry saturated."""
    a = saturated(p=p1)
    return (saturated(p=p2).hg - a.hf) / a.hfg


def r(x, n):
    return round(x, n)


def opening():
    """Every step of the opening case, from values rounded as printed."""
    p = GAUGE + P_KABUL
    s300, s400 = saturated(p=300), saturated(p=400)
    a, b = saturated(p=380), saturated(p=400)
    ts_lin = between(p, 380, 400, r(a.t, 2), r(b.t, 2))
    v300 = [r(vapour(300, t).v, 4) for t in (140, 150)]
    v400s, v400 = r(s400.vg, 4), r(vapour(400, 150).v, 4)
    t400s = r(s400.t, 2)
    at300 = between(T_STEAM, 140, 150, *v300)
    at400 = between(T_STEAM, t400s, 150, v400s, v400)
    lin = between(p, 300, 400, at300, at400)
    inv = between(p, 300, 400, at300, at400, inverse)
    true = vapour(p, T_STEAM).v
    return dict(p=p, ts=ts_lin, ts_true=t_sat(p), v300=v300, t400s=t400s, v400s=v400s, v400=v400, at300=at300,
                at400=at400, lin=lin, inv=inv, true=true, wrong=s300.vg, sat=saturated(p=p).vg,
                wt300=.6, wt400=(T_STEAM - t400s) / (150 - t400s), wlin=(p - 300) / 100,
                winv=(1 / 300 - 1 / p) / (1 / 300 - 1 / 400))


T_ROWS = [0.01] + list(range(5, 201, 5))                # every printed row
P_ROWS = [1, 2, 3, 4, 5, 7.5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 120, 140, 150, 160, 180, 200, 220, 240, 260, 280, 300,
          320, 340, 360, 380, 400, 450, 500, 550, 600, 650, 700, 750, 800, 900, 1000]
P_ROWS = sorted(P_ROWS + [P_KABUL, P_HERAT, constant("standard_atmosphere_pressure"), round(p_sat(134), 2)])
LN = dict(fy=math.log, back=math.exp)


def error_rows(T_ROWS=T_ROWS, P_ROWS=P_ROWS):
    """(name, linear error, error in the better coordinate); per cent, or K for a temperature.

    h_l from T starts at 5 C: h_l is zero at 0.01 C, so a relative error there says nothing.
    """
    T = lambda name: (lambda t: getattr(saturated(t=t), name))      # noqa: E731
    P = lambda name: (lambda p: getattr(saturated(p=p), name))      # noqa: E731
    return [
        ("T: P_sat", worst(T("p"), T_ROWS), worst(T("p"), T_ROWS, inverse_kelvin, **LN)),
        ("T: v_v", worst(T("vg"), T_ROWS), worst(T("vg"), T_ROWS, inverse_kelvin, **LN)),
        ("T: h_l", worst(T("hf"), [t for t in T_ROWS if t >= 5]), None),
        ("T: h_fg", worst(T("hfg"), T_ROWS), None),
        ("T: h_v", worst(T("hg"), T_ROWS), None),
        ("P: T_sat (K)", worst(P("t"), P_ROWS, relative=False), worst(P("t"), P_ROWS, math.log, relative=False)),
        ("P: v_v", worst(P("vg"), P_ROWS), worst(P("vg"), P_ROWS, inverse)),
        ("P: h_l", worst(P("hf"), P_ROWS), worst(P("hf"), P_ROWS, math.log)),
        ("P: h_fg", worst(P("hfg"), P_ROWS), worst(P("hfg"), P_ROWS, math.log)),
    ]


SUPER_P = [10, 50, 100, 200, 300, 400, 500, 650, 800, 1000]


T_SUPER = [100] + list(range(110, 201, 10)) + [220, 250, 300]


def super_errors():
    """Largest error in P between columns, over every printed temperature: v, h, s, cp."""
    def over(n, fx):
        found = []
        for t in T_SUPER:
            ps = [p for p in SUPER_P[1:] if t_sat(p) < t]
            if len(ps) > 1:
                found.append(worst(lambda p: getattr(vapour(p, t), n), ps, fx))
        return max(found, key=lambda e: abs(e[0]))
    return [(n, over(n, same), over(n, fx)) for n, fx in (("v", inverse), ("h", same), ("s", math.log), ("cp", same))]


def t_errors(prop, lo, hi):
    """Largest error in T inside every column, from t = lo to hi; the first point is the saturated state."""
    found = []
    for p in SUPER_P[1:]:
        ts = t_sat(p)
        rows = [t for t in [ts] + [t for t in T_SUPER if t > ts] if lo <= t <= hi]
        found.append(worst(lambda t: getattr(vapour(p, max(t, ts)), prop), rows))
    return max(found, key=lambda e: abs(e[0]))


def column(prop, p, t):
    """One step in T inside the column p, with the saturated state as the first point."""
    ts = t_sat(p)
    rows = [ts] + [x for x in T_SUPER if x > ts]
    a, b = max(x for x in rows if x <= t), min(x for x in rows if x > t)
    return between(t, a, b, getattr(vapour(p, a), prop), getattr(vapour(p, b), prop))


def cp_two_way():
    """Largest error of c_p with straight lines in T and P: (per cent, C, kPa)."""
    best = (0.0, None, None)
    for a, b in zip(SUPER_P[1:], SUPER_P[2:]):
        for i in range(1, 10):
            p = a + (b - a) * i / 10
            for t in range(100, 300):
                if t > t_sat(b):
                    x = vapour(p, t).cp
                    e = 100 * (between(p, a, b, column("cp", a, t), column("cp", b, t)) / x - 1)
                    best = max(best, (abs(e), t, p))
    return best


def near_saturation(p, t, p1, p2, t2):
    """T_sat(p) < t < T_sat(p2): from the saturated state at p itself to the row t2. Returns v."""
    s = saturated(p=p)
    return between(t, s.t, t2, s.vg, between(p, p1, p2, vapour(p1, t2).v, vapour(p2, t2).v, inverse))


def plot(name, header, rows):
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows([[f"{x:.6g}" for x in row] for row in rows])
    path = os.path.join(ROOT, "diagrams", "data", name + ".csv")
    if not os.path.exists(path) or open(path, encoding="utf-8").read() != buf.getvalue():
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(buf.getvalue())


def main():
    def out(name, lines):
        print("---", name)
        write_output(__file__, name, [
            part for s in lines for part in (textwrap.wrap(s, 78, subsequent_indent="   ") if len(s) > 78 else [s])])

    o = opening()
    out("a_opening", [
        f"P = {GAUGE} + {P_KABUL} = {o['p']:.2f} kPa; T_sat table {o['ts']:.2f}, IF97 {o['ts_true']:.2f}",
        f"superheat {T_STEAM - o['ts_true']:.2f} K",
        f"300 kPa: 140, 150 C -> {o['v300']}; weight 0.6 -> {o['at300']:.5f} (IF97 {vapour(300, 146).v:.5f})",
        f"400 kPa: sat {o['t400s']} C {o['v400s']}, 150 C {o['v400']}; weight {o['wt400']:.4f}"
        f" -> {o['at400']:.5f}",
        f"   IF97 at 400 kPa, 146 C: {vapour(400, 146).v:.5f}",
        f"P weight linear {o['wlin']:.4f} -> {o['lin']:.5f}; inverse {o['winv']:.4f} -> {o['inv']:.5f}",
        f"IF97 {o['true']:.5f}; errors {100 * (o['lin'] / o['true'] - 1):.2f} %, "
        f"{100 * (o['inv'] / o['true'] - 1):.3f} %",
        f"gas-law error (P-P1)(P2-P)/(P1 P2): {100 * gas_error(o['p'], 300, 400):.2f} %; "
        f"150 kPa between 100 and 200: {100 * gas_error(150, 100, 200):.1f} %",
        f"rows 380, 400 kPa: T_sat {saturated(p=380).t:.2f}, {saturated(p=400).t:.2f}",
        f"wrong readings: saturated at 300 {o['wrong']:.4f} (+{100 * (o['wrong'] / o['true'] - 1):.1f} %); "
        f"saturated at P {o['sat']:.4f} ({100 * (o['sat'] / o['true'] - 1):.1f} %)",
        f"area {math.pi * BORE ** 2 / 4:.6f} m2; speed {speed(FLOW, r(o['inv'], 4)):.2f} (right), "
        f"{speed(FLOW, o['wrong']):.2f} (wrong) m/s; IF97 {speed(FLOW, o['true']):.2f}",
        f"limit {LIMIT:g} m/s at {FLOW * LIMIT / speed(FLOW, o['true']):.0f} kg/h, or at a pressure lower by "
        f"{o['p'] - p_limit():.1f} kPa; {speed(FLOW, vapour(GAUGE + 78.9, T_STEAM).v):.2f} m/s with 78.9 kPa outside; "
        f"2 K more: {speed(FLOW, vapour(o['p'], T_STEAM + 2).v) - speed(FLOW, o['true']):+.2f} m/s",
        f"near saturation, {o['p']:.2f} kPa and 142.5 C: {near_saturation(o['p'], 142.5, 300, 400, 150):.4f}, "
        f"IF97 {vapour(o['p'], 142.5).v:.4f}",
        f"in Herat: P {GAUGE + P_HERAT:.2f}, T_sat {t_sat(GAUGE + P_HERAT):.2f}, "
        f"v {vapour(GAUGE + P_HERAT, T_STEAM).v:.4f}",
    ])
    head = "column            linear: % (at)        better: % (at)"
    show = lambda found: [f"{n:14s} {a[0]:9.4f} ({a[1]:7.2f})  "        # noqa: E731
                          + (f"{b[0]:9.4f} ({b[1]:7.2f})" if b else "-") for n, a, b in found]
    high = [p for p in P_ROWS if p >= 100]
    out("b_errors", [head] + show(error_rows()) + ["only 110 to 150 C and 200 to 400 kPa:"] + show(
        error_rows([t for t in T_ROWS if 110 <= t <= 150], [p for p in P_ROWS if 200 <= p <= 400])) + [
        f"superheated, {n} from P: linear {a[0]:.3f} % at {a[1]:.0f}; better {b[0]:.4f} % at {b[1]:.0f}"
        for n, a, b in super_errors()] + [
        f"T direction, {n}: to 200 C {t_errors(n, 0, 200)[0]:.4f} %, 200 to 300 C {t_errors(n, 200, 300)[0]:.4f} %"
        for n in ("v", "h", "s", "cp")] + [
        "c_p, straight lines in T and P: {:.2f} % at {} C, {:.0f} kPa".format(*cp_two_way()),
        f"from 100 kPa up, linear in P: T_sat {error_rows(P_ROWS=high)[5][1][0]:.3f} K, "
        f"h_l {error_rows(P_ROWS=high)[7][1][0]:.3f} %"] + [
        f"{n} from P, all rows: linear {worst(f, P_ROWS)[0]:.3f} %, ln P {worst(f, P_ROWS, math.log)[0]:.4f} %"
        for n, f in (("s_l", lambda p: saturated(p=p).sf), ("s_v", lambda p: saturated(p=p).sg),
                     ("h_v", lambda p: saturated(p=p).hg))])
    p1, p2 = r(p_sat(130), 2), r(p_sat(135), 2)
    q = between(132, 130, 135, p1, p2)
    q2 = between(132, 130, 135, p1, p2, inverse_kelvin, **LN)
    d2 = (slope(132.51) - slope(132.49)) / .02
    out("c_line", [
        f"P(130) {p1}, P(135) {p2}: at 132 linear {q:.2f}, log {q2:.3f}, IF97 {p_sat(132):.3f}",
        f"P'' at 132.5 {d2:.4f}: estimate {d2 * 2 * 3 / 2:.3f}, error {q - p_sat(132):.3f} kPa; "
        f"slope {slope(132):.3f} kPa/K, in temperature {(q - p_sat(132)) / slope(132):.3f} K",
    ])

    # examples and exercises
    a, b = saturated(p=70), saturated(p=80)
    pk = 78.9
    lin = between(pk, 70, 80, r(a.t, 2), r(b.t, 2))
    log = between(pk, 70, 80, r(a.t, 2), r(b.t, 2), math.log)
    h1 = r(saturated(p=800).hg, 1)
    h150, h160, h170 = (r(vapour(400, t).h, 1) for t in (150, 160, 170))
    t2 = between(h1, h150, h160, 150, 160)
    x = wet(320, .96)
    s180, s200 = saturated(p=180), saturated(p=200)
    out("d_examples", [
        f"1: P {pk}: T(70) {a.t:.2f}, T(80) {b.t:.2f}: linear {lin:.2f}, log {log:.2f}, IF97 {t_sat(pk):.2f}",
        f"   mean slope 1/{(80 - 70) / (b.t - a.t):.3f} kPa/K; Kabul standard {t_sat(P_KABUL):.2f}",
        f"2: wet 320 kPa, 0.96: v {x.v:.4f}, h {x.h:.1f}, rho {1 / x.v:.3f}; "
        f"vg {saturated(p=320).vg:.4f}, hf {saturated(p=320).hf:.1f} hfg {saturated(p=320).hfg:.1f}",
        f"3: h1 {h1}; 400 kPa: h150 {h150}, h160 {h160}, h170 {h170}; T2 {t2:.2f}, "
        f"IF97 {throttle(800, 400, chi1=1).t:.2f}, superheat {throttle(800, 400, chi1=1).superheat:.2f}",
        f"   inlet dryness 0.99: {throttle(800, 400, chi1=.99).t:.1f} C; dry saturated outlet at inlet "
        f"{chi_dry(800, 400):.4f}; inlet 0.97: outlet {throttle(800, 400, chi1=.97).chi:.3f}, "
        f"{throttle(800, 400, chi1=.97).t:.1f} C",
    ])
    e = [saturated(t=t) for t in (80, 85)]
    v2 = [vapour(200, t).v for t in (130, 140)]
    p45 = 45.0
    gH, gK = p_sat(121.1) - P_HERAT, p_sat(121.1) - P_KABUL
    zc = 1400.0
    out("e_exercises", [
        f"1: gauge at 121.1 C: Herat {gH:.1f}, Kabul {gK:.1f}",
        f"2: h_l(82) from {e[0].hf:.1f}, {e[1].hf:.1f}: {between(82, 80, 85, r(e[0].hf, 1), r(e[1].hf, 1)):.2f}, "
        f"IF97 {saturated(t=82).hf:.2f}",
        f"3: T_sat({p45}) from {saturated(p=40).t:.2f}, {saturated(p=50).t:.2f}: "
        f"{between(p45, 40, 50, r(saturated(p=40).t, 2), r(saturated(p=50).t, 2)):.2f}, "
        f"log {between(p45, 40, 50, r(saturated(p=40).t, 2), r(saturated(p=50).t, 2), math.log):.2f}, "
        f"IF97 {t_sat(p45):.2f}",
        f"4: v(200 kPa,136 C) from {v2[0]:.4f}, {v2[1]:.4f}: "
        f"{between(136, 130, 140, r(v2[0], 4), r(v2[1], 4)):.4f}, IF97 {vapour(200, 136).v:.4f}",
        f"5: density at 230 kPa: v220 {saturated(p=220).vg:.4f}, v240 {saturated(p=240).vg:.4f}; "
        f"lin {between(230, 220, 240, r(saturated(p=220).vg, 4), r(saturated(p=240).vg, 4)):.5f}, "
        f"inv {between(230, 220, 240, r(saturated(p=220).vg, 4), r(saturated(p=240).vg, 4), inverse):.5f}, "
        f"IF97 {saturated(p=230).vg:.5f}",
        f"6: flash 304.2 -> Kabul {throttle(p_sat(134), P_KABUL, t1=None, chi1=0).chi:.4f}; "
        f"h_l {saturated(t=134).hf:.1f}, {saturated(p=P_KABUL).hf:.1f}, h_fg {saturated(p=P_KABUL).hfg:.1f}",
        f"7: step for 0.1 % error in P at 134: P''/P = {(slope(134.01) - slope(133.99)) / .02 / p_sat(134):.6f}; "
        f"h = {math.sqrt(8 * .001 * p_sat(134) / ((slope(134.01) - slope(133.99)) / .02)):.2f} K",
        f"8: z {zc}: P {atmosphere(zc):.2f}; rows 1250 {atmosphere(1250):.2f}, 1500 {atmosphere(1500):.2f}; "
        f"T {t_sat(atmosphere(zc)):.2f}; rows {t_sat(atmosphere(1250)):.2f} {t_sat(atmosphere(1500)):.2f}",
        f"9: ratio P2/P1 for 1 % at the middle: {ratio(.01):.3f}",
        f"compressed liquid 20 C: rho sat {1 / saturated(t=20).vf:.2f}, at 1500 kPa {1 / liquid(1500, 20).v:.2f}",
        f"   h sat {saturated(t=20).hf:.2f}, at 1500 kPa {liquid(1500, 20).h:.2f}; "
        f"v_l (P - P_sat) = {saturated(t=20).vf * (1500 - p_sat(20)):.2f} kJ/kg",
        "gas law below 50 kPa, saturated: " + ", ".join(
            f"{p} kPa {100 * (.461526 * (t_sat(p) + K) / p / saturated(p=p).vg - 1):+.2f} %" for p in (10, 30, 50)),
    ])
    lin5 = lambda t, h: between(t, h * math.floor(t / h), h * math.floor(t / h) + h,   # noqa: E731
                                p_sat(h * math.floor(t / h)), p_sat(h * math.floor(t / h) + h))
    plot("appB-error", ["t", "ten", "five"], [
        (t / 4, 100 * (lin5(t / 4, 10) / p_sat(t / 4) - 1), 100 * (lin5(t / 4, 5) / p_sat(t / 4) - 1))
        for t in range(480, 601)])
    plot("appB-saturation", ["t", "p"], [(t / 2, p_sat(t / 2)) for t in range(260, 303)])


if __name__ == "__main__":
    main()
