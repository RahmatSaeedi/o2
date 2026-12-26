"""Chapter 21: suction line, condenser, drain, leak hole, valves, instrument line."""
from __future__ import annotations

import math

from ch21_pump import CP, D, P_ATM, P_LOW, P_HIGH, P_EXP, T_EV, V, constant, liquid, p_sat, saturated, t_sat

G = constant("standard_gravity")
R = constant("gas_constant")
R_AIR = R / constant("molar_mass_dry_air") * 1000        # J/(kg K)
R_ST = R / constant("molar_mass_water") * 1000
MU_AIR, MU_ST = 1.85e-5, 1.05e-5         # Pa s, recalled (air 25 C; steam near 50 C)
ROUGH = 4.5e-5                           # m, drawn or welded pipe, recalled
PIPES = {"DN25": 27.9, "DN40": 42.7, "DN50": 54.8, "DN65": 66.9}   # mm inside, schedule 10S (recalled)
LINE, K_SUM = 6.0, 8.0                   # m; inlet, strainer, 2 valves, elbows, check valve (assumed)
SHORT = 1.5                              # m, chamber to condenser when the condenser is close (assumed)
K_SHORT = 4.0
RHO_W = 998.0
APPROACH, U_COND = 5.0, 1.5              # K; kW/(m2 K), assumed


def rho_g(p):
    return 1 / saturated(p=p).vg


def friction(re, rel):
    if re < 2300:
        return 64 / re
    return 0.25 / math.log10(rel / 3.7 + 5.74 / re ** 0.9) ** 2          # Swamee and Jain


def loss(rho, u, d, mu, length, k):
    """Pa: (f L/d + K) rho u^2 / 2, with Re and f."""
    re = rho * u * d / mu
    f = friction(re, ROUGH / d)
    return (f * length / d + k) * rho * u * u / 2, re, f


def air_line(flow_m3h, dn, p=P_LOW, t=22.0, length=LINE, k=K_SUM):
    d = PIPES[dn] / 1000
    u = flow_m3h / 3600 / (math.pi / 4 * d * d)
    rho = p * 1000 / (R_AIR * (t + 273.15))
    dp, re, f = loss(rho, u, d, MU_AIR, length, k)
    return u, re, f, dp / (p * 1000)                     # last: relative loss


def steam_line(kg_s, dn, p=P_LOW, length=LINE, k=K_SUM):
    d, s = PIPES[dn] / 1000, saturated(p=p)
    u = kg_s * s.vg / (math.pi / 4 * d * d)
    dp, re, f = loss(1 / s.vg, u, d, MU_ST, length, k)
    return u, re, f, dp / 1000                           # kPa


# --- steam of each evacuation -------------------------------------------------
KEEP = D("retained_condensate_fraction")
PULSES = D("steam_pulse_masses")
HEAT = D("steam_heating_mass")


def vapour(p_start, condensed):
    """kg that leave above and below atmospheric pressure in one evacuation from p_start to 10 kPa.
    The retained condensate is counted below atmospheric pressure (safe side)."""
    above = V * (rho_g(p_start) - rho_g(P_ATM))
    below = V * (rho_g(P_ATM) - rho_g(P_LOW)) + KEEP * condensed
    return above, below


def condensed(mass, p2):
    return mass - V * (rho_g(p2) - rho_g(P_LOW))


def water_per_kg(h, t_out, t_in):
    """kg cooling water per kg of steam or hot water with enthalpy h, mixed or cooled to t_out."""
    return (h - CP * t_out) / (CP * (t_out - t_in))


def condenser_duty(p_cond, t_in, kg, minutes, t_cond_out=None):
    """Heat kW, water L/min, area m2; condensate leaves at the saturation temperature of p_cond."""
    ts = t_sat(p_cond)
    h = saturated(p=30).hg - saturated(p=p_cond).hf      # mean vapour state taken at 30 kPa
    q = kg * h / (minutes * 60)
    t_out = ts - APPROACH
    w = q / (CP * (t_out - t_in)) * 60
    lm = ((ts - t_in) - APPROACH) / math.log((ts - t_in) / APPROACH)
    return ts, h, q, t_out, w, q / (U_COND * lm)


def condenser_water(kg_retained, at_end, t_in=26.0, t_max=60.0, n=4000):
    """kg of cooling water for one evacuation from atmospheric pressure to 10 kPa in small pressure steps.
    The water leaves APPROACH below the saturation temperature of the moment, never above t_max.
    Retained condensate boils off as the saturation temperature falls, or (at_end) all of it at 10 kPa."""
    span = t_sat(P_ATM) - t_sat(P_LOW)

    def need(p):
        s = saturated(p=p)
        out = min(s.t - APPROACH, t_max)
        return (s.hg - s.hf) / (CP * (out - t_in))
    total, step = 0.0, (P_ATM - P_LOW) / n
    for i in range(n):
        p1, p2 = P_ATM - i * step, P_ATM - (i + 1) * step
        dm = V * (rho_g(p1) - rho_g(p2))
        if not at_end:
            dm += kg_retained * (t_sat(p1) - t_sat(p2)) / span
        total += dm * need((p1 + p2) / 2)
    return total + (kg_retained * need(P_LOW) if at_end else 0.0)


# --- choked flow ---------------------------------------------------------------
def choke(gamma):
    return math.sqrt(gamma) * (2 / (gamma + 1)) ** ((gamma + 1) / (2 * (gamma - 1)))


def critical_ratio(gamma):
    return (2 / (gamma + 1)) ** (gamma / (gamma - 1))


def choked_flux(p_kpa, t_c, r_spec, gamma):
    """kg/(s m2)"""
    return choke(gamma) * p_kpa * 1000 / math.sqrt(r_spec * (t_c + 273.15))


def leak_hole(rise_kpa_min, t_out=22.0, t_in=22.0):
    """Diameter mm of a round hole that gives this pressure rise in the chamber."""
    m = V * rise_kpa_min * 1000 / 60 / (R_AIR * (t_in + 273.15))
    a = m / choked_flux(P_ATM, t_out, R_AIR, 1.4)
    return m, math.sqrt(4 * a / math.pi) * 1000


def mixture_temperature(m_cold, t_cold, m_hot, h_hot):
    return (m_cold * CP * t_cold + m_hot * h_hot) / (CP * (m_cold + m_hot))
