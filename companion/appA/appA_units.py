"""Appendix A: conversion factors, each built from exact definitions.

    python companion/appA/appA_units.py

factor("psi") is the size of one unit in the coherent SI unit of its quantity.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, write_output  # noqa: E402

G = constant("standard_gravity")
# exact by definition
INCH, POUND, HOUR, DAY = 0.0254, 0.45359237, 3600.0, 86400.0
FOOT = 12 * INCH
GAL_US, GAL_UK = 231 * INCH ** 3, 4.54609e-3
LBF = POUND * G
BTU = 1055.05585262                  # International Table
DF = 1 / 1.8                         # size of one degree Fahrenheit, in kelvin
HG = 13595.1                         # conventional density of mercury, kg/m3
# recalled standard molar masses, g/mol
M_CACO3, M_CAO = 100.087, 56.077

FACTORS = {
    # pressure, Pa
    "bar": 1e5, "mbar": 100.0, "atm": 101325.0, "psi": LBF / INCH ** 2, "kgf/cm2": G / 1e-4,
    "mmHg": HG * G * 1e-3, "inHg": HG * G * INCH,
    "mH2O": 1000 * G, "inH2O": 1000 * G * INCH,
    # flow, m3/s ; kg/s ; flux m/s
    "m3/h": 1 / HOUR, "L/min": 1e-3 / 60, "gpm(US)": GAL_US / 60, "gpm(UK)": GAL_UK / 60,
    "cfm": FOOT ** 3 / 60, "lb/h": POUND / HOUR, "kg/h": 1 / HOUR,
    "L/(m2 h)": 1e-3 / HOUR, "gfd": GAL_US / FOOT ** 2 / DAY,
    # energy, power
    "kWh": 3.6e6, "Btu": BTU, "kcal": 4186.8, "Btu/h": BTU / HOUR,
    "hp": 550 * FOOT * LBF, "hp(metric)": 75 * G,
    "hp(boiler)": 9809.50,           # NIST SP 811, Appendix B.9 (opened 2026-12-25)
    "ton_refrig": 12000 * BTU / HOUR,
    # heat
    "Btu/lb": BTU / POUND, "Btu/(h ft2 F)": BTU / HOUR / FOOT ** 2 / DF,
    "Btu/(h ft F)": BTU / HOUR / FOOT / DF,
    # others
    "lb/ft3": POUND / FOOT ** 3, "cP": 1e-3, "uS/cm": 1e-4,
}


# [start: convert]
def convert(value, old, new):
    """The same quantity in another unit: multiply by [old]/[new] = 1."""
    return value * FACTORS[old] / FACTORS[new]
# [end: convert]


def celsius(fahrenheit):
    return (fahrenheit - 32) / 1.8


def absolute(gauge, atmosphere):
    return gauge + atmosphere


def pump(dp_psi, gallons, unit="gpm(US)"):
    """Power given to the water, W: pressure rise times volume flow."""
    return dp_psi * FACTORS["psi"] * gallons * FACTORS[unit]


def kv_of_cv():
    """Kv (m3/h at 1 bar) of a valve with Cv = 1 (US gpm at 1 psi)."""
    return FACTORS["gpm(US)"] / FACTORS["m3/h"] / (FACTORS["psi"] / 1e5) ** .5


def hardness():
    """One unit of hardness, in mg/L as CaCO3."""
    return {"mmol/L": M_CACO3, "meq/L": M_CACO3 / 2, "German degree": 10 * M_CACO3 / M_CAO,
            "French degree": 10.0, "grain/US gal": POUND / 7000 * 1e6 / (GAL_US * 1e3)}


def main() -> None:
    f = FACTORS
    show = [("psi", 1e3, "kPa"), ("kgf/cm2", 1e3, "kPa"), ("atm", 1e3, "kPa"), ("bar", 1e3, "kPa"), ("mbar", 1e3, "kPa"),
            ("mmHg", 1, "Pa"), ("inHg", 1e3, "kPa"), ("mH2O", 1e3, "kPa"), ("inH2O", 1, "Pa"),
            ("gpm(US)", f["m3/h"], "m3/h"), ("gpm(UK)", f["m3/h"], "m3/h"),
            ("L/min", f["m3/h"], "m3/h"), ("cfm", f["m3/h"], "m3/h"), ("lb/h", f["kg/h"], "kg/h"),
            ("gfd", f["L/(m2 h)"], "L/(m2 h)"), ("kWh", 1e6, "MJ"), ("Btu", 1e3, "kJ"),
            ("kcal", 1e3, "kJ"), ("Btu/h", 1, "W"), ("hp", 1e3, "kW"), ("hp(metric)", 1e3, "kW"),
            ("hp(boiler)", 1e3, "kW"), ("ton_refrig", 1e3, "kW"),
            ("Btu/lb", 1e3, "kJ/kg"), ("Btu/(h ft2 F)", 1, "W/(m2 K)"),
            ("Btu/(h ft F)", 1, "W/(m K)"), ("lb/ft3", 1, "kg/m3"), ("uS/cm", 1e-3, "mS/m")]
    us, uk = pump(150, 10), pump(150, 10, "gpm(UK)")
    write_output(__file__, "a_units", [
        *[f"1 {n:14s} = {f[n] / s:12.6g} {u}" for n, s, u in show],
        f"US gallon {GAL_US * 1e3:.6f} L, UK gallon {GAL_UK * 1e3:.5f} L, ratio {GAL_UK / GAL_US:.4f}",
        *[f"1 {n:14s} = {v:9.4f} mg/L as CaCO3" for n, v in hardness().items()],
        f"Kv = {kv_of_cv():.4f} Cv, Cv = {1 / kv_of_cv():.4f} Kv",
        "pump label: 150 psi, 10 gpm, 140 F",
        f"  {150 * f['psi'] / 1e3:.1f} kPa; {convert(10, 'gpm(US)', 'm3/h'):.4f} m3/h;"
        f" {10 * f['gpm(US)']:.4e} m3/s; {celsius(140):.1f} C",
        f"  power US {us:.1f} W, UK {uk:.1f} W; share of 750 W: {us / 750:.3f}, {uk / 750:.3f}",
        f"  shaft power at efficiency 0.5: {us / .5:.0f} W",
        f"  UK flow {convert(10, 'gpm(UK)', 'm3/h'):.4f} m3/h",
        f"30 psi gauge = {30 * f['psi'] / 1e3:.1f} kPa gauge; absolute at 101.3:"
        f" {absolute(30 * f['psi'] / 1e3, 101.3):.1f}, at 82.0: {absolute(30 * f['psi'] / 1e3, 82):.1f}",
        f"difference of 18 F = {18 / 1.8:.1f} K; reading 18 F = {celsius(18):.2f} C",
    ])


if __name__ == "__main__":
    main()
