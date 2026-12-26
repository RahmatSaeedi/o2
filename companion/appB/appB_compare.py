"""Appendix B: the printed values against the NIST WebBook (IAPWS-95, another equation).

    python companion/appB/appB_compare.py

appB_nist_*.csv were downloaded from the NIST WebBook (key nist_webbook_fluids) on 2026-12-25.
"""
from __future__ import annotations

import csv
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from appB_interp import LN, inverse_kelvin, worst  # noqa: E402
from appB_transport import saturated_transport  # noqa: E402
from bookdata import write_output  # noqa: E402
from steam import liquid, saturated, vapour  # noqa: E402


def rows(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as fh:
        return [{k: float(v) for k, v in r.items()} for r in csv.DictReader(fh)]


def differences():
    """{property: (largest difference, at t)}: per cent, but kJ/kg for h and kJ/(kg K) for s."""
    out = {}

    def note(name, ours, nist, t, relative=True):
        d = abs(100 * (ours / nist - 1)) if relative else abs(ours - nist)
        if d > out.get(name, (0, 0))[0]:
            out[name] = (d, t)

    for r in rows("appB_nist_saturated.csv"):
        t = r["t"]
        q = saturated(t=t)
        (_, cpl, mul, _, kl, _), (_, cpv, muv, _, kv, _) = saturated_transport(t)
        for n, x in (("p", q.p), ("vl", q.vf), ("vv", q.vg), ("cpl", cpl), ("cpv", cpv), ("mul", mul * 1e6),
                     ("muv", muv * 1e6), ("kl", kl), ("kv", kv)):
            note(n, x, r[n], t)
        for n, x in (("hl", q.hf), ("hv", q.hg), ("sl", q.sf), ("sv", q.sg)):
            note(n, x, r[n], t, False)
    for r in rows("appB_nist_400kPa.csv")[1:]:
        s = vapour(400, r["t"])
        note("v 400 kPa", s.v, r["v"], r["t"])
        note("h 400 kPa", s.h, r["h"], r["t"], False)
        note("s 400 kPa", s.s, r["s"], r["t"], False)
        note("cp 400 kPa", s.cp, r["cp"], r["t"])
    return out


LIQUID_ROWS = [5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 134, 150, 160, 170, 180, 200]


def viscosity_rows():
    """Largest interpolation error (%) of liquid viscosity between printed rows: straight, ln(mu)-1/T."""
    def mu(t):
        return saturated_transport(t)[0][2]
    return worst(mu, LIQUID_ROWS), worst(mu, LIQUID_ROWS, inverse_kelvin, **LN)


def main():
    a, b = viscosity_rows()
    units = {"h": "kJ/kg", "s": "kJ/(kg K)"}
    write_output(__file__, "f_nist", [
        f"saturated: {len(rows('appB_nist_saturated.csv'))} states, 0.03 to 205 C; superheated 400 kPa: "
        f"{len(rows('appB_nist_400kPa.csv')) - 1}"] + [
        f"{n:11s} largest difference {d:.5f} {units.get(n[0], '%')} at {t:.1f} C" for n, (d, t) in differences().items()] + [
        f"pressure on liquid at 20 C, 1500 kPa against saturation: v {100 * (liquid(1500, 20).v / saturated(t=20).vf - 1):.3f} %",
        f"liquid mu between rows: linear {a[0]:.2f} % at {a[1]:.0f} C; log {b[0]:.2f} % at {b[1]:.0f} C"])


if __name__ == "__main__":
    main()
