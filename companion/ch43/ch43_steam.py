"""Chapter 43, steam side: slow cycle, flow test, order of checks, belief, pair of readings, wet load.

Pressures kPa absolute, temperature C, masses kg, time min, steam flow kg/h.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "design")]
import steam                                    # noqa: E402
from bookdata import read, write_output         # noqa: E402
from design_cycle import admission              # noqa: E402

D = lambda key: read("design", key)             # noqa: E731
PLAN = [1.5, 1.5, 1.5, 5.0]                     # planned minutes of the four steam phases
SLOW_HEATING = 8.0                              # min, seen on the record (invented)
R_CRIT = 0.577                                  # critical pressure ratio of saturated steam
C_REDUCER = 0.30                                # kg/h per kPa, reducing valve fully open (invented)


# ---------------------------------------------------------------- the slow cycle
def masses(c_load=None, door_start=None, chi=None, share=None):
    """Steam (kg) of three pulses and of heating: energy balance of chapter 19, with changed inputs."""
    cl = D("load_heat_capacity") if c_load is None else c_load
    td = D("door_start_temperature") if door_start is None else door_start
    x = D("supply_dryness") if chi is None else chi
    app = D("pulse_approach_fraction") if share is None else share
    cd, v, tl = D("door_heat_capacity"), D("chamber_volume"), D("room_temperature")
    h = steam.wet(D("sterilizer_supply_pressure"), x).h
    p1, out = D("pulse_low_pressure"), []
    for p2, s in [(D("pulse_high_pressure"), app)] * 3 + [(D("exposure_pressure"), 1.0)]:
        ts = steam.t_sat(p2)
        dl, dd = s * (ts - tl), s * (ts - td)
        total, _, cond = admission(v, p1, p2, h, cl * dl + cd * dd)
        out.append(total)
        cool = D("retained_condensate_fraction") * cond * steam.saturated(p=p2).hfg / (cl + cd)
        tl, td = tl + dl - cool, td + dd - cool
    return out


def phase_times(m, capacity):
    """Planned time, or the time the steam supply needs, whichever is longer."""
    return [max(t, 60 * x / capacity) for t, x in zip(PLAN, m)]


def healthy_capacity():
    return 60 * D("steam_pulse_masses")[0] / PLAN[0]


def restricted_flow():
    return 60 * D("steam_heating_mass") / SLOW_HEATING


def causes():
    """Extra minutes of a whole cycle, one cause changed at a time."""
    cap = healthy_capacity()
    heavy = 8 * (12 * 0.5 + 1.4) + 30 * 0.5
    rows = [("heavy sets, 12 kg steel per unit", masses(c_load=heavy), cap),
            ("steam dryness 0.90", masses(chi=0.90), cap),
            ("supply 350 instead of 400 kPa", masses(), cap * 350 / 400),
            ("doors at 22 C, first cycle", masses(door_start=22), cap),
            ("all four together", masses(c_load=heavy, chi=0.90, door_start=22), cap * 350 / 400),
            ("restriction, 34 kg/h", masses(), restricted_flow())]
    return [(n, sum(m), sum(phase_times(m, c)) - sum(PLAN)) for n, m, c in rows]


# ---------------------------------------------------------------- the flow test
def psi(r):
    """Flow over critical flow (ellipse approximation) for the pressure ratio r."""
    return 1.0 if r <= R_CRIT else math.sqrt(max(0.0, 1 - ((r - R_CRIT) / (1 - R_CRIT)) ** 2))


def upstream(flow, c, p_out):
    """Pressure before an opening of size c that passes `flow` into p_out."""
    lo, hi = p_out, 5000.0
    for _ in range(80):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if c * mid * psi(p_out / mid) < flow else (lo, mid)
    return hi


def line_pressure(flow):
    """Generator pressure minus main and branch drop, scaled with flow squared."""
    drop = D("steam_main_pressure_drop") + D("steam_branch_pressure_drop")
    return D("generator_pressure") - drop * (flow / D("steam_peak_minute")) ** 2


def flow_test(chamber):
    """P1 before the strainer, P2 before and P3 after the reducing valve, for two faults at 34 kg/h."""
    q, ca = restricted_flow(), healthy_capacity() / D("sterilizer_supply_pressure")
    p1 = line_pressure(q + D("jacket_steam_flow"))
    p3 = upstream(q, ca, chamber)
    return p1, upstream(q, C_REDUCER, p3), p3


def critical_flux(p0):
    """Largest isentropic mass flux of dry saturated steam, kg/(m2 s), and its pressure ratio."""
    s0 = steam.saturated(p=p0)
    best = (0.0, 1.0)
    for i in range(400, 990):
        w = steam.saturated(p=p0 * i / 1000)
        chi = (s0.sg - w.sf) / (w.sg - w.sf)
        dh = s0.hg - (w.hf + chi * w.hfg)
        g = math.sqrt(2000 * dh) / (w.vf + chi * (w.vg - w.vf))
        best = max(best, (g, i / 1000))
    return best


def share_of_critical(p0, r):
    """Exact isentropic mass flux at pressure ratio r over the largest one: the test of psi."""
    s0, w = steam.saturated(p=p0), steam.saturated(p=p0 * r)
    chi = (s0.sg - w.sf) / (w.sg - w.sf)
    dh = s0.hg - (w.hf + chi * w.hfg)
    return math.sqrt(2000 * dh) / (w.vf + chi * (w.vg - w.vf)) / critical_flux(p0)[0]


def open_hole():
    """Diameter (mm) of one round hole that passes the restricted flow."""
    q = (restricted_flow() + D("jacket_steam_flow")) / 3600
    area = q / critical_flux(line_pressure(3600 * q))[0]
    return 1000 * math.sqrt(4 * area / math.pi)


# ---------------------------------------------------------------- belief and order
def update(prior, likelihood):
    w = [p * q for p, q in zip(prior, likelihood)]
    return [x / sum(w) for x in w]


PRIOR = [0.6, 0.3, 0.1]                          # reducing valve, strainer, hand valve
LOW_BEFORE = [0.02, 0.95, 0.95]                  # chance of a low P2 under flow
SEEN_OPEN = [0.99, 0.99, 0.05]                   # chance that the hand valve is seen fully open
CHECK_TIME = [120.0, 45.0, 2.0]                  # min: change valve, open strainer, look at hand valve


def expected_time(p, c, order):
    t = e = 0.0
    for i in order:
        t += c[i]
        e += p[i] * t
    return e


# ---------------------------------------------------------------- pressure and temperature together
def pair(p_read=None, t_read=132.0, second=150.0):
    """Two explanations of one pair, and what each predicts at a second pressure."""
    p = D("exposure_pressure") if p_read is None else p_read
    air = p - steam.p_sat(t_read)
    shift = steam.t_sat(p) - t_read
    return dict(t_sat=steam.t_sat(p), p_steam=steam.p_sat(t_read), air=air, share=air / p, shift=shift,
                second_air=steam.t_sat(second) - steam.t_sat(second - air), second_shift=shift,
                rate=10 ** (-shift / 10))


# ---------------------------------------------------------------- wet load
def span_error(second=150.0):
    """Pressure gauge that reads a fixed factor too high: reading at the open door, gap at the second pressure."""
    f = D("exposure_pressure") / steam.p_sat(132.0)
    return f, f * D("atmospheric_pressure"), steam.t_sat(second) - steam.t_sat(second / f)


def per_kelvin(t1, t2, n=400):
    """Integral of dT / h_fg between two temperatures, kg K/kJ."""
    step = (t2 - t1) / n
    return sum(step / steam.saturated(t=t1 + (i + 0.5) * step).hfg for i in range(n))


def drying(p_dry=10.0, t0=22.0, te=134.0):
    """Condensate of the load, water its own heat can evaporate (kg), and their ratio."""
    c, tv = D("load_heat_capacity"), steam.t_sat(p_dry)
    cond, dry = c * per_kelvin(t0, te), c * per_kelvin(tv, te)
    return cond, dry, dry / cond


def flooded_branch():
    """Drying surplus (kg), pipe length it fills (m), and idle hours until a dead trap collects it."""
    cond, dry, _ = drying()
    spare = dry - D("retained_condensate_fraction") * cond
    s = steam.saturated(p=D("generator_pressure"))
    per_m = math.pi / 4 * (D("steam_branch_inside_diameter") / 1000) ** 2 / s.vf
    rate = D("steam_branch_heat_loss_per_metre") * D("steam_branch_length") * 3.6 / s.hfg
    return spare, spare / per_m, rate, spare / rate, per_m


def curves():
    """Plot data: saturation line, drying limit."""
    data = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    for name, head, rows in (
            ("ch43-saturation", "p,t", [(p, steam.t_sat(p)) for p in range(100, 361, 5)]),
            ("ch43-drying", "p,f", [(p, 100 * drying(p)[2]) for p in range(5, 61)])):
        with open(os.path.join(data, name + ".csv"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(head + "\n" + "\n".join(",".join(f"{x:.5g}" for x in r) for r in rows) + "\n")


def main():
    curves()
    cap, low, m = healthy_capacity(), restricted_flow(), masses()
    t = phase_times(m, low)
    out = [f"healthy capacity {cap:.1f} kg/h, restricted {low:.2f} kg/h",
           "phase masses  " + "  ".join(f"{x:.3f}" for x in m),
           "slow times    " + "  ".join(f"{x:.2f}" for x in t),
           f"extra {sum(t) - sum(PLAN):.2f} min; cycle {D('cycle_time') + sum(t) - sum(PLAN):.2f} min",
           f"mass if pulses reach steam temperature {sum(masses(share=1.0)):.2f} against {sum(m):.2f} kg", "",
           "cause changed alone                      steam kg  extra min"]
    out += [f"{n:40s} {a:7.2f} {b:9.2f}" for n, a, b in causes()]
    write_output(__file__, "a_cycle", out)
    out = ["chamber kPa   P1    P2 (strainer)   P3    P2 (valve fault) = P1"]
    out += [f"{p:7.0f} {a:9.1f} {b:9.1f} {c:9.1f}" for p, (a, b, c) in ((p, flow_test(p)) for p in (10, 150, 250, 304.2))]
    g, r = critical_flux(796.0)
    out += [f"critical flux at 796 kPa {g:.0f} kg/(m2 s) at ratio {r:.3f}; hole {open_hole():.2f} mm",
            f"open share of the pipe area {(open_hole() / D('steam_branch_inside_diameter')) ** 2:.4f}"]
    out += [f"ratio {x:.2f}: exact {share_of_critical(400, x):.3f}, ellipse {psi(x):.3f}" for x in (.7, .8, .9, .95)]
    out += [f"trial P3 {x}: flow {healthy_capacity() / 400 * x * psi(150 / x):.1f}" for x in (155, 160, 163.4, 170)]
    r3 = flow_test(150)
    out += [f"reducing valve: ratio {r3[2] / r3[1]:.3f} psi {psi(r3[2] / r3[1]):.3f}; line loss {800 - r3[0]:.1f} kPa"]
    write_output(__file__, "b_flowtest", out)
    one = update(PRIOR, LOW_BEFORE)
    two = update(one, SEEN_OPEN)
    p, c = PRIOR, CHECK_TIME
    out = ["belief         valve  strainer  hand valve",
           "start        " + "  ".join(f"{x:.3f}" for x in p),
           "P2 low       " + "  ".join(f"{x:.3f}" for x in one),
           "seen open    " + "  ".join(f"{x:.3f}" for x in two),
           f"valve first {expected_time(p, c, [0, 2, 1]):.1f}; by p/c {expected_time(p, c, [2, 1, 0]):.1f} min",
           f"measure 10 min first {10 + p[0] * c[0] + p[2] * c[2] + p[1] * (c[2] + c[1]):.1f} min"]
    write_output(__file__, "c_belief", out)
    r = pair()
    out = [f"{k:14s} {v:.4f}" for k, v in r.items()]
    out.append("factor error: %.4f, open door %.1f, gap at 150 kPa %.2f" % span_error())
    for q in (10, 20, 30, 50):
        a, b, f = drying(q)
        out.append(f"drying {q} kPa: T {steam.t_sat(q):.1f}, condensed {a:.3f}, can dry {b:.3f}, limit {f:.3f}")
    s = flooded_branch()
    out.append(f"surplus {s[0]:.3f} kg = {s[1]:.2f} m; branch {s[2]:.3f} kg/h, {s[3]:.2f} h, {s[4]:.4f} kg/m")
    write_output(__file__, "d_pair_wet", out)


if __name__ == "__main__":
    main()
