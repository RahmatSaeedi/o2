"""Chapter 14: element-by-element projection of a staged array.

Solves, for every element in turn, the water flux, salt flux, polarisation, channel
pressure loss and the two balances of the chapter.

    python companion/ch14/ch14_projection.py
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
from bookdata import constant, publish  # noqa: E402
from ch14_balance import save  # noqa: E402

PHI = 0.95                          # osmotic coefficient NaCl, 0.94 to 0.97 here (Hamer and Wu)
M_NACL = 58.44
GAS = constant("gas_constant")
AREA = 37.0                         # m2, data sheet
GPM = 0.2271247                     # m3/h
PSI = 6.894757                      # kPa


def osmotic(c, T):
    """Osmotic pressure (kPa) of c mg/L salt counted as NaCl; T in Celsius."""
    return PHI * 2 * c / M_NACL * GAS * (T + 273.15) / 1000


def tcf(T):
    """Manufacturer's temperature factor of both permeabilities, 1 at 25 C."""
    return math.exp((2640 if T >= 25 else 3020) * (1 / 298 - 1 / (273 + T)))


def channel_loss(q):
    """Pressure loss (kPa) of one 8-inch element at mean flow q (m3/h)."""
    return 0.01 * (q / GPM) ** 1.7 * PSI


def from_data_sheet():
    """A_w (L/(m2 h kPa)) and B_s (L/(m2 h)) from the standard test of BW30-400."""
    qp, y, c, P, R = 40 / 24, .15, 2000., 225 * PSI, .995
    J = 1000 * qp / AREA
    qf = qp / y
    q = qf - qp / 2
    cp = (1 - R) * c
    cm = c * (1 + (1 - y * (1 - R)) / (1 - y)) / 2 * math.exp(.7 * y)
    ndp = P - channel_loss(q) / 2 - osmotic(cm - cp, 25)
    return dict(J=J, qf=qf, loss=channel_loss(q), cm=cm, dpi=osmotic(cm - cp, 25), ndp=ndp, A=J / ndp, B=J * cp / (cm - cp))


A25, B25 = (lambda d: (d["A"], d["B"]))(from_data_sheet())


def element(q, c, P, T, ff=1.0, sf=1.0, area=AREA, Pp=0.0):
    """One element: feed q (m3/h), c (mg/L), P (kPa gauge) -> dict of results.

    ff and sf multiply the water and the salt permeability (ageing)."""
    A, B = A25 * tcf(T) * ff, B25 * tcf(T) * sf

    def state(J):
        """Everything that follows from a guessed flux J (L/(m2 h))."""
        qp = J * area / 1000
        y, qc, cp = qp / q, q - qp, 0.0
        beta, dp = math.exp(.7 * y), channel_loss(q - qp / 2)
        for _ in range(5):
            cc = (q * c - qp * cp) / qc
            cm = beta * (c + cc) / 2
            cp = B * cm / (J + B)
        return qp, y, qc, cc, cp, beta, dp, cm

    def excess(J):
        *_, cp, _, dp, cm = state(J)
        return J - A * (P - dp / 2 - Pp - osmotic(cm - cp, T))

    J = root(excess, 1e-6, 950 * q / area)      # guessed flux = flux of the driving pressure
    qp, y, qc, cc, cp, beta, dp, cm = state(J)
    return dict(qf=q, cf=c, P=P, J=J, qp=qp, y=y, qc=qc, cc=cc, cp=cp, beta=beta, dp=dp, cm=cm,
                dpi=osmotic(cm - cp, T), ndp=P - dp / 2 - Pp - osmotic(cm - cp, T))


def array(Qf, cf, P, T, stages=((2, 6), (1, 6)), **kw):
    """Stages of (vessels, elements in series). Returns the elements of one vessel per stage."""
    out, q, c = [], Qf, cf
    for vessels, n in stages:
        qv, line = q / vessels, []
        for _ in range(n):
            e = element(qv, c, P, T, **kw)
            line.append(e)
            qv, c, P = e["qc"], e["cc"], e["P"] - e["dp"]
        out.append((vessels, line))
        q = qv * vessels
    return out


def totals(res):
    qp = sum(v * e["qp"] for v, ln in res for e in ln)
    salt = sum(v * e["qp"] * e["cp"] for v, ln in res for e in ln)
    v, ln = res[-1]
    return dict(qp=qp, cp=salt / qp, qc=v * ln[-1]["qc"], cc=ln[-1]["cc"], P_out=ln[-1]["P"] - ln[-1]["dp"])


def root(f, lo, hi, tol=1e-10):
    """Root of an increasing function between lo and hi (false position, Illinois rule)."""
    a, b, fa, fb, side = lo, hi, f(lo), f(hi), 0
    if fa * fb > 0:
        return lo if fa > 0 else hi
    x = lo
    for _ in range(80):
        old, x = x, (a * fb - b * fa) / (fb - fa)
        if abs(x - old) <= tol * abs(x):
            break
        fx = f(x)
        if fx * fb > 0:
            b, fb = x, fx
            fa *= .5 if side == 1 else 1
            side = 1
        else:
            a, fa = x, fx
            fb *= .5 if side == -1 else 1
            side = -1
    return x


def project(Qp, Y, cf, T, **kw):
    """Feed pressure that gives permeate Qp at recovery Y, and the element table."""
    Qf = Qp / Y
    P = root(lambda p: totals(array(Qf, cf, p, T, **kw))["qp"] - Qp, 100, 6000, 1e-9)
    return P, array(Qf, cf, P, T, **kw)


def flow_at(P, Y, cf, T, **kw):
    """Permeate (m3/h) and element table at a given feed pressure and recovery."""
    Qp = root(lambda q: totals(array(q / Y, cf, P, T, **kw))["qp"] * -1 + q, 1, 30, 1e-9)
    return Qp, array(Qp / Y, cf, P, T, **kw)


def published(ff, area=AREA):
    """The manual's example with this permeability factor: lead element fixed at 28.4 m3/d."""
    Qp = root(lambda q: project(q, .75, 2000, 25, ff=ff, area=area)[1][0][1][0]["qp"] * 24 - 28.4, 11, 20, 1e-6)
    return (Qp, *project(Qp, .75, 2000, 25, ff=ff, area=area))


def published_factor():
    return root(lambda f: 1590 - published(f)[1], .4, 1.2, 1e-5)


def lines(res):
    out = ["pos    qf    P(kPa)  J     y     beta  cc    cp   dpi    dp   ndp"]
    for s, (_, ln) in enumerate(res, 1):
        out += [f"{s}-{i} {e['qf']:6.2f} {e['P']:7.0f} {e['J']:5.1f} {e['y']:6.3f} {e['beta']:6.3f} {e['cc']:5.0f}"
                f" {e['cp']:5.1f} {e['dpi']:5.0f} {e['dp']:5.1f} {e['ndp']:5.0f}" for i, e in enumerate(ln, 1)]
    return out


def stage_rows(res):
    out = []
    for s, (v, ln) in enumerate(res, 1):
        qf, qc = v * ln[0]["qf"], v * ln[-1]["qc"]
        qp = qf - qc
        cp = sum(e["qp"] * e["cp"] for e in ln) / sum(e["qp"] for e in ln)
        dp = sum(e["dp"] for e in ln)
        out.append(f"stage {s}: feed {qf:.2f} at {ln[0]['cf']:.0f}; permeate {qp:.2f} at {cp:.1f}; conc {qc:.2f} at"
                   f" {ln[-1]['cc']:.0f}\n   Y {qp / qf:.3f}, mean flux {1000 * qp / (v * len(ln) * AREA):.1f},"
                   f" P in {ln[0]['P']:.0f}, loss {dp:.0f}")
    return [x for r in out for x in r.split("\n")]


def main():
    d = from_data_sheet()
    rows = ["standard test of the element", *[f"  {k} = {v:.5g}" for k, v in d.items()],
            f"A_w = {A25 * 1000:.2f} L/(m2 h MPa); B_s = {B25:.3f} L/(m2 h)",
            f"osmotic pressure of 1000 mg/L at 25 C: {osmotic(1000, 25):.1f} kPa; at 15 C: {osmotic(1000, 15):.1f} kPa",
            "TCF: " + ", ".join(f"{T} C {tcf(T):.3f}" for T in (5, 10, 15, 17, 20, 25, 30, 35)),
            f"channel loss coefficient: {channel_loss(1):.3f} kPa at 1 m3/h; at 8: {channel_loss(8):.1f}"]
    save(__file__, "data_sheet", rows)
    hand, cases = {}, {}
    for name, Y, T, ff, sf in (("cold75", .75, 15, 1, 1), ("warm75", .75, 25, 1, 1), ("cold85", .85, 15, 1, 1),
                               ("warm85", .85, 25, 1, 1), ("aged75", .75, 15, .85, 1), ("hot75", .75, 35, 1, 1),
                               ("oldhot75", .75, 35, .85, 1.5), ("aged85", .85, 15, .85, 1)):
        P, res = project(12, Y, 1000, T, ff=ff, sf=sf)
        t = totals(res)
        cases[name] = (P, res, t)
        save(__file__, name, [
            f"{name}: Qp 12, Y {Y}, T {T} C, feed 1000 mg/L, flow factor {ff}, salt factor {sf}", f"feed pressure {P:.0f} kPa gauge",
            *lines(res), *stage_rows(res),
            f"permeate {t['qp']:.3f} m3/h at {t['cp']:.1f} mg/L; concentrate {t['qc']:.3f} at {t['cc']:.0f}; out {t['P_out']:.0f} kPa",
            f"flux lead {res[0][1][0]['J']:.1f}, tail {res[-1][1][-1]['J']:.1f}, ratio {res[0][1][0]['J'] / res[-1][1][-1]['J']:.2f}",
            f"salt in {t['qp'] / Y * 1000:.0f} g/h, out {t['qp'] * t['cp'] + t['qc'] * t['cc']:.0f} g/h"])
        hand[name] = P
    # hand estimate for cold75 with averages
    P, res, t = cases["cold75"]
    loss = res[0][1][0]["P"] - t["P_out"]
    mean = -math.log(.25) / .75
    pol = math.exp(.7 * (1 - .25 ** (1 / 12)))
    J = 12000 / (18 * AREA)
    ndp = J / (A25 * tcf(15))
    est = ndp + osmotic(1000 * mean * pol, 15) + loss / 2
    # whole-array loss by hand: mean flow of each stage, 6 elements
    h1, h2 = 6 * channel_loss((8 + 4) / 2), 6 * channel_loss((8 + 4) / 2)
    est2 = ndp + osmotic(1000 * mean * pol, 15) + (h1 + h2) / 2
    save(__file__, "hand", [
        f"J {J:.2f}; NDP {ndp:.0f}; mean ratio {mean:.3f}; beta {pol:.4f}; pi {osmotic(1000 * mean * pol, 15):.0f}",
        f"losses by hand {h1:.0f} + {h2:.0f}; estimate {est2:.0f} kPa; program {P:.0f} kPa ({100 * (est2 / P - 1):+.1f} %)",
        f"with the losses of the program: {est:.0f}"])
    # the same estimate for the seller's 85 % at 25 C: every element recovers the same share
    y = 1 - .15 ** (1 / 12)
    q1, q2 = 12 / .85 / 2, 12 / .85 * .15 ** .5
    m1, m2 = q1 * (1 + .15 ** .5) / 2, q2 * (1 + .15 ** .5) / 2
    loss, w = 6 * (channel_loss(m1) + channel_loss(m2)), J / A25
    pi = osmotic(1000 * -math.log(.15) / .85 * math.exp(.7 * y), 25)
    P = cases["warm85"][0]
    rows85 = [f"85 %, 25 C: y {y:.4f}, vessel means {m1:.2f} {m2:.2f}, water {w:.0f}, pi {pi:.0f}, loss {loss:.0f};"
              f" estimate {w + pi + loss / 2:.0f}, program {P:.0f} ({100 * ((w + pi + loss / 2) / P - 1):+.1f} %)"]
    save(__file__, "hand85", rows85)
    # published example, manual figure 3.11: lead 28.4 m3/d, 2:1, 75 %, 2000 mg/L, 25 C
    rows = ["the manual's figure: lead 28.4, tail 12.5, mean 22 m3/d per element",
            "read from the figure: inlet about 230 psi = 1590 kPa, last element 175 psi = 1210"]
    for name, ff, area in (("permeability of today's data sheet", 1.0, 37.), ("fitted to the inlet pressure", published_factor(), 37.),
                           ("smaller element, 29.7 m2", 1.0, 29.7), ("smaller element, 29.7 m2", .85, 29.7)):
        Qp, P, res = published(ff, area)
        rows += [f"{name}: factor {ff:.3f}", f"  lead {res[0][1][0]['qp'] * 24:.1f}, tail {res[1][1][-1]['qp'] * 24:.1f},"
                 f" mean {Qp * 24 / 18:.1f} m3/d; inlet {P:.0f}, last element {res[1][1][-1]['P']:.0f} kPa",
                 "  recoveries: " + " ".join(f"{100 * e['y']:.1f}" for _, ln in res for e in ln)]
    save(__file__, "published", rows)
    data = os.path.join(HERE, "..", "..", "diagrams", "data")
    for name in ("cold75", "hot75"):
        with open(os.path.join(data, f"ch14-{name}.csv"), "w", newline="\n") as fh:
            fh.write("n,J,P,dpi,qf,cc\n")
            for n, e in enumerate((e for _, ln in cases[name][1] for e in ln), 1):
                fh.write(f"{n},{e['J']:.3f},{(e['P'] - e['dp'] / 2):.1f},{e['dpi']:.1f},{e['qf']:.3f},{e['cc']:.1f}\n")
    publish("ch14", {
        "element_water_permeability_25C": dict(value=round(A25 * 1000, 2), unit="L/(m2 h MPa)", note="A_w of the example 8-inch element from its standard test",
                                               tag="computed", source="companion/ch14/ch14_projection.py from the BW30-400 data sheet", retrieved="2026-12-25"),
        "element_salt_permeability_25C": dict(value=round(B25, 3), unit="L/(m2 h)", note="B_s of the example 8-inch element from its standard test",
                                              tag="computed", source="companion/ch14/ch14_projection.py from the BW30-400 data sheet", retrieved="2026-12-25")})


if __name__ == "__main__":
    main()
