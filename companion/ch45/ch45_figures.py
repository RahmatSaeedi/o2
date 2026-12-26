"""Plot data of chapter 45: night cooling, silica and contact time, installed over required size."""
import math

import ch45_model  # puts companion/ on the path  # noqa: F401
from ch45_kabul import checks, recovery
from ch45_sensitivity import d, write_csv
from ch45_verify import morning


def main():
    g = morning()
    t0, te = d("room_temperature"), d("exposure_temperature")
    write_csv("ch45-night.csv", ["h", "t"], [(h / 4, t0 + (te - t0) * math.exp(-h / 4 / g["tau"])) for h in range(0, 57)])
    rows = []
    last = None
    for i in range(150, 401):
        si = i / 10
        y = recovery(si, 8.0)[1]
        c = d("carbon_volume_total") / 1000 / (d("first_pass_permeate_flow") / y) * 60
        if last is not None and c != last:
            rows.append((si, last))
        if c != last or i == 400:
            rows.append((si, c))
        last = c
    write_csv("ch45-silica.csv", ["si", "min"], rows)
    ratio = [(c / a, e / b) for a, b, c, e in checks().values()]
    write_csv("ch45-ratio.csv", ["i", "herat", "kabul"], [(i, a, b) for i, (a, b) in enumerate(ratio)])


if __name__ == "__main__":
    main()
