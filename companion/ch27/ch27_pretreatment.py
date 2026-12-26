"""Chapter 27: filter bed, softener, carbon bed, dosing and the water balance, as functions.

Units: SI in the bed equations; elsewhere the unit stands in the name or the docstring.
Hardness is in mg/L (= g/m3) as CaCO3.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ch06"))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ch12"))
from bookdata import constant, read, write_output  # noqa: E402
from ch06_flow import water  # noqa: E402
from ch12_water import full  # noqa: E402

G, R = constant("standard_gravity"), constant("gas_constant")
M_CACO3, M_NACL, M_CL2 = 100.087, 58.44, 70.90
M_SMBS = 2 * 22.990 + 2 * 32.06 + 5 * 15.999          # Na2S2O5
EQ_CACO3 = M_CACO3 / 2                                 # g per equivalent


def design(key, site=""):
    """Project value; Kabul keys exist only where Kabul differs."""
    try:
        return read("design", key + site)
    except KeyError:
        return read("design", key)


# [start: bed]
def bed_gradient(u, dg, eps, rho, mu):
    """Ergun: pressure drop per metre of bed (Pa/m), u = flow / area (m/s)."""
    return (150 * mu * (1 - eps) ** 2 * u / (eps ** 3 * dg ** 2)
            + 1.75 * rho * (1 - eps) * u ** 2 / (eps ** 3 * dg))


def fluidised_porosity(u, dg, drho, rho, mu, packed):
    """Porosity at which the drag carries the grains; `packed` if it does not."""
    def surplus(eps):                                  # drag minus weight
        return bed_gradient(u, dg, eps, rho, mu) - (1 - eps) * drho * G
    if surplus(packed) <= 0:
        return packed
    lo, hi = packed, 0.999
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if surplus(mid) > 0 else (lo, mid)
    return lo


def fluidisation_velocity(dg, drho, eps, rho, mu):
    """Smallest velocity (m/s) that carries the bed."""
    a = 1.75 * rho / (eps ** 3 * dg)
    b = 150 * mu * (1 - eps) / (eps ** 3 * dg ** 2)
    return (-b + math.sqrt(b * b + 4 * a * drho * G)) / (2 * a)
# [end: bed]


def expansion(eps, packed):
    """Growth of the bed height as a share of the packed height."""
    return (1 - packed) / (1 - eps) - 1


def terminal_velocity(dg, drho, rho, mu):
    """Velocity (m/s) of one sphere falling alone; drag of Schiller and Naumann (recalled)."""
    u = drho * G * dg ** 2 / (18 * mu)
    for _ in range(200):
        re = rho * u * dg / mu
        drag = 24 / re * (1 + 0.15 * re ** 0.687)
        u = 0.5 * u + 0.5 * math.sqrt(4 * drho * G * dg / (3 * rho * drag))
    return u


def porosity_richardson_zaki(u, dg, drho, rho, mu, packed):
    """Second route: u = u_t eps^n, n = 4.45 Re_t^-0.1 for 1 < Re_t < 500 (recalled)."""
    ut = terminal_velocity(dg, drho, rho, mu)
    n = 4.45 * (rho * ut * dg / mu) ** -0.1
    return max(packed, (u / ut) ** (1 / n))


# [start: exchange]
def resin_calcium(x, c_total, k=None, capacity=2.0):
    """Equivalent share y of Ca on the resin in equilibrium with share x in water.

    y/(1-y)^2 = (K q_t / c_t) x/(1-x)^2, c_total and capacity in eq/L."""
    k = selectivity() if k is None else k
    g = k * capacity / c_total * x / (1 - x) ** 2
    if g == 0:
        return 0.0
    return ((2 * g + 1) - math.sqrt(4 * g + 1)) / (2 * g)


def selectivity():
    """Ca2+ + 2 NaR = CaR2 + 2 Na+, from the maker's values against H+ (8 % DVB)."""
    return 4.06 / 1.56 ** 2
# [end: exchange]


def run_volume(capacity_g_l, resin_l, hardness):
    """m3 of water until the resin is used up."""
    return capacity_g_l * resin_l / hardness


def salt_min():
    """g NaCl per g CaCO3 taken out, if no salt were lost."""
    return 2 * M_NACL / M_CACO3


def bypass(x, hardness, leakage):
    """Hardness after mixing a share x of raw water into softened water."""
    return x * hardness + (1 - x) * leakage


# [start: carbon]
def remaining(k, minutes):
    """c_out / c_in of a first-order reaction in plug flow; k in 1/s."""
    return math.exp(-k * 60 * minutes)


def rate_needed(c_in, c_out, minutes):
    """Smallest k (1/s) that reaches c_out."""
    return math.log(c_in / c_out) / (60 * minutes)


def channelled(share, k, minutes):
    """The same, when a share of the water passes without touching the carbon."""
    return share + (1 - share) * remaining(k, minutes / (1 - share))
# [end: carbon]


def activation_energy(k1, t1, k2, t2):
    """J/mol from two rate constants (temperatures in C)."""
    return R * math.log(k2 / k1) / (1 / (t1 + 273.15) - 1 / (t2 + 273.15))


def rate_at(k1, t1, energy, t):
    return k1 * math.exp(energy / R * (1 / (t1 + 273.15) - 1 / (t + 273.15)))


def smbs_ratio():
    """g Na2S2O5 per g Cl2: one mole reduces two moles."""
    return M_SMBS / (2 * M_CL2)


IONS = {"Ca": "calcium", "Mg": "magnesium", "Na": "sodium", "K": "potassium", "HCO3": "bicarbonate",
        "SO4": "sulfate", "Cl": "chloride", "NO3": "nitrate", "F": "fluoride"}


def raw_water(site=""):
    return {s: design("raw_" + n, site) for s, n in IONS.items()}


def softened(water_, left):
    """Ca and Mg reduced to the share `left`; the same charge of Na added."""
    out = dict(water_)
    eq = (water_["Ca"] / 40.078 + water_["Mg"] / 24.305) * 2 * (1 - left)      # meq/L
    out["Ca"], out["Mg"] = water_["Ca"] * left, water_["Mg"] * left
    out["Na"] = water_["Na"] + eq * 22.990
    return out


def return_flow():
    """m3/h of second-pass concentrate that joins the first-pass feed AFTER the carbon (chapters 28, 31)."""
    return design("second_pass_permeate_flow") * (1 / design("second_pass_recovery") - 1)


def concentrate_index(site="", hardness=None, t=25.0, second_pass=False):
    """Saturation index of calcite in the concentrate for a given hardness of softened water.

    Speciation program of chapter 12; dissolved CO2 is the same on both sides.
    second_pass=True: its nearly salt-free concentrate dilutes the feed (its own salt is neglected)."""
    w, h0 = raw_water(site), design("raw_hardness", site)
    if hardness is not None:
        w = softened(w, hardness / h0)
    co2 = full(w, ph=design("raw_ph", site), t=t)[3]
    n = 1 / (1 - design("first_pass_recovery", site))
    if second_pass:
        n *= 1 - return_flow() / design("first_pass_feed_flow", site)
    return full({i: c * n for i, c in w.items()}, co2=co2, t=t)[1]["calcite"]


def concentrate_langelier(site="", hardness=None):
    """The same by the short Langelier formula of the project (25 C)."""
    base, h0 = design("concentrate_langelier_without_softener", site), design("raw_hardness", site)
    return base + (math.log10(hardness / h0) if hardness is not None else 0.0)


# [start: balance]
def plant(site=""):
    """The water and hardness balance of the design day and the sizes that follow."""
    def v(key):
        return design(key, site)

    p = {}
    p["to_ro"] = (v("permeate_design_day") / v("first_pass_recovery")
                  - v("second_pass_concentrate_design_day"))
    p["process"] = (v("cycles_design_day") * v("soft_water_per_cycle")
                    + v("units_design_day") * v("washer_soft_water_per_unit")) / 1000
    p["soft"] = p["to_ro"] + p["process"]
    p["load"] = p["soft"] * v("raw_hardness") / 1000
    vessel = v("softener_resin_volume")
    p["regenerations"] = p["load"] * 1000 / v("resin_working_capacity") / vessel
    p["salt"] = p["regenerations"] * vessel * v("salt_per_litre_resin")
    p["brine"] = p["regenerations"] * vessel * 7 / 1000
    p["filter_flow"] = (v("first_pass_feed_flow")
                        + p["process"] / 16 * v("process_water_peak_factor"))
    p["area"] = math.pi / 4 * v("filter_diameter") ** 2
    p["backwash"] = p["area"] * 35 * 10 / 60
    p["raw"] = p["soft"] + p["brine"] + p["backwash"]
    p["contact"] = v("carbon_volume_total") / 1000 / v("first_pass_feed_flow") * 60
    return p
# [end: balance]
