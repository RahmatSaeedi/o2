"""Chapter 17: air pressure of a place, and what one water analysis says.

Every value of companion/design with owner 17 is reproduced here by an own route:
the pressure from the four constants of the standard atmosphere (not the short formula),
the water from the analysis with the relations of chapter 12.
"""
import math
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from bookdata import constant, read, write_output            # noqa: E402
import steam                                                 # noqa: E402

R = constant("gas_constant")
G = constant("standard_gravity")
P0 = constant("standard_atmosphere_pressure")
T0 = constant("standard_atmosphere_temperature")
LAPSE = constant("standard_atmosphere_lapse_rate")
M = constant("molar_mass_dry_air") / 1000
EXPONENT = M * G / (R * LAPSE)

# molar mass g/mol, charge number, limiting conductivity S cm2/mol (recalled)
IONS = {"calcium": (40.078, 2, 119.0), "magnesium": (24.305, 2, 106.0), "sodium": (22.990, 1, 50.1),
        "potassium": (39.098, 1, 73.5), "bicarbonate": (61.017, -1, 44.5), "sulfate": (96.06, -2, 160.0),
        "chloride": (35.453, -1, 76.3), "nitrate": (62.004, -1, 71.4), "fluoride": (18.998, -1, 55.4)}


def pressure(height, t0=T0):
    """Closed form, kPa: temperature falls linearly with height."""
    return P0 * (1 - LAPSE * height / t0) ** (M * G / (R * LAPSE))


def pressure_steps(height, n=2000):
    """The same balance added up layer by layer (midpoint rule on ln p)."""
    dh, log = height / n, 0.0
    for i in range(n):
        log -= M * G / (R * (T0 - LAPSE * (i + 0.5) * dh)) * dh
    return P0 * math.exp(log)


def from_sea_level(p_sea, height, t_station):
    """Undo the reduction of a weather service, kPa: column below the station, mean temperature
    = station temperature + half the lapse (t in C)."""
    mean = t_station + 273.15 + LAPSE * height / 2
    return p_sea * math.exp(-M * G * height / (R * mean))


def air_density(p, t):
    return p * 1000 * M / (R * (t + 273.15))


def analysis(w, silica, ph, t=25.0, phi=0.95):
    """Everything the sheet implies. w: mg/L of the nine ions."""
    c = {i: w[i] / IONS[i][0] for i in IONS}                          # mmol/L
    e = {i: c[i] * IONS[i][1] for i in IONS}                          # signed meq/L
    cat, an = sum(x for x in e.values() if x > 0), -sum(x for x in e.values() if x < 0)
    strength = sum(c[i] * IONS[i][1] ** 2 for i in IONS) / 2000       # mol/L
    root = math.sqrt(strength)
    y = 10 ** (-0.5 * (root / (1 + root) - 0.3 * strength))
    kappa0 = sum(c[i] * IONS[i][2] for i in IONS)
    tds = sum(w[i] for i in IONS) + silica
    a = (math.log10(tds) - 1) / 10
    b = -13.12 * math.log10(t + 273.15) + 34.55
    phs = 9.3 + a + b - (math.log10(100.087 * c["calcium"]) - 0.4) - math.log10(50.04 * c["bicarbonate"])
    pf = 0.509 * (root / (1 + root) - 0.3 * strength)
    phs2 = 10.329 - 8.480 - math.log10(c["calcium"] / 1000) - math.log10(c["bicarbonate"] / 1000) + 5 * pf
    return dict(cation_charge=cat, anion_charge=an, charge_balance_error=100 * (cat - an) / (cat + an),
                hardness=100.087 * (c["calcium"] + c["magnesium"]), alkalinity=50.04 * c["bicarbonate"], tds=tds,
                ionic=strength, factor=y * y, kappa0=kappa0, conductivity=kappa0 * y * y,
                moles=sum(c.values()) + silica / 60.084,
                osmotic_pressure=phi * R * (t + 273.15) * (sum(c.values()) + silica / 60.084) / 1e6,
                carbon_dioxide=c["bicarbonate"] * 10 ** (6.35 - ph) * 44.01,
                saturation_ph=phs, langelier_index=ph - phs, index_constants=ph - phs2)


def project_water(suffix=""):
    if suffix:                                       # a key that Kabul shares with Herat has no suffix
        def get(k):
            try:
                return read("design", k + suffix)
            except KeyError:
                return read("design", k)
    else:
        def get(k):
            return read("design", k)
    return {i: get("raw_" + i) for i in IONS}, get("raw_silica"), get("raw_ph")


HERAT, KABUL = constant("elevation_herat"), constant("elevation_kabul")


def altitude_lines():
    out = [f"exponent M g/(R Gamma) = {EXPONENT:.4f}"]
    p134 = steam.p_sat(134)
    for name, h in (("Herat", HERAT), ("Kabul", KABUL)):
        p = pressure(h)
        out += [f"{name}: h {h:.0f} m, base {1 - LAPSE * h / T0:.5f}, P {p:.3f} kPa, by steps {pressure_steps(h):.3f}",
                f"  boiling {steam.t_sat(p):.2f} C; gauge {p134 - p:.2f} kPa; dP/dh {-air_density(p, T0 - 273.15 - LAPSE * h) * G:.2f} Pa/m",
                f"  air density at 30 C {air_density(p, 30):.4f} kg/m3; ratio to sea level {p / P0:.4f}",
                f"  suction head lost {(P0 - p) * 1000 / (998 * G):.2f} m of water"]
    out.append(f"P_sat(134) {p134:.2f}; gauge at sea level {p134 - P0:.2f}")
    for name, h in (("Herat", HERAT), ("Kabul", KABUL)):
        absolute = p134 - P0 + pressure(h)
        out.append(f"{name}, sea-level gauge kept: {absolute:.2f} kPa, {steam.t_sat(absolute):.2f} C, "
                   f"rate {10 ** ((steam.t_sat(absolute) - 134) / 10):.3f}")
    wrong = p134 - 100.4
    out.append(f"weather page 100.4 kPa used: gauge {wrong:.2f}, abs {wrong + pressure(HERAT):.2f}, "
               f"{steam.t_sat(wrong + pressure(HERAT)):.2f} C")
    st = from_sea_level(100.4, HERAT, 29)
    out.append(f"sea-level 100.4 kPa, July 29 C, column {29 + 273.15 + LAPSE * HERAT / 2:.2f} K: station {st:.2f} kPa")
    out.append(f"elevation 900 instead of 920 m: {pressure(900):.2f} kPa; 977 m: {pressure(977):.2f}")
    return out


def water_lines():
    out = []
    for name, s in (("Herat", ""), ("Kabul", "_kabul")):
        w, si, ph = project_water(s)
        a = analysis(w, si, ph)
        out.append(name)
        out += [f"  {i:12s} {w[i]:7.1f} mg/L {w[i] / IONS[i][0]:7.4f} mmol/L {abs(w[i] / IONS[i][0] * IONS[i][1]):7.3f} meq/L" for i in IONS]
        out += [f"  {k:22s} {v:10.4f}" for k, v in a.items()]
    return out


if __name__ == "__main__":
    write_output(__file__, "ch17_altitude", altitude_lines())
    write_output(__file__, "ch17_water", water_lines())
