"""Chapter 44: stored energy, door force, layers of protection, bypass, slow instrument.

    python companion/ch44/ch44_safety.py
"""
from __future__ import annotations

import math
import os
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "ch10")]
from bookdata import constant, read, write_output  # noqa: E402
from steam import liquid, saturated, vapour  # noqa: E402


def d(key):
    return read("design", key)


G = constant("standard_gravity")
PATM, PATM_K = d("atmospheric_pressure"), d("atmospheric_pressure_kabul")
AREA = math.pi / 4 * (d("door_gasket_diameter") / 1000) ** 2          # m2, inside the door gasket
WATER_COMPRESSIBILITY = 4.6e-10                                       # 1/Pa, near 20 C (recalled)
E_COLD = 200000.0                                                     # MPa, steel on the day of the water test (recalled)
CAR = 1500.0                                                          # kg, a car for comparison


# [start: expansion]
def expansion(p1, phase, p0=PATM):
    """Isentropic expansion of saturated water or steam from p1 to p0 (kPa absolute).

    Returns the dryness after the expansion and the net work in kJ/kg:
    fall of internal energy minus the work done against the atmosphere."""
    a, b = saturated(p=p1), saturated(p=p0)
    s1, h1, v1 = (a.sf, a.hf, a.vf) if phase == "water" else (a.sg, a.hg, a.vg)
    chi = (s1 - b.sf) / (b.sg - b.sf)
    v2 = b.vf + chi * (b.vg - b.vf)
    h2 = b.hf + chi * (b.hg - b.hf)
    fall = (h1 - p1 * v1) - (h2 - p0 * v2)
    return chi, fall - p0 * (v2 - v1)
# [end: expansion]


def compressed_water(volume, gauge):
    """J; volume m3, gauge pressure Pa: average force times the small shrinkage."""
    return 0.5 * WATER_COMPRESSIBILITY * gauge ** 2 * volume


def bent_doors(gauge, thickness=d("door_thickness_nominal"), modulus=E_COLD):
    """J in the two flat doors, bent like springs. gauge in MPa.

    Chapter 34 gives the deflection of the old hot door (1 mm corroded, steel at 150 C). It grows with the pressure
    and with 1/(modulus x thickness^3); the test is done on a new, cold door.

    w = w0 (1 - s)(1 - c s), s = (r/a)^2; its mean over the disc is 1/2 - c/6."""
    nu = 0.3
    c = (1 + nu) / (5 + nu)
    w0 = d("door_deflection") / 1000 * gauge / d("chamber_design_pressure")   # m, centre
    w0 *= ((d("door_thickness_nominal") - 1) / thickness) ** 3 * d("chamber_elastic_modulus") / modulus
    return d("sterilizer_doors") * 0.5 * gauge * 1e6 * AREA * (0.5 - c / 6) * w0


def stretched_shell(volume, gauge):
    """J in the cylinder wall (thin closed cylinder, new and cold): half pressure times the growth of the volume."""
    e, wall = E_COLD, d("chamber_wall_nominal")
    growth = gauge * d("chamber_inside_diameter") / 2 / (e * wall) * (2.5 - 2 * 0.3)
    return 0.5 * gauge * 1e6 * volume * growth


def compressed_air(volume, gauge, p0=PATM, k=1.4):
    """kJ; reversible adiabatic expansion of air to p0 minus the work against the atmosphere."""
    p1 = p0 + gauge
    v2 = volume * (p1 / p0) ** (1 / k)
    return (p1 * volume - p0 * v2) / (k - 1) - p0 * (v2 - volume)


def all_work_of_air(volume, gauge, p0=PATM, k=1.4):
    """kJ; the same expansion, the share that pushes the atmosphere away included (chapter 34)."""
    p1 = p0 + gauge
    return (p1 * volume - p0 * volume * (p1 / p0) ** (1 / k)) / (k - 1)


def door_force(dp):
    """kN for a pressure difference in kPa."""
    return dp * AREA


# layers: teaching values, per year or per demand
CYCLES = d("cycles_design_year_mean") * d("working_days_per_year")
SENSORS, NU_SENSOR = d("sterilizers_total"), 0.02       # a sensor in each sterilizer reads low, per year
OPEN_ERROR = 1e-4          # per cycle: the sequence asks for the door too early
Q_INTERLOCK, Q_CATCH = 0.01, 0.05
NU_CONTROL, Q_TRIP = 0.10, 0.01        # chapter 8: control fails, trip not ready


# [start: bypass]
def bypassed(nu, q, b):
    """Frequency of the event when the protection is switched off for a share b of the year."""
    return nu * ((1 - b) * q + b)
# [end: bypass]


def slow_instrument(minutes, tau=1.5):
    import ch10_lag
    return ch10_lag.f0_exact(minutes, tau=tau)


def generator_energy():
    chi, w = expansion(d("generator_pressure"), "water")
    return chi, w, w * d("generator_water_content")


def report():
    chi, w, tot = generator_energy()
    v = d("chamber_volume")
    s = saturated(p=d("exposure_pressure"))
    cs, ws = expansion(d("exposure_pressure"), "steam")
    test = d("chamber_test_pressure")
    parts = [compressed_water(v, test * 1e6), bent_doors(test), stretched_shell(v, test)]
    a = saturated(p=d("generator_pressure"))
    b0 = saturated(p=PATM)
    fall = w + PATM * (b0.vf + chi * (b0.vg - b0.vf) - a.vf)
    out = ["Stored energy, set free by a sudden expansion to 90.75 kPa",
           f"  generator water {d('generator_water_content')} kg: dryness {chi:.4f}, {w:.2f} kJ/kg, {tot:.0f} kJ",
           f"  mass that flashes {chi * d('generator_water_content'):.1f} kg; lifts a car of 1500 kg {tot * 1000 / CAR / G:.0f} m",
           f"  chamber steam at 134 C: {v / s.vg:.3f} kg, {ws:.1f} kJ/kg, {ws * v / s.vg:.0f} kJ",
           f"  water test {test} MPa gauge: {compressed_water(v, test * 1e6):.1f} J",
           f"  same test with air: {compressed_air(v, test * 1e3):.0f} kJ",
           f"  all work of the air: {all_work_of_air(v, test * 1e3):.0f} kJ in Herat, {all_work_of_air(v, test * 1e3, 101.325):.0f} at sea level",
           f"  water test: water {parts[0]:.1f} J, two doors {parts[1]:.0f} J, shell {parts[2]:.0f} J, sum {sum(parts):.0f} J",
           f"  ratio of the air test to the water test {compressed_air(v, test * 1e3) * 1000 / sum(parts):.0f}",
           f"  generator without subtracting the atmosphere: {fall:.1f} kJ/kg, {fall * d('generator_water_content'):.0f} kJ"]
    b = saturated(p=PATM)
    skin = liquid(PATM, 45).h
    hot = liquid(PATM, 95).h
    out += [f"Burn: steam to water at 45 C {b.hg - skin:.0f} kJ/kg, water 95 to 45 C {hot - skin:.0f} kJ/kg, "
            f"ratio {(b.hg - skin) / (hot - skin):.1f}"]
    out += ["Door", f"  area {AREA:.4f} m2"]
    for dp in (0.3, 1, 3, 5, PATM - PATM_K, 213.45):
        out.append(f"  dp {dp:7.2f} kPa  force {door_force(dp):8.3f} kN  = weight of {door_force(dp) * 1000 / G:7.0f} kg")
    nu0 = CYCLES * OPEN_ERROR
    shared = nu0 * Q_INTERLOCK * Q_CATCH + SENSORS * NU_SENSOR * Q_CATCH
    out += ["Layers", f"  cycles per year {CYCLES:.0f}; early commands {nu0:.3f} per year",
            f"  after the interlock {nu0 * Q_INTERLOCK:.5f}; after the catch {nu0 * Q_INTERLOCK * Q_CATCH:.6f}",
            f"  with one person hurt fatally in 1 of 10: {nu0 * Q_INTERLOCK * Q_CATCH * 0.1:.2e}",
            f"  with a shared sensor in each of {SENSORS} sterilizers: {shared:.6f} = {shared / (nu0 * Q_INTERLOCK * Q_CATCH):.1f} times; "
            f"fatal in 1 of 10: {shared * 0.1:.2e}"]
    out.append("Bypass (nu 0.10 per year, q 0.01)")
    for hours in (0, 8, 24, 88.5, 168, 720, 8760):
        f = bypassed(NU_CONTROL, Q_TRIP, hours / 8760)
        out.append(f"  {hours:6.1f} h/a: {f:.5f} per year, {f / (NU_CONTROL * Q_TRIP):.2f} times")
    out.append(f"  doubled at b = {Q_TRIP / (1 - Q_TRIP):.5f} = {Q_TRIP / (1 - Q_TRIP) * 8760:.1f} h")
    out.append("Shorter exposure")
    L = 10 ** 1.29
    f4, f3 = slow_instrument(4), slow_instrument(3)
    out += [f"  chamber: 4 min {4 * L:.1f}, 3 min {3 * L:.1f} equivalent min",
            f"  slow instrument of chapter 10: {f4:.2f} and {f3:.2f}, lost {100 * (1 - f3 / f4):.0f} %"]
    for tau in (0.1, 0.25, 0.5, 1.0, 1.5):
        g4, g3 = slow_instrument(4, tau), slow_instrument(3, tau)
        out.append(f"  time constant {tau:4.2f} min: {g4:.1f} and {g3:.1f}, lost {100 * (1 - g3 / g4):.0f} %")
    out.append(f"  decades for D = 1.5 min: {f4 / 1.5:.1f} and {f3 / 1.5:.1f}")
    for t in (26, 35):
        out.append(f"  vapour pressure of seal water at {t} C {saturated(t=t).p:.2f} kPa")
    return out


def main():
    write_output(__file__, "safety", [w for s in report() for w in textwrap.wrap(s, 78, subsequent_indent="    ")])
    folder = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    with open(os.path.join(folder, "ch44-bypass.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("h,f\n")
        for k in range(0, 61):
            h = 10 ** (0 + k * math.log10(8760) / 60)
            fh.write(f"{h:.4g},{bypassed(NU_CONTROL, Q_TRIP, h / 8760):.5g}\n")


if __name__ == "__main__":
    main()
