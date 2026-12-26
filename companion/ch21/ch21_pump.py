"""Chapter 21: pump-down of the chamber, liquid-ring pump, ring water, leak, power.

Equation solved everywhere:   V dP/dt = V r - S0 (P - Pu)
    V chamber volume, r leak as a pressure rise rate, S0 nominal suction flow,
    Pu lowest pressure of the pump. Pressures kPa absolute, time min, flow m3/min.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read      # noqa: E402
from steam import liquid, p_sat, saturated, t_sat        # noqa: E402

D = lambda key: read("design", key)      # noqa: E731
V = D("chamber_volume")                  # m3
P_ATM, P_ATM_K = D("atmospheric_pressure"), D("atmospheric_pressure_kabul")
P_LOW, P_HIGH, P_EXP = D("pulse_low_pressure"), D("pulse_high_pressure"), D("exposure_pressure")
T_EV = D("evacuation_time")
FRESH, POWER = D("vacuum_pump_fresh_water"), D("vacuum_pump_power")
CP = 4.186                               # kJ/(kg K), as in companion/design
# Leaflet LEM 25/50, page 2, LEM 50 at 3500 rpm and 120 mbar:
TOTAL_60 = 0.48 * 1000 / 60              # L/min, all the water through the pump of about 60 m3/h
MAKE_UP = ((10, 0.12), (5, 0.20), (2, 0.31))   # K above the fresh water, m3/h of fresh water


# [start: pumpdown]
def pumpdown_time(v, s0, p1, p2, pu=0.0, rise=0.0):
    """Minutes from p1 to p2; s0 in m3/min, leak given as pressure rise (kPa/min)."""
    end = pu + rise * v / s0             # pressure at which the pump only balances the leak
    if p2 <= end:
        return math.inf
    return v / s0 * math.log((p1 - end) / (p2 - end))


def flow_needed(v, minutes, p1, p2, pu=0.0):
    """Nominal suction flow, m3/h."""
    return 60 * v / minutes * math.log((p1 - pu) / (p2 - pu))
# [end: pumpdown]


def catalogue():
    with open(os.path.join(HERE, "ch21_lem50.csv"), encoding="utf-8") as fh:
        rows = csv.DictReader(s for s in fh if not s.startswith("#"))
        return [tuple(float(r[k]) for k in ("pressure_kPa", "flow_m3h", "power_kW")) for r in rows]


def fit():
    """S = S0 (1 - Pu/P) at the points up to 20 kPa, least squares in 1/P. Returns S0, Pu at 15 C."""
    pts = [(1 / p, s) for p, s, _ in catalogue() if p <= 20]
    n = len(pts)
    mx, my = sum(x for x, _ in pts) / n, sum(y for _, y in pts) / n
    b = sum((x - mx) * (y - my) for x, y in pts) / sum((x - mx) ** 2 for x, _ in pts)
    s0 = my - b * mx
    return s0, -b / s0


S_FIT, PU_15 = fit()
EXCESS = PU_15 - p_sat(15)               # kPa above the vapour pressure of the water that ENTERS (15 C)


def total_water(nominal=60.0):
    """L/min through the pump, scaled with the nominal flow (assumption)."""
    return TOTAL_60 * nominal / 60


def outlet_temperature(t_fresh, fresh=FRESH, power=POWER):
    """C of the water that leaves the pump and overflows; all motor power goes into the water."""
    return t_fresh + power * 60 / (fresh * CP)


def inlet_temperature(t_fresh, fresh=FRESH, power=POWER, total=TOTAL_60):
    """C of the water that enters the pump: fresh water mixed with water that comes back."""
    return t_fresh + max(0.0, 1 - fresh / total) * power * 60 / (fresh * CP)


def lowest_pressure(t_in):
    """t_in: water that enters. The warming inside the pump is a part of EXCESS."""
    return p_sat(t_in) + EXCESS


def lowest_pressure_strict(t_out, test_power=1.89):
    """Upper estimate: the ring is as warm as the water that leaves, also in the maker's test."""
    return p_sat(t_out) + PU_15 - p_sat(15 + test_power * 60 / (TOTAL_60 * CP))


def required(t_fresh, p_atm=P_ATM, fresh=FRESH, power=POWER, minutes=T_EV, total=TOTAL_60):
    pu = lowest_pressure(inlet_temperature(t_fresh, fresh, power, total))
    return flow_needed(V, minutes, p_atm, P_LOW, pu)


def isothermal_power(flow_m3h, p, p_out):
    """kW to compress a perfect gas at constant temperature from p to p_out."""
    return flow_m3h / 3600 * p * math.log(p_out / p)


def by_steps(v, s0, p1, p2, pu, rise=0.0, dt=1e-4):
    """Second route: small time steps."""
    p, t = p1, 0.0
    while p > p2:
        p += (rise - s0 / v * (p - pu)) * dt
        t += dt
        if t > 60:
            return math.inf
    return t


def by_catalogue(v, p1, p2, n=4000):
    """Second route: integrate V dP / (P S) with the read points, S by straight lines in log P."""
    pts = [(math.log(p), s / 60) for p, s, _ in catalogue()]

    def s_at(p):
        x = math.log(min(max(p, 3.3), 90))
        for (a, sa), (b, sb) in zip(pts, pts[1:]):
            if x <= b:
                return sa + (sb - sa) * (x - a) / (b - a)
        return pts[-1][1]
    h = math.log(p1 / p2) / n
    return sum(v / s_at(p2 * math.exp((i + .5) * h)) * h for i in range(n))
