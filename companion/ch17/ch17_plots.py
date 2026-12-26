"""Chapter 17: data files of the figures (diagrams/data/ch17-*.csv)."""
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
from bookdata import ROOT, read                              # noqa: E402
from ch17_basis import design_units                          # noqa: E402
from ch17_site import pressure                               # noqa: E402
from ch17_wells import table                                 # noqa: E402


def save(name, head, rows):
    with open(pathlib.Path(ROOT) / "diagrams" / "data" / f"ch17-{name}.csv", "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "\n" + "\n".join(",".join(f"{x:.6g}" for x in r) for r in rows) + "\n")


def main():
    save("altitude", "h,p", [(h, pressure(h)) for h in range(0, 3001, 100)])
    t = table()
    save("sheet", "calc,meas", [(r["conductivity"], r["measured"]) for r in t if .7 < r["ratio"] < 1.3 and r["measured"] < 6000])
    save("sheet-odd", "calc,meas", [(r["conductivity"], r["measured"]) for r in t if not .7 < r["ratio"] < 1.3])
    y = sorted((r["recovery"] for r in t), reverse=True)
    save("wells", "share,y", [(100 * (i + 1) / len(y), v) for i, v in enumerate(y)])
    today = design_units() / read("design", "workload_growth_factor")
    save("growth", "year,low,mid,high", [(n, today * 1.01 ** n, today * 1.02 ** n, today * 1.03 ** n) for n in range(0, 21)])
    m = read("design", "first_pass_mtbf")
    save("proof", "day,conf", [(d, 100 * (1 - math.exp(-24 * d / m))) for d in range(0, 366, 5)])
    print(sum(r["measured"] >= 6000 for r in t), "wells beyond the axis; growth at 20:", round(today * 1.02 ** 20, 1))


if __name__ == "__main__":
    main()
