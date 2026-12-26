"""Chapter 29: pump, membrane train and valves of one reverse-osmosis skid, solved together.

Pressures in MPa gauge, flows in m3/h, concentrations in mg/L, temperature in C.
The membrane march is written again here (chapters 13, 14 and 28 explain it); it does not
import companion/design, so that the feed pressure of chapter 28 is a real test for it.
"""
from __future__ import annotations

import csv
import functools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read  # noqa: E402
from steam import if97  # noqa: E402

G = constant("standard_gravity")


@functools.lru_cache(None)
def D(key):
    """A value of the running project, by name."""
    return read("design", key)


C = functools.lru_cache(None)(constant)


@functools.lru_cache(None)
def density(t, p_kpa=300.0):
    return 1 / if97.liquid(p_kpa, t).v


# ---------------------------------------------------------------- pump
with open(os.path.join(HERE, "ch29_pump.csv"), encoding="utf-8") as fh:
    CURVE = [{k: float(v) for k, v in row.items()} for row in csv.DictReader(fh)]


def table(column, flow):
    """Straight line between the read points; the last two points are extended."""
    pts = [(r["flow_m3_h"], r[column]) for r in CURVE]
    i = min(max(1, next((k for k, q in enumerate(pts) if q[0] >= flow), len(pts) - 1)), len(pts) - 1)
    (x0, y0), (x1, y1) = pts[i - 1], pts[i]
    return y0 + (y1 - y0) * (flow - x0) / (x1 - x0)


# [start: pump]
def head(flow, speed=1.0, column="head_19_m"):
    """Affinity laws: the point (V/s) of the full-speed curve moves to V, s^2 H."""
    return speed ** 2 * table(column, flow / speed)


def shaft_kw(flow, speed=1.0, t=10.0, column="head_19_m"):
    """Shaft power = rho g H V / efficiency; efficiency read at the similar point V/s."""
    eta = table("efficiency_pct", flow / speed) / 100
    return density(t) * G * head(flow, speed, column) * flow / 3600 / eta / 1000
# [end: pump]


# ---------------------------------------------------------------- membranes
def tcf(t):
    k = C("filmtec_tcf_above_25c") if t >= 25 else C("filmtec_tcf_below_25c")
    return math.exp(k * (1 / 298.15 - 1 / (t + 273.15)))


def train(feed, conc, pressure, t, new=False, back=0.05, array=(2, 1), per=3, blocked=1.0):
    """March element by element; per element the water balance is solved by halving."""
    area = D("membrane_element_area")
    a = D("membrane_water_permeability") * tcf(t) * (1 if new else D("membrane_water_ageing"))
    b = D("membrane_salt_permeability") * tcf(t) * (1 if new else D("membrane_salt_ageing"))
    pi = D("softened_osmotic_pressure") / D("softened_tds")
    q, c, p, made, salt, rows = feed, conc, pressure, 0.0, 0.0, []
    for stage, housings in enumerate(array):
        for _ in range(per):
            qe = q / housings

            def state(y):
                mean = -c * math.log(1 - y) / y
                beta = math.exp(0.7 * y)
                drop = blocked * 0.012 * (qe * (1 - y / 2)) ** 1.7
                j = y * qe * 1000 / area
                cp = b * beta * mean / (j + b)
                can = a * (p - drop / 2 - back - pi * (beta * mean - cp))
                return j, cp, drop, can, pi * (beta * mean - cp)
            lo, hi = 1e-6, 0.95
            for _ in range(34):
                y = (lo + hi) / 2
                j, cp, drop, can, dpi = state(y)
                lo, hi = (y, hi) if can > j else (lo, y)
            perm = y * q
            salt += perm * cp
            made += perm
            c = (q * c - perm * cp) / (q - perm)
            q -= perm
            p -= drop
            rows.append(dict(stage=stage + 1, flux=j, tds=cp, pressure=p, flow=q / housings, wall=math.exp(0.7 * y) * c,
                             recovery=y, dpi=dpi, housings=housings))
    mean_dpi = sum(r["dpi"] * r["housings"] for r in rows) / sum(r["housings"] for r in rows)
    return dict(dpi=mean_dpi, permeate=made, tds=salt / made, concentrate=q, conc_tds=c, pc=p, drop=pressure - p, rows=rows)


def fresh_tds():
    """Salinity of the water before the recycle joins it, back from the balance of chapter 28."""
    w, r = D("first_pass_feed_flow"), D("first_pass_recycle_flow")
    return (D("first_pass_feed_tds") * (w + r) - r * D("first_pass_concentrate_tds")) / w


def valve_kv(flow, dp_mpa):
    return flow / math.sqrt(dp_mpa / 0.1)


def valve_flow(kv, dp_mpa):
    return kv * math.sqrt(max(dp_mpa, 0) / 0.1)


# ---------------------------------------------------------------- the whole skid
# [start: skid]
def skid(t, speed, kv_out, kv_drain, kv_recycle, new=False, ps=None, blocked=1.0):
    """Flows of the skid for given valve settings. Unknown: feed pressure and pump flow.

    pump:      P_feed = P_suction + rho g H(V) - (V / kv_out)^2 x 0.1
    membranes: march(V, P_feed) gives permeate, concentrate and P_concentrate
    valves:    concentrate = drain(P_concentrate) + recycle(P_concentrate - P_suction)
    """
    ps = D("pump_suction_pressure") if ps is None else ps
    c = fresh_tds()
    feed_c = c * 1.05
    for _ in range(12):
        def lack(v):
            pf = ps + density(t) * G * head(v, speed) / 1e6 - (v / kv_out) ** 2 * 0.1
            m = train(v, feed_c, pf, t, new, blocked=blocked)
            out = valve_flow(kv_drain, m["pc"]) + valve_flow(kv_recycle, m["pc"] - ps)
            return m["concentrate"] - out, m, pf
        lo, hi = 0.4, 4.3
        for _ in range(32):
            v = (lo + hi) / 2
            lo, hi = (v, hi) if lack(v)[0] < 0 else (lo, v)
        _, m, pf = lack(v)
        rec = valve_flow(kv_recycle, m["pc"] - ps)
        old, feed_c = feed_c, ((v - rec) * c + rec * m["conc_tds"]) / v
        if abs(old - feed_c) < 1e-3:
            break
    drain = valve_flow(kv_drain, m["pc"])
    return dict(m, pump=v, pf=pf, drain=drain, recycle=rec, feed_tds=feed_c, recovery=m["permeate"] / (m["permeate"] + drain),
                shaft=shaft_kw(v, speed, t), last=m["rows"][-1]["flow"])
# [end: skid]


def design_point(t, new=False, permeate=None, drain=None, recycle=None, array=(2, 1)):
    """Feed pressure for the wanted flows; returns the march at that pressure."""
    vp = permeate or D("first_pass_permeate_flow")
    vd = drain or D("first_pass_concentrate_flow")
    vr = D("first_pass_recycle_flow") if recycle is None else recycle
    c, feed = fresh_tds(), vp + vd + vr
    fc = c * 1.05
    for _ in range(15):
        lo, hi = 0.1, 3.0
        for _ in range(32):
            p = (lo + hi) / 2
            lo, hi = (p, hi) if train(feed, fc, p, t, new, array=array)["permeate"] < vp else (lo, p)
        m = train(feed, fc, p, t, new, array=array)
        old, fc = fc, ((vp + vd) * c + vr * m["conc_tds"]) / feed
        if abs(old - fc) < 1e-3:
            break
    return dict(m, pf=p, pump=feed, feed_tds=fc)


def speed_for(flow, dp_mpa, t):
    """Speed ratio at which the pump gives `flow` with the rise `dp_mpa`."""
    lo, hi = 0.4, 1.2
    for _ in range(50):
        s = (lo + hi) / 2
        lo, hi = (s, hi) if density(t) * G * head(flow, s) / 1e6 < dp_mpa else (lo, s)
    return s


def silica_solubility(t):
    return 10 ** (4.52 - 731 / (t + 273.15))


def wall_silica(m, recovery):
    """Silica at the wall of the last element: beta = exp(0.7 y) with the recovery y of that element."""
    return math.exp(0.7 * m["rows"][-1]["recovery"]) * D("raw_silica") / (1 - recovery)


def drain_opened(t, recovery, setting):
    """Full speed, outlet valve as set in winter, drain valve opened until the wanted recovery is reached."""
    lo, hi = setting["kv_drain"], 5 * setting["kv_drain"]
    for _ in range(18):
        kv = (lo + hi) / 2
        r = skid(t, 1.0, **dict(setting, kv_drain=kv))
        lo, hi = (kv, hi) if r["recovery"] > recovery else (lo, kv)
    return kv, r


def winter_setting():
    """Valve settings that give the design flows in winter with the pump at full speed."""
    t = D("raw_water_temperature_winter")
    m = design_point(t)
    ps = D("pump_suction_pressure")
    rise = density(t) * G * head(m["pump"]) / 1e6
    return dict(kv_out=valve_kv(m["pump"], ps + rise - m["pf"]),
                kv_drain=valve_kv(D("first_pass_concentrate_flow"), m["pc"]),
                kv_recycle=valve_kv(D("first_pass_recycle_flow"), m["pc"] - ps)), m
