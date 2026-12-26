"""Chapter 6: every printed number and the data of the figures.

    python companion/ch06/ch06_results.py
"""
import csv
import math
import os
import textwrap

from ch06_flow import (G, HERE, LARGE, PATM, SMALL, Line, Pump, area, bisect, duty, friction, gas_drop, gas_drop_full,
                       gas_limit, npsha, operating, p_sat, reynolds, saturated, viscosity, water, write_output)

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")


def save(name, head, rows):
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, f"ch06-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(",".join(head) + "\n")
        for r in rows:
            fh.write(",".join("nan" if v is None else f"{v:.6g}" for v in r) + "\n")


def emit(name, lines):
    out = []
    for s in lines:
        out += textwrap.wrap(s, 77, subsequent_indent="      ", replace_whitespace=False) if len(s) > 78 else [s]
    write_output(__file__, name, out)


def nikuradse():
    with open(os.path.join(HERE, "ch06_nikuradse.csv"), encoding="utf-8") as fh:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def lessons_a_to_c():
    rho, mu = water(20)
    r5, m5 = water(5)
    r60, m60 = water(60)
    out = [f"water 20 C: rho {rho:.2f} kg/m3, mu {mu * 1e3:.4f} mPa s, nu {mu / rho * 1e6:.4f} mm2/s",
           f"water  5 C: rho {r5:.2f}, mu {m5 * 1e3:.4f}; 60 C: rho {r60:.2f}, mu {m60 * 1e3:.4f}",
           f"rho g at 20 C = {rho * G:.0f} Pa/m; 1 atm = {PATM * 1e3 / rho / G:.2f} m of water",
           "a. velocity of 6 m3/h"]
    v = 6 / 3600
    u = {d: v / area(d) for d in (.035, .052)}
    for d in u:
        out.append(f"  d {d * 1e3:.0f} mm: A {area(d) * 1e4:.3f} cm2, u {u[d]:.3f} m/s")
    out.append(f"  ratio {u[.035] / u[.052]:.3f}")
    s1, s2 = saturated(p=300), saturated(p=150)
    A = area(.035)
    out += [f"  steam 100 kg/h in 35 mm: 300 kPa rho {1 / s1.vg:.3f}, u {100 / 3600 * s1.vg / A:.1f} m/s;"
            f" 150 kPa rho {1 / s2.vg:.3f}, u {100 / 3600 * s2.vg / A:.1f}",
            "b. Bernoulli, 52 to 35 mm at 6 m3/h",
            f"  u^2/2g: {u[.052] ** 2 / 2 / G:.4f} and {u[.035] ** 2 / 2 / G:.4f} m;"
            f" fall {(u[.035] ** 2 - u[.052] ** 2) / 2 / G:.4f} m"
            f" = {rho / 2 * (u[.035] ** 2 - u[.052] ** 2):.0f} Pa",
            f"  Torricelli 2 m: {math.sqrt(4 * G):.2f} m/s; through 35 mm {math.sqrt(4 * G) * A * 3600:.1f} m3/h",
            "c. sample tube 3 m long, 1 m of head"]
    dp = rho * G
    for d in (.002, .004):
        w = dp * d * d / 32 / mu / 3
        out.append(f"  d {d * 1e3:.0f} mm laminar: u {w:.3f} m/s, Re {reynolds(rho, w, d, mu):.0f},"
                   f" flow {w * area(d) * 6e7:.1f} mL/min")
    tw = dp * .002 / 4 / 3
    out.append(f"  wall shear stress, 2 mm: {tw:.2f} Pa")
    w5 = r5 * G * 4e-6 / 32 / m5 / 3
    out.append(f"  d 2 mm at 5 C: {w5 * area(.002) * 6e7:.1f} mL/min, ratio {w5 * 32 * mu * 3 / dp / 4e-6:.3f}")
    d = .004
    w = bisect(lambda x: dp - friction(reynolds(rho, x, d, mu), 0) * 3 / d * rho * x * x / 2, .3, 3)
    out.append(f"  d 4 mm turbulent, smooth: u {w:.3f} m/s, Re {reynolds(rho, w, d, mu):.0f},"
               f" f {friction(reynolds(rho, w, d, mu), 0):.4f}, flow {w * area(d) * 6e7:.0f} mL/min")
    out.append(f"  largest laminar u in 35 mm (Re 2300): {2300 * mu / rho / .035:.4f} m/s,"
               f" {2300 * mu / rho / .035 * A * 3600:.3f} m3/h")
    emit("a_basics", out)
    save("profile", ["r", "lam", "turb"],
         [(x / 50, 2 * (1 - (x / 50) ** 2),
           (1 - abs(x / 50)) ** (1 / 7) / (2 * 49 / 120)) for x in range(-50, 51)])


def lesson_d():
    small, large = Line(**SMALL), Line(**LARGE)
    a, b = small.at(6), large.at(6)
    rho, mu = water(20)
    out = [f"6 m3/h, 35 mm: u {a['u']:.4f}, Re {a['re']:.0f}, eps/d {.15 / 35:.5f}"]
    x = 1 / math.sqrt(.03)
    for i in range(1, 5):
        x = -2 * math.log10(.15 / 35 / 3.7 + 2.51 * x / a["re"])
        out.append(f"  pass {i}: 1/sqrt f = {x:.4f}, f = {1 / x / x:.5f}")
    out += [f"  terms: eps/3.7d {.15 / 35 / 3.7:.6f}, 2.51/(Re sqrt f) {2.51 * x / a['re']:.6f}",
            f"  pipe loss {a['pipe']:.2f} m = {a['pipe'] * rho * G / 1e3:.1f} kPa for 80 m;"
            f" u2/2g {a['vhead']:.4f}; smooth pipe f {friction(a['re'], 0):.4f}",
            f"  wall shear stress {a['f'] * rho * a['u'] ** 2 / 8:.2f} Pa,"
            f" friction velocity {math.sqrt(a['f'] / 8) * a['u']:.4f} m/s",
            f"  viscous length nu/u* {mu / rho / math.sqrt(a['f'] / 8) / a['u'] * 1e6:.1f} um",
            f"  if laminar: f {64 / a['re']:.5f}",
            f"6 m3/h, 52 mm: u {b['u']:.4f}, Re {b['re']:.0f}, f {b['f']:.4f}, pipe {b['pipe']:.3f} m",
            f"  ratio of losses {a['pipe'] / b['pipe']:.2f}; (52/35)^5 = {(52 / 35) ** 5:.2f};"
            f" ratio of f {a['f'] / b['f']:.3f}",
            f"6.6 instead of 6 m3/h in 35 mm: loss x {small.at(6.6)['pipe'] / a['pipe']:.3f} (1.1^2 = 1.21)",
            "roughness of the 35 mm pipe doubled: f x "
            f"{friction(a['re'], .3 / 35) / a['f']:.3f}",
            "Nikuradse (TM 1292, tables 2 and 5) against Colebrook",
            " r/k  log Re   f meas   f Colebrook  meas/Col",
            *[f"{r['r_over_k']:4.0f} {r['log_re']:7.3f} {10 ** r['log_100f'] / 100:8.4f}"
              f" {friction(10 ** r['log_re'], .5 / r['r_over_k']):10.4f}"
              f" {10 ** r['log_100f'] / 100 / friction(10 ** r['log_re'], .5 / r['r_over_k']):10.2f}"
              for r in nikuradse()],
            *[f"rough limit r/k {k}: Nikuradse formula {(1.74 + 2 * math.log10(k)) ** -2:.4f},"
              f" Colebrook {(2 * math.log10(3.7 * 2 * k)) ** -2:.4f}" for k in (507, 60)],
            f"log law, kappa 0.4: factor {math.log(10) / .4 / math.sqrt(8):.3f};"
            f" rough: y0 = k/{math.exp(8.48 * .4):.1f}, smooth: y0 = nu/({math.exp(5.5 * .4):.1f} u*)",
            f"  mean over the circle: u/u* = {8.48 - 3.75:.2f} + 5.75 log(R/k); 1/sqrt f = {(8.48 - 3.75) / math.sqrt(8):.2f}"
            f" + {5.75 / math.sqrt(8):.2f} log(R/k)",
            f"  smooth: 1/sqrt f = {5.75 / math.sqrt(8):.2f} log(Re sqrt f)"
            f" {(5.5 - 3.75) / math.sqrt(8) - 5.75 / math.sqrt(8) * math.log10(2 * math.sqrt(8)):.2f};"
            f" fitted 2 log - 0.80: {10 ** .4:.2f}; 1.74 -> {10 ** .87 / 2:.2f}",
            f"  alpha of the 1/7 profile {8 ** 3 * 15 ** 3 / (4 * 7 ** 4 * 10 * 17):.3f}",
            f"  constants: rough {math.exp(8.48 * .4) / math.exp(1.5) / 2:.2f},"
            f" smooth {2 * math.sqrt(8) * math.exp(1.5) / math.exp(5.5 * .4):.2f}"]
    emit("d_friction", out)
    res = [10 ** (3.4 + .05 * i) for i in range(int((8 - 3.4) / .05) + 1)]
    rels = (0, 1e-4, 1e-3, .15 / 35, 1e-2, 3e-2)
    save("moody", ["re"] + [f"f{i}" for i in range(len(rels))], [[r] + [friction(r, e) for e in rels] for r in res])
    save("nik-curves", ["re", "f507", "f60"],
         [(r, friction(r, .5 / 507), friction(r, .5 / 60)) for r in res if 4e3 <= r <= 1.2e6])
    for k in (507, 60):
        save(f"nik-{k}", ["re", "f"], [(10 ** r["log_re"], 10 ** r["log_100f"] / 100)
                                       for r in nikuradse() if r["r_over_k"] == k])


def lesson_e():
    s = Line(**SMALL).at(6)
    rho, _ = water(20)
    ratio = (35 / 52) ** 2
    dyn = rho * s["u"] ** 2 / 2
    parts = [("8 elbows", 240), ("2 gate valves", 20), ("check valve", 100)]
    kv = lambda K: .0399862 * 35 ** 2 / math.sqrt(K)          # noqa: E731
    out = [f"35 mm at 6 m3/h: f {s['f']:.4f}, u2/2g {s['vhead']:.4f} m, dynamic pressure {dyn:.0f} Pa",
           *[f"  {n}: L/d {q}, K {s['f'] * q:.2f}, loss {s['f'] * q * s['vhead']:.2f} m" for n, q in parts],
           f"  entrance and exit: K 1.5, loss {1.5 * s['vhead']:.2f} m",
           f"  fittings {s['fit']:.2f} m, pipe {s['pipe']:.2f} m, together {s['loss']:.2f}, with lift {s['total']:.2f}",
           f"  fittings as length {360 * .035:.1f} m; all K {s['f'] * 360 + 1.5:.2f}",
           f"  globe valve L/d 400: K {s['f'] * 400:.1f}, {s['f'] * 400 * s['vhead']:.2f} m; 75 % open gate L/d 35,"
           f" 25 % open L/d 900: K {s['f'] * 900:.1f}, {s['f'] * 900 * s['vhead']:.2f} m",
           f"expansion 35 to 52 mm: K {(1 - ratio) ** 2:.3f}, loss {(1 - ratio) ** 2 * s['vhead']:.4f} m;"
           f" pressure recovery ideal {(1 - ratio ** 2) * s['vhead']:.4f}, real"
           f" {(1 - ratio ** 2 - (1 - ratio) ** 2) * s['vhead']:.4f}",
           f"Kv constant {3600 * math.pi / 4 * math.sqrt(200) / 1e6:.6f} (d in mm)",
           f"  globe valve, K {s['f'] * 400:.1f}: Kv {kv(s['f'] * 400):.1f};"
           f" dp at 6 m3/h {100 * (6 / kv(s['f'] * 400)) ** 2 * rho / 1000:.1f} kPa",
           f"  control valve Kv 10 at 6 m3/h: {100 * .36 * rho / 1000:.1f} kPa = {100e3 * .36 / 1000 / G:.2f} m"]
    emit("e_fittings", out)


def lessons_f_to_h():
    small, large = Line(**SMALL), Line(**LARGE)
    p = Pump()
    U = 2 * math.pi * 2900 / 60 * .08
    out = [f"rim speed 2900 rpm, r 80 mm: {U:.1f} m/s, U^2/g {U * U / G:.1f} m, U^2/2g {U * U / 2 / G:.1f}",
           "pump alone:  V      H     eta   hydraulic W  shaft W"]
    rho, _ = water(20)
    for v in (2, 4, 6, 8, 10, 12):
        hy = rho * G * p.head(v) * v / 3600
        out.append(f"  {v:9.0f} {p.head(v):7.2f} {p.eta(v):6.3f} {hy:9.0f} {hy / p.eta(v):10.0f}")
    out.append("line 35 mm:  V   loss   needed   pump   difference")
    for v in (0, 2, 4, 6, 6.5, 7, 8, 10):
        n = small.head(v)
        out.append(f"  {v:11.1f} {n - 12:7.2f} {n:7.2f} {p.head(v):7.2f} {p.head(v) - n:9.2f}")
    k = small.at(6)["loss"] / 36
    k2 = large.at(10)["loss"] / 100
    out += [f"  by hand: k = {k:.4f}, V = {math.sqrt(20 / (.1 + k)):.2f}; two pumps {math.sqrt(20 / (.025 + k)):.2f};"
            f" wide pipe k = {k2:.4f}, V = {math.sqrt(20 / (.1 + k2)):.2f}",
            "case                      V     H    eta  shaft W  kWh/m3  Re     NPSHR"]
    cases = [("one pump, 35 mm", p, small), ("two pumps, 35 mm", Pump(n=2), small), ("one pump, 52 mm", p, large),
             ("two pumps, 52 mm", Pump(n=2), large)]
    for n, q, l in cases:
        d = duty(q, l)
        out.append(f"{n:20s} {d['V']:7.2f} {d['H']:6.2f} {d['eta']:.3f} {d['shaft']:7.0f} {d['kwh']:7.3f}"
                   f" {l.at(d['V'])['re']:7.0f} {q.npshr(d['V']):5.2f}")
    b = duty(p, small)
    for n, q, l in cases[1:]:
        d = duty(q, l)
        out.append(f"  {n}: flow x {d['V'] / b['V']:.3f}, energy per m3 x {d['kwh'] / b['kwh']:.3f}")
    t = 1.0 / b["V"] * 60
    out.append(f"  1 m3 is filled in {t:.1f} min")
    out.append(f"  head times share: friction part of head at 35 mm {small.at(b['V'])['loss'] / b['H']:.3f}")
    out.append(f"  two pumps in series, 35 mm: {math.sqrt((64 - 12) / (.2 + k)):.2f} m3/h by hand")
    v = bisect(lambda q: 2 * p.head(q) - small.head(q), 1, 17)
    out.append(f"    with f at each flow: V {v:.2f}, H {2 * p.head(v):.1f}, eta {p.eta(v):.2f},"
               f" {rho * G * 2 * p.head(v) / p.eta(v) / 3.6e6:.3f} kWh/m3, x {rho * G * 2 * p.head(v) / p.eta(v) / 3.6e6 / b['kwh']:.2f}")
    for h in (0, 12, 24):
        c1 = [operating(Pump(n=i), Line(**dict(SMALL, lift=h))) for i in (1, 2)]
        out.append(f"  static head {h} m: one pump {c1[0]:.2f}, two {c1[1]:.2f}, gain {(c1[1] / c1[0] - 1) * 100:.1f} %")
    out.append(f"  air, 1.2 kg/m3: 32 m = {1.2 * G * 32:.0f} Pa = {1.2 * 32 / rho * 100:.1f} cm of water")
    # 10 m3/h through the wide pipe: valve against speed
    need = large.head(10)
    s = math.sqrt((need + .1 * 100) / 32)
    e1, e2 = p.eta(10), Pump(s=s).eta(10)
    c = rho * G / 3600 * 10
    out += [f"10 m3/h in 52 mm needs {need:.2f} m (loss {need - 12:.2f}); pump at full speed gives {p.head(10):.2f}",
            f"  valve burns {p.head(10) - need:.2f} m; shaft {c * p.head(10) / e1:.0f} W",
            f"  speed ratio {s:.4f} ({s * 2900:.0f} rpm), eta {e2:.4f} at V/Vb {1 / s:.3f}, Vb {10 * s:.2f}, shaft {c * need / e2:.0f} W,"
            f" saving {1 - need / e2 / (p.head(10) / e1):.3f}; kWh/m3 {c * need / e2 / 1e4:.4f}"
            f" and {c * p.head(10) / e1 / 1e4:.4f}",
            f"  K of the valve on 52 mm: {(p.head(10) - need) / large.at(10)['vhead']:.1f}"]
    for sp in (.9, .8, .7, .62, .61):
        q = Pump(s=sp)
        o = operating(q, large) if q.head(0) > 12 else 0
        out.append(f"  speed x {sp}: V {o:.2f} m3/h = {o / duty(p, large)['V']:.3f} of full speed")
    out.append(f"  no flow below speed ratio {math.sqrt(12 / 32):.3f}")
    emit("f_pump", out)
    vs = [i * .25 for i in range(65)]
    save("curves", ["v", "one", "two", "small", "large", "eta", "shaft", "slow"],
         [(v, p.head(v), Pump(n=2).head(v), small.head(v), large.head(v), p.eta(v),
           rho * G * p.head(v) * v / 3600 / p.eta(v) if v else None, Pump(s=s).head(v)) for v in vs])


def lesson_i():
    p = Pump()
    out = ["open tank, surface 0.8 m above the pump, suction loss 0.5 m, 10 m3/h, NPSHR "
           f"{p.npshr(10):.2f} m", "   t    Psat kPa   rho    (P-Psat)/rho g   NPSHA   margin   ratio"]
    rows = []
    for t in (20, 40, 60, 80, 85, 90, 95, 99.9):
        a = npsha(PATM, t, .8, .5)
        out.append(f"{t:6.1f} {p_sat(t):8.2f} {1 / saturated(t=t).vf:8.2f} {a - .3:10.2f} {a:12.2f}"
                   f" {a - p.npshr(10):8.2f} {a / p.npshr(10):7.2f}")
    for t in range(5, 101):
        rows.append((t, npsha(PATM, min(t, 99.97), .8, .5)))
    save("npsh", ["t", "a"], rows)
    lim = bisect(lambda t: npsha(PATM, t, .8, .5) - 3.5, 20, 99)
    lim2 = bisect(lambda t: npsha(PATM, t, .8, .5) - 1.25 * 3.5, 20, 99)
    out += [f"limit 3.5 m at {lim:.1f} C; limit 1.25 x 3.5 = {1.25 * 3.5:.3f} m at {lim2:.1f} C",
            f"95 C: surface needed above the pump {3.5 * 1.25 + .5 - (npsha(PATM, 95, 0, 0)):.2f} m",
            f"boiling water, any pressure: surface needed {3.5 * 1.25 + .5:.2f} m",
            f"cold water 20 C: greatest suction lift {npsha(PATM, 20, 0, 0) - .5 - 3.5 * 1.25:.2f} m",
            f"surface pressure 82 kPa, 85 C: NPSHA {npsha(82, 85, .8, .5):.2f} m",
            f"NPSHR at 11.7 m3/h {p.npshr(11.7):.2f}, at 6.7 {p.npshr(6.7):.2f}"]
    emit("i_suction", out)


def lesson_j():
    s = saturated(p=300)
    rho, mu = 1 / s.vg, viscosity(s.t + 273.15, 1 / s.vg)
    d, L, eps = .053, 40, .045e-3
    out = [f"dry saturated steam 300 kPa: t {s.t:.2f} C, rho {rho:.4f} kg/m3, mu {mu * 1e6:.2f} uPa s;"
           f" d 53 mm, L 40 m, eps 0.045 mm"]
    for m in (300, 600, 900):
        u = m / 3600 / rho / area(d)
        re = reynolds(rho, u, d, mu)
        f = friction(re, eps / d)
        dp = f * L / d * rho * u * u / 2
        x = dp / 3e5
        y = gas_drop(x)
        out.append(f"  {m} kg/h: u {u:.1f}, Re {re:.0f}, f {f:.4f}, liquid formula {dp / 1e3:.2f} kPa,"
                   f" x {x:.4f}, corrected {y * 300:.2f} kPa,"
                   f" u out {u / (1 - y):.1f}")
        a, z = rho * u * u / 3e5, 1 - y
        for _ in range(50):                      # with the acceleration of the gas
            z = math.sqrt(1 - 2 * a * (f * L / d / 2 - math.log(z)))
        out.append(f"       with acceleration {300 * (1 - z):.2f} kPa")
        out.append(f"       ratio of kinetic term rho u2/P1 {rho * u * u / 3e5:.4f}, outlet {rho * u * u / 3e5 / (1 - y) ** 2:.4f}")
    out.append("   x     true dP/P1   error of the liquid formula")
    for x in (.01, .05, .1, .2, .3, .4, .45):
        y = gas_drop(x)
        out.append(f"{x:5.2f} {y:10.4f} {(y - x) / y * 100:10.1f} %")
    lim = bisect(lambda x: (gas_drop(x) - x) / gas_drop(x) - .05, .01, .4)
    out.append(f"error 5 % at x = {lim:.4f}, dP/P1 = {gas_drop(lim):.4f}")
    c = 7.41
    xl = gas_limit(c)
    out.append(f"limit of the flow, f L/2d = {c}: x {xl:.4f}, true drop {1 - math.sqrt(xl / c):.3f} of P1,"
               f" without acceleration {gas_drop(xl):.3f}")
    out.append(f"water at 133.5 C: rho {1 / s.vf:.1f}; same 900 kg/h as water: u {900 / 3600 * s.vf / area(d):.4f} m/s")
    emit("j_gas", out)
    save("gas", ["x", "y"], [(i / 200, gas_drop(i / 200)) for i in range(101)])
    save("gas-full", ["x", "y"], [(xl * i / 100, gas_drop_full(xl * i / 100, c)) for i in range(100)]
         + [(xl, 1 - math.sqrt(xl / c))])


def lesson_k():
    s = 1.0
    base = dict(LARGE)
    cases = [("base, 20 C", {}, 20), ("winter, 5 C", {}, 5), ("lower tank level, lift 14 m", dict(lift=14.0), 20),
             ("old pipe, eps 1 mm", dict(eps=1e-3), 20), ("old pipe, 14 m, 5 C", dict(eps=1e-3, lift=14.0), 5),
             ("old pipe, bore 50 mm", dict(eps=1e-3, d=.05), 20),
             ("the same, 14 m, 5 C", dict(eps=1e-3, d=.05, lift=14.0), 5)]
    out = ["pump at full speed, 52 mm line", "case                           V      H    loss    f     shaft W  u"]
    for n, c, t in cases:
        l = Line(**dict(base, **c), t=t)
        d = duty(Pump(s=s), l)
        a = l.at(d["V"])
        out.append(f"{n:28s} {d['V']:6.2f} {d['H']:6.2f} {a['loss']:6.2f} {a['f']:.4f} {d['shaft']:7.0f} {a['u']:6.3f}")
    l = Line(**base)
    a = l.at(10)
    out += [f"by hand at 10 m3/h: u {a['u']:.4f}, Re {a['re']:.0f}, f {a['f']:.5f}, u2/2g {a['vhead']:.5f},"
            f" pipe {a['pipe']:.3f}, fittings {a['fit']:.3f}, total {a['total']:.2f}",
            f"  factor f(L/d + 360) + 1.5 = {a['f'] * (80 / .052 + 360) + 1.5:.2f}"]
    for e in (.05e-3, .30e-3):
        d = duty(Pump(), Line(**dict(base, eps=e)))
        out.append(f"roughness {e * 1e3:.2f} mm: V {d['V']:.2f}")
    for e in (.05e-3, .30e-3):
        d = duty(Pump(), Line(**dict(SMALL, eps=e)))
        d2 = duty(Pump(n=2), Line(**dict(SMALL, eps=e)))
        out.append(f"35 mm, roughness {e * 1e3:.2f} mm: V {d['V']:.2f}, two pumps {d2['V']:.2f}, ratio {d2['V'] / d['V']:.3f}")
    worst = dict(base, eps=1e-3, d=.05, lift=14.0)
    f0 = l.at(10)["f"]
    out.append("old pipe 50 mm, 14 m, 5 C, one input changed:")
    for n, c in (("f 10 % lower", dict(ffac=.9)), ("f 10 % higher", dict(ffac=1.1)), ("eps 0.5 mm", dict(eps=.5e-3)),
                 ("eps 2 mm", dict(eps=2e-3)), ("fittings with K of the new pipe", dict(leq=0, K=1.5 + 360 * f0))):
        out.append(f"  {n}: V {operating(Pump(), Line(**{**worst, 't': 5, **c})):.2f}")
    v = operating(Pump(), Line(**worst, t=5))
    out.append(f"shortage in the worst case: {10 - v:.2f} m3/h = {24 * (10 - v):.0f} m3 a day = {(10 - v) * 10:.0f} %")
    out.append("aged pipe with a measured flow at base conditions, and what it gives at 14 m and 5 C:")
    for d in (.052, .051, .050):
        for goal in (10.5, 11.0):
            e = bisect(lambda x: operating(Pump(), Line(**dict(base, d=d, eps=x))) - goal, 1e-6, 3e-3, 50)
            w = operating(Pump(), Line(**dict(base, d=d, eps=e, lift=14.0), t=5))
            out.append(f"  bore {d * 1e3:.0f} mm, eps {e * 1e3:.2f} mm: base {goal:.1f} -> {w:.2f}")
    emit("k_duty", out)


def examples():
    rho, mu = water(60)
    d, L = .041, 50.0
    out = [f"exm 1: water 60 C rho {rho:.1f} mu {mu * 1e3:.4f}; 5 m3/h in 41 mm, L 50, eps 0.045, K 6, no lift"]
    u = 5 / 3600 / area(d)
    re = reynolds(rho, u, d, mu)
    f = friction(re, .045 / 41)
    dp = (f * L / d + 6) * rho * u * u / 2
    out += [f"  u {u:.4f}, Re {re:.0f}, f {f:.5f}, factor {f * L / d + 6:.2f}, rho u2/2 {rho * u * u / 2:.1f} Pa,"
            f" dp {dp / 1e3:.2f} kPa, head {dp / rho / G:.3f} m, P {dp * 5 / 3600:.1f} W, shaft eta 0.5 {dp * 5 / 3600 / .5:.0f} W"]
    # size a pipe: 12 m3/h, 60 m, at most 3 m of loss, plastic smooth
    r20, m20 = water(20)
    for q in (.042, .053, .063, .078):
        w = 12 / 3600 / area(q)
        ff = friction(reynolds(r20, w, q, m20), .0015e-3 / q)
        out.append(f"exm 2: d {q * 1e3:.0f} mm: u {w:.3f}, Re {reynolds(r20, w, q, m20):.0f}, f {ff:.4f},"
                   f" loss {(ff * 60 / q + 5) * w * w / 2 / G:.2f} m")
    # exm 3: suction lift from a well-like sump at altitude 82 kPa, 30 C, 0.8 m loss, npshr 3.0
    a = npsha(82, 30, 0, .8)
    out.append(f"exm 3: 82 kPa, 30 C, loss 0.8: Psat {p_sat(30):.3f}, rho {1 / saturated(t=30).vf:.1f},"
               f" NPSHA at zero lift {a:.2f}, lift with 1.25 x 3.0: {a - 3.75:.2f};"
               f" at 101.325 kPa {npsha(PATM, 30, 0, .8) - 3.75:.2f}")
    out.append(f"exm 2, own step: {12 * math.sqrt(3 / 3.09):.2f} m3/h; estimate of d"
               f" {(8 * .02 * 60 * (12 / 3600) ** 2 / (math.pi ** 2 * G * 3)) ** .2 * 1e3:.1f} mm")
    # exercises
    v = 3 / 3600
    out.append(f"ex 1: 3 m3/h in 25 and 32 mm: {v / area(.025):.2f}, {v / area(.032):.2f} m/s")
    out.append(f"ex 2: venturi 50/25 mm, dp 4 kPa: u2 {math.sqrt(2 * 4000 / r20 / (1 - (25 / 50) ** 4)):.3f} m/s,"
               f" V {math.sqrt(2 * 4000 / r20 / (1 - .0625)) * area(.025) * 3600:.2f} m3/h")
    w = .5
    re = reynolds(r20, w, .02, m20)
    out.append(f"ex 3: 20 mm, 0.5 m/s: Re {re:.0f}; smooth f {friction(re, 0):.4f}, laminar formula {64 / re:.4f},"
               f" ratio {friction(re, 0) / 64 * re:.2f}; loss per m {friction(re, 0) / .02 * r20 * .125:.0f} Pa")
    out.append(f"ex 4: 4 to 6 m3/h: loss x {1.5 ** 2:.2f}, hydraulic friction power x {1.5 ** 3:.3f}")
    vk = 25 * math.sqrt(40 / 100 * 1000 / r60_(60))
    out.append(f"ex 5: Kv 25, 40 kPa, 60 C: {vk:.2f} m3/h; Kv for 8 m3/h at 20 kPa: {8 / math.sqrt(.2):.1f}")
    out.append(f"ex 6: H = 40 - 0.08 V2, Hs = 10 + 0.12 V2: V {math.sqrt(30 / .2):.2f}, H {40 - .08 * 150:.1f};"
               f" two in parallel {math.sqrt(30 / .14):.2f}; no lift: one {math.sqrt(40 / .2):.2f}, two {math.sqrt(40 / .14):.2f};"
               f" series {math.sqrt(70 / .28):.2f}")
    s = math.sqrt((10 + .12 * 100 + .08 * 100) / 40)
    out.append(f"ex 7: speed for 10 m3/h: {s:.4f}, of 1450 rpm {1450 * s:.0f}; affinity alone {10 / math.sqrt(150):.3f}")
    out.append(f"ex 8: 98 C open tank, level 3 m, loss 0.4: NPSHA {npsha(PATM, 98, 3, .4):.2f};"
               f" 120 C closed at Psat: {npsha(p_sat(120), 120, 3, .4):.2f}")
    out.append(f"ex 9: x 0.15 -> {gas_drop(.15):.4f}; P1 400 kPa: liquid 60, true {400 * gas_drop(.15):.1f} kPa,"
               f" speed ratio {1 / (1 - gas_drop(.15)):.3f}; half the length {400 * gas_drop(.075):.1f}")
    lo = Line(**dict(SMALL, d=.041))
    d = duty(Pump(), lo)
    out.append(f"ex 10: 41 mm pipe: V {d['V']:.2f}, H {d['H']:.2f}, eta {d['eta']:.3f}, shaft {d['shaft']:.0f},"
               f" kWh/m3 {d['kwh']:.3f}, loss at 9: {lo.at(9)['loss']:.2f}, f {lo.at(9)['f']:.4f}")
    emit("m_examples", out)


def r60_(t):
    return water(t)[0]


if __name__ == "__main__":
    lessons_a_to_c()
    lesson_d()
    lesson_e()
    lessons_f_to_h()
    lesson_i()
    lesson_j()
    lesson_k()
    examples()
