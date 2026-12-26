"""Chapter 26: condensate load, flash steam, trap orifice, drainage, two-phase flow, water hammer.

Pressures in kPa absolute, temperatures in C, everything else in SI units unless the name says so.
Steam properties: companion/steam (IAPWS-IF97).
"""
from __future__ import annotations

import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import steam                                            # noqa: E402
from bookdata import constant                           # noqa: E402

G = constant("standard_gravity")


# ---------------------------------------------------------------- load
def pipe_mass(d_in, d_out, length, density):
    """Mass of a pipe, kg (diameters in m)."""
    return density * math.pi / 4 * (d_out ** 2 - d_in ** 2) * length


def warm_up_condensate(mass, c, t1, p):
    """kg of steam condensed to warm `mass` from t1 to saturation at p (all heat from h_fg at p)."""
    s = steam.saturated(p=p)
    return mass * c * (s.t - t1) / s.hfg


def warm_up_condensate_early(mass, c, t1, p, steps=2000):
    """The same if every bit of condensate leaves at once, at the metal temperature of that moment.

    dm (h_g(p) - h_l(T)) = M c dT
    """
    s = steam.saturated(p=p)
    dt = (s.t - t1) / steps
    total = 0.0
    for i in range(steps):
        t = t1 + (i + 0.5) * dt
        total += mass * c * dt / (s.hg - steam.saturated(t=t).hf)
    return total


def running_condensate(loss_per_metre, length, p):
    """kg/h condensed by a heat loss in W/m."""
    return loss_per_metre * length * 3.6 / steam.saturated(p=p).hfg


def insulation_heat(r_in, r_out, k, rho, cp, rise, seconds, linear=True, n=60):
    """J per metre of pipe that insulation takes while the pipe wall warms by `rise` (explicit steps, 10 W/(m2 K) outside).

    linear: the wall warms at a constant rate; otherwise it is hot from the first moment.
    """
    dr = (r_out - r_in) / n
    r = [r_in + i * dr for i in range(n + 1)]
    steps = int(seconds / (0.2 * dr * dr * rho * cp / k)) + 1
    dt, t, heat = seconds / steps, [0.0] * (n + 1), 0.0
    for j in range(steps):
        t[0] = rise * ((j + 0.5) / steps if linear else 1.0)
        q = [2 * math.pi * k * (r[i] + dr / 2) * (t[i] - t[i + 1]) / dr for i in range(n)]
        heat += q[0] * dt
        for i in range(1, n):
            t[i] += dt * (q[i - 1] - q[i]) / (rho * cp * 2 * math.pi * r[i] * dr)
        t[n] += dt * (q[-1] - 20 * math.pi * r_out * t[n]) / (rho * cp * math.pi * r_out * dr)
    return heat + rho * cp * math.pi * r_in * dr * rise          # the half cell at the wall


# ---------------------------------------------------------------- flash steam
def flash_fraction(p1, p2):
    """kg of vapour per kg of saturated water that falls from p1 to p2 at constant enthalpy."""
    a, b = steam.saturated(p=p1), steam.saturated(p=p2)
    return (a.hf - b.hf) / b.hfg


def void_fraction(x, rho_l, rho_v, slip=1.0):
    """Share of the pipe section filled by vapour; slip = u_v / u_l."""
    return 1 / (1 + slip * (1 - x) / x * rho_v / rho_l)


def mixture_density(x, rho_l, rho_v):
    """Density of a homogeneous mixture (both phases with one velocity)."""
    return 1 / (x / rho_v + (1 - x) / rho_l)


# ---------------------------------------------------------------- orifice
def liquid_flow(d, cd, rho, dp_kpa):
    """kg/h of liquid that does not flash, through an orifice of diameter d (m)."""
    return 3600 * cd * math.pi / 4 * d * d * math.sqrt(2 * rho * dp_kpa * 1000)


def orifice_diameter(flow_kg_h, cd, rho, dp_kpa):
    """Diameter (m) for a flow of liquid that does not flash."""
    return math.sqrt(flow_kg_h / 3600 / (cd * math.pi / 4 * math.sqrt(2 * rho * dp_kpa * 1000)))


# [start: critical]
def equilibrium_flux(p1, p2, liquid=True, steps=400):
    """Largest G = rho sqrt(2 (h1 - h)) between p1 and p2, kg/(m2 s), and the pressure there."""
    a = steam.saturated(p=p1)
    h1, s1 = (a.hf, a.sf) if liquid else (a.hg, a.sg)
    best, where = 0.0, p1
    for i in range(1, steps + 1):
        p = p1 - (p1 - p2) * i / steps
        b = steam.saturated(p=p)
        x = (s1 - b.sf) / (b.sg - b.sf)
        h = b.hf + x * b.hfg
        v = b.vf + x * (b.vg - b.vf)
        g = math.sqrt(2000 * (h1 - h)) / v
        if g > best:
            best, where = g, p
    return best, where
# [end: critical]


def equilibrium_flow(d, cd, p1, p2, liquid=True):
    """kg/h through an orifice in thermodynamic equilibrium (lower limit for flashing water)."""
    return 3600 * cd * math.pi / 4 * d * d * equilibrium_flux(p1, p2, liquid)[0]


def head_for_flow(flow_kg_h, d, cd, rho):
    """Height (m) of water above the trap that drives this flow of water without flashing."""
    u = flow_kg_h / 3600 / (cd * math.pi / 4 * d * d * rho)
    return u * u / (2 * G)


def largest_shortage(minutes, capacity):
    """kg by which a demand (kg/h, one value a minute) runs ahead of a constant supply (kg/h) at the worst moment."""
    level = worst = 0.0
    for q in minutes:
        level = min(0.0, level + (capacity - q) / 60)
        worst = min(worst, level)
    return -worst


# ---------------------------------------------------------------- traps
def float_largest_pressure(volume, mass, arm_ratio, d_seat, rho_l):
    """Largest pressure difference (kPa) against which a float can open its valve."""
    force = (rho_l * volume - mass) * G * arm_ratio
    return force / (math.pi / 4 * d_seat ** 2) / 1000


def cooling_leg(flow_kg_h, cp, subcooling, h_out, d_out, t_mean, t_room):
    """Length (m) of bare pipe in which the condensate loses `subcooling` K."""
    q = flow_kg_h / 3600 * cp * 1000 * subcooling
    return q / (h_out * math.pi * d_out * (t_mean - t_room))


# ---------------------------------------------------------------- drainage
def segment(depth, d):
    """Area (m2), wetted wall (m) and surface width (m) of water of `depth` in a round pipe."""
    a = 2 * math.acos(1 - 2 * depth / d)
    return d * d / 8 * (a - math.sin(a)), d * a / 2, d * math.sin(a / 2)


def drainage_depth(flow_kg_h, d, slope, rho, mu, roughness=4.5e-5):
    """Depth (m) at which water runs down a sloping pipe by its weight alone (steady)."""
    q = flow_kg_h / 3600 / rho
    lo, hi = 1e-6, 0.9 * d
    for _ in range(80):
        y = (lo + hi) / 2
        area, wet, _ = segment(y, d)
        dh = 4 * area / wet
        u = 0.1
        for _ in range(40):
            re = rho * u * dh / mu
            f = 64 / re if re < 2300 else 0.25 / math.log10(roughness / dh / 3.7 + 5.74 / re ** 0.9) ** 2
            u = 0.5 * u + 0.5 * math.sqrt(8 * G * slope * area / wet / f)
        lo, hi = (y, hi) if u * area < q else (lo, y)
    return y, u, area / (math.pi / 4 * d * d), re


def reversal_velocity(depth, slope, f, rho_l, rho_v):
    """Steam velocity whose drag equals the weight component of water of MEAN depth `depth` (area / surface width)."""
    return math.sqrt(8 * rho_l * G * slope * depth / (f * rho_v))


# ---------------------------------------------------------------- two-phase pressure drop
def friction(re, rel):
    return 64 / re if re < 2300 else 0.25 / math.log10(rel / 3.7 + 5.74 / re ** 0.9) ** 2


def homogeneous_drop(flow_kg_h, x, d, length, rho_l, rho_v, mu, roughness=4.5e-5):
    """kPa, velocity m/s, friction factor (one velocity, viscosity mu)."""
    g = flow_kg_h / 3600 / (math.pi / 4 * d * d)
    rho = mixture_density(x, rho_l, rho_v)
    f = friction(g * d / mu, roughness / d)
    return f * length / d * g * g / (2 * rho) / 1000, g / rho, f


def lockhart_martinelli_drop(flow_kg_h, x, d, length, rho_l, rho_v, mu_l, mu_v, big_c, roughness=4.5e-5):
    """kPa from the drop of each phase alone and Chisholm's constant (recalled)."""
    g = flow_kg_h / 3600 / (math.pi / 4 * d * d)

    def alone(share, rho, mu):
        gi = g * share
        return friction(gi * d / mu, roughness / d) * length / d * gi * gi / (2 * rho) / 1000

    pl, pv = alone(1 - x, rho_l, mu_l), alone(x, rho_v, mu_v)
    return pl + big_c * math.sqrt(pl * pv) + pv, pl, pv


# ---------------------------------------------------------------- water hammer
def joukowsky(rho, wave, dv, kappa=1.0):
    """kPa; kappa = 1 against a closed end, 0.5 against a column of water."""
    return kappa * rho * wave * dv / 1000


def wave_speed(rho, bulk, d, wall, e):
    """m/s in a water-filled elastic pipe (thin wall, free ends)."""
    return math.sqrt(bulk / rho / (1 + bulk * d / (e * wall)))


# [start: slug]
def slug_velocity(dp_kpa, rho, slug, bubble, d, f):
    """Velocity (m/s) of a slug of fixed length after it has crossed the bubble."""
    k = f * bubble / d
    work = 2 * dp_kpa * 1000 / rho * bubble / slug
    return math.sqrt(work * (1 - math.exp(-k)) / k) if k else math.sqrt(work)
# [end: slug]


def slug_velocity_in_time(dp_kpa, rho, slug, bubble, d, f, dt=1e-6):
    """Second route: Newton's law step by step."""
    x = v = t = 0.0
    while x < bubble:
        v += dt * (dp_kpa * 1000 / (rho * slug) - f * v * v / (2 * d))
        x += dt * v
        t += dt
    return v, t


def wedge_volume(d, slope):
    """m3 of water that stands behind a closed low end, up to the point where the surface meets the top.

    The surface is level and the pipe falls by `slope`; the water touches the top only at the end.
    """
    n = 4000
    return sum(segment((i + 0.5) / n * d, d)[0] for i in range(n)) * d / slope / n


# ---------------------------------------------------------------- drain temperature
def quench_water(mass, h, t_limit, t_cold):
    """kg of cold water that brings `mass` of enthalpy h down to t_limit."""
    hl = steam.liquid(101.325, t_limit).h
    return mass * (h - hl) / (hl - steam.liquid(101.325, t_cold).h)
