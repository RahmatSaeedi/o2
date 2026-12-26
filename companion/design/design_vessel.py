"""The sterilizer chamber as a pressure vessel: a cylinder with a jacket and two flat doors.

Why a cylinder and not the common rectangular box: hoop stress, buckling under vacuum and
jacket pressure, and a round flat door all have closed formulas that can be done by hand. A
box needs stiffeners and a finite-element model. The price (extra steam volume) is computed too.
Pressures in MPa, lengths in mm in this module.
"""
import math

from design_base import bisect

STANDARD_WALL = [3, 4, 5, 6, 8, 10, 12]
STANDARD_DOOR = [20, 25, 30, 35, 40]


def shell_internal(p, r, s, e):
    """Thickness of a thin cylinder under inside pressure (common code formula)."""
    return p * r / (s * e - 0.6 * p)


def shell_collapse(t, do, length, modulus, nu=0.3):
    """Elastic collapse pressure of a short cylinder (Windenburg and Trilling, recalled)."""
    k = t / do
    return 2.42 * modulus * k ** 2.5 / ((1 - nu ** 2) ** 0.75 * (length / do - 0.45 * math.sqrt(k)))


def vessel(b):
    a, c = b.assume, b.compute
    n = a("chamber_units", 8, "units", "units in one full load: 2 wide x 2 high x 2 deep", "common large size", 34)
    d = a("chamber_inside_diameter", 950.0, "mm", "inside diameter of the round chamber",
          "the 600 x 600 mm load needs 849 mm; 50 mm clearance on each side", 34)
    length = a("chamber_inside_length", 1350.0, "mm", "inside length between the doors",
               "load 1200 mm and 75 mm clearance at each end", 34)
    c("chamber_load_diagonal", 600 * math.sqrt(2), "mm", "diagonal of the square load section", "600 x square root of 2", 34)
    v = c("chamber_volume", math.pi / 4 * d * d * length / 1e9, "m3", "inside volume of the chamber",
          "pi/4 x diameter^2 x length", 34)
    c("chamber_volume_rectangular_alternative", 0.66 * 0.66 * length / 1000, "m3",
      "volume of a 660 x 660 mm box of the same length, for comparison", "width x height x length", 34)
    c("chamber_volume_use", n * 0.054 / v, "", "share of the chamber filled by the units",
      "units x 0.054 m3 / chamber volume", 34)
    p = a("chamber_design_pressure", 0.30, "MPa gauge", "design inside pressure of chamber and of jacket",
          "about 40 percent above the operating gauge pressure at 134 C", 34)
    a("chamber_design_temperature", 150.0, "C", "design metal temperature",
      "above the saturation temperature at the design pressure", 34)
    ext = c("chamber_design_external_pressure", p + 0.101325, "MPa",
            "outside over inside pressure: jacket at design pressure, full vacuum inside, sea-level atmosphere",
            "jacket design pressure + standard atmosphere", 34)
    a("chamber_material", "316L", "", "stainless steel of chamber, jacket and doors", "low carbon, weldable, more resistant to chloride than 304L", 34)
    s = a("chamber_allowable_stress", 115.0, "MPa", "allowable stress of 316L at 150 C",
          "recalled value; TO BE CONFIRMED in the current code tables", 34)
    e = a("chamber_joint_efficiency", 0.85, "", "efficiency of the butt welds", "spot radiography; confirm with the code", 34)
    ca = a("chamber_corrosion_allowance", 1.0, "mm", "metal kept for corrosion and polishing",
           "clean steam on stainless steel, teaching value", 34)
    em = a("chamber_elastic_modulus", 186000.0, "MPa", "elastic modulus of 316L at 150 C", "recalled", 34)
    fs = a("chamber_buckling_safety_factor", 3.0, "", "collapse pressure / allowed outside pressure",
           "usual code factor, recalled", 34)
    ti = c("chamber_wall_internal_pressure", shell_internal(p, d / 2 + ca, s, e), "mm",
           "wall needed for inside pressure, without corrosion allowance", "P R / (S E - 0.6 P), corroded radius", 34)

    def allowed(t):                       # corroded wall t, nominal outside diameter
        return shell_collapse(t, d + 2 * ca + 2 * t, length, em) / fs
    tx = c("chamber_wall_external_pressure", bisect(lambda t: allowed(t) - ext, 1, 30), "mm",
           "wall needed against buckling, without corrosion allowance",
           "thickness at which collapse pressure / safety factor = outside design pressure", 34)
    need = c("chamber_wall_required", max(ti, tx) + ca, "mm", "required wall with corrosion allowance",
             "larger of the two walls + corrosion allowance", 34)
    tw = c("chamber_wall_nominal", float(next(t for t in STANDARD_WALL if t >= need)), "mm", "chosen plate of the chamber",
           "next standard plate", 34)
    c("chamber_allowed_external_pressure", allowed(tw - ca), "MPa", "outside pressure allowed for the chosen corroded wall",
      "collapse pressure / safety factor", 34)
    c("chamber_hoop_stress", p * (d / 2 + ca + (tw - ca) / 2) / (tw - ca), "MPa", "hoop stress at design pressure, corroded wall",
      "P x mean radius / corroded wall", 34)
    gap = a("jacket_gap", 40.0, "mm", "steam space between chamber and jacket", "room for steam and condensate", 34)
    dj = c("jacket_inside_diameter", d + 2 * tw + 2 * gap, "mm", "inside diameter of the jacket",
           "chamber outside diameter + 2 gaps", 34)
    jr = c("jacket_wall_required", shell_internal(p, dj / 2 + ca, s, e) + ca, "mm", "required wall of the jacket",
           "P R / (S E - 0.6 P) + corrosion allowance", 34)
    # one plate thicker than the pressure asks: handling, nozzles and supports
    tj = c("jacket_wall_nominal", float(STANDARD_WALL[STANDARD_WALL.index(next(t for t in STANDARD_WALL if t >= jr)) + 1]),
           "mm", "chosen plate of the jacket", "next standard plate, then one step more for nozzles and supports", 34)
    dg = a("door_gasket_diameter", 1000.0, "mm", "diameter on which the door gasket seals", "25 mm outside the bore on each side", 34)
    cf = a("door_plate_factor", 0.30, "", "edge factor C of a flat round door", "simply supported plate; confirm with the code", 34)
    do = c("door_thickness_required", dg * math.sqrt(cf * p / s) + ca, "mm", "required flat door plate",
           "gasket diameter x root(C P / S) + corrosion allowance", 34)
    td = c("door_thickness_nominal", float(next(t for t in STANDARD_DOOR if t >= do)), "mm", "chosen door plate", "next standard plate", 34)
    c("door_deflection", (5 + .3) / (64 * 1.3) * p * (dg / 2) ** 4 / (em * (td - ca) ** 3 / (12 * (1 - .09))), "mm",
      "deflection at the centre at design pressure, corroded plate",
      "(5+nu)/(64(1+nu)) x P a^4 / plate stiffness", 34)
    load = c("door_load_design", p * math.pi / 4 * dg * dg / 1000, "kN", "force that pushes one door open at design pressure",
             "design pressure x area inside the gasket", 34)
    c("door_load_operating", (b["exposure_pressure"] - b["atmospheric_pressure"]) / 1000 * math.pi / 4 * dg * dg / 1000, "kN",
      "force on one door at 134 C", "operating gauge pressure x area inside the gasket", 34)
    k = a("door_locking_bars", 12, "bars", "radial bars that hold one door", "evenly around the rim", 34)
    c("door_load_per_bar", load / k, "kN", "design force on one bar, if shared equally", "door force / number of bars", 34)
    a("sterilizer_doors", 2, "doors", "pass-through sterilizer: clean side and sterile side", "wall between the two rooms", 34)
    rho = a("steel_density", 7980.0, "kg/m3", "density of 316L", "recalled", 7)
    c("chamber_shell_mass", rho * math.pi * (d + tw) * tw * length / 1e9, "kg", "mass of the chamber cylinder",
      "density x mean circumference x wall x length", 34)
    c("jacket_shell_mass", rho * math.pi * (dj + tj) * tj * length / 1e9, "kg", "mass of the jacket cylinder",
      "density x mean circumference x wall x length", 34)
    c("door_mass", rho * math.pi / 4 * (dg + 50) ** 2 * td / 1e9, "kg", "mass of one door plate",
      "density x area (gasket diameter + 50 mm) x thickness", 34)
    c("chamber_test_pressure", 1.3 * p, "MPa gauge", "water test pressure of chamber and jacket",
      "1.3 x design pressure (rule recalled; confirm with the code)", 34)
    a("sterilizer_design_life", 20, "a", "design life", "usual planning value", 34)


def fatigue(b):
    n = b["cycles_design_year_mean"] / b["sterilizers_total"] * b["working_days_per_year"] * b["sterilizer_design_life"]
    b.compute("chamber_life_cycles", n, "cycles", "full pressure cycles of one chamber in its life",
              "mean cycles per day in the design year / sterilizers x days x years", 34)
    b.compute("chamber_life_pressure_swings", n * (1 + b["vacuum_pulses"]), "swings",
              "all pressure swings in the life", "cycles x (1 + vacuum pulses)", 34)
