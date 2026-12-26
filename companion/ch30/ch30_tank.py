"""Chapter 30: demand, production and the permeate tank, from the hourly profiles."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from bookdata import read                                            # noqa: E402


def d(key):
    return read("design", key)


# [start: demand]
def rinse_profile(units, per_unit_l, sinks, arrival):
    """Units are rinsed one hour before they are ready for the sterilizer."""
    return [units * per_unit_l / 1000 * arrival[(h + 1) % 24] + (sinks / 16 if 7 <= h < 23 else 0) for h in range(24)]


def net_demand(makeup, rinse, dialysis, concentrate2, loss):
    """Water that leaves the tank for good in each hour, m3/h."""
    return [(m + r + s + c) * (1 + loss) for m, r, s, c in zip(makeup, rinse, dialysis, concentrate2)]
# [end: demand]


# [start: deficit]
def deficits(demand, production, days=3, start=0.0):
    """Water missing from a full tank at the end of each hour of the last day."""
    out, x = [], start
    for h in list(range(24)) * days:
        x = max(0.0, x + demand[h] - production)
        out.append(x)
    return out[-24:]
# [end: deficit]


def rippl(demand, production):
    """Second route: cumulative curves. Largest rise of (use - production) between any two moments."""
    s, cum = 0.0, [0.0]
    for h in list(range(24)) * 2:
        s += demand[h] - production
        cum.append(s)
    return max(cum[j] - cum[i] for i in range(len(cum)) for j in range(i, len(cum)))


def reserve(demand, hours):
    return max(sum(demand[(h + k) % 24] for k in range(hours)) for h in range(24))


def true_worst(demand, production, hours):
    """Largest water missing at the end of an outage that starts at any full hour: (value, start hour)."""
    x = deficits(demand, production)
    return max((x[h - 1] + sum(demand[(h + k) % 24] for k in range(hours)), h) for h in range(24))


def autonomy(demand, production, usable, start):
    """Hours until the tank is empty when all production stops at full hour `start`."""
    left, t = usable - deficits(demand, production)[start - 1], 0.0
    for k in range(24 * 40):
        q = demand[(start + k) % 24]
        if q >= left:
            return t + left / q
        left, t = left - q, t + 1
    return t


def refill(demand, production, missing, start):
    """Hours until the tank is full again when production returns at `start` with `missing` m3 absent."""
    t = 0.0
    for k in range(24 * 40):
        q = demand[(start + k) % 24] - production
        if missing + q <= 0:
            return t + missing / -q
        missing, t = missing + q, t + 1
    return math.inf


def nominal(balance, res, fraction):
    return math.ceil((balance + res) / fraction - 1e-9)


def followed(p, inlet, release=0.0, growth=0.0, passed=0.0, draw2=0.0, days=30, step=60):
    """Concentration in the tank, followed in small steps through repeated design days.

    inlet: concentration of the first-pass permeate; growth in 1/h; passed: share of the tank concentration that the
    surplus of the second pass still carries when it comes back; draw2: m3/h of the surplus that never comes back
    because the rinse takes it (list of 24). Returns (mean of each hour, level-weighted) of the last day."""
    c, x, out = inlet, 0.0, []
    draw2 = draw2 or [0.0] * 24
    for _ in range(days):
        out = []
        for h in range(24):
            total = 0.0
            for _ in range(step):
                use = p["use"][h] - draw2[h]
                make = p["q1"] if x > 0 or use > p["q1"] else use
                dt = 1.0 / step
                if x + (use - make) * dt < 0:
                    make = use + x / dt
                v = p["usable"] - x
                back = p["surplus"][h] - draw2[h]
                c += dt * (make * (inlet - c) / v - back * (1 - passed) * c / v + growth * c + release)
                x = max(0.0, x + (use - make) * dt)
                total += c / step
            out.append(total)
    return out


def revised_days(day, hours):
    """Hourly use when the second pass runs `hours` a day (24); and the same with the make-up scaled to the revised day."""
    p = plant()
    assert hours == 24
    conc = [d("second_pass_permeate_flow") * (1 / d("second_pass_recovery") - 1)] * 24
    loss = d("permeate_loss_fraction")
    night = net_demand(p["makeup"], p["rinse"], p["dialysis"], conc, loss)
    f = 1 + (day - sum(night)) / (1 + loss) / sum(p["makeup"])
    return dict(night=night, whole=net_demand([f * m for m in p["makeup"]], p["rinse"], p["dialysis"], conc, loss))


def plant():
    """The design day of the hospital, rebuilt from its inputs."""
    q2, y2 = d("second_pass_permeate_flow"), d("second_pass_recovery")
    conc = [q2 * (1 / y2 - 1) * r for r in d("second_pass_run_profile")]
    steam = d("steam_hourly_profile")
    makeup = [s / sum(steam) * d("makeup_water_design_day") / 1000 for s in steam]
    rinse = rinse_profile(d("units_design_day"), d("final_rinse_per_unit"), d("manual_rinse_water"), d("arrival_profile"))
    dial = d("dialysis_hourly_profile")
    use = net_demand(makeup, rinse, dial, conc, d("permeate_loss_fraction"))
    surplus = [q2 * r - s for r, s in zip(d("second_pass_run_profile"), dial)]      # comes back to the tank
    q1 = d("first_pass_permeate_flow")
    x = deficits(use, q1)
    b, r = max(x), reserve(use, int(d("tank_reserve_hours")))
    v = nominal(b, r, d("tank_usable_fraction"))
    usable = v * d("tank_usable_fraction")
    return dict(makeup=makeup, rinse=rinse, dialysis=dial, concentrate2=conc, surplus=surplus, use=use, q1=q1, deficit=x, balance=b,
                reserve=r, nominal=v, usable=usable, day=sum(use), residence=usable / sum(use) * 24)
