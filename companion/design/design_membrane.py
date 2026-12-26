"""Reverse osmosis, element by element, for one train (solution-diffusion model).

water flux  Jw = A TCF Fa (P - Pp - (beta pi_f - pi_p))            L/(m2 h), MPa
salt flux   cp = B TCF beta c_f / (Jw + B TCF)                     mg/L
polarisation beta = exp(0.7 Ye), Ye recovery of the element (rule of the makers, recalled)
"""
import math

from design_base import root

MINIMUM_CONCENTRATE = 0.70   # m3/h per 4-inch housing, recalled guide value


def temperature_factor(t, warm=2640.0, cold=3020.0):
    """Water permeability at t (C) over that at 25 C (recalled constants)."""
    return math.exp((warm if t >= 25 else cold) * (1 / 298.15 - 1 / (t + 273.15)))


def from_datasheet(area, flow_m3_d, rejection, pressure, salt, recovery, temperature=25.0):
    """A in L/(m2 h MPa) and B in L/(m2 h) from the maker's standard test (NaCl)."""
    j = flow_m3_d * 1000 / 24 / area
    pi = lambda c: 2 * 0.93 * 8.314462618 * (temperature + 273.15) * c / 58.44 / 1e6
    beta = math.exp(0.7 * recovery)
    mean = salt * -math.log(1 - recovery) / recovery
    cp = salt * (1 - rejection)
    a = j / (pressure - (beta * pi(mean) - pi(cp)))
    b = j * cp / (beta * mean - cp)
    return a, b


def train(feed, tds, pressure, t, array, per_housing, area, a, b, pi_per_mg, age_a, age_b, back):
    """March through the elements. Flows m3/h, pressure MPa gauge. Returns a dict."""
    tcf = temperature_factor(t)
    q, c, p, salt, perm, fluxes = feed, tds, pressure, 0.0, 0.0, []
    for housings in array:
        for _ in range(per_housing):
            qe = q / housings
            y, j = 0.1, 20.0
            for _ in range(9):
                mean = c * -math.log(1 - y) / y
                drop = 0.012 * (qe * (1 - y / 2)) ** 1.7            # MPa per element, recalled form
                beta = math.exp(0.7 * y)
                bb = b * tcf * age_b
                for _ in range(2):
                    cp = bb * beta * mean / (j + bb)
                    j = max(a * tcf * age_a * (p - drop / 2 - back - pi_per_mg * (beta * mean - cp)), 0.01)
                y = min(max(j * area / 1000 / qe, 1e-4), 0.6)
                j = y * qe * 1000 / area            # never more than 60 percent of the feed
            made = j * area / 1000 * housings
            perm, salt = perm + made, salt + made * cp
            c = (q * c - made * cp) / (q - made)
            q, p = q - made, p - drop
            fluxes.append(j)
    return dict(permeate=perm, tds=salt / perm, concentrate=q, concentrate_tds=c, drop=pressure - p,
                flux_first=fluxes[0], flux_last=fluxes[-1], per_last_housing=q / array[-1])


def operate(permeate, recovery, raw_tds, t, array, per_housing, area, a, b, pi, age_a, age_b, back):
    """Feed pressure for the wanted permeate and recovery, with concentrate recycle if needed."""
    fresh = permeate / recovery
    waste = fresh - permeate
    recycle = max(MINIMUM_CONCENTRATE * array[-1] - waste, 0.0)
    feed = fresh + recycle
    c = (fresh * raw_tds + recycle * raw_tds / (1 - recovery)) / feed      # first guess: no salt in permeate
    window = (back + 0.05, 3.0)
    for _ in range(20):
        run = lambda p: train(feed, c, p, t, array, per_housing, area, a, b, pi, age_a, age_b, back)
        p = root(lambda x: run(x)["permeate"] - permeate, *window)
        window = (p - 0.05, p + 0.05)
        r = run(p)
        new = (fresh * raw_tds + recycle * r["concentrate_tds"]) / feed
        if abs(new - c) < 1e-6 * raw_tds:
            break
        c = new
    r.update(pressure=p, recycle=recycle, feed=feed, fresh=fresh, waste=waste, feed_tds=c)
    return r
