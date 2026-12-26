"""Chapter 17: the same RO train in cold and warm feed water; two sizes, two worst days.

Uses the element-by-element model of companion/design with the values of the project.
"""
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
for folder in ("design", "", "ch17"):
    sys.path.insert(0, str(HERE.parent / folder))
from bookdata import ROOT, read, write_output                # noqa: E402
from design_membrane import operate                          # noqa: E402


def d(key):
    return read("design", key)


def fresh_feed():
    """Salinity of softened water mixed with the returned concentrate of the second pass, mg/L."""
    a, b = d("softened_water_to_ro_design_day"), d("second_pass_concentrate_design_day")
    return (a * d("softened_tds") + b * d("second_pass_concentrate_tds")) / (a + b)


def state(t, age_a=None, age_b=None):
    return operate(d("first_pass_permeate_flow"), d("first_pass_recovery"), fresh_feed(), t, d("first_pass_array"),
                   d("elements_per_housing"), d("membrane_element_area"), d("membrane_water_permeability"),
                   d("membrane_salt_permeability"), d("softened_osmotic_pressure") / d("softened_tds"),
                   age_a or d("membrane_water_ageing"), age_b or d("membrane_salt_ageing"), 0.05)       # 0.05 MPa behind the membrane, as in design_water


def main():
    out = [f"fresh feed {fresh_feed():.1f} mg/L"]
    csv = ["T,p,c,pnew,cnew"]
    for t in range(6, 31, 2):
        old, new = state(t), state(t, 1.0, 1.0)
        csv.append(f"{t},{old['pressure']:.4f},{old['tds']:.3f},{new['pressure']:.4f},{new['tds']:.3f}")
        out.append(f"{t:3d} C aged {old['pressure']:.3f} MPa {old['tds']:.2f} mg/L; new {new['pressure']:.3f} {new['tds']:.2f}")
    with open(pathlib.Path(ROOT) / "diagrams" / "data" / "ch17-cases.csv", "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(csv) + "\n")
    write_output(__file__, "ch17_cases", out)


if __name__ == "__main__":
    main()
