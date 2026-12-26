"""Chapter 41: traceability matrix of the teaching example; gaps, orphans, effect of a change.

    python companion/ch41/ch41_trace.py

Requirement values come from companion/design. The matrix is a teaching example, not a validation plan.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read, write_output  # noqa: E402

REQUIREMENTS = {
    "R1": "316L chamber and sensors as drawn", "R2": "instruments calibrated, traceable",
    "R3": "leakage at most 1.3 kPa in 10 min", "R4": "air removed: 4 evacuations, 10 to 150 kPa abs",
    "R5": "134 to 137 C at every probe", "R6": "holding time of the slowest item",
    "R7": "steam dryness at least 0.97", "R8": "non-condensable gas at most 3.5 mL/100 mL",
    "R9": "load dry at the end", "R10": "door locked under pressure",
    "R11": "14 min between two starts, 17 min before the first cycle of a cooled machine",
    "R12": "record complete for every cycle",
    "R13": "feed water and steam condensate inside the agreed limits"}
TESTS = {
    "T1": "installation check against drawings", "T2": "calibration certificates and check",
    "T3": "air leakage test", "T4": "automatic control test", "T5": "small-load thermometric, Bowie-Dick",
    "T6": "full-load thermometric", "T7": "steam quality tests", "T8": "load dryness test",
    "T9": "door interlock test", "T10": "PQ with the real load", "T11": "sound level",
    "T12": "water and condensate samples"}
COVERS = {"T1": ["R1"], "T2": ["R2"], "T3": ["R3"], "T4": ["R6", "R12"], "T5": ["R4"],
          "T6": ["R5", "R6"], "T7": ["R7", "R8"], "T8": ["R9"], "T9": ["R10"],
          "T10": ["R5", "R6", "R9"], "T11": [], "T12": ["R13"]}
CHANGES = {"set-point 135.5 to 135.8 C": ["R5", "R6"], "new door gasket": ["R3", "R4", "R10"],
           "instrument set of 12 kg instead of 6 kg": ["R5", "R6", "R9"],
           "new membranes in the RO plant": ["R13"],
           "3 to 4 evacuations": ["R4", "R9"]}


# [start: basic]
def matrix(covers):
    return {r: [int(r in covers[t]) for t in TESTS] for r in REQUIREMENTS}


def gaps(covers):
    """Requirements that no test touches."""
    return [r for r, row in matrix(covers).items() if sum(row) == 0]


def orphans(covers):
    """Tests that answer to no requirement."""
    return [t for t in TESTS if not covers[t]]


def to_repeat(changed, covers):
    """Tests that support a requirement touched by the change."""
    return [t for t in TESTS if set(covers[t]) & set(changed)]
# [end: basic]


def main():
    out = ["requirements x tests"] + [f"  {r:4s}" + " ".join(map(str, row)) + f"  sum {sum(row)}"
                                      for r, row in matrix(COVERS).items()]
    done = len(REQUIREMENTS) - len(gaps(COVERS))
    out += [f"gaps: {gaps(COVERS)}", f"orphans: {orphans(COVERS)}",
            f"covered: {done} of {len(REQUIREMENTS)} = {done / len(REQUIREMENTS):.3f}"]
    out += [f"{c}: {to_repeat(r, COVERS)}" for c, r in CHANGES.items()]
    out += ["project values:"]
    for k in ("exposure_temperature", "exposure_time", "vacuum_pulses", "pulse_low_pressure",
              "pulse_high_pressure", "start_interval", "supply_dryness", "chamber_units",
              "chamber_material", "load_steel_per_unit", "load_steel_per_unit_high", "sterilizers_total"):
        out.append(f"  {k} = {read('design', k)}")
    out.append("  start_interval: first input; chapters 20, 32 and 40 use 14 min")
    for k in ("evacuations_per_cycle", "steam_pulses_per_cycle", "start_interval",
              "start_interval_cold_machine"):
        out.append(f"  revised: {k} = {read('revised_steam', k)}")
    small, picked = ("R5", "R6", "R10", "R11"), ("T6", "T4", "T9", "T11")
    out.append("small matrix " + " ".join(picked))
    out += [f"  {r:4s}" + " ".join(str(int(r in COVERS[t])) for t in picked)
            + f"  r {sum(r in COVERS[t] for t in picked)}" for r in small]
    out.append("  g   " + " ".join(str(sum(r in COVERS[t] for r in small)) for t in picked))
    out.append(f"  leak limit {constant('leak_test_limit_10min')} kPa; gas limit "
               f"{constant('steam_ncg_limit_ml_per_100ml')} mL/100 mL")
    write_output(__file__, "d_trace", out)


if __name__ == "__main__":
    main()
