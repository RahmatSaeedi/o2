"""Chapter 29: housing, seals, stopping, instruments, valves and cleaning. Small relations, SI inside.

    F = P A          Q = C a sqrt(2 dP / rho)        c(V) = c_w + (c_0 - c_w) exp(-V / V_h)
"""
from __future__ import annotations

import math

from ch29_skid import C, D, G, density, head, shaft_kw, table
from steam import if97

HOUSING_BORE = 0.1016            # m, nominal 4 inch (data sheet of the element)
ELEMENT_LENGTH = 1.016           # m (data sheet)
SPACER = 34 * 25.4e-6            # m, feed spacer 34 mil (data sheet)
SPACER_POROSITY = 0.89           # assumed
END_AND_PIPE = 0.010             # m3, assumed: housing ends and pipes of the skid
CONDUCTIVITY_NACL = 126.4        # S cm2/mol, limiting, 25 C, recalled
DISCHARGE = 0.60                 # sharp hole, recalled


def end_force(p_mpa, bore=HOUSING_BORE):
    return p_mpa * 1e6 * math.pi / 4 * bore ** 2


def drain_line(flow, p1_abs, p2_abs, kv_first, kv_last, fl=.90, t=10.0):
    """Orifice, valve, orifice in series (kPa absolute, m3/h): valve kv and (inlet, drop, largest useful drop) of each."""
    a, b = 100 * (flow / kv_first) ** 2, 100 * (flow / kv_last) ** 2
    pm, pn = p1_abs - a, p2_abs + b
    steps = [(p, d, fl ** 2 * (p - if97.p_sat(t))) for p, d in ((p1_abs, a), (pm, pm - pn), (pn, b))]
    return flow / math.sqrt((pm - pn) / 100), steps


def stored_energy(volume_m3, p_mpa, t=10.0):
    """J given back when the pressure falls to that of the air: water (elastic), air (constant temperature)."""
    patm = D("atmospheric_pressure")
    p1, p2 = patm, patm + p_mpa * 1000
    bulk = -(p2 - p1) * 1000 * if97.liquid(p1, t).v / (if97.liquid(p2, t).v - if97.liquid(p1, t).v)
    return (p_mpa * 1e6) ** 2 * volume_m3 / 2 / bulk, p2 * 1000 * volume_m3 * (math.log(p2 / p1) - 1 + p1 / p2), bulk


def leak_flow(area_mm2, dp_mpa, t):
    """m3/h through a small gap."""
    return DISCHARGE * area_mm2 * 1e-6 * math.sqrt(2 * dp_mpa * 1e6 / density(t)) * 3600


def leak_area(flow_m3_h, dp_mpa, t):
    return flow_m3_h / leak_flow(1.0, dp_mpa, t)


def mix(q1, c1, q2, c2):
    return (q1 * c1 + q2 * c2) / (q1 + q2)


def conductivity(tds):
    """uS/cm at 25 C, all salt counted as dilute NaCl."""
    return CONDUCTIVITY_NACL * tds / C("molar_mass_sodium_chloride")


# ---------------------------------------------------------------- stopping
def static_height(dp_mpa, t=10.0):
    return dp_mpa * 1e6 / (density(t) * G)


def hold_up():
    """m3 on the feed side: half the membrane area x spacer thickness x porosity, plus ends and pipes."""
    channel = D("first_pass_elements") * D("membrane_element_area") / 2 * SPACER * SPACER_POROSITY
    return channel, channel + END_AND_PIPE


def flush_volume(c0, cw, c_end):
    return hold_up()[1] * math.log((c0 - cw) / (c_end - cw))


# ---------------------------------------------------------------- suction
def npsh_available(ps_mpa, t, p_atm=None):
    """Head at the pump inlet above boiling; velocity head left out (safe side)."""
    p = (D("atmospheric_pressure") if p_atm is None else p_atm) + ps_mpa * 1000
    return (p - if97.p_sat(t)) * 1000 / (density(t) * G)


def lowest_suction(flow, t, margin=1.25, p_atm=None):
    """Gauge suction pressure (MPa) at which NPSH available = margin x required."""
    p = (D("atmospheric_pressure") if p_atm is None else p_atm)
    need = margin * table("npshr_m", flow)
    return (need * density(t) * G / 1000 + if97.p_sat(t) - p) / 1000


def pump_warming(flow, speed, t):
    """K in the pump: shaft power minus the power that leaves as pressure, over the flow."""
    lost = shaft_kw(flow, speed, t) - density(t) * G * head(flow, speed) * flow / 3600 / 1000
    return lost / (flow / 3600 * density(t) * if97.liquid(300, t).cp)


def closed_pump_heating(volume_m3, stages=19, t=26.0):
    """K/s when all shaft power stays in the water of the pump."""
    return stages * table("shaft_kw_per_stage", 0) * 1000 / (density(t) * volume_m3 * if97.liquid(300, t).cp * 1000)


# ---------------------------------------------------------------- instruments
def recovery_errors(y, r):
    """Standard uncertainty of the recovery from three pairs of flow meters, each with relative r."""
    k = math.sqrt(2) * r
    return {"permeate and drain": y * (1 - y) * k, "drain and feed": (1 - y) * k, "permeate and feed": y * k}


# ---------------------------------------------------------------- control valve
def valve_limit(p1_kpa, t, fl=0.90):
    """Largest useful pressure drop (kPa) of a valve in water: pressure in the jet reaches boiling."""
    return fl ** 2 * (p1_kpa - if97.p_sat(t))


def highest_middle_pressure(p_out_kpa, t, fl=0.90):
    """Absolute pressure before the second restriction, so that it just does not boil."""
    return (p_out_kpa - fl ** 2 * if97.p_sat(t)) / (1 - fl ** 2)


# ---------------------------------------------------------------- cleaning
def cleaning(flow_per_housing=2.0, pipe_length=20.0, pipe_bore=0.040, hours=1.0, t1=15.0, t2=35.0, tank=0.15):
    housing = math.pi / 4 * HOUSING_BORE ** 2 * (3 * ELEMENT_LENGTH + 0.25)
    pipes = math.pi / 4 * pipe_bore ** 2 * pipe_length
    velocity = 2 * flow_per_housing / 3600 / (math.pi / 4 * pipe_bore ** 2)
    heater = tank * density(t1) * 4.18 * (t2 - t1) / (hours * 3600)
    return dict(housing=housing, pipes=pipes, total=3 * housing + pipes, velocity=velocity, heater=heater)
