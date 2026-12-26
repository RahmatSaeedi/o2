"""Record keeping for the project numbers, and two small tools everybody needs.

Every number enters through one of three doors, so its origin is never lost:
    b.assume(...)    chosen for teaching, with a one-line reason
    b.document(...)  read in a source that was opened
    b.compute(...)   calculated here, with the formula in words
"""
from __future__ import annotations

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

TODAY = "2026-12-25"
GAS_CONSTANT = 8.314462618        # J/(mol K), exact
GRAVITY = 9.80665                 # m/s2, by convention
ZERO_C = 273.15


class Book:
    """Dictionary of values (b["key"]) that also remembers unit, meaning, origin."""

    def __init__(self, site: str, scenario: str = "expected"):
        self.site, self.scenario, self.rows = site, scenario, {}

    def __getitem__(self, key):
        return self.rows[key]["value"]

    def _add(self, key, value, unit, note, formula, owner, tag, source):
        if key in self.rows:
            raise ValueError(f"{key} is defined twice")
        self.rows[key] = dict(value=value, unit=unit, note=note, tag=tag, source=source,
                              retrieved=TODAY, formula=formula, owner=owner)
        return value

    def assume(self, key, value, unit, note, reason, owner):
        """`value` may be a dict low/expected/high or a dict herat/kabul."""
        if isinstance(value, dict):
            value = value[self.scenario if "low" in value else self.site]
        return self._add(key, value, unit, note, "input: " + reason, owner, "assumed",
                         "teaching assumption: " + reason)

    def document(self, key, value, unit, note, source, owner):
        if isinstance(value, dict):
            value = value[self.site]
        return self._add(key, value, unit, note, "input: " + source, owner, "document", source)

    def compute(self, key, value, unit, note, formula, owner):
        return self._add(key, value, unit, note, formula, owner, "computed",
                         "companion/design: " + formula)


def tidy(value, digits=5):
    """Five significant digits; lists item by item; whole numbers stay whole."""
    if isinstance(value, (list, tuple)):
        return [tidy(v, digits) for v in value]
    if isinstance(value, (str, int)):
        return value
    if value == 0:
        return 0.0
    return round(float(value), digits - 1 - math.floor(math.log10(abs(value))))


def round_up(x, step):
    return round(math.ceil(x / step - 1e-9) * step, 6)


def bisect(f, lo, hi, n=80):
    """Root of an increasing function f between lo and hi."""
    if f(lo) > 0 or f(hi) < 0:
        raise ValueError("no root in the interval")
    for _ in range(n):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) < 0 else (lo, mid)
    return (lo + hi) / 2


def root(f, lo, hi, tolerance=1e-7):
    """Root of a smooth increasing function (false position, Illinois rule)."""
    flo, fhi = f(lo), f(hi)
    if flo > 0 or fhi < 0:
        raise ValueError("no root in the interval")
    side = 0
    for _ in range(100):
        x = (lo * fhi - hi * flo) / (fhi - flo)
        fx = f(x)
        if abs(fx) < tolerance or hi - lo < tolerance:
            return x
        if fx > 0:
            hi, fhi = x, fx
            flo = flo / 2 if side == 1 else flo
            side = 1
        else:
            lo, flo = x, fx
            fhi = fhi / 2 if side == -1 else fhi
            side = -1
    return x


def atmosphere_kpa(elevation):
    """Standard atmosphere (troposphere), kPa, elevation in m."""
    return 101.325 * (1 - 2.25577e-5 * elevation) ** 5.25588


def water_viscosity(t):
    """Pa s, liquid water, t in C (Vogel equation, recalled, 1 percent)."""
    return 2.414e-5 * 10 ** (247.8 / (t + ZERO_C - 140))


def friction_factor(re, roughness_ratio):
    """Darcy friction factor: laminar, or Swamee and Jain."""
    if re < 2300:
        return 64 / re
    return 0.25 / math.log10(roughness_ratio / 3.7 + 5.74 / re ** 0.9) ** 2


def pipe(flow_kg_h, density, viscosity, d, length, roughness=4.5e-5):
    """Velocity m/s, Reynolds number, Darcy factor, pressure drop kPa."""
    u = flow_kg_h / 3600 / density / (math.pi / 4 * d * d)
    re = density * u * d / viscosity
    f = friction_factor(re, roughness / d)
    return u, re, f, f * length / d * density * u * u / 2 / 1000
