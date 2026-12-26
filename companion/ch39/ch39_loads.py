"""Chapter 39, lessons a to f: masses, forces under the feet, floor, earthquake, lashing, slings, corner.

    python companion/ch39/ch39_loads.py

Values of the running project are read by name from companion/design. Everything in ASSUMED was chosen for teaching.
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import constant, read, write_output  # noqa: E402

G = constant("standard_gravity")


def D(key):
    return read("design", key)


ASSUMED = {
    "frame": 160.0, "pipes_and_valves": 90.0,            # kg
    "vacuum_pump": 60.0, "insulation_and_cladding": 60.0, "control_cabinet": 40.0,      # kg
    "water_in_service": 20.0, "transport_skid": 90.0,                                   # kg
    "feet_across": 0.90, "feet_along": 1.30, "centre_height": 1.05,                     # m
    "foot_stiffness": 20.0,                                                             # kN/mm
    "slab_span": 4.50, "machine_pitch": 1.90,                                           # m
    "tank_diameter": 1.90,                                                              # m
    "gap_tolerance": 0.3,                               # mm, left under one foot after setting: our own requirement
}
PARTS = ("frame", "pipes_and_valves", "vacuum_pump", "insulation_and_cladding", "control_cabinet")
# Read in the sources named in the data section
VA_CLINICAL_PSF, VA_MECHANICAL_PSF, ROOM_POINT_LOAD_KN = 80.0, 150.0, 4.45
KPA_PER_PSF = 0.04788026
SA_HERAT, SA_KABUL = 0.62, 1.13            # 0.2 s spectral acceleration, 2 % in 50 years, in g (USGS 2007, table 2)
FA_HERAT, FA_KABUL = 1.30, 1.05            # soil factors, recalled
AP, RP, IP, OMEGA = 1.0, 2.5, 1.5, 2.0     # as in OPM-0484


# ---- lesson a: masses ------------------------------------------------------------------
def masses():
    main_parts = D("chamber_shell_mass") + D("jacket_shell_mass") + D("sterilizer_doors") * D("door_mass")
    vessel = read("ch35", "sterilizer_vessel_mass")                      # with end rings, guide rings and locking bars
    dry = vessel + sum(ASSUMED[k] for k in PARTS)
    chamber_water = D("chamber_volume") * 998.0
    inner = (D("chamber_inside_diameter") + 2 * D("chamber_wall_nominal")) / 1000
    outer = D("jacket_inside_diameter") / 1000
    jacket_water = math.pi / 4 * (outer**2 - inner**2) * D("chamber_inside_length") / 1000 * 998.0
    service = dry + D("load_mass") + ASSUMED["water_in_service"]
    return {"main_parts": main_parts, "vessel": vessel, "dry": dry, "service": service, "chamber_water": chamber_water, "jacket_water": jacket_water,
            "test": dry + chamber_water + jacket_water}


def weight(mass):
    return mass * G / 1000                                              # kN


# ---- lesson b: four feet ----------------------------------------------------------------
# [start: feet]
def four_feet(w, k, gap):
    """Forces (kN) of feet 1 to 4, in order around the frame;
    the floor under foot 1 is `gap` mm low."""
    shift = min(k * gap, w) / 4     # feet 1 and 3 reach zero at k gap = w
    return (w / 4 - shift, w / 4 + shift, w / 4 - shift, w / 4 + shift)
# [end: feet]


def four_feet_solved(w, k, gap, steps=200000):
    """Second route: a rigid frame on four springs that can only push; relaxation until forces and moments balance."""
    xy = [(1, 1), (1, -1), (-1, -1), (-1, 1)]
    down = [gap, 0, 0, 0]
    z = a = b = 0.0
    for _ in range(steps):
        f = [max(0.0, k * (z + a * x + b * y - g)) for (x, y), g in zip(xy, down)]
        r0 = w - sum(f)
        r1, r2 = -sum(p * x for p, (x, _) in zip(f, xy)), -sum(p * y for p, (_, y) in zip(f, xy))
        z, a, b = z + 0.2 * r0 / k, a + 0.2 * r1 / k, b + 0.2 * r2 / k
        if abs(r0) + abs(r1) + abs(r2) < 1e-10:
            break
    return tuple(f)


def feet_under_moments(w, m_across, m_along, across, along, k, gap, both_ways=False):
    """Rigid frame on four springs with two overturning moments (kN m); feet that would pull are left out one after the
    other. With both_ways the anchor bolts hold every foot down with the same stiffness."""
    xy = [(across / 2, along / 2), (across / 2, -along / 2), (-across / 2, -along / 2), (-across / 2, along / 2)]
    low = [gap, 0.0, 0.0, 0.0]
    active = [True] * 4
    for _ in range(30):
        a = [[0.0] * 4 for _ in range(3)]
        for (x, y), g, on in zip(xy, low, active):
            for r, p in enumerate((1, x, y)):
                for c, q in enumerate((1, x, y)):
                    a[r][c] += k * p * q * on
                a[r][3] += k * g * p * on
        for r, load in enumerate((w, m_across, m_along)):
            a[r][3] += load
        for c in range(3):
            top = max(range(c, 3), key=lambda r: abs(a[r][c]))
            a[c], a[top] = a[top], a[c]
            if abs(a[c][c]) < 1e-9:
                return None                                              # two feet only: no position of rest
            for r in range(3):
                if r != c:
                    q = a[r][c] / a[c][c]
                    a[r] = [u - q * v for u, v in zip(a[r], a[c])]
        z, sx, sy = (a[i][3] / a[i][i] for i in range(3))
        force = [k * (z + sx * x + sy * y - g) for (x, y), g in zip(xy, low)]
        if both_ways:
            return force
        now = [f > 0 for f in force]
        if now == active:
            return [f if on else 0.0 for f, on in zip(force, active)]
        active = now
    return None


def quake_uneven(w, sds, height, across, along, k, gap):
    """Greatest foot force with one-way feet, and greatest pull with anchored feet, over all signs and both 100/30 cases."""
    eh, ev = horizontal_factor(sds) * w, 0.2 * sds * w
    foot, pull = 0.0, 0.0
    for sx in (1, -1):
        for sy in (1, -1):
            for u, v in ((1, .3), (.3, 1)):
                f = feet_under_moments(w + ev, sx * u * eh * height, sy * v * eh * height, across, along, k, gap)
                foot = max([foot] + (f or []))
                b = feet_under_moments(.9 * w - ev, OMEGA * sx * u * eh * height, OMEGA * sy * v * eh * height, across, along, k, gap, True)
                pull = max(pull, -min(b))
    return foot, pull


# ---- lesson c: floor ----------------------------------------------------------------------
def equivalent_uniform(w, span, feet, width):
    """Uniform load (kPa) with the same mid-span moment as two rows of feet, w/2 each, `feet` apart, on a simple strip."""
    return 2 * w * (span - feet) / (span**2 * width)


def equivalent_uniform_tank(w, span, diameter, width):
    """The same for a flat-bottomed tank at mid-span whose weight is spread over the length `diameter`."""
    return w * (2 * span - diameter) / (span**2 * width)


# ---- lesson d: earthquake -------------------------------------------------------------------
def horizontal_factor(sds, zh=0.0, ap=AP, rp=RP, ip=IP):
    f = 0.4 * ap * sds * ip / rp * (1 + 2 * zh)
    return max(0.3 * sds * ip, min(1.6 * sds * ip, f))


def quake(w, sds, height, across, along, omega=OMEGA, zh=0.0):
    """Horizontal force, vertical force, largest foot force, pull and shear of one of four anchors (unit of w)."""
    eh, ev = horizontal_factor(sds, zh) * w, 0.2 * sds * w
    couple = eh * height / (2 * across) + 0.3 * eh * height / (2 * along)
    return {"eh": eh, "ev": ev, "foot": (w + ev) / 4 + couple,
            "pull": omega * couple - (0.9 * w - ev) / 4, "shear": omega * 1.3 * eh / 4}


def design_acceleration(sa, fa):
    return 2 / 3 * fa * sa


# ---- lesson e: road ------------------------------------------------------------------------
def lashings(w, demand, friction, tension, angle_deg):
    """Number of straps over the top so that friction alone holds the load."""
    return (demand - friction) * w / (2 * friction * tension * math.sin(math.radians(angle_deg)))


# ---- lesson f: sling and corner ----------------------------------------------------------------
def sling_tension(w, angle_deg, legs=2, dynamic=1.2):
    return dynamic * w / (legs * math.sin(math.radians(angle_deg)))


def corner_room(a, b, length, n=20000):
    """Greatest width of a rectangle of this length that passes a right-angle corner between corridors a and b."""
    best = min(a, b)
    for i in range(1, n):
        t = math.pi / 2 * i / n
        best = min(best, a * math.sin(t) + b * math.cos(t) - length * math.sin(t) * math.cos(t))
    return best


def corner_equal(a, length):
    return min(a, math.sqrt(2) * a - length / 2)


def results():
    m = masses()
    w = {k: weight(v) for k, v in m.items()}
    k = ASSUMED["foot_stiffness"]
    c, l, h = ASSUMED["feet_across"], ASSUMED["feet_along"], ASSUMED["centre_height"]
    span, pitch = ASSUMED["slab_span"], ASSUMED["machine_pitch"]
    out = {"m": m, "w": w}
    out["gap_critical"] = {s: w[s] / k for s in ("dry", "service", "test")}
    out["uniform"] = {s: equivalent_uniform(w[s], span, l, pitch) for s in ("dry", "service", "test")}
    out["sds"] = {"herat": design_acceleration(SA_HERAT, FA_HERAT), "kabul": design_acceleration(SA_KABUL, FA_KABUL)}
    out["quake"] = {p: quake(w["service"], s, h, c, l) for p, s in out["sds"].items()}
    out["transport"] = weight(m["dry"] + ASSUMED["transport_skid"])
    tank_v = D("permeate_tank_volume") / 2
    out["tank_height"] = tank_v / (math.pi / 4 * ASSUMED["tank_diameter"]**2)
    out["tank_pressure"] = 998 * G * out["tank_height"] / 1000
    return out


def main():
    r = results()
    m, w = r["m"], r["w"]
    print("masses (kg):", {k: round(v, 1) for k, v in m.items()})
    print("weights (kN):", {k: round(v, 2) for k, v in w.items()})
    lines = ["Chapter 39, loads. Equations: eq-ch39-feet, -gap, -uniform, -fp, -pull, -lash, -sling, -corner", ""]
    lines += [f"{'state':10s}{'mass kg':>10s}{'weight kN':>11s}{'one foot':>10s}{'two feet':>10s}{'gap mm':>8s}{'floor kPa':>11s}"]
    for s in ("dry", "service", "test"):
        lines.append(f"{s:10s}{m[s]:10.0f}{w[s]:11.2f}{w[s] / 4:10.2f}{w[s] / 2:10.2f}{r['gap_critical'][s]:8.2f}{r['uniform'][s]:11.2f}")
    lines += [f"water chamber {m['chamber_water']:.0f} kg, jacket {m['jacket_water']:.0f} kg; parts assumed "
              f"{sum(ASSUMED[k] for k in PARTS):.0f} kg; vessel {m['vessel']:.0f} kg, of it shells and door plates {m['main_parts']:.0f} kg"]
    f = four_feet(w["service"], ASSUMED["foot_stiffness"], 0.3)
    lines += ["feet, service, gap 0.3 mm: " + " ".join(f"{x:.2f}" for x in f)]
    lines += [f"VA floor loads: clinical {VA_CLINICAL_PSF * KPA_PER_PSF:.2f} kPa, mechanical {VA_MECHANICAL_PSF * KPA_PER_PSF:.2f} kPa"]
    lines += [f"tank 5 m3: height {r['tank_height']:.2f} m, pressure {r['tank_pressure']:.1f} kPa"]
    tw = weight(D("permeate_tank_volume") / 2 * 998 + 250)
    lines += [f"tank weight {tw:.2f} kN, equivalent uniform load "
              f"{equivalent_uniform_tank(tw, ASSUMED['slab_span'], ASSUMED['tank_diameter'], ASSUMED['tank_diameter']):.1f} kPa"]
    c, l, h, k = (ASSUMED[x] for x in ("feet_across", "feet_along", "centre_height", "foot_stiffness"))
    lines += [f"levelling tolerance {ASSUMED['gap_tolerance']} mm changes a foot by {k * ASSUMED['gap_tolerance'] / 4:.1f} kN"]
    for s in ("service", "test"):
        for g in (0.0, 0.1, 0.3, 0.5, 0.94):
            foot, pull = quake_uneven(w[s], r["sds"]["herat"], h, c, l, k, g)
            lines.append(f"Herat earthquake, {s}, gap {g} mm: foot {foot:.2f}, pull {pull:.2f} kN")
    for p in ("herat", "kabul"):
        q = quake(w["service"], r["sds"][p], h, c, l, omega=1.0)
        lines.append(f"{p}: least foot {(0.9 * w['service'] - q['ev']) / 4:.2f} - C {(q['pull'] + (0.9 * w['service'] - q['ev']) / 4):.2f} = {-q['pull']:.2f} kN (factor 1)")
    for p in ("herat", "kabul"):
        q = r["quake"][p]
        lines.append(f"{p}: SDS {r['sds'][p]:.3f}, Fp/W {q['eh'] / w['service']:.3f}, " +
                     ", ".join(f"{k} {v:.2f}" for k, v in q.items()) + " kN")
    lines.append(f"horizontal factor before the lower limit, Herat: {0.4 * r['sds']['herat'] * IP / RP:.3f}")
    wt = r["transport"]
    n8 = lashings(wt, 0.8, 0.3, 4.0, 80)
    n5 = lashings(wt, 0.5, 0.3, 4.0, 80)
    lines += [f"road: weight {wt:.2f} kN, straps forward {n8:.2f} (x1.25 {1.25 * n8:.2f}), sideways {n5:.2f} (x1.25 {1.25 * n5:.2f})"]
    lines += [f"tipping: half base needed sideways {0.5 * h:.3f} m, braking {0.8 * h:.3f} m; two wheels carry {wt / 2:.2f} kN each"]
    lines += [f"sling 60 deg {sling_tension(wt, 60):.2f} kN, 45 deg {sling_tension(wt, 45):.2f}, 30 deg {sling_tension(wt, 30):.2f} kN"]
    for a, b in ((1.5, 1.5), (1.6, 1.6), (1.8, 1.45), (1.5, 1.8)):
        lines.append(f"corner {a:.2f} x {b:.2f} m, length 1.80: greatest width {corner_room(a, b, 1.8):.3f} m")
    lines = [x for s in lines for x in (textwrap.wrap(s, 76, subsequent_indent="    ", drop_whitespace=True) if len(s) > 76 else [s])]
    write_output(__file__, "a_loads", lines)
    data = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    with open(os.path.join(data, "ch39-gap.csv"), "w", newline="\n") as fh:
        fh.write("gap,high,low\n")
        for i in range(0, 121, 2):
            f = four_feet(w["service"], ASSUMED["foot_stiffness"], i / 100)
            fh.write(f"{i / 100:.2f},{f[1]:.4f},{f[0]:.4f}\n")
    with open(os.path.join(data, "ch39-corner.csv"), "w", newline="\n") as fh:
        fh.write("angle,a150,a160\n")
        for i in range(0, 91, 2):
            t = math.radians(i)
            fh.write(f"{i}," + ",".join(f"{a * (math.sin(t) + math.cos(t)) - 1.8 * math.sin(t) * math.cos(t):.4f}" for a in (1.5, 1.6)) + "\n")


if __name__ == "__main__":
    main()
