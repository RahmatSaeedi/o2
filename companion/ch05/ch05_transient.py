"""Chapter 5, lessons f and g: time constant, Biot and Fourier numbers, heating of rods and packs.

    python companion/ch05/ch05_transient.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from ch05_film import film, ROD  # noqa: E402
from ch05_steady import CSV, constant, outside, write_output  # noqa: E402

STEEL = tuple(constant(f"stainless_304_{x}") for x in ("conductivity", "density", "heat_capacity"))
PEEK = tuple(constant(f"peek_{x}") for x in ("conductivity", "density", "heat_capacity"))
COTTON = (constant("cotton_fibre_conductivity_dry"), 200.0, constant("cotton_heat_capacity"))
T0, TS, NEAR = 20.0, 134.0, 133.0        # start, steam, "hot" (1 K below the steam)
R, HS = 0.015, 8000.0                    # rod radius (m), film coefficient (W/m2K)


def bessel(n, x, m=64):
    """J_n(x) from its integral, trapezoidal rule (exact to rounding for small x)."""
    return sum((0.5 if i in (0, m) else 1) * math.cos(n * a - x * math.sin(a))
               for i in range(m + 1) for a in (math.pi * i / m,)) / m


# [start: root]
def first_root(shape, bi):
    """lambda and A of the slowest term; bi = h L/k, L = radius or half thickness."""
    if shape == "cylinder":
        f = lambda x: x * bessel(1, x) - bi * bessel(0, x)              # noqa: E731
        lo, hi = 1e-9, 2.404825557695773
    else:
        f = lambda x: x * math.sin(x) - bi * math.cos(x)                # noqa: E731
        lo, hi = 1e-9, math.pi / 2
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    x = (lo + hi) / 2
    if shape == "cylinder":
        j0, j1 = bessel(0, x), bessel(1, x)
        return x, 2 * j1 / (x * (j0 * j0 + j1 * j1))
    return x, 4 * math.sin(x) / (2 * x + math.sin(2 * x))
# [end: root]


def diffusivity(mat):
    return mat[0] / (mat[1] * mat[2])


def centre_time(shape, mat, size, h, theta):
    """Time (s) until the centre has the fraction theta of the first difference left."""
    lam, amp = first_root(shape, h * size / mat[0])
    return math.log(amp / theta) / lam**2 * size**2 / diffusivity(mat)


# [start: rings]
def rod_history(mat, radius, h_of, t_end, gas=lambda t: TS, n=40, start=T0):
    """Rod cut into n rings: (time, centre, surface). h_of(drop) is the coefficient."""
    k, c = mat[0], mat[1] * mat[2]
    dr = radius / n
    vol = [math.pi * ((i + 1) ** 2 - i * i) * dr * dr for i in range(n)]
    temp, t, out = [start] * n, 0.0, []
    dt = 0.2 * dr * dr / (k / c)
    while t < t_end:
        h = h_of(max(gas(t) - temp[-1], 1e-6))
        flow = [0.0] + [2 * math.pi * k * i * (temp[i] - temp[i - 1]) for i in range(1, n)]
        edge = 2 * math.pi * radius * (gas(t) - temp[-1]) / (1 / h + dr / (2 * k))
        flow.append(edge)
        out.append((t, temp[0], temp[-1] + edge / (2 * math.pi * radius) * dr / (2 * k)))
        temp = [x + dt * (flow[i + 1] - flow[i]) / (c * vol[i]) for i, x in enumerate(temp)]
        t += dt
    return out
# [end: rings]


def reach(history, target, column=1):
    for a, b in zip(history, history[1:]):
        if a[column] < target <= b[column]:
            return a[0] + (b[0] - a[0]) * (target - a[column]) / (b[column] - a[column])
    return math.nan


def main():
    th = (TS - NEAR) / (TS - T0)
    out = [f"left fraction for 133 C: theta = {th:.6f}"]
    # f: sensors and rods as one temperature
    out += ["", "[f] time constant rho c d/(4 h) of a steel cylinder"]
    for name, d, h in (("sensor 6 mm, still air", .006, 10), ("sensor 6 mm, moving air", .006, 50),
                       ("sensor 6 mm, steam", .006, HS), ("sensor 3 mm, moving air", .003, 50),
                       ("rod 30 mm, still air", .03, 10), ("rod 30 mm, steam", .03, HS)):
        tau = STEEL[1] * STEEL[2] * d / (4 * h)
        out.append(f"{name:25s} tau = {tau:9.2f} s, Bi = h d/4k = {h * d / 4 / STEEL[0]:.4f},"
                   f" t(133) = {tau * math.log(1 / th):9.1f}")
    lam, amp = first_root("cylinder", HS * .003 / STEEL[0])
    out.append(f"sensor 6 mm in steam, exact: Bi0 = {HS * .003 / STEEL[0]:.2f}, slowest time constant"
               f" {.003**2 / diffusivity(STEEL) / lam**2:.2f} s, t(133) ="
               f" {centre_time('cylinder', STEEL, .003, HS, th):.1f} s")
    h_real = outside(77, 20, .006, .12)
    out.append(f"free convection and radiation on 6 mm at 77 C: h = {h_real:.1f}")
    # error of the lumped rate against the exact root
    out.append("Bi(V/A)   rate exact/lumped (cylinder)   (slab)")
    for bi in (.01, .05, .1, .2, .5, 1, 2):
        lc, _ = first_root("cylinder", 2 * bi)
        ls, _ = first_root("slab", bi)
        out.append(f"{bi:6.2f} {lc * lc / (4 * bi):14.4f} {ls * ls / bi:20.4f}")
    # g: two rods
    out += ["", f"[g] rods of radius 15 mm, h = {HS:.0f} W/m2K, 20 C -> 134 C"]
    times = {}
    for name, mat in (("steel", STEEL), ("PEEK", PEEK)):
        a, bi = diffusivity(mat), HS * R / mat[0]
        lam, amp = first_root("cylinder", bi)
        t = centre_time("cylinder", mat, R, HS, th)
        times[name] = t
        num = rod_history(mat, R, lambda d: HS, 1.3 * t, n=60 if name == "PEEK" else 40)
        num30 = rod_history(mat, R, lambda d: HS, 1.3 * t, n=30)
        out += [f"{name:5s} a = {a:.4e} m2/s, R2/a = {R * R / a:.2f} s, Bi = {bi:.2f},"
                f" rho c = {mat[1] * mat[2] / 1e6:.3f} MJ/m3K",
                f"      lambda = {lam:.4f}, A = {amp:.4f}, Fo = {t * a / R / R:.4f},"
                f" t = {t:.1f} s = {t / 60:.2f} min",
                f"      rings: {reach(num, NEAR):.1f} s (60 or 40), {reach(num30, NEAR):.1f} s (30);"
                f" surface at 133 C after {reach(num, NEAR, 2):.2f} s"]
        for h in (4000, 16000):
            out.append(f"      h = {h}: {centre_time('cylinder', mat, R, h, th):.1f} s")
        with open(os.path.join(CSV, f"ch05-rod-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("min,centre,surface\n")
            step = max(1, len(num) // 300)
            for i, x in enumerate(num):
                if x[0] >= 3 and (i % step == 0 or i < 40):
                    fh.write(f"{x[0] / 60:.5f},{x[1]:.3f},{x[2]:.3f}\n")
    out.append(f"ratio of times {times['PEEK'] / times['steel']:.1f}, of R2/a"
               f" {diffusivity(STEEL) / diffusivity(PEEK):.1f}")
    # data that decide the result: conductivity alone changed
    for name, mat, ks in (("steel", STEEL, (13.8,)), ("PEEK", PEEK, (.20, .30))):
        for k in ks:
            t = centre_time("cylinder", (k, *mat[1:]), R, HS, th)
            out.append(f"{name}, k = {k}: {t:.1f} s = {t / 60:.1f} min")
    film_h = lambda d: film(TS, TS - max(d, .05), ROD)[2]                # noqa: E731
    cal = [(d, film_h(d)) for d in (0.05, .1, .2, .5, 1, 2, 5, 10, 20, 50, 100, 113)]

    def quick(d):                               # h ~ d^(-1/4) between tabulated points
        d = min(max(d, .05), 113)
        for (x, y), (u, v) in zip(cal, cal[1:]):
            if d <= u:
                return y * (d / x) ** (math.log(v / y) / math.log(u / x))
        return cal[-1][1]
    for f, label in ((1, "pure steam"), (.5, "h halved")):
        rod = rod_history(STEEL, R, lambda d: f * quick(d), 200)
        out.append(f"steel, film coefficient changes with the drop, {label}:"
                   f" {reach(rod, NEAR):.1f} s")
    # ramp of 5 minutes instead of a step
    for name, mat in (("steel", STEEL), ("PEEK", PEEK)):
        tr = 300.0
        num = rod_history(mat, R, lambda d: HS, tr + 1.2 * times[name] + 60,
                          gas=lambda t: T0 + (TS - T0) * min(t / tr, 1), n=30)
        out.append(f"{name}: steam rises linearly in 5 min; centre at 133 C"
                   f" {reach(num, NEAR) - tr:.0f} s after the chamber")
    # rod length: middle of 150 mm between two hot ends
    fo = diffusivity(PEEK) * times["PEEK"] / (ROD / 2) ** 2
    out.append(f"PEEK rod 150 mm long: axial Fo at that time = {fo:.4f}")
    out.append(f"PEEK 20 mm rod: {centre_time('cylinder', PEEK, .010, HS, th) / 60:.2f} min;"
               f" 40 mm: {centre_time('cylinder', PEEK, .020, HS, th) / 60:.2f} min")
    # cotton pack, conduction only
    tc = centre_time("slab", COTTON, .10, 1e9, th)
    out += ["", f"[g] cotton pack 200 mm thick, 200 kg/m3: a = {diffusivity(COTTON):.3e} m2/s,"
            f" t = {tc:.0f} s = {tc / 3600:.1f} h"]
    tc3 = centre_time("slab", (3 * COTTON[0], *COTTON[1:]), .10, 1e9, th)
    out.append(f"cotton pack, conductivity three times larger: {tc3 / 3600:.1f} h")
    for bi in (.1, 1, 8, 480, 1e9):
        out.append(f"cylinder Bi {bi:g}: lambda {first_root('cylinder', bi)[0]:.5f}"
                   f" A {first_root('cylinder', bi)[1]:.4f}; slab"
                   f" {first_root('slab', bi)[0]:.5f} {first_root('slab', bi)[1]:.4f}")
    # example: steel mould, slab 40 mm thick, both faces in steam
    for h in (8000, 4000):
        lam, amp = first_root("slab", h * .02 / STEEL[0])
        out.append(f"steel block 40 mm, h {h}: Bi {h * .02 / STEEL[0]:.3f}, lambda {lam:.4f},"
                   f" A {amp:.4f}, t {centre_time('slab', STEEL, .02, h, th):.1f} s")
    # sensor in a gas that warms at a constant rate for 5 minutes, then stays
    tau, rate = STEEL[1] * STEEL[2] * .006 / 200, (TS - T0) / 300

    def sensor(t, tau):
        if t <= 300:
            return T0 + rate * (t - tau * (1 - math.exp(-t / tau)))
        return TS - (TS - sensor(300, tau)) * math.exp(-(t - 300) / tau)
    lag = TS - sensor(300, tau)
    out += ["", f"ramp {rate:.3f} K/s, tau {tau:.1f} s: rate x tau = {rate * tau:.1f} K; lag at 5 min"
            f" {lag:.1f} K; within 1 K after another {tau * math.log(lag):.0f} s;"
            f" tau 5 s: lag {TS - sensor(300, 5):.2f} K"]
    with open(os.path.join(CSV, "ch05-sensor.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("min,gas,slow\n")
        for t in range(0, 901, 5):
            fh.write(f"{t / 60:.4f},{min(TS, T0 + rate * t):.3f},{sensor(t, tau):.3f}\n")
    # profiles in a slab when half of the heat has entered
    with open(os.path.join(CSV, "ch05-profiles.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("x,b01,b1,b10\n")
        lam = [first_root("slab", b)[0] for b in (.1, 1, 10)]
        for i in range(-20, 21):
            x = i / 20
            fh.write(f"{x}," + ",".join(f"{1 - .5 * v / math.sin(v) * math.cos(v * x):.4f}"
                                        for v in lam) + "\n")
    out.append("slab, half of the heat inside: temperature fraction in the centre and at the face: "
               + "; ".join(f"Bi {b}: {1 - .5 * v / math.sin(v):.3f}, {1 - .5 * v / math.tan(v):.3f}"
                           for b, v in zip((.1, 1, 10), lam)))
    write_output(__file__, "c_transient",
                 [w for x in out for w in textwrap.wrap(x, 78, subsequent_indent="      ") or [""]])


if __name__ == "__main__":
    main()
