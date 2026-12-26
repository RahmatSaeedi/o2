"""Chapter 32: numbers of the worked examples, exercises, and the tests of causes.

    python companion/ch32/ch32_answers.py
"""
from __future__ import annotations

import ch32_steam as S
import ch32_times as T
import ch32_water as W
import steam
from bookdata import write_output


def uncapped(wait, n=4, dt=0.02):
    """Lowest pressure if the heaters could go on storing heat above 800 kPa (they cannot)."""
    h = low = S.water_enthalpy(800)
    for i in range(int(90 / dt)):
        t = i * dt
        out = S.BASE + sum(S.chamber_flow(t - k * wait) for k in range(n))
        h += (2 * S.CAP - out) / 60 * S.HEAT / 300 * dt
        low = min(low, h)
    return S.pressure(low)


def hf(p):
    return steam.saturated(p=p).hf


def main():
    out = ["test of a cause: heat stored without the 800 kPa limit"]
    good = [w / 10 for w in range(141) if uncapped(w / 10) >= 650]
    out.append(f"  shortest interval {good[0]:.1f} min; at 10 min lowest {uncapped(10):.0f} kPa")
    r = 100 * (hf(600) - hf(450)) / 2390
    net = (35 - 5) / 60
    out += ["", f"example 1: hf {hf(600):.1f} {hf(450):.1f}, reserve {r:.2f} kg, net {net:.3f} kg/min, "
            f"burst {((3 * 6 - r) / net - 12) / 2:.1f} min, endless {6 / net:.1f} min"]
    out.append(f"example 2: washers off after {(6 - 6 * .8 - .5) / .5:.2f} h; until 16:00 need {7 * .8:.1f}, left {6 - 7 * .8:.1f} m3")
    out.append("example 3: " + ", ".join(f"n {n}: {T.false_trips(.02, n, .5):.3g}/a" for n in (4, 5, 6)))
    out += ["", f"exercise reserve 800 to 700: hf {hf(700):.2f}, {S.reserve(700):.2f} kg"]
    out.append(f"exercise three generators: {S.CYCLE_STEAM / (3 * S.CAP - S.BASE) * 60:.2f} min")
    five = S.restart(n=5, wait=S.INTERVAL, p_start=S.P_START, base=S.BASE + S.D("jacket_steam_flow"))
    base = S.BASE + S.D("jacket_steam_flow")
    net5 = (2 * S.CAP - base) / 60
    out.append(f"exercise five starts, five jackets: base {base:.2f} kg/h, net {net5:.3f} kg/min, bound "
               f"{((5 * S.CYCLE_STEAM - S.reserve(650)) / net5 - 14.5) / 4:.2f} min; program at 14 min lowest {five[1]:.0f} kPa")
    need = W.committed(13 + 19 / 60)
    out.append(f"exercise dialysis 5 percent more: committed at 13:19 {need:.2f}, extra {.05 * need:.2f} m3; "
               f"sinks {W.RINSE[22] * (20 - 13 - 19 / 60):.2f} m3")
    d = T.heat_up_minutes(90)
    out.append(f"exercise hot water 90 C: {d:.1f} min, chain {33 + 15 + 60} min, begin {T.clock(480 - 108)}")
    out.append(f"exercise frozen, 0.20 m3/h: {T.frozen_time(.2, .3):.1f} h")
    x = W.outage(12, "forecast", 9)
    v16 = next(a[1] for a in x["rows"] if a[0] >= 16 - 1e-9)
    out += ["", f"stop at 12:00: washers off {W.clock(x['off'])}, at 16:00 {v16:.2f} m3; the shift needs "
            f"{W.committed(16):.2f} + {W.SHIFT_MARGIN} = {W.committed(16) + W.SHIFT_MARGIN:.2f}"]
    n = next(a[1] for a in W.outage(13, "forecast")["rows"] if a[0] >= 16 - 1e-9)
    out.append(f"stop at 13:00: at 16:00 {n:.2f} m3")
    write_output(__file__, "answers", [w for s in out for w in (T.textwrap.wrap(s, 78) or [""])])


if __name__ == "__main__":
    main()
