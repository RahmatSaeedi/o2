"""Chapter 25: the design day in half minutes, the generator pressure behind it, and what is left before the farthest valve.

Every steam admission starts and ends on a half minute, so this clock is exact; the design tables use whole
minutes. The generator follows the energy balance of chapter 23, M dh_f/dt = Q - m q, written again here:
hot water at saturation, constant content, heater proportional over the last 20 kPa below 800 kPa.
"""
from __future__ import annotations

from ch25_steam_line import INSIDE, flux, outlet, pipe_state
from bookdata import read
from steam import saturated

D = lambda key: read("design", key)
STEP = 0.5                              # min
BAND = 20.0                             # kPa in which the heater goes from zero to full power, assumed (chapter 23)
_P = [500 + 2 * i for i in range(201)]
_H = [saturated(p=p).hf for p in _P]


def day_flow(starts=None):
    """Steam to all sterilizers (kg/h) in every half minute of the design day, without line losses."""
    pulses, wait = D("steam_pulse_masses"), int(D("evacuation_time") / STEP)
    one = [0.0] * int(D("loading_time") / STEP)
    for m in pulses:
        one += [0.0] * wait + [m / D("pulse_time") * 60] * int(D("pulse_time") / STEP)
    one += [D("steam_heating_mass") / D("heating_time") * 60] * int(D("heating_time") / STEP)
    first = int(D("sterilizer_day_start") * 60 / STEP)
    q = [0.0] * first + [D("sterilizers_duty") * D("jacket_steam_flow")] * (2880 - first)
    for s in starts or D("schedule_start_minutes"):
        for i, x in enumerate(one):
            k = int(s / STEP) + i
            if k < 2880:
                q[k] += x
    return q


def _pressure(h):
    i = min(range(len(_H) - 1), key=lambda j: abs((_H[j] + _H[j + 1]) / 2 - h))
    return _P[i] + 2 * (h - _H[i]) / (_H[i + 1] - _H[i])


def generator_pressure(flow, on_line, dt=6.0):
    """Pressure (kPa) at the end of every half minute with `on_line` generators sharing the flow."""
    line, q_kg = D("steam_line_condensate"), D("generator_heat_per_kg")
    top, water = D("generator_heat_input"), D("generator_water_content")
    h, p, out = saturated(p=800).hf, 800.0, []
    for m in flow:
        for _ in range(int(STEP * 60 / dt)):
            power = top * min(1.0, max(0.0, (800 - p) / BAND))
            h += dt * (power - (m + line) / 3600 * q_kg / on_line) / water
            p = _pressure(h) if h < _H[-1] else 800.0 + (h - _H[-1]) * 4.0
        out.append(p)
    return out


def worst_pulse(on_line):
    """(flow, generator pressure at its end) for the overlap half minute and for the end of the worst pulse."""
    q = day_flow()
    p = generator_pressure(q, on_line)
    big, one = max(q), D("steam_main_flow")
    overlap = min((p[i], q[i]) for i in range(2880) if q[i] > one + 1)
    end = min((p[i], q[i]) for i in range(2880) if abs(q[i] - one) < 0.5)
    assert abs(overlap[1] - big) < 1
    return (overlap[1], overlap[0]), (end[1], end[0])


def pulse_alone(on_line, gap=14.5):
    """The same end-of-pulse pair when no heating overlaps a pulse (starts `gap` minutes apart)."""
    q = day_flow([600 + gap * i for i in range(12)])
    p = generator_pressure(q, on_line)
    assert max(q) < D("steam_main_flow") + 1
    return min((p[i], q[i]) for i in range(2880) if q[i] > 140)


def before_valve(flow, main, branch, p, one=None, rough_factor=1.0, extra_k=0.0):
    """End of the main and pressure before the farthest valve. `branch` = its nominal size.

    rough_factor multiplies the friction (through the length); extra_k adds fittings to the branch.
    """
    one = D("steam_branch_flow") if one is None else one
    p2 = outlet(flow, INSIDE[main] / 1000, D("steam_main_length") * rough_factor, p)
    if not p2:
        return None, None
    d = INSIDE[branch] / 1000
    f = pipe_state(one, d, p2)[2]
    return p2, outlet(one, d, D("steam_branch_length") * rough_factor + extra_k * d / f, p2)


def end_velocity(flow, main, p):
    p2 = outlet(flow, INSIDE[main] / 1000, D("steam_main_length"), p)
    return flux(flow, INSIDE[main] / 1000) * saturated(p=p2).vg
