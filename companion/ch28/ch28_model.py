"""Chapter 28: one reverse-osmosis train, element by element.

Units: pressure MPa (gauge), flux L/(m2 h), flow m3/h, concentration mg/L, temperature C.
Written for this chapter; it shares the equations, not the code, with companion/design.
"""
from __future__ import annotations

import functools
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import constant, read  # noqa: E402

R = constant("gas_constant")
NACL = constant("molar_mass_sodium_chloride")
WARM, COLD = constant("filmtec_tcf_above_25c"), constant("filmtec_tcf_below_25c")
LEAST = 0.70          # m3/h, least concentrate flow of a 4-inch element (maker's guide)
LOSS = 0.012          # MPa at 1 m3/h, pressure loss of one 4-inch element (assumed)


@functools.lru_cache(None)
def D(key):
    return read("design", key)


AREA = D("membrane_element_area")


def root(f, x, dx, lo, hi, tol=1e-10):
    """Secant search from x, kept between lo and hi (a root outside gives that end)."""
    y, x1 = f(x), x + dx
    for _ in range(40):
        y1 = f(x1)
        if y1 == y:
            break
        new = min(max(x1 - y1 * (x1 - x) / (y1 - y), lo), hi)
        x, y, x1 = x1, y1, new
        if abs(x1 - x) < tol:
            break
    return x1


def tcf(t):
    """Water permeability at t over that at 25 C (maker's constants)."""
    return math.exp((WARM if t >= 25 else COLD) * (1 / 298.15 - 1 / (t + 273.15)))


def beta(y):
    """Concentration polarisation factor of an element with recovery y."""
    return math.exp(0.7 * y)


def mean_ratio(y):
    """Mean concentration along the channel over the feed concentration."""
    return -math.log(1 - y) / y


def osmotic_nacl(c, t=25.0, phi=0.93):
    return 2 * phi * R * (t + 273.15) * c / NACL / 1e6


def data_sheet(flow=None, rejection=None, pressure=1.55, salt=2000.0, y=0.15):
    """A_w and B_s from the maker's test; every step returned."""
    flow = flow or D("membrane_test_flow")
    rejection = rejection or D("membrane_test_rejection")
    j = flow * 1000 / 24 / AREA
    wall = beta(y) * mean_ratio(y) * salt
    cp = (1 - rejection) * salt
    dpi = osmotic_nacl(wall) - osmotic_nacl(cp)
    ndp = pressure - dpi
    return dict(J=j, wall=wall, cp=cp, dpi=dpi, ndp=ndp, A=j / ndp, B=j * cp / (wall - cp))


SHEET = data_sheet()


# [start: element]
def element(q, c, p, a, b, pi, back):
    """One element: feed q, c, p; a and b already at temperature and age."""
    def state(j):
        y = j * AREA / 1000 / q
        wall = beta(y) * mean_ratio(y) * c              # salt at the membrane
        cp = b * wall / (j + b)                         # salt that passes
        drop = LOSS * (q * (1 - y / 2)) ** 1.7          # loss of the feed channel
        return y, wall, cp, drop, a * (p - drop / 2 - back - pi * (wall - cp))
    j = root(lambda j: j - state(j)[4], min(20.0, 300 * q / AREA), 0.1, 1e-3, 600 * q / AREA)
    y, wall, cp, drop, _ = state(j)
    qp = j * AREA / 1000
    return dict(q=q, c=c, p=p, j=j, y=y, beta=beta(y), wall=wall, cp=cp, drop=drop,
                qp=qp, qc=q - qp, cc=(q * c - qp * cp) / (q - qp))
# [end: element]


def train(q, c, p, t, array=(2, 1), each=3, age_a=None, age_b=None, pi=None, back=0.05, tcf_b=None):
    """March through the housings: list of (number of parallel housings, element)."""
    a = SHEET["A"] * tcf(t) * (D("membrane_water_ageing") if age_a is None else age_a)
    b = SHEET["B"] * (tcf_b or tcf)(t) * (D("membrane_salt_ageing") if age_b is None else age_b)
    pi = pi or D("softened_osmotic_pressure") / D("softened_tds")
    out = []
    for housings in array:
        qh = q / housings
        for _ in range(each):
            e = element(qh, c, p, a, b, pi, back)
            out.append((housings, e))
            qh, c, p = e["qc"], e["cc"], p - e["drop"]
        q = qh * housings
    return out


def totals(run):
    qp = sum(h * e["qp"] for h, e in run)
    last_h, last = run[-1]
    return dict(qp=qp, cp=sum(h * e["qp"] * e["cp"] for h, e in run) / qp, qc=last_h * last["qc"], cc=last["cc"],
                drop=run[0][1]["p"] - last["p"] + last["drop"], first=run[0][1]["j"], last=last["j"],
                least=min(e["qc"] for _, e in run), ymax=max(e["y"] for _, e in run),
                qmax=max(e["qp"] for _, e in run) * 24)


# [start: operate]
def operate(qp, recovery, c_fresh, t, recycle=None, **kw):
    """Feed pressure that gives the permeate qp at the recovery wanted."""
    fresh = qp / recovery
    waste = fresh - qp
    if recycle is None:                                 # keep the last housing above its least flow
        recycle = max(LEAST * kw.get("array", (2, 1))[-1] - waste, 0.0)
    q, c, p = fresh + recycle, c_fresh, 1.0
    for _ in range(60):
        p = root(lambda x: totals(train(q, c, x, t, **kw))["qp"] - qp, p, 0.01, 0.12, 4.5, 1e-8)
        run = train(q, c, p, t, **kw)
        new = (fresh * c_fresh + recycle * totals(run)["cc"]) / q       # salt balance at the pump
        if abs(new - c) < 1e-5:
            break
        c = new
    if not 0.121 < p < 4.49:
        raise ValueError("no pressure gives this permeate")
    return dict(p=p, q=q, c=c, fresh=fresh, waste=waste, recycle=recycle, run=run, **totals(run))
# [end: operate]


def fine(q, c, p, t, array=(2, 1), each=3, slices=200):
    """Second route: the balances as differential equations along the channel.

    The flux follows the local salt and pressure; beta is taken from the recovery
    that the element would have at the local flux. Returns totals only.
    """
    a = SHEET["A"] * tcf(t) * D("membrane_water_ageing")
    b = SHEET["B"] * tcf(t) * D("membrane_salt_ageing")
    pi = D("softened_osmotic_pressure") / D("softened_tds")
    made = salt = 0.0
    for housings in array:
        qh = q / housings
        for _ in range(each):
            j, q0 = 20.0, qh
            for _ in range(slices):
                for _ in range(4):
                    wall = beta(j * AREA / 1000 / q0) * c
                    cp = b * wall / (j + b)
                    j = a * (p - 0.05 - pi * (wall - cp))
                d = j * AREA / 1000 / slices
                p -= LOSS * qh ** 1.7 / slices
                c = (qh * c - d * cp) / (qh - d)
                qh -= d
                made, salt = made + housings * d, salt + housings * d * cp
        q = qh * housings
    return dict(qp=made, cp=salt / made, cc=c, qc=q)
