"""Chapter 18, design studio: a small invented hospital where the answer is not that of Herat."""
from __future__ import annotations

import math

from ch18_architecture import YEAR, group_off, off

DATA = dict(steam=120.0, heat=0.70, line_loss=30.0, hot=16.0, length=120.0, el=0.12, fuel=0.07, eta_e=0.95,
            eta_b=0.80, demand=0.5, usable=0.85, tank=3.0, share=0.05, ro_up=2000.0, ro_rep=36.0, pre_up=4000.0,
            pre_rep=10.0, train=28000.0, line=18000.0)


def break_even(x=DATA):
    ratio = x["el"] * x["eta_b"] / (x["fuel"] * x["eta_e"]) - 1
    return ratio * x["steam"] * x["heat"] / (x["line_loss"] / 1000 * x["hot"])


def steam_costs(x=DATA):
    loss = x["line_loss"] / 1000 * x["hot"] * x["length"] / (x["steam"] * x["heat"])
    return x["heat"] / x["eta_e"] * x["el"], x["heat"] / x["eta_b"] * (1 + loss) * x["fuel"], loss


def reserve(x=DATA):
    return x["tank"] * x["usable"] / x["demand"]


def hours(trains=1, lines=1, x=DATA):
    tb = reserve(x)
    ro = YEAR * group_off(1, trains, off(x["ro_up"], x["ro_rep"]), x["share"], x["ro_rep"], tb)
    pre = YEAR * group_off(1, lines, off(x["pre_up"], x["pre_rep"]), x["share"], x["pre_rep"], tb)
    return ro, pre, ro + pre
