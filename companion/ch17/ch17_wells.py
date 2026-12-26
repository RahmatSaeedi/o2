"""Chapter 17: 186 wells of the Kabul basin (BGR 2005, Appendix 10; sampled in 2004).

What one sample can and cannot say, the check of a sheet by charge and by conductivity,
and the recovery that each well would allow by its silica.
"""
import csv
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from bookdata import read, write_output                      # noqa: E402
from ch17_site import IONS, analysis                         # noqa: E402


def wells():
    with open(HERE / "ch17_kabul_wells_2004.csv", encoding="utf-8") as fh:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def quantile(values, p):
    """Linear interpolation between the sorted values."""
    v = sorted(values)
    x = p * (len(v) - 1)
    i = min(int(x), len(v) - 2)
    return v[i] + (x - i) * (v[i + 1] - v[i])


def solubility(t):
    """Amorphous silica, mg/L (Fournier, recalled; chapter 14)."""
    return 10 ** (4.52 - 731 / (t + 273.15))


def recovery_limit(silica, t, beta=1.1):
    return 1 - beta * silica / solubility(t)


def samples_needed(share, confidence):
    """Samples so that at least one lies in the worst `share` of the cases."""
    return math.ceil(math.log(1 - confidence) / math.log(1 - share))


def table():
    rows = wells()
    for r in rows:
        r.update(analysis(r, r["silica"], r["ph"]))
        r["measured"] = float(r["conductivity_field"])
        r["ratio"] = r["conductivity"] / r["measured"]
        r["recovery"] = recovery_limit(r["silica"], read("design", "raw_water_temperature_winter_kabul"))
    return rows


def lines():
    rows = table()
    out = [f"wells with a complete analysis: {len(rows)}", f"{'':22s}{'min':>9s}{'10 %':>9s}{'median':>9s}{'90 %':>9s}{'max':>10s}"]
    for k in list(IONS) + ["silica", "hardness", "tds", "measured", "charge_balance_error", "ratio", "recovery"]:
        v = [r[k] for r in rows]
        out.append(f"{k:22s}" + "".join(f"{quantile(v, p):9.3f}" for p in (0, .1, .5, .9)) + f"{max(v):10.3f}")
    n = len(rows)
    for y in (0.60, 0.65, 0.70):
        k = sum(r["recovery"] >= y for r in rows)
        out.append(f"recovery limit >= {y:.2f}: {k} wells, {100 * k / n:.1f} %")
    out.append("charge balance outside 5 %: " + str(sum(abs(r["charge_balance_error"]) > 5 for r in rows)))
    for r in rows:
        if not 0.7 < r["ratio"] < 1.3:
            out.append(f"well {r['nr']:.0f}: calculated {r['conductivity']:.0f}, measured {r['measured']:.0f} uS/cm, "
                       f"charge error {r['charge_balance_error']:.2f} %, tds {r['tds']:.0f}")
    out.append(f"samples for the worst tenth: 90 % {samples_needed(.1, .9)}, 95 % {samples_needed(.1, .95)}; "
               f"worst quarter 90 % {samples_needed(.25, .9)}")
    out.append(f"chance with 1, 4, 12 samples (tenth): {.1:.2f} {1 - .9 ** 4:.3f} {1 - .9 ** 12:.3f}")
    return out


if __name__ == "__main__":
    write_output(__file__, "ch17_wells", lines())
