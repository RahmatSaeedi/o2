"""Chapter 24: dryness along the steam line, separator, pressure reduction, salt in the steam.

    python companion/ch24/ch24_results.py       # runs everything of the chapter

Pressures kPa absolute, temperatures C, enthalpies kJ/kg, flows kg/h.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read  # noqa: E402
from steam import liquid, p_sat, saturated, t_sat, throttle, vapour, wet  # noqa: E402,F401

G = constant("standard_gravity")
R = constant("gas_constant")
M_W = constant("molar_mass_water") / 1000
K = 273.15


def D(key):
    """A number of the running project, by name."""
    return read("design", key)


P1, P2, P3 = D("generator_pressure"), D("sterilizer_supply_pressure"), D("exposure_pressure")
PATM, PATM_K = D("atmospheric_pressure"), D("atmospheric_pressure_kabul")
CHI_G = 0.99            # dryness at the generator outlet; assumed by design_steam.generation
ETA = 0.95              # share of the water that a separator removes; teaching assumption
CL_IN_NACL = 35.453 / 58.443


# [start: line]
def dryness_after(chi0, loss_per_metre, length, flow, p):
    """Dryness at the end of a pipe that loses heat and is not drained (W/m, m, kg/h)."""
    return chi0 - loss_per_metre * length * 3.6 / (flow * saturated(p=p).hfg)


def separate(chi, eta):
    """Dryness behind a separator that removes the share eta of the water."""
    return chi / (chi + (1 - eta) * (1 - chi))
# [end: line]


def dryness_by_marching(chi0, loss_per_metre, length, flow, p, n=2000):
    """Second route: follow vapour and water separately, metre by metre."""
    s = saturated(p=p)
    vapour_flow, water_flow = chi0 * flow, (1 - chi0) * flow
    for _ in range(n):
        dm = loss_per_metre * length / n * 3.6 / s.hfg
        vapour_flow, water_flow = vapour_flow - dm, water_flow + dm
    return vapour_flow / (vapour_flow + water_flow)


def supply_chain(main_flow, branch_flow):
    """Dryness at the generator, end of main, end of branch, behind the separator."""
    a = dryness_after(CHI_G, D("steam_main_heat_loss_per_metre"), D("steam_main_length"), main_flow, P1)
    b = dryness_after(a, D("steam_branch_heat_loss_per_metre"), D("steam_branch_length"), branch_flow, P1)
    return CHI_G, a, b, separate(b, ETA)


def superheat(p1, chi1, p2):
    """Superheat (K) after throttling from p1, chi1 to p2; negative means still wet: returns dryness deficit."""
    r = throttle(p1, p2, chi1=chi1)
    return r.t - t_sat(p2) if r.phase == "superheated" else 0.0


def dryness_for_superheat(p1, p2, dt):
    """Dryness before the valve that gives exactly the superheat dt (K) behind it."""
    s = saturated(p=p1)
    h = saturated(p=p2).hg if dt == 0 else vapour(p2, t_sat(p2) + dt).h
    return (h - s.hf) / s.hfg


# --------------------------------------------------------------- droplets
def viscosity_dilute(t):
    """Viscosity of steam at low density, Pa s (IAPWS R12-08, eq. 11)."""
    tr = (t + K) / 647.096
    h = (1.67752, 2.20462, 0.6366564, -0.241605)
    return 1e-6 * 100 * math.sqrt(tr) / sum(c / tr ** i for i, c in enumerate(h))


def stokes_diameter(u, p, accel=G):
    """Diameter (m) of the droplet that falls at the speed u (Stokes)."""
    s = saturated(p=p)
    return math.sqrt(18 * viscosity_dilute(s.t) * u / ((1 / s.vf - 1 / s.vg) * accel))


def cut_diameter(u, radius, path, gap, p):
    """Droplet that just crosses the gap while it turns with the steam on a curved path."""
    return stokes_diameter(u * gap / path, p, accel=u * u / radius)


# --------------------------------------------------------------- salt
def salt_in_steam(chi_g, eta, boiler_tds):
    """Dissolved solids of the condensed steam, mg/L (= mg per kg)."""
    return (1 - chi_g) * (1 - eta) * boiler_tds


def boiler_tds_for(limit, chi_g, eta, share):
    return limit / (share * (1 - chi_g) * (1 - eta))


def blowdown(feed, boiler):
    """Blowdown / steam from the salt balance (carry-over neglected)."""
    return feed / (boiler - feed)


# --------------------------------------------------------------- water that reaches the load
def water_for_heat(q, chi, p):
    """kg of water left at saturation when wet steam of dryness chi gives the heat q (kJ)."""
    return q / (chi * saturated(p=p).hfg)


def water_dried(heat_capacity, t_hot, p_low):
    """kg of water that a hot load can evaporate while it cools to saturation at p_low."""
    s = saturated(p=p_low)
    return heat_capacity * (t_hot - s.t) / s.hfg


def pack_with_slug(slug, heat_capacity, t0, p_exp, evacuations_after, share=0.7, keep=0.2, p_high=150.0, p_low=10.0):
    """Water (kg) on one pack just before drying: a slug lands with the first pulse, then the pack
    boils in each later evacuation. Returns (water left, own condensate kept, list of boiled masses).
    evacuations_after: 2 in the cycle's time table (three vacuum pulses, slug with the first one)."""
    t, water, own, boiled = t0, slug, 0.0, []
    s_low = saturated(p=p_low)
    for k, p in enumerate([p_high] * 3 + [p_exp]):
        s = saturated(p=p)
        rise = (share if k < 3 else 1.0) * (s.t - t)
        t += rise
        kept = keep * heat_capacity * rise / s.hfg
        water, own = water + kept, own + kept
        if k < evacuations_after:
            gone = min(water, heat_capacity * (t - s_low.t) / s_low.hfg)
            water -= gone
            boiled.append(gone)
            t -= gone * s_low.hfg / heat_capacity
    return water, own, boiled


def record_gap(p, chi1=None, y_gas=0.0, p1=P1):
    """Measured temperature minus T_sat(P) in the chamber: superheat, wet steam or gas."""
    if chi1 is not None:
        return superheat(p1, chi1, p)
    return t_sat((1 - y_gas) * p) - t_sat(p)
