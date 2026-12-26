"""Chapter 16: what a dialysis patient's blood meets through one membrane, and what
that demands of the water.

    python companion/ch16/ch16_exposure.py

Everything here is built from printed inputs, so that a reader with a pencil can reach
every number:

  * the water of one treatment and of one week (dialysate flow x time);
  * the limits of drinking water and of dialysis water side by side (opened documents,
    see the chapter's data section);
  * the single-pool model of a solute that moves from the dialysate into the patient;
  * the endotoxin budget of one treatment against the threshold pyrogenic dose;
  * the rejection that the ILLUSTRATIVE Herat well demands of a membrane, ion by ion,
    before and after softening.

Nothing here says that any water, machine or plant is ready for patients.
"""
from __future__ import annotations

import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")

# ---------------------------------------------------------------- inputs
DIALYSATE_FLOW = 0.5          # L/min, the flow of one machine (teaching assumption)
TREATMENT_TIME = 4.0          # h, the session used for the water balance (not a prescription)
RINSE_PER_TREATMENT = 20.0    # L, rinse and disinfection of one machine between treatments
TREATMENTS_PER_WEEK = 3       # treatments of one patient in a week (teaching assumption)
DRINK_PER_DAY = 2.0           # L/d, the drinking water of the WHO derivation (60 kg adult)
BODY_MASS = 70.0              # kg, the adult of the endotoxin budget (teaching assumption)

# maximum concentrations, mg/L. drinking: WHO/UK values of the chapter's data section;
# dialysis: BS EN ISO 13959:2015 as reproduced in the UK guideline (opened).
LIMITS = [
    # name_fa, name_en, drinking, dialysis
    ("آلومینیم", "aluminium", 0.2, constant("dialysis_water_aluminium_limit")),
    ("کلر کل", "total chlorine", 5.0, constant("dialysis_water_total_chlorine_limit")),
    ("مس", "copper", 2.0, 0.1),
    ("فلوئورید", "fluoride", 1.5, 0.2),
    ("سدیم", "sodium", 200.0, 70.0),
    ("نیترات (برحسب N)", "nitrate as N", 11.3, 2.0),
    ("سولفات", "sulfate", 250.0, 100.0),
    ("سرب", "lead", 0.01, 0.005),
    ("کلسیم", "calcium", None, 2.0),
    ("منیزیم", "magnesium", None, 4.0),
    ("پتاسیم", "potassium", None, 8.0),
]
# microbiology, dialysis water: BS EN ISO 13959:2015 (opened, UK guideline)
WATER_CFU = constant("dialysis_water_bacteria_limit")        # CFU/mL
WATER_EU = constant("dialysis_water_endotoxin_limit")        # EU/mL
ULTRAPURE_CFU, ULTRAPURE_EU = 0.1, 0.03      # CFU/mL, EU/mL, dialysis FLUID
RD52_CFU, RD52_EU = 200.0, 2.0               # CFU/mL, EU/mL, AAMI RD52:2004 (opened, CMS)
ENDOTOXIN_THRESHOLD = constant("endotoxin_threshold_dose")   # EU/(kg h), FDA guide

# single-pool model of a solute carried into the patient
CLEARANCE = 0.15              # L/min, dialyser clearance for a small solute (assumption)
POOL_VOLUME = 35.0            # L, body water that the solute reaches (assumption)
FREE_FRACTION = 0.20          # ultrafiltrable share of the solute in plasma (assumption)
PLASMA_WATCH = 60.0           # ug/L, serum aluminium above which toxicity is reported (opened)


def water_of_one_treatment(flow_l_min=DIALYSATE_FLOW, hours=TREATMENT_TIME,
                           rinse=RINSE_PER_TREATMENT):
    """Dialysate volume = flow x time; the machine also takes rinse water."""
    dialysate = flow_l_min * 60.0 * hours
    return dialysate, dialysate + rinse


def uptake_exact(c_dialysate, sessions, clearance=CLEARANCE, hours=TREATMENT_TIME,
                 pool=POOL_VOLUME, free=FREE_FRACTION):
    """Total concentration in the pool after each treatment, exact within the model.

    During a treatment the pool loses nothing and gains mass at the rate
    K_D (c_d - phi c_p), so dc_p/dt = K_D (c_d - phi c_p)/V. Between treatments nothing
    is removed, because the patient has no kidney function left. The solution of one
    session is a step toward the ceiling c_d/phi with the factor exp(-K_D phi t/V).
    """
    ceiling = c_dialysate / free
    decay = math.exp(-clearance * 60.0 * hours * free / pool)
    c, out = 0.0, []
    for _ in range(sessions):
        c = ceiling + (c - ceiling) * decay
        out.append(c)
    return out, ceiling


def uptake_lumped(c_dialysate, sessions, clearance=CLEARANCE, hours=TREATMENT_TIME,
                  pool=POOL_VOLUME, free=FREE_FRACTION):
    """Second route: the concentration is held constant DURING each session, so the
    whole session transfers K_D t (c_d - phi c_p). A hand calculation can do this."""
    c, out = 0.0, []
    for _ in range(sessions):
        c += clearance * 60.0 * hours * (c_dialysate - free * c) / pool
        out.append(c)
    return out


def endotoxin_offered(eu_per_ml, litres):
    """Endotoxin units in the fluid that passes the dialyser in one treatment."""
    return eu_per_ml * litres * 1000.0


def endotoxin_allowed(mass=BODY_MASS, hours=TREATMENT_TIME, k=ENDOTOXIN_THRESHOLD):
    """Threshold pyrogenic dose of the pharmacopoeial rule K x mass x time."""
    return k * mass * hours


def rejection_needed(feed, limit):
    """Share of the ion that the membranes must hold back: 1 - limit/feed."""
    return None if feed <= limit else 1.0 - limit / feed


def softened(water, hardness_caco3, leakage=5.0):
    """Calcium and magnesium exchanged for the same CHARGE of sodium (chapter 27).

    The bed lets a little hardness through: `leakage` mg/L as CaCO3 (a teaching
    assumption of this book, printed in the chapter). So each of calcium and magnesium
    keeps the share leakage/H of its mass, with H the total hardness as CaCO3, and the
    charge that was taken out comes back as sodium, one sodium ion per charge:

        c'_Ca = c_Ca (leakage / H),   c'_Mg = c_Mg (leakage / H)
        dc_Na = 22.990 (1 - leakage / H) (2 c_Ca / 40.078 + 2 c_Mg / 24.305)
    """
    keep = leakage / hardness_caco3
    out = dict(water)
    eq = (water["calcium"] / 40.078 * 2 + water["magnesium"] / 24.305 * 2) * (1 - keep)
    out["calcium"] *= keep
    out["magnesium"] *= keep
    out["sodium"] += eq * 22.990
    return out


def csv_rows(name, header, rows):
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def main():
    lines = []
    say = lines.append

    dialysate, per_treatment = water_of_one_treatment()
    week_dialysate = dialysate * TREATMENTS_PER_WEEK
    week_water = per_treatment * TREATMENTS_PER_WEEK
    week_drink = DRINK_PER_DAY * 7
    say("A. water that meets one patient in a week")
    say(f"  dialysate of one treatment      {dialysate:8.1f} L")
    say(f"  with rinse water                {per_treatment:8.1f} L")
    say(f"  dialysate of a week (3 x)       {week_dialysate:8.1f} L")
    say(f"  water of a week with rinse      {week_water:8.1f} L")
    say(f"  drinking water of a week        {week_drink:8.1f} L")
    say(f"  ratio, dialysate / drinking     {week_dialysate / week_drink:8.1f}")
    say(f"  ratio, all water / drinking     {week_water / week_drink:8.1f}")

    say("")
    say("B. limits of drinking and of dialysis water, mg/L")
    say("  substance            drinking   dialysis   ratio")
    rows = []
    for fa, en, drink, dial in LIMITS:
        ratio = f"{drink / dial:7.1f}" if drink else "      -"
        say(f"  {en:18s} {('%9.4g' % drink) if drink else '        -'}  {dial:9.4g} {ratio}")
        if drink:                       # the figure shows the ratio of the pairs
            rows.append([en, drink, dial, round(drink / dial, 2)])
    csv_rows("ch16-limits.csv", ["en", "drinking", "dialysis", "ratio"], rows)

    say("")
    say("C. a solute that moves into the patient, dialysate at the aluminium limit")
    c_d = LIMITS[0][3] * 1000.0                      # ug/L
    exact, ceiling = uptake_exact(c_d, 12)
    lump = uptake_lumped(c_d, 12)
    csv_rows("ch16-uptake.csv", ["session", "exact", "lumped", "ceiling"],
             [[i + 1, round(e, 4), round(l, 4), ceiling] for i, (e, l) in enumerate(zip(exact, lump))])
    say(f"  dialysate                       {c_d:8.1f} ug/L")
    say(f"  ceiling c_d / phi               {ceiling:8.1f} ug/L")
    say(f"  after 1 treatment               {exact[0]:8.2f} ug/L (lumped {lump[0]:5.2f})")
    say(f"  after 6 treatments              {exact[5]:8.2f} ug/L (lumped {lump[5]:5.2f})")
    say(f"  after 12 treatments             {exact[11]:8.2f} ug/L (lumped {lump[11]:5.2f})")
    say(f"  reported toxicity above         {PLASMA_WATCH:8.1f} ug/L")
    mass_first = CLEARANCE * 60.0 * TREATMENT_TIME * c_d
    say(f"  offered by the first treatment  {mass_first:8.0f} ug")
    say(f"  kept after the first treatment  {exact[0] * POOL_VOLUME:8.0f} ug")
    # the share of the offered mass that can reach the blood at all: K_D t / V_d
    say(f"  ceiling of f_m, K_D t / V_d     {CLEARANCE * 60.0 * TREATMENT_TIME / dialysate:8.2f}")

    say("")
    say("D. endotoxin budget of one treatment")
    allowed = endotoxin_allowed()
    say(f"  threshold dose 5 EU/(kg h)      {allowed:8.0f} EU in {TREATMENT_TIME:.0f} h")
    rows = []
    for name, eu in (("RD52 water 2 EU/mL", RD52_EU), ("ISO water 0.25 EU/mL", WATER_EU),
                     ("ultrapure 0.03 EU/mL", ULTRAPURE_EU)):
        offered = endotoxin_offered(eu, dialysate)
        hold = 1 - allowed / offered
        say(f"  {name:22s} {offered:9.0f} EU   hold back >= {100 * hold:5.1f} %")
        rows.append([name, eu, round(offered), round(100 * hold, 1)])
    csv_rows("ch16-endotoxin.csv", ["fluid", "eu_per_ml", "offered_eu", "hold_percent"],
             rows + [["allowed", "", round(allowed), ""]])
    # strict reading of the opened guide: 5 EU/kg for the whole treatment, not a rate
    strict = ENDOTOXIN_THRESHOLD * BODY_MASS
    say(f"  strict reading, 5 EU/kg a dose  {strict:8.0f} EU   hold back >= "
        f"{100 * (1 - strict / endotoxin_offered(WATER_EU, dialysate)):5.1f} %")

    say("")
    say("E. chlorine: oxidant offered to the blood side in one treatment")
    for name, c in (("raw water of the site", read("design", "raw_free_chlorine")),
                    ("dialysis limit", 0.1)):
        say(f"  {name:22s} {c:5.2f} mg/L -> {c * dialysate:7.1f} mg per treatment")

    say("")
    say("F. rejection that the ILLUSTRATIVE Herat well demands, ion by ion")
    ions = {"calcium": read("design", "raw_calcium"),
            "magnesium": read("design", "raw_magnesium"),
            "sodium": read("design", "raw_sodium"),
            "sulfate": read("design", "raw_sulfate"),
            "nitrate": read("design", "raw_nitrate"),
            "fluoride": read("design", "raw_fluoride")}
    soft = softened(ions, read("design", "raw_hardness"))
    limits = {"calcium": 2.0, "magnesium": 4.0, "sodium": 70.0, "sulfate": 100.0,
              "nitrate": 2.0 * 62.004 / 14.007, "fluoride": 0.2}
    say("  ion          raw mg/L  softened   limit   need raw  need softened")
    rows = []
    for ion in ions:
        r1, r2 = rejection_needed(ions[ion], limits[ion]), rejection_needed(soft[ion], limits[ion])
        say(f"  {ion:12s} {ions[ion]:8.1f} {soft[ion]:9.1f} {limits[ion]:7.2f}"
            f" {('%8.3f' % r1) if r1 else '       -'} {('%8.3f' % r2) if r2 else '       -'}")
        rows.append([ion, round(ions[ion], 2), round(soft[ion], 2), round(limits[ion], 3),
                     "" if r1 is None else round(r1, 4), "" if r2 is None else round(r2, 4)])
    csv_rows("ch16-rejection.csv", ["ion", "raw", "softened", "limit", "need_raw",
                                    "need_softened"], rows)

    say("")
    say("G. ESTIMATE of one pass, same rejection for every ion (no quality claim)")
    rej = read("design", "first_pass_rejection_system")
    say(f"  system rejection of the first pass, summer: {rej:.4f}")
    say("  ion            permeate mg/L   limit   margin")
    for ion in ions:
        c = soft[ion] * (1 - rej)
        say(f"  {ion:12s} {c:13.3f} {limits[ion]:8.2f} {limits[ion] / c:8.1f} x")
    write_output(__file__, "a_exposure", lines)


if __name__ == "__main__":
    main()
