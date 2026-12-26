"""Chapter 8, lessons on control: the test vessel under on-off, P, PI and PID control.

The program solves the heat balance of the vessel, the lag of the heater element and the
lag of the sensor step by step; the controller sees only the reading, once a second.

    python companion/ch08/ch08_loop.py
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import write_output  # noqa: E402
from steam import liquid, p_sat, saturated, t_sat  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
# teaching values of the test vessel
WATER, STEEL, CP_STEEL = 10.0, 20.0, 0.5          # kg, kg, kJ/(kg K)
QMAX, UA, T_ROOM = 6.0, 0.015, 25.0               # kW, kW/K, C
STEAM = 2.0                                       # kg/h, steam taken when the valve is open
LAG_HEATER, LAG_SENSOR = 20.0, 20.0               # s
SET = 134.0
C = round(WATER * liquid(p_sat(SET), SET).cp + STEEL * CP_STEEL, 1)      # kJ/K
LOAD = round(STEAM * saturated(t=SET).hfg / 3600, 2)                     # kW
HYST = 0.2                                        # half-width of the on-off band, C


class OnOff:
    def __init__(self, setpoint, half=HYST):
        self.sp, self.half, self.w = setpoint, half, 0.0

    def __call__(self, reading, dt):
        if reading > self.sp + self.half:
            self.w = 0.0
        elif reading < self.sp - self.half:
            self.w = 1.0
        return self.w


# [start: pid]
class PID:
    """w = bias + Kc*e + sum - Kc*td*slope of the reading, within 0 and 1."""

    def __init__(self, setpoint, kc, ti=math.inf, td=0.0, bias=0.0, windup=False):
        self.sp, self.kc, self.ti, self.td = setpoint, kc, ti, td
        self.total, self.windup, self.old, self.slope = bias, windup, None, 0.0

    def __call__(self, reading, dt):
        e = self.sp - reading
        if self.td and self.old is not None:
            share = dt / (self.td / 10 + dt)                 # filter of the slope
            self.slope += share * ((reading - self.old) / dt - self.slope)
        self.old = reading
        step = self.kc * e * dt / self.ti
        w = self.kc * e + self.total + step - self.kc * self.td * self.slope
        if self.windup or 0 < w < 1 or (w >= 1) != (step > 0):
            self.total += step                               # else: hold the sum
        return min(1.0, max(0.0, w))
# [end: pid]


def run(control, seconds, load, start=SET, noise=0.0, dt=0.1, seed=1, steady=None, heater=True, lag=LAG_SENSOR):
    """Return rows (time, true, reading, w). load(t) in kW. steady = heater power at t=0, kW."""
    rng = random.Random(seed)
    t_true = t_read = start
    q = UA * (start - T_ROOM) if steady is None else steady
    w, rows, each = q / QMAX, [], round(1 / dt)
    for i in range(int(seconds / dt) + 1):
        now = i * dt
        if i % each == 0:
            seen = t_read + (rng.gauss(0, noise) if noise else 0)
            if control is not None:
                w = control(seen, 1.0)
            rows.append((now, t_true, seen, w))
        d_true = (q - UA * (t_true - T_ROOM) - load(now)) / C
        d_read = (t_true - t_read) / lag
        q += (w * QMAX * heater - q) / LAG_HEATER * dt
        t_true += d_true * dt
        t_read += d_read * dt
    return rows


def rates():
    """Rising and falling rates (C/s): heater on or off, steam valve open or closed."""
    loss = UA * (SET - T_ROOM)
    return {"up_open": (QMAX - loss - LOAD) / C, "up_shut": (QMAX - loss) / C,
            "down_open": (loss + LOAD) / C, "down_shut": loss / C}


def simc():
    """PI and PID settings from the slope k' and the lags (rules of skogestad_simc)."""
    k = QMAX / C
    theta = LAG_SENSOR / 2 + LAG_HEATER
    kc = 1 / (k * 2 * theta)
    th2, t2 = LAG_SENSOR / 2, LAG_HEATER + LAG_SENSOR / 2
    kc2, ti2 = 1 / (k * 2 * th2), 8 * th2
    f = 1 + t2 / ti2                              # series form -> parallel form
    return {"k": k, "theta": theta, "kc": kc, "ti": 8 * theta,
            "kc2": kc2 * f, "ti2": ti2 + t2, "td2": t2 / f, "kc2_series": kc2, "ti2_series": ti2, "t2": t2}


def step(t):
    """Steam valve opens at 60 s and shuts at 1860 s."""
    return LOAD if 60 <= t < 1860 else 0.0


def excursions(rows, after=60):
    v = [r[1] - SET for r in rows if r[0] >= after]
    return -min(v), max(v)


class WithForward:
    """A PI controller plus the known steam load: extra power while the valve is open."""

    def __init__(self, inner, known=1.0, valve=step):
        self.inner, self.extra, self.now, self.valve = inner, known * LOAD / QMAX, 0.0, valve

    def __call__(self, reading, dt):
        w = self.inner(reading, dt) + (self.extra if self.valve(self.now) else 0.0)
        self.now += dt
        return min(1.0, w)


def controllers():
    s, b = simc(), UA * (SET - T_ROOM) / QMAX
    return {"on-off": OnOff(SET), "P": PID(SET, s["kc"], bias=b), "PI": PID(SET, s["kc"], s["ti"], bias=b),
            "PID": PID(SET, s["kc2"], s["ti2"], s["td2"], bias=b)}


class RawPID(PID):
    """The same controller without the filter of the slope."""

    def __call__(self, reading, dt):
        old = self.old
        self.old = None                                      # the inner filter sees no old value
        if old is not None:
            self.slope = (reading - old) / dt
        w = super().__call__(reading, dt)
        self.old = reading
        return w


def spread(control):
    """Standard deviation of w at rest when the reading has a noise of 0.05 C."""
    w = [r[3] for r in run(control, 1500, lambda t: 0.0, noise=0.05) if r[0] > 300]
    m = sum(w) / len(w)
    return math.sqrt(sum((x - m) ** 2 for x in w) / len(w))


def save(name, head, rows):
    with open(os.path.join(DATA, name), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "\n")
        fh.writelines(",".join(f"{x:.4g}" if abs(x) < 1 else f"{x:.3f}" for x in r) + "\n" for r in rows)


def pulse(start, long):
    """Steam valve open from start for `long` seconds."""
    return lambda t: LOAD if start <= t < start + long else 0.0


def onoff_worst(lag=LAG_SENSOR):
    """Largest dip and rise when the valve moves at the worst moment of the swing (open about 30 min)."""
    dip = rise = 0.0
    for start in range(1200, 1400, 10):
        for long in range(1700, 1801, 20):
            d, u = excursions(run(OnOff(SET), start + long + 400, pulse(start, long), dt=0.2, lag=lag), start)
            dip, rise = max(dip, d), max(rise, u)
    return dip, rise


def forward_worst():
    """PI with a load assumed 30 % wrong: the valve shuts again before the temperature has settled."""
    worst = (0.0, 0.0, 0)
    for known in (0.7, 1.3):
        for long in range(20, 401, 20):
            v = pulse(60, long)
            d, u = excursions(run(WithForward(controllers()["PI"], known, v), 1500, v, dt=0.2))
            worst = (max(worst[0], d), max(worst[1], u), long if u > worst[1] else worst[2])
    return worst


def onoff_cycle(load, lag=LAG_SENSOR):
    rows = [r for r in run(OnOff(SET), 6000, lambda t: load, lag=lag) if r[0] > 2400]
    ups = [a[0] for a, b in zip(rows, rows[1:]) if a[3] < b[3]]
    v, m = [r[1] - SET for r in rows], [r[2] - SET for r in rows]
    return -min(v), max(v), (ups[-1] - ups[0]) / (len(ups) - 1), max(m) - min(m)


def keep(name, lines):
    write_output(__file__, name, [p for s in lines for p in textwrap.wrap(s, 78, subsequent_indent="    ")])


def main() -> None:
    r, s = rates(), simc()
    loss = UA * (SET - T_ROOM)
    th = s["theta"]
    out = [f"C = {C} kJ/K, loss {loss:.3f} kW, steam {LOAD:.2f} kW, time constant C/UA {C / UA:.0f} s"]
    out += [f"rate {n}: {v:.4f} C/s" for n, v in r.items()]
    out += [f"estimate, delay {th:.0f} s: dip {HYST + r['down_open'] * th:.2f}, rise {HYST + r['up_shut'] * th:.2f} C"]
    hold = {}
    for name, load in (("valve shut", 0.0), ("valve open", LOAD)):
        d, u, per, seen = hold[name] = onoff_cycle(load)
        k = "shut" if load == 0 else "open"
        up, dn = r["up_" + k], r["down_" + k]
        est = (2 * HYST + (up + dn) * th) * (1 / up + 1 / dn)
        out += [f"program, {name}: dip {d:.2f}, rise {u:.2f} C, period {per:.0f} s (estimate {est:.0f} s),"
                f" reading swings {seen:.2f}, true {d + u:.2f} C"]
    worst = hold["on-off"] = onoff_worst()
    out += [f"valve moves at the worst moment: dip {worst[0]:.2f}, rise {worst[1]:.2f} C"]
    d5, u5 = onoff_cycle(LOAD, 5.0)[0], onoff_cycle(0.0, 5.0)[1]
    w5 = onoff_worst(5.0)
    out += [f"sensor lag 5 s: steady swing dip {d5:.2f}, rise {u5:.2f};"
            f" valve at the worst moment dip {w5[0]:.2f}, rise {w5[1]:.2f} C"]
    out += [f"water taken in 30 min: {STEAM / 2:.1f} kg, C falls by {100 * STEAM / 2 * 4.27 / C:.0f} %"]
    keep("f_onoff", out)
    save("ch08-onoff.csv", "t,true,read,w", [(a - 2400, b, c, d) for a, b, c, d in
         run(OnOff(SET), 3000, lambda t: LOAD) if a >= 2400 and a % 4 == 0])

    k = s["k"]
    out = [f"k' = {k:.4f} C/s, theta = {th:.0f} s, Kc = {s['kc']:.4f} 1/C, tau_I = {s['ti']:.0f} s",
           f"limit gain pi/(2 k' theta) = {math.pi / 2 / k / th:.4f} 1/C, period 4 theta = {4 * th:.0f} s",
           f"P alone: rest error {LOAD / (s['kc'] * QMAX + UA):.2f} C;  bound without loss {LOAD / QMAX / s['kc']:.2f} C",
           f"PID, series: Kc {s['kc2_series']:.4f}, tau_I {s['ti2_series']:.0f}, tau_D {s['t2']:.0f};"
           f" parallel: {s['kc2']:.4f} {s['ti2']:.0f} {s['td2']:.1f}"]
    traces = {}
    for name in ("P", "PI", "PID"):
        rows = run(controllers()[name], 3600, step)
        d, u = excursions(rows)
        traces[name] = rows
        hold[name] = (d, u)
        out += [f"{name:4s} dip {d:.2f}, rise {u:.2f} C; at 1800 s error {SET - rows[1800][1]:.2f} C;"
                f" noise 0.05 C gives w +-{100 * spread(controllers()[name]):.1f} %"]
    save("ch08-loops.csv", "t,p,pi,pid", [(a[0], a[1], b[1], c[1]) for a, b, c in
         zip(traces["P"], traces["PI"], traces["PID"]) if a[0] <= 1200 and a[0] % 5 == 0])
    for known in (1.0, 0.7, 1.3):
        rows = run(WithForward(controllers()["PI"], known), 3600, step)
        d, u = excursions(rows)
        out += [f"PI + known load x {known}: dip {d:.2f}, rise {u:.2f} C"]
        if known == 1:
            forward = rows
            out += [f"  estimate from heater lag alone: {LOAD * LAG_HEATER / C:.2f} C"]
        else:
            hold["PI + load"] = tuple(max(x, y) for x, y in zip((d, u), hold.get("PI + load", (0, 0))))
    d, u, long = forward_worst()
    out += [f"PI + load, valve shuts early: dip {d:.2f}, rise {u:.2f} C (open {long} s)"]
    b = UA * (SET - T_ROOM) / QMAX
    out += [f"PID limit gain with delay 10 s: {math.pi / 2 / k / 10:.2f} 1/C; slope not filtered:"
            f" w +-{100 * spread(RawPID(SET, s['kc2'], s['ti2'], s['td2'], bias=b)):.0f} %",
            f"  linear estimate, not filtered: {100 * s['kc2'] * s['td2'] * math.sqrt(2) * .05:.0f} %"]
    save("ch08-forward.csv", "t,ff", [(a[0], a[1]) for a in forward if a[0] <= 1200 and a[0] % 5 == 0])
    for name, wind in (("sum held", False), ("sum runs on", True)):
        c = PID(SET, s["kc"], s["ti"], windup=wind)
        rows = run(c, 3600, lambda t: 0.0, start=100.0, steady=0.0)
        out += [f"start from 100 C, {name}: highest {max(x[1] for x in rows):.2f} C"]
        save(f"ch08-start-{'wind' if wind else 'held'}.csv", "t,true", [(x[0], x[1]) for x in rows if x[0] % 10 == 0 and x[0] <= 2400])
    keep("g_pid", out)

    # last lesson: set-point for true temperature between 134 and 137 C
    from ch08_measure import CALIBRATED, NEW_B, combined
    low, high, out = 134.0, 137.0, []
    od, ou = hold["on-off"]
    for a, parts in (("calibrated", CALIBRATED), ("class B, two wires", NEW_B)):
        u2 = 2 * combined(parts)[1]
        for b, (d, u) in (("on-off", (od, ou)), ("P", hold["P"]), ("PI", hold["PI"]), ("PID", hold["PID"]),
                          ("PI + load", hold["PI + load"])):
            sp = low + u2 + d
            out += [f"{a:18s} {b:9s} 2u {u2:.2f} dip {d:.2f} rise {u:.2f}: lowest set-point {sp:.2f},"
                    f" highest {high - u2 - u:.2f} C", f"      width needed {2 * u2 + d + u:.2f} of {high - low:.1f} C"
                    f" -> {'fits' if sp + u + u2 <= high else 'does not fit'}"]
    top = 135.5
    d, u = hold["PI + load"]
    bare = 2 * combined([p for p in CALIBRATED if not p[0].startswith("place")])[1]
    out += [f"place added directly: 2u without it {bare:.2f}; set-point {low + bare + .3 + d:.2f}"
            f" to {high - bare - .3 - u:.2f} C",
            f"  and rise {forward_worst()[1]:.2f} C: highest {high - bare - .3 - forward_worst()[1]:.2f} C;"
            f" margin at {top}: {(top - d - low) / combined(CALIBRATED)[1]:.1f} u"]
    slow = run(lambda x, dt: 1.0, 120, lambda t: 0.0, start=top, dt=0.02)
    out += [f"heater fails on from rest: reading 136.5 C after {next(x[0] for x in slow if x[2] >= 136.5):.0f} s,"
            f" true t_sat(340) after {next(x[0] for x in slow if x[1] >= t_sat(340)):.0f} s",
            f"relief valve 400 kPa absolute = {400 - 101.3:.0f} kPa gauge at 101.3, {400 - 90:.0f} at 90 kPa"]
    r_up = r["up_shut"]
    out += [f"pressure at 134, 135.5, 137, 138, 143.6 C: " + " ".join(f"{p_sat(x):.0f}" for x in (134, 135.5, 137, 138, 143.6)),
            f"t_sat(330) = {t_sat(330):.2f}, t_sat(340) = {t_sat(340):.2f}, t_sat(400) = {t_sat(400):.2f} C",
            f"stuck heater from {top} C: {r_up:.4f} C/s; to t_sat(340) {(t_sat(340) - top) / r_up:.0f} s,"
            f" from there to t_sat(400) {(t_sat(400) - t_sat(340)) / r_up:.0f} s"]
    # stuck heater: when does the reading reach the alarm limit?
    lag = r_up * LAG_SENSOR
    t = next(i / 10 for i in range(3000) if r_up * i / 10 - lag * (1 - math.exp(-i / 10 / LAG_SENSOR)) >= 136.5 - top)
    out += [f"reading reaches 136.5 C after {t:.0f} s (hand formula); true then {top + r_up * t:.2f} C"]
    keep("k_setpoint", out)


if __name__ == "__main__":
    main()
