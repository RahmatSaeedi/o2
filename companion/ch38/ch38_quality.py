"""Chapter 38: inspection, conformity, the thin plate, pressure test and factory test."""
import functools
import math
import pathlib
import statistics
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from bookdata import read              # noqa: E402
from steam import saturated            # noqa: E402

ATM = 101.325      # kPa, sea level


@functools.lru_cache(maxsize=None)
def D(key):
    return read("design", key)


def phi(z):
    return 0.5 * (1 + math.erf(z / math.sqrt(2)))


# ---- inspection -----------------------------------------------------------
def least_flaw_probability(c_inspect, detect, c_late, c_early):
    """An inspection pays when p d (C_late - C_early) > C_inspect; returns the limit of p."""
    return c_inspect / (detect * (c_late - c_early))


def escape(p, detections):
    for d in detections:
        p *= 1 - d
    return p


def pass_probability(lot, bad, n):
    """A sample of n without replacement holds no bad piece."""
    return math.comb(lot - bad, n) / math.comb(lot, n)


def sample_size(lot, bad, risk):
    return next(n for n in range(lot + 1) if pass_probability(lot, bad, n) <= risk)


# ---- plate and pressure ---------------------------------------------------
def allowed_outside(t_corroded, t_plate):
    """Allowed outside pressure (MPa) of the chamber: Windenburg-Trilling collapse / factor (rule of chapter 34)."""
    ca, nu = D("chamber_corrosion_allowance"), 0.3
    do = D("chamber_inside_diameter") + 2 * ca + 2 * t_corroded
    k = t_corroded / do
    pc = 2.42 * D("chamber_elastic_modulus") * k ** 2.5 / ((1 - nu ** 2) ** 0.75 * (D("chamber_inside_length") / do - 0.45 * math.sqrt(k)))
    return pc / D("chamber_buckling_safety_factor")


def allowed_with_yield(t_corroded, t_plate, sy=150.0):
    """Elastic collapse stress, stress with yielding (parabola, sy in MPa as in chapter 34), allowed pressure (MPa)."""
    do = D("chamber_inside_diameter") + 2 * D("chamber_corrosion_allowance") + 2 * t_corroded
    sf = D("chamber_buckling_safety_factor")
    elastic = sf * allowed_outside(t_corroded, t_plate) * do / (2 * t_corroded)
    stress = elastic if elastic < sy / 2 else sy * (1 - sy / (4 * elastic))
    return elastic, stress, 2 * t_corroded * stress / do / sf


def outside_in_jacket_test(p_test, p_air, p_chamber=None):
    """Outside pressure on the chamber wall (kPa): p_test gauge, p_air and p_chamber absolute; None = chamber open."""
    return p_test + p_air - (p_air if p_chamber is None else p_chamber)


def plate_with_yield():
    """Least plate (mm, with corrosion allowance) that carries the outside design pressure when yielding is counted."""
    ca, lo, hi = D("chamber_corrosion_allowance"), 3.0, 12.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if allowed_with_yield(mid, mid + ca)[2] < D("chamber_design_external_pressure") else (lo, mid)
    return lo + ca


def energy_gas(p_gauge, volume):
    """Work of air that expands without heat exchange to the atmosphere, kJ (p kPa gauge, V m3)."""
    p, g = p_gauge + ATM, 1.4
    return p * volume / (g - 1) * (1 - (ATM / p) ** ((g - 1) / g))


def energy_water(p_gauge, volume, bulk=2.2e6):
    """Elastic energy of compressed water, kJ (bulk modulus in kPa, recalled)."""
    return p_gauge ** 2 * volume / (2 * bulk)


COLD_MODULUS = 200000.0    # MPa, steel on the test day (as in companion/revised_vessel)


def door_centre(p_gauge, test_day=False):
    """Deflection (mm) of the door centre: corroded and hot as in the design, or new and cold on the test day."""
    w = D("door_deflection") * p_gauge / (D("chamber_design_pressure") * 1000)
    new = D("door_thickness_nominal")
    corroded = new - D("chamber_corrosion_allowance")
    return w * (corroded / new) ** 3 * D("chamber_elastic_modulus") / COLD_MODULUS if test_day else w


def energy_doors(p_gauge, test_day=False):
    """Elastic energy of the bent doors, kJ: half of pressure x volume swept by the plate, two doors."""
    w0 = door_centre(p_gauge, test_day) / 1000
    area = math.pi / 4 * (D("door_gasket_diameter") / 1000) ** 2
    mean = 0.5 - (1.3 / 5.3) / 6                  # mean / centre deflection of a simply supported plate
    return D("sterilizer_doors") * 0.5 * p_gauge * mean * w0 * area


def pv_bar_litre(volume_m3):
    return D("chamber_design_pressure") * 10 * volume_m3 * 1000


def category(ps_bar, litres):
    """Annex II, table 2 of Directive 2014/68/EU: vessels for gases of group 2, 0.5 < PS <= 4 bar, V > 1 L."""
    pv = ps_bar * litres
    return next((c for c, top in (("article 4(3)", 50), ("I", 200), ("II", 1000)) if pv <= top), "III")


def jacket_space():
    d1 = (D("chamber_inside_diameter") + 2 * D("chamber_wall_nominal")) / 1000
    d2 = D("jacket_inside_diameter") / 1000
    return math.pi / 4 * (d2 ** 2 - d1 ** 2) * D("chamber_inside_length") / 1000


# ---- factory test ---------------------------------------------------------
READINGS = [12.9, 12.6, 12.8, 12.7, 13.0]      # kg of steam per cycle (invented)
SCALE_U = 0.08                                 # kg, standard uncertainty of the weighing (invented)
FACTORY_LOAD_T = 17.0                          # C


def factory_steam(limit=12.4):
    n = len(READINGS)
    mean, s = statistics.mean(READINGS), statistics.stdev(READINGS)
    shift = D("load_heat_capacity") * (D("room_temperature") - FACTORY_LOAD_T) / saturated(t=D("exposure_temperature")).hfg
    y = mean - shift
    ua = s / math.sqrt(n)
    u = math.hypot(ua, SCALE_U)
    return dict(mean=mean, s=s, shift=shift, y=y, ua=ua, u=u, U=2 * u, excess=y - limit, pc=phi((limit - y) / u),
                nu=(u / ua) ** 4 * (n - 1))


def leak_mass(rate):
    """g/min of air for a pressure rise in kPa/min in the empty chamber at 22 C."""
    return rate * 1000 * D("chamber_volume") * 28.96 / (8.314462618 * (D("room_temperature") + 273.15))


def tcf(t):
    """Water permeability at t (C, below 25) over that at 25 C (rule of chapter 28, recalled)."""
    return math.exp(3020 * (1 / 298.15 - 1 / (t + 273.15)))


def skid_uncertainty(ndp, t, u_flow=0.02, u_t=0.5, u_p=0.01):
    """Relative standard uncertainty of A_w = J_w / (F_T NDP); parts of flow, temperature (C), pressure (MPa)."""
    parts = u_flow, 3020 * u_t / (t + 273.15) ** 2, u_p / ndp
    return parts, math.sqrt(sum(x * x for x in parts))


def skid(flow, t, p_feed, tds, recovery):
    """Driving pressure and A_w found from one factory run of the first pass. MPa, L/(m2 h)."""
    mean = -math.log(1 - recovery) / recovery
    pi = D("raw_osmotic_pressure") / D("raw_tds") * tds * mean * D("design_polarisation_factor")
    ndp = p_feed - D("first_pass_pressure_drop") / 2 - pi
    area = D("first_pass_elements") * D("membrane_element_area")
    flux = flow * 1000 / area
    return dict(mean=mean, pi=pi, ndp=ndp, flux=flux, tcf=tcf(t), a=flux / (tcf(t) * ndp),
                expected=D("membrane_water_permeability") * tcf(t) * ndp * area / 1000)
