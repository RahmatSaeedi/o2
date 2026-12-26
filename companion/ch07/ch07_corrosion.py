"""Chapter 7: corrosion rate, passive film, pits, crevices, galvanic couples, condensate.

    python companion/ch07/ch07_corrosion.py
Lengths in m, concentrations in mol/m3, currents in A/m2, unless the name says otherwise.
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import textwrap  # noqa: E402

import bookdata  # noqa: E402
from bookdata import constant  # noqa: E402


def write_output(program, name, lines):
    bookdata.write_output(program, name, [w for s in lines for w in textwrap.wrap(s, 78, subsequent_indent='    ')])


F = constant("faraday_constant")
YEAR = 365.25 * 86400
RHO_SS = constant("density_steel_304l")
M_FE, RHO_FE = 0.05585, 7800.0
# teaching composition of 304L: 18 % Cr, 8 % Ni, the rest counted as iron
# (mass share, molar mass kg/mol, valence)
ALLOY = [(0.74, 0.05585, 2), (0.18, 0.05200, 3), (0.08, 0.05869, 2)]
M_NACL, M_CL, M_O2 = 58.44, 35.45, 32.00
D_O2 = 2.0e-9            # m2/s, oxygen in water at about 25 C (assumed)
D_ION = 1.0e-9           # m2/s, metal ions in a pit (assumed)
PIT_PRODUCT = 0.84       # A/m, 304L in 0.6 M NaCl (pit304l)
I_PASSIVE = 2.5e-4       # A/m2 = 0.025 uA/cm2 after 43 ks (ohtsuka2016)
K1_CO2 = 4.45e-7         # mol/L, first ionisation of dissolved CO2, 25 C (assumed)


# [start: faraday]
def rate(i, equivalent, density):
    """Loss of thickness (m/s) at current density i (A/m2); equivalent in kg per mole of electrons."""
    return i * equivalent / (F * density)
# [end: faraday]


def equivalent_alloy():
    """kg of alloy dissolved per mole of electrons."""
    return 1 / sum(w * z / m for w, m, z in ALLOY)


def valence_alloy():
    """Mean electrons per mole of metal atoms, and mean molar mass."""
    atoms = sum(w / m for w, m, _ in ALLOY)
    return sum(w * z / m for w, m, z in ALLOY) / atoms, sum(w for w, _, _ in ALLOY) / atoms


def oxygen_limited(c, delta):
    """Largest current (A/m2) that oxygen (c, mol/m3) can feed through a still layer delta (m)."""
    return 4 * F * D_O2 * c / delta


# [start: pit]
def pit_depth(t, product=PIT_PRODUCT):
    """Depth (m) of a one-dimensional pit after t seconds of growth with i*x = product (A/m)."""
    n, m = valence_alloy()
    return math.sqrt(2 * product * m / (n * F * RHO_SS) * t)
# [end: pit]


def pit_time(depth, product=PIT_PRODUCT):
    n, m = valence_alloy()
    return depth ** 2 * n * F * RHO_SS / (2 * product * m)


def pit_time_stepped(depth, steps=20000):
    """Second route: add thin slices; each slice takes dx/(rate at that depth)."""
    e, t, dx = equivalent_alloy(), 0.0, depth / steps
    for k in range(steps):
        x = (k + 0.5) * dx
        t += dx / rate(PIT_PRODUCT / x, e, RHO_SS)
    return t


def diffusion_ratio(t1, t2):
    """D(t2) / D(t1) in water, D proportional to T / viscosity; viscosity from the usual three-constant
    fit (recalled), temperatures in C."""
    mu = lambda t: 2.414e-5 * 10 ** (247.8 / (t + 273.15 - 140))           # noqa: E731
    return (t2 + 273.15) / (t1 + 273.15) * mu(t1) / mu(t2)


def crevice_time(c, gap, i, walls=2):
    """Seconds until a closed gap (m) has used its oxygen; both walls are steel for walls=2."""
    return 4 * F * c * gap / (walls * i)


def crevice_depth(c, gap, i, walls=2):
    """Depth (m) from the mouth at which oxygen reaches zero in the steady state."""
    return math.sqrt(2 * 4 * F * D_O2 * c * gap / (walls * i))


def crevice_depth_numeric(c, gap, i, walls=2, n=4000):
    """Second route: for a trial length solve D g c'' = walls*i/4F by finite differences,
    with no flow at the inner end, and find by bisection the length whose inner end is just empty."""
    def inner(length):
        dx = length / n
        sink = walls * i / (4 * F * D_O2 * gap)
        slope, value = 0.0, 0.0                 # march from the inner end (c = 0, c' = 0)
        for _ in range(n):
            slope += sink * dx
            value += (slope - sink * dx / 2) * dx
        return value
    lo, hi = 0.0, 1.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if inner(mid) < c else (lo, mid)
    return (lo + hi) / 2


# [start: puddle]
def puddle(c0, drained, cycles):
    """Chloride (same unit as c0) in a puddle that is refilled each cycle, loses the share
    `drained` with its salt, and dries out; value just after the last filling."""
    salt = 0.0
    for _ in range(cycles):
        c = salt + c0
        salt = (1 - drained) * c
    return c
# [end: puddle]


def ph_co2(ppm):
    c = ppm / 44.01e3
    h = (-K1_CO2 + math.sqrt(K1_CO2 ** 2 + 4 * K1_CO2 * c)) / 2
    return -math.log10(h), -math.log10(math.sqrt(K1_CO2 * c))


def pren(cr, mo, n):
    return cr + 3.3 * mo + 16 * n


def main():
    mmy = 1000 * YEAR
    eq, (n, m) = equivalent_alloy(), valence_alloy()
    c_o2 = 8.0 / M_O2
    out = ["alloy 304L: %.4f g per mole of electrons, n = %.3f, M = %.2f g/mol" % (eq * 1000, n, m * 1000),
           "iron, 1 A/m2: %.3f mm/year; 304L, 1 A/m2: %.3f mm/year"
           % (rate(1, M_FE / 2, RHO_FE) * mmy, rate(1, eq, RHO_SS) * mmy)]
    for d in (0.5e-3, 0.05e-3):
        i = oxygen_limited(c_o2, d)
        out.append("oxygen 8 mg/L = %.3f mol/m3, layer %.2f mm: i = %.3f A/m2, iron %.3f mm/year"
                   % (c_o2, d * 1000, i, rate(i, M_FE / 2, RHO_FE) * mmy))
    i = oxygen_limited(0.02 / M_O2, 0.5e-3)
    out.append("oxygen 0.02 mg/L, 0.5 mm: iron %.5f mm/year" % (rate(i, M_FE / 2, RHO_FE) * mmy))
    r = rate(I_PASSIVE, eq, RHO_SS) * mmy
    out += ["passive 304L at %.1e A/m2: %.3e mm/year = %.3f um/year" % (I_PASSIVE, r, r * 1000),
            "years for 3 mm: %.0f; for 2.54 mm: %.0f" % (3 / r, 2.54 / r),
            "one film of 1.3 nm (as metal) per %.2f days at that rate" % (1.3e-6 / r * 365.25)]
    write_output(__file__, "a_loss", out)

    sf = PIT_PRODUCT / (n * F)
    out = ["D*Csat = %.3e mol/(m s); Csat = %.2f mol/L with D = %.1e m2/s" % (sf, sf / D_ION / 1000, D_ION),
           "chloride that balances it: %.2f mol/L = %.0f g/L" % (n * sf / D_ION / 1000, n * sf / D_ION * M_CL / 1000),
           "growth constant x^2/t = %.3e m2/s" % (pit_depth(1) ** 2)]
    for x in (0.1, 1, 3):
        out.append("depth %.1f mm: %.2f h; current there %.0f A/m2; rate %.0f mm/year"
                   % (x, pit_time(x / 1000) / 3600, PIT_PRODUCT / (x / 1000),
                      rate(PIT_PRODUCT / (x / 1000), eq, RHO_SS) * mmy))
    out.append("6 mm wall: %.1f h" % (pit_time(6e-3) / 3600))
    f = diffusion_ratio(25, 134)
    out.append("diffusion at 134 C is %.1f times that at 25 C; same saturation: 3 mm in %.1f h" % (f, pit_time(3e-3) / 3600 / f))
    out += ["PREN 304L (18.1 Cr, 0 Mo, 0.05 N): %.1f; 316L (17.2, 2.1, 0.04): %.1f; 2205 (22.4, 3.2, 0.17): %.1f"
            % (pren(18.1, 0, .05), pren(17.2, 2.1, .04), pren(22.4, 3.2, .17))]
    write_output(__file__, "b_pit", out)

    out = []
    for i, name in ((1e-3, "0.1 uA/cm2"), (I_PASSIVE, "0.025 uA/cm2")):
        for g in (20e-6, 200e-6, 2e-3):
            out.append("i %s gap %.3f mm: oxygen gone in %.2f h; steady depth %.2f mm (check %.2f)"
                       % (name, g * 1000, crevice_time(c_o2, g, i) / 3600, crevice_depth(c_o2, g, i) * 1000,
                          crevice_depth_numeric(c_o2, g, i) * 1000))
    for f in (0.5, 0.1, 0.01):
        out.append("puddle, c0 = 20 mg/L, drained %.2f: limit %.0f mg/L, after 3000 cycles %.0f"
                   % (f, 20 / f, puddle(20, f, 3000)))
    out.append("no drainage: 10 cycles %.0f, 50 cycles %.0f, 3000 cycles %.0f mg/L"
               % tuple(puddle(20, 0, k) for k in (10, 50, 3000)))
    out.append("cycles to reach 95 %% of the limit at f = 0.01: %.0f" % (math.log(0.05) / math.log(0.99)))
    out.append("saturated NaCl, 26.4 %% by mass, 1.2 kg/L: %.0f g/L chloride" % (0.264 * 1200 * M_CL / M_NACL))
    write_output(__file__, "c_crevice", out)

    base = rate(oxygen_limited(c_o2, 0.5e-3), M_FE / 2, RHO_FE) * mmy
    out = ["area ratio %4.1f: carbon steel %.2f mm/year" % (a, base * (1 + a)) for a in (0, 0.02, 1, 10, 50)]
    i = oxygen_limited(c_o2, 0.5e-3)
    for name, k in (("demineralised", 2e-6), ("drinking", 5e-4), ("sea", 4e-2)):
        out.append("%s, %.0e S/cm: reach at 0.5 V and %.3f A/m2: %.2f mm" % (name, k, i, k * 100 * .5 / i * 1000))
    for p in (1, 3, 10):
        out.append("CO2 %2d mg/kg: pH %.2f (full), %.2f (short formula)" % ((p,) + ph_co2(p)))
    write_output(__file__, "d_couples", out)


if __name__ == "__main__":
    main()
