"""Chapter 3: one day of a small teaching plant. Water, chloride and energy balances,
the test of the possible faults, and the reconciliation of the measurements.

    python companion/ch03/ch03_plant.py

All readings are invented for teaching. Water: 1 m3 is taken as 1000 kg.
Volumes m3/day, chloride g/m3, steam and condensate t/day, energy MJ/day.
"""
from __future__ import annotations

import functools
import math
import os
import sys
import textwrap

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import steam  # noqa: E402
import bookdata  # noqa: E402


def write_output(program, name, lines):
    """Long lines are folded to the printed width."""
    bookdata.write_output(program, name, [w for s in lines for w in
                          (textwrap.wrap(s, 78, subsequent_indent="    ") if len(s) > 78 else [s])])

# readings of the day: (value, standard uncertainty)
READ = {"Vf": (12.10, 0.121), "Vc_meter": (3.00, 0.03), "Vr": (5.15, 0.0515), "Vg": (2.85, 0.0285),
        "dVt": (0.50, 0.05), "cf": (100.0, 2.0), "cp": (3.0, 0.3), "cc": (326.0, 6.5),
        "mk": (0.80, 0.016), "mb": (0.20, 0.02), "El": (2600 * 3.6, 26 * 3.6), "Ql": (60 * 3.6, 15 * 3.6)}
RUN_HOURS, BUCKET_L, BUCKET_S = 20.0, 10.0, 204.0
P_STEAM, T_MAKEUP, T_RETURN = 400.0, 20.0, 95.0        # kPa absolute, C, C


@functools.lru_cache
def enthalpies():
    """kJ/kg = MJ/t: steam and boiler water at P_STEAM, makeup, returned condensate."""
    s = steam.saturated(p=P_STEAM)
    return s.hg, s.hf, steam.liquid(P_STEAM, T_MAKEUP).h, steam.liquid(P_STEAM, T_RETURN).h


# [start: salt]
def concentrate_from_salt(vf, cf, cp, cc):
    """Concentrate volume from the water and chloride balances of the RO unit."""
    return vf * (cf - cp) / (cc - cp)
# [end: salt]


def spread(f, items):
    """Standard uncertainty of f(*values): each input alone moved by its own u."""
    x = [v for v, _ in items]
    parts = []
    for i, (v, u) in enumerate(items):
        up, dn = x.copy(), x.copy()
        up[i], dn[i] = v + u, v - u
        parts.append((f(*up) - f(*dn)) / 2)
    return math.sqrt(sum(p * p for p in parts))


def steam_from_electricity(el, ql, mg, mk, mb):
    """Steam (t/day) from the energy and water balances of the generator."""
    hs, hb, hg, hk = enthalpies()
    return (el - ql - mb * (hb - hg) + mk * (hk - hg)) / (hs - hg)


def faults():
    """The missing 0.60 m3 put at each place in turn: Vf, Vp, Vc seen by the RO unit."""
    vf, vc, vr, vg, dv = (READ[k][0] for k in ("Vf", "Vc_meter", "Vr", "Vg", "dVt"))
    use = vr + vg + dv
    gap = vf - vc - use
    cases = [("concentrate pipe", vf, use, vc + gap), ("permeate, rinse, generator", vf, use + gap, vc),
             ("raw water before RO", vf - gap, use, vc)]
    cf, cp, cc = (READ[k][0] for k in ("cf", "cp", "cc"))
    return gap, [(n, f, p, c, f * cf, p * cp + c * cc) for n, f, p, c in cases]


# [start: single]
def reconcile_one(values, u, signs):
    """One balance sum(signs*values) = 0: corrections in proportion to the variances."""
    r = sum(s * v for s, v in zip(signs, values))
    total = sum((s * w) ** 2 for s, w in zip(signs, u))
    return r, math.sqrt(total), [v - s * w * w * r / total for s, v, w in zip(signs, values, u)]
# [end: single]


NAMES = ["Vf", "Vc", "Vr", "Vg", "dVt", "cf", "cp", "cc", "mk", "mb", "El", "Ql"]


def bucket():
    v = BUCKET_L / BUCKET_S * 3600 * RUN_HOURS / 1000
    return v, 0.02 * v


def measured():
    d = dict(READ)
    d["Vc"] = bucket()
    return np.array([d[k][0] for k in NAMES]), np.array([d[k][1] for k in NAMES])


# [start: constraints]
def constraints(z):
    """z = the 12 measured values, then permeate and steam."""
    vf, vc, vr, vg, dv, cf, cp, cc, mk, mb, el, ql, vp, ms = z
    hs, hb, hg, hk = enthalpies()
    return np.array([vf - vp - vc,  # RO unit, water
                     vf * cf - vp * cp - vc * cc,  # RO unit, chloride
                     vp - vr - vg - dv,  # tank, water
                     vg + mk - ms - mb,  # generator, water
                     el - ql + vg * hg + mk * hk - ms * hs - mb * hb])  # generator, energy
# [end: constraints]


def reconcile_all():
    """Least corrections (each divided by its u) that satisfy all five balances."""
    x, u = measured()
    z = np.concatenate([x, [x[2] + x[3] + x[4], x[3] + x[8] - x[9]]])
    weight = np.concatenate([1 / u ** 2, [0, 0]])
    n = len(z)
    for _ in range(20):
        g = constraints(z)
        jac = np.array([(constraints(z + dz) - constraints(z - dz)) / (2 * h) for dz, h in
                        ((np.eye(n)[i] * 1e-4 * max(1, abs(z[i])), 1e-4 * max(1, abs(z[i]))) for i in range(n))]).T
        size = np.abs(jac).max(axis=1)
        a = np.block([[np.diag(weight), (jac / size[:, None]).T], [jac / size[:, None], np.zeros((5, 5))]])
        rhs = np.concatenate([weight * (np.concatenate([x, z[n - 2:]]) - z), -g / size])
        dz = np.linalg.solve(a, rhs)[:n]
        z = z + dz
        if np.abs(dz / np.maximum(1, np.abs(z))).max() < 1e-12:
            break
    return x, u, z, float((((z[:12] - x) / u) ** 2).sum())


def energy_table(vg, mk, ms, mb, ql):
    """Energy above makeup water at 20 C, MJ/day."""
    hs, hb, hg, hk = enthalpies()
    return {"steam": ms * (hs - hg), "blowdown": mb * (hb - hg), "loss": ql, "returned": mk * (hk - hg)}


# peak hour of the same plant (assumed flows): m3/h and t/h
PEAK = {"Vf": 0.605, "Vc": 0.180, "Vp": 0.425, "Vr": 0.80, "Vg": 0.35, "mk": 0.09, "ms": 0.42, "mb": 0.02, "Ql": 9.0}


def main() -> None:
    v = {k: a for k, (a, _) in READ.items()}
    c = [READ[k] for k in ("Vf", "cf", "cp", "cc")]
    vc = concentrate_from_salt(*[a for a, _ in c])
    uc = spread(concentrate_from_salt, c)
    single = [spread(concentrate_from_salt, [(a, w if i == j else 0) for j, (a, w) in enumerate(c)]) for i in range(4)]
    vb, ub = bucket()
    first = v["Vf"] - v["Vc_meter"] - v["Vr"] - v["Vg"]
    gap, rows = faults()
    ug = math.sqrt(sum(READ[k][1] ** 2 for k in ("Vf", "Vc_meter", "Vr", "Vg", "dVt")))
    write_output(__file__, "a_gap", [
        f"missing at first {first:.2f}; in the tank {v['dVt']:.2f}; left {gap:.2f} m3 (u {ug:.3f}, ratio {gap / ug:.1f})",
        f"concentrate from chloride: {vc:.3f} m3 (u {uc:.3f}); recovery {1 - vc / v['Vf']:.4f}",
        "  each input alone (Vf, cf, cp, cc): " + ", ".join(f"{q:.4f}" for q in single),
        f"  from the water balance 3.60, u {math.sqrt(ug ** 2 - .03 ** 2):.3f}",
        f"share of concentrate in feed (cf-cp)/(cc-cp) = {vc / v['Vf']:.4f}; meter 3.00, difference {vc - 3:.3f}",
        f"  difference / u = {(vc - 3) / math.hypot(uc, .03):.1f}",
        "fault at                    Vf     Vp     Vc    Cl in   Cl out  in-out  (in-out)/u",
        *[f"{n:26s} {f:5.2f}  {p:5.2f}  {q:5.2f}  {i:6.0f}  {o:6.0f}  {i - o:6.0f}  "
          f"{(i - o) / salt_u(f, p, q):5.1f} u {salt_u(f, p, q):.1f}" for n, f, p, q, i, o in rows],
        f"bucket: {BUCKET_L / BUCKET_S * 60:.3f} L/min -> {vb:.3f} m3/day (u {ub:.3f});"
        f" at 3.00 m3/day the bucket needs {BUCKET_L / (3000 / RUN_HOURS / 3600):.0f} s, at 3.60 {BUCKET_L / (3600 / RUN_HOURS / 3600):.0f} s",
    ])
    hs, hb, hg, hk = enthalpies()
    ms_w = v["Vg"] + v["mk"] - v["mb"]
    u_w = math.sqrt(READ["Vg"][1] ** 2 + READ["mk"][1] ** 2 + READ["mb"][1] ** 2)
    it = [READ[k] for k in ("El", "Ql", "Vg", "mk", "mb")]
    ms_e, u_e = steam_from_electricity(*[a for a, _ in it]), spread(steam_from_electricity, it)
    write_output(__file__, "b_generator", [
        f"kJ/kg: steam {hs:.1f}, boiler water {hb:.1f}, makeup {hg:.1f}, returned {hk:.1f}",
        f"t_sat {steam.t_sat(P_STEAM):.1f} C, latent {hs - hb:.1f}, steam above makeup {hs - hg:.1f}",
        f"steam from water balance {ms_w:.3f} t (u {u_w:.3f})",
        f"El-Ql {v['El'] - v['Ql']:.0f}; blowdown {v['mb'] * (hb - hg):.1f}; returned {v['mk'] * (hk - hg):.1f} MJ",
        f"steam from electricity  {ms_e:.3f} t (u {u_e:.3f}); difference {ms_e - ms_w:.3f},"
        f" ratio {(ms_e - ms_w) / math.hypot(u_w, u_e):.1f}",
        f"feed water mixture: {(v['Vg'] * hg + v['mk'] * hk) / (v['Vg'] + v['mk']):.1f} kJ/kg",
        f"feed temperature about {(v['Vg'] * 20 + v['mk'] * 95) / (v['Vg'] + v['mk']):.1f} C",
        f"chloride in boiler water {v['Vg'] * v['cp'] / v['mb']:.2f} g/m3, ratio {v['Vg'] / v['mb']:.2f}",
        f"no return: extra energy {v['mk'] * (hk - hg) / 3.6:.0f} kWh/day",
    ])
    b = bucket()
    vals = [v["Vf"], b[0], v["Vr"], v["Vg"], v["dVt"]]
    us = [READ["Vf"][1], b[1], READ["Vr"][1], READ["Vg"][1], READ["dVt"][1]]
    r, ur, new = reconcile_one(vals, us, [1, -1, -1, -1, -1])
    write_output(__file__, "c_one_balance", [
        f"residual {r:.4f} m3, u {ur:.4f}, ratio {r / ur:.2f}",
        *[f"{n:4s} {a:7.3f} u {w:.4f}  u^2 {w * w:.5f} -> {q:7.3f}  ({q - a:+.4f})"
          for n, a, w, q in zip(("Vf", "Vc", "Vr", "Vg", "dVt"), vals, us, new)],
        f"sum of u^2 {ur ** 2:.5f}; balance after {new[0] - sum(new[1:]):.1e}"])
    x, u, z, q = reconcile_all()
    e = energy_table(z[3], z[8], z[13], z[9], z[11])
    hb_ = [f"{n:4s} {a:9.3f}  u {w:7.4f} -> {s:9.3f}  ({(s - a) / w:+.2f} u)" for n, a, w, s in zip(NAMES, x, u, z)]
    write_output(__file__, "d_all_balances", [
        *hb_, f"Vp {z[12]:.3f}  ms {z[13]:.3f}  recovery {z[12] / z[0]:.4f}",
        f"sum of squares {q:.2f} with 3 redundant balances; 95 % limit 7.81",
        "chloride: feed {:.0f} permeate {:.1f} concentrate {:.0f} g/day".format(z[0] * z[5], z[12] * z[6], z[1] * z[7]),
        f"to drain and exhaust from the sterilizers: {z[13] - z[8]:.3f} t",
        "energy above 20 C, kWh/day: electricity {:.0f}; ".format(z[10] / 3.6)
        + ", ".join(f"{k} {w / 3.6:.0f}" for k, w in e.items()),
        f"  out - returned = {(e['steam'] + e['blowdown'] + e['loss'] - e['returned']) / 3.6:.0f} kWh;"
        f" left at the sterilizers {(e['steam'] - e['returned']) / 3.6:.0f}"])
    pk = PEAK
    ep = energy_table(pk["Vg"], pk["mk"], pk["ms"], pk["mb"], pk["Ql"])
    power = (ep["steam"] + ep["blowdown"] + ep["loss"] - ep["returned"]) / 3.6
    write_output(__file__, "e_peak", [
        f"RO: {pk['Vf']} - {pk['Vc']} = {pk['Vf'] - pk['Vc']:.3f} m3/h; tank {pk['Vp'] - pk['Vr'] - pk['Vg']:+.3f} m3/h",
        f"steam {pk['ms']} = {pk['Vg']} + {pk['mk']} - {pk['mb']} t/h",
        "kW: " + ", ".join(f"{k} {w / 3.6:.1f}" for k, w in ep.items()) + f"; electricity {power:.1f}",
        f"left at the sterilizers {(ep['steam'] - ep['returned']) / 3.6:.1f} kW",
        f"mean power of the day {z[10] / 3.6 / 24:.0f} kW over 24 h"])


def salt_u(vf, vp, vc):
    """u of (chloride in - chloride out): 1 % on volumes, and the three analyses."""
    cf, cp, cc = (READ[k] for k in ("cf", "cp", "cc"))
    return math.sqrt((vf * cf[1]) ** 2 + (vp * cp[1]) ** 2 + (vc * cc[1]) ** 2
                     + (.01 * vf * cf[0]) ** 2 + (.01 * vp * cp[0]) ** 2 + (.01 * vc * cc[0]) ** 2)


if __name__ == "__main__":
    main()
