"""Site and ILLUSTRATIVE raw water of the two cities. Nobody sampled these wells."""
import math

from design_base import GAS_CONSTANT, ZERO_C, atmosphere_kpa
from bookdata import constant

# ion: (molar mass g/mol, charge, limiting molar conductivity S cm2/mol, all recalled)
IONS = {
    "calcium": (40.078, 2, 119.0), "magnesium": (24.305, 2, 106.0),
    "sodium": (22.990, 1, 50.1), "potassium": (39.098, 1, 73.5),
    "bicarbonate": (61.017, -1, 44.5), "sulfate": (96.06, -2, 160.0),
    "chloride": (35.453, -1, 76.3), "nitrate": (62.004, -1, 71.4),
    "fluoride": (18.998, -1, 55.4),
}
# mg/L; chosen so that the charges balance; types follow search summaries, papers not opened:
# Herat sodium-bicarbonate, Kabul magnesium-calcium-bicarbonate
WATER = {
    "herat": dict(calcium=58, magnesium=30, sodium=124, potassium=4, bicarbonate=305,
                  sulfate=145, chloride=88, nitrate=18, fluoride=0.5),
    "kabul": dict(calcium=90, magnesium=62, sodium=78, potassium=6, bicarbonate=470,
                  sulfate=115, chloride=88, nitrate=32, fluoride=0.5),
}
SILICA_MOLAR = 60.084
NOTE = {"herat": "sodium-bicarbonate type, as a search summary says of the Herat aquifer (paper not opened)",
        "kabul": "Mg-(Ca,Na)-HCO3 type, as a search summary says of the lower Kabul basin (paper not opened)"}


def millimoles(water):
    return {i: water[i] / IONS[i][0] for i in IONS}


def charges(water):
    """Cations and anions, meq/L."""
    m = millimoles(water)
    return (sum(m[i] * IONS[i][1] for i in m if IONS[i][1] > 0),
            -sum(m[i] * IONS[i][1] for i in m if IONS[i][1] < 0))


def conductivity(water):
    """uS/cm at 25 C: sum of limiting ion conductivities times an ionic-strength factor."""
    m = millimoles(water)
    first = sum(m[i] * abs(IONS[i][2]) for i in m)
    ionic = sum(m[i] * IONS[i][1] ** 2 for i in m) / 2000
    root = math.sqrt(ionic)
    y = 10 ** (-0.5 * (root / (1 + root) - 0.3 * ionic))
    return first * y * y


def osmotic_mpa(water, silica, t, coefficient):
    total = sum(millimoles(water).values()) + silica / SILICA_MOLAR      # mol/m3
    return coefficient * GAS_CONSTANT * (t + ZERO_C) * total / 1e6


def soften(water, leakage_caco3):
    """Calcium and magnesium replaced by the same charge of sodium."""
    hard = hardness(water)
    keep = leakage_caco3 / hard
    out = dict(water)
    eq = sum(water[i] / IONS[i][0] * 2 for i in ("calcium", "magnesium")) * (1 - keep)
    out["calcium"], out["magnesium"] = water["calcium"] * keep, water["magnesium"] * keep
    out["sodium"] = water["sodium"] + eq * IONS["sodium"][0]
    return out


def hardness(water):
    """mg/L as CaCO3."""
    return 100.087 * (water["calcium"] / 40.078 + water["magnesium"] / 24.305)


def langelier(water, tds, ph, t):
    """Langelier index, common short formula (recalled)."""
    a = (math.log10(tds) - 1) / 10
    b = -13.12 * math.log10(t + ZERO_C) + 34.55
    c = math.log10(water["calcium"] * 2.497) - 0.4
    d = math.log10(water["bicarbonate"] * 50.04 / 61.017)
    return ph - (9.3 + a + b - c - d)


def silica_solubility(t):
    """Amorphous silica, mg/L SiO2 near neutral pH (Fournier formula, recalled)."""
    return 10 ** (4.52 - 731 / (t + ZERO_C))


def site(b):
    z = b.document("site_elevation", {"herat": constant("elevation_herat"), "kabul": constant("elevation_kabul")}, "m", "elevation of the site",
                   "data/constants.yml, elevation of the city", 17)
    b.compute("atmospheric_pressure", atmosphere_kpa(z), "kPa", "absolute atmospheric pressure at the site",
              "standard-atmosphere formula with the elevation", 17)
    b.assume("room_temperature", 22.0, "C", "indoor air of plant room and sterile service",
             "normal ventilated room", 17)
    b.assume("raw_water_temperature_winter", {"herat": 10.0, "kabul": 8.0}, "C", "coldest feed water",
             "well water cooled in tanks and pipes in winter", 17)
    b.assume("raw_water_temperature_summer", {"herat": 26.0, "kabul": 22.0}, "C", "warmest feed water",
             "well water warmed in roof or yard tanks", 17)
    w = WATER[b.site]
    for ion, value in w.items():
        b.assume("raw_" + ion, float(value), "mg/L", f"ILLUSTRATIVE well water: {ion}", NOTE[b.site], 17)
    si = b.assume("raw_silica", {"herat": 22.0, "kabul": 28.0}, "mg/L", "ILLUSTRATIVE well water: silica as SiO2",
                  "usual range of groundwater from alluvial basins", 17)
    ph = b.assume("raw_ph", {"herat": 7.6, "kabul": 7.5}, "", "ILLUSTRATIVE well water: pH at 25 C",
                  "usual for bicarbonate water", 17)
    b.assume("raw_free_chlorine", 0.5, "mg/L", "free chlorine after disinfection of the hospital supply",
             "reason for the carbon filter", 17)
    b.assume("raw_silt_density_index", 5.0, "%/min", "SDI(15 min) before the filters", "clean well with some fines", 17)
    cat, an = charges(w)
    b.compute("raw_cation_charge", cat, "meq/L", "sum of cation charges",
              "sum of concentration / molar mass x charge", 17)
    b.compute("raw_anion_charge", an, "meq/L", "sum of anion charges",
              "sum of concentration / molar mass x charge", 17)
    b.compute("raw_charge_balance_error", 100 * (cat - an) / (cat + an), "%", "error of the charge balance",
              "100 x (cations - anions) / (cations + anions)", 17)
    b.compute("raw_hardness", hardness(w), "mg/L as CaCO3", "total hardness",
              "100.087 x (Ca / 40.078 + Mg / 24.305)", 17)
    b.compute("raw_alkalinity", w["bicarbonate"] * 50.04 / 61.017, "mg/L as CaCO3", "alkalinity",
              "bicarbonate x 50.04 / 61.017", 17)
    tds = b.compute("raw_tds", sum(w.values()) + si, "mg/L", "dissolved solids: sum of all ions and silica",
                    "sum of the analysis, bicarbonate counted as itself", 17)
    b.compute("raw_conductivity", conductivity(w), "uS/cm", "estimated conductivity at 25 C",
              "sum of limiting ion conductivities x ionic-strength correction", 17)
    phi = b.assume("osmotic_coefficient", 0.95, "", "osmotic coefficient of dilute natural water",
                   "near 1 for dilute solutions", 13)
    b.compute("raw_osmotic_pressure", osmotic_mpa(w, si, 25, phi), "MPa", "osmotic pressure of raw water at 25 C",
              "osmotic coefficient x R x T x total mol/m3", 17)
    b.compute("raw_carbon_dioxide", w["bicarbonate"] / 61.017 * 10 ** (6.35 - ph) * 44.01, "mg/L",
              "dissolved CO2, which passes the first membrane",
              "bicarbonate (mmol/L) x 10^(6.35 - pH) x 44.01", 17)
    b.compute("raw_langelier_index", langelier(w, tds, ph, 25), "", "Langelier index of raw water at 25 C",
              "pH - saturation pH (short formula)", 17)
