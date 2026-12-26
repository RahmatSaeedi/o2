"""Chapter 33: every number that the chapter prints, the curves of its figures and the values for later chapters.

    python companion/ch33/ch33_results.py          # about one minute (long clock of the simulation)
"""
from __future__ import annotations

import math
import os
import random
import sys
import textwrap

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import ch33_model as M  # noqa: E402
import ch33_simulate as S  # noqa: E402
from bookdata import ROOT, publish  # noqa: E402
from bookdata import write_output as _write  # noqa: E402

Y, D = M.YEAR, M.d
CSV = os.path.join(ROOT, "diagrams", "data")


def wrap(s):
    return textwrap.wrap(s, 78, subsequent_indent="    ") if len(s) > 78 else [s]


def write_output(program, name, lines):
    _write(program, name, [x for line in lines for x in wrap(line)])


def csv(name, head, rows):
    with open(os.path.join(CSV, f"ch33-{name}.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "\n" + "".join(",".join(f"{v:.6g}" for v in r) + "\n" for r in rows))


def rates():
    out = ["a. one unit: failures a year = 8760/t_u; survival r(t) = exp(-t/t_u)"]
    n = M.counts("sterilizer")[1]
    tu = D("sterilizer_mtbf")
    out += [f"five sterilizers: {n * Y / tu:.1f} failures a year, one every {tu / n / 24:.1f} days",
            f"r(1500) {M.survival(1500, tu):.4f}  r(750) {M.survival(750, tu):.4f}  r(168) {M.survival(168, tu):.4f}"
            f"  half {tu * math.log(2):.0f} h"]
    out += [f"r(46 min) one load {M.survival(46 / 60, tu):.6f}"]
    csv("survival", "t,r", [(t, M.survival(t, tu)) for t in range(0, 6001, 50)])
    out += ["", "b. unit              t_u   t_r   A_v       q         hours a year down"]
    for k in M.GROUPS:
        u = M.unit(k)
        out.append(f"{k:14s} {D(k + '_mtbf'):7.0f} {D(k + '_mttr'):5.2f} {1 - u:.6f} {u:.6f} {u * Y:8.2f}")
    write_output(__file__, "a_units", out)


def groups():
    out = ["group          m n  q alone    q group     A_v group  hours a year"]
    q = {k: M.q_group(k) for k in M.GROUPS}
    for k, v in q.items():
        m, n = M.counts(k)
        out.append(f"{k:14s} {m} {n}  {M.unit(k):.6f}  {v:.7f}  {1 - v:.5f}  {v * Y:6.2f}")
    s, di = M.chain(q[k] for k in M.STERILE), M.chain(q[k] for k in M.DIALYSIS)
    out += [f"sterile service  A_v {1 - s:.5f}  {s * Y:.2f} h/a; sum of the parts {sum(q[k] for k in M.STERILE) * Y:.2f}",
            f"dialysis water   A_v {1 - di:.5f}  {di * Y:.2f} h/a; sum of the parts {sum(q[k] for k in M.DIALYSIS) * Y:.2f}",
            f"dialysis if NOTHING had a spare: {M.chain(M.unit(k) for k in M.DIALYSIS) * Y:.1f} h/a"]
    sh = [q[k] for k in M.SHARED]
    b = M.both([q["sterilizer"], q["generator"]], [q["second_pass"]], sh)
    out += [f"both out together: {b * Y:.2f} h/a; if independent {s * di * Y:.3f} h/a; ratio {b / s / di:.0f};"
            f" shared {M.chain(sh) * Y:.2f}"]
    u = M.unit("first_pass")
    g = D("common_cause_fraction")
    out += ["", "first-pass trains n: hours a year, independent | with the common share"]
    rows = []
    for n in (1, 2, 3, 4):
        a, c = M.at_least(1, n, u) * Y, M.group(1, n, u, g) * Y
        rows.append((n, a, c))
        out.append(f"  n={n}  {a:10.5f}  {c:8.3f}")
    csv("trains", "n,ind,com", rows)
    out += [f"floor gamma u 8760 = {g * u * Y:.3f} h; own part at n=2 {M.at_least(1, 2, u * (1 - g)) * Y:.3f} h",
            f"without isolation valves (both must be free of repair): {M.at_least(2, 2, u) * Y:.1f} h/a"]
    for gg in (0.02, 0.05, 0.10):
        out.append(f"  gamma {gg:.2f}: n=2 {M.group(1, 2, u, gg) * Y:.2f}, n=3 {M.group(1, 3, u, gg) * Y:.2f} h/a")
    us = M.unit("sterilizer")
    out += ["", "sterilizers: hours a year with fewer than m working"]
    for m in (5, 4, 3, 2):
        w = M.group(m, 5, us, g) * Y
        ind = M.at_least(m, 5, us) * Y
        four = f"   one in service: {M.group(m, 4, us, g):.5f}" if m < 5 else ""
        out.append(f"  m={m}: independent {ind:8.3f}  common {w:8.2f}{four}")
    out += [f"  binomial of 5: " + " ".join(f"P({j} down)={math.comb(5, j) * us**j * (1 - us)**(5 - j):.6f}" for j in range(4))]
    per = D("cycles_per_sterilizer_day")
    line = D("steam_all_running_mean") - 5 * D("steam_mean_flow_sterilizer")
    out += [f"  loads a day of m machines: " + ", ".join(f"{m}: {m * per:.0f}" for m in (5, 4, 3, 2)),
            f"  needed: design day {D('cycles_design_day')}, mean day {D('cycles_design_year_mean'):.1f}, today {D('cycles_today'):.1f}",
            f"  one generator {D('generator_capacity')} kg/h carries ({D('generator_capacity')}-{line:.2f})/{D('steam_mean_flow_sterilizer'):.2f}"
            f" = {(D('generator_capacity') - line) / D('steam_mean_flow_sterilizer'):.2f} sterilizers"]
    write_output(__file__, "b_groups", out)


def hidden():
    tu, tr = D("first_pass_mtbf"), D("first_pass_mttr")
    rng = random.Random(3307)
    out = ["pair of trains, own failures only: hours a year with both down",
           "check every   formula   simulation"]
    for tc, name in ((24, "day"), (168, "week"), (720, "30 days")):
        sim = S.pair_with_checks(rng, tu, tr, tc, 1.5e8) * Y
        out.append(f"{name:10s} {M.standby(tu, tr, tc) * Y:8.2f} {sim:10.2f}   hidden share {1 - (1 - math.exp(-tc / tu)) / (tc / tu):.4f}")
    out.append(f"no hidden failure: {(tr / tu) ** 2 * Y:.3f}")
    write_output(__file__, "c_standby", out)


SHARE, LEAD = 0.30, 1440.0            # teaching: share of the failures that need the pump part; delivery 60 days


def parts():
    tu, tr, g = D("first_pass_mtbf"), D("first_pass_mttr"), D("common_cause_fraction")
    a = 2 * SHARE / tu * LEAD
    out = [f"demand in one delivery time a = 2 x {SHARE} x {LEAD:.0f} / {tu:.0f} = {a:.4f}", "stock  waiting B  t_repair   u        hours a year (group) | dialysis with the tank"]
    rows = []
    for s in range(5):
        p = M.waiting(s, a)
        t = M.repair_time(s, tr, SHARE, LEAD, a)
        di = sum(M.dialysis_hours(dict(M.project(), first_pass=(tu, t))).values())
        u = M.unavailability(tu, t)
        q = M.group(1, 2, u, g) * Y
        rows.append((s, q))
        out.append(f"{s:3d} {p:10.5f} {t:9.2f} {u:8.5f} {q:10.2f} {di:10.2f}")
    csv("parts", "s,h", rows)
    u = M.unavailability(tu, tr + SHARE * LEAD)
    out += [f"third train instead of a part: {M.group(1, 3, u, g) * Y:.1f} h/a",
            f"delivery 120 days: a {2 * a:.3f}, B(2) {M.waiting(2, 2 * a):.4f}, t_repair {M.repair_time(2, tr, SHARE, 2 * LEAD, 2 * a):.1f} h",
            "simulation, both trains use one shelf, 200 million hours: a common failure asks for 1 part | 1 for each train"]
    rng = random.Random(3308)
    for s in (2, 3, 4):
        r = [S.shared_shelf(rng, tu, tr, SHARE, LEAD, s, 2e8, g, k) * Y for k in (1, 2)]
        out.append(f"  stock {s}: {r[0]:.2f} | {r[1]:.2f} h/a")
    write_output(__file__, "d_parts", out)


def tank():
    c, shed = M.cover(), M.cover(shed_rinse=True)
    big, one = M.cover(2 * D("permeate_tank_volume")), M.cover(D("permeate_tank_volume") / 2)
    csv("cover", "h,full,shed", [(h, c[h], shed[h]) for h in range(24)])
    p = M.project()
    nt, wt = M.dialysis_hours(p, credit=False), M.dialysis_hours(p, hours=c)
    lv, use = M.levels(), M.demand()
    out = [f"cover: least {min(c):.2f} h at {c.index(min(c))} h, most {max(c):.2f} h at {c.index(max(c))} h, mean {sum(c) / 24:.2f}",
           "  by hour " + " ".join(f"{x:.1f}" for x in c),
           f"  dialysis alone: least {min(shed):.2f}; one tank only: least {min(one):.2f}; double tank: least {min(big):.2f}",
           f"  at 14 h: level {lv[14]:.3f} m3; draws " + " ".join(f"{use[k]:.3f}" for k in range(14, 20)),
           f"P(repair > cover) mean of the day: pretreatment 8 h {M.pass_fraction(8, c):.3f}; 24 h {M.pass_fraction(24, c):.3f}; 12 h {M.pass_fraction(12, c):.3f}",
           f"  at the least cover: {math.exp(-min(c) / 8):.3f}; left of one 8 h repair {M.uncovered(8, min(c)):.2f} h",
           "dialysis, hours a year by cause     without tank   with tank"]
    out += [f"  {k:14s} {nt[k]:24.2f} {wt[k]:11.2f}" for k in nt]
    out += [f"  sum {sum(nt.values()):35.2f} {sum(wt.values()):11.2f}"]
    own = M.at_least(1, 2, M.unit("first_pass") * (1 - D("common_cause_fraction"))) * Y * M.pass_fraction(12, c)
    w8, w12, w24 = (M.pass_in_window(t, c) for t in (8, 12, 24))
    shift = w8 * wt["pretreatment"] + w12 * own + w24 * (wt["first_pass"] - own) + 15 / 24 * (wt["second_pass"] + wt["power"])
    out += [f"between 6 and 21 h (dialysis draws water): {shift:.2f} of {sum(wt.values()):.2f} h/a; without tank {15 / 24 * sum(nt.values()):.2f}",
            f"  shares {w8:.3f} (8 h) {w12:.3f} (12 h) {w24:.3f} (24 h)",
            f"  first pass: independent {own:.2f}, common {wt['first_pass'] - own:.2f}",
            f"  one tank: least cover at {one.index(min(one))} h, level {M.levels(D('permeate_tank_volume') / 2)[one.index(min(one))]:.3f} m3"]
    rng, hor = random.Random(33), 1.5e8
    st = [S.group_outages(rng, k, hor) for k in ("first_pass", "pretreatment")]
    dry = S.tank_dry(S.union(st, hor), hor) / hor * Y
    out += [f"simulation, 150 million hours: dry tank {dry:.2f} h/a against {wt['pretreatment'] + wt['first_pass']:.2f}"]
    for k, x in zip(("first_pass", "pretreatment"), st):
        out.append(f"  {k} group down {S.total(x) / hor * Y:.2f} h/a against {M.q_group(k) * Y:.2f}")
    x = S.group_outages(rng, "sterilizer", 5e7)
    out.append(f"  fewer than four sterilizers {S.total(x) / 5e7 * Y:.2f} h/a against {M.q_group('sterilizer') * Y:.2f}")
    soft = D("softened_water_process_design_day")
    out += [f"softened water that bypasses the tank: {soft:.2f} m3/d, {soft / 16:.2f} m3/h in 16 h, for 8 h {soft / 2:.1f} m3"]
    write_output(__file__, "e_tank", out)
    csv("causes", "i,without,with", [(i, nt[k], wt[k]) for i, k in enumerate(nt)])
    return c, big, wt, shift


def power():
    tu, tc = D("power_mtbf"), D("cycle_time") / 60
    n = D("cycles_design_year_mean") * D("working_days_per_year")
    p = 1 - math.exp(-tc / tu)
    out = [f"interruptions a year {Y / tu:.1f}; hours without power {M.q_group('power') * Y:.2f}",
           f"chance that one load is hit {p:.6f}; loads a year {n:.0f}; loads lost {n * p:.1f}",
           f"machine hours to repeat them {n * p * D('sterilizer_occupied_time') / 60:.1f}; steam {n * p * D('steam_per_cycle'):.0f} kg",
           f"ratio {n * p * D('sterilizer_occupied_time') / 60 / (M.q_group('power') * Y):.0f}"]
    write_output(__file__, "f_power", out)
    return n * p


def sterile_hours(lines=1, p=None, hours=None, soft_tank=False):
    """Hours a year in which fewer than four sterilizers can run; the permeate tank covers the RO trains only."""
    p = p or M.project()
    pre = M.dialysis_hours(p, hours=hours, lines=lines, credit=soft_tank)["pretreatment"]
    return pre + M.dialysis_hours(p, hours=hours)["first_pass"] + sum(M.q_group(k) for k in ("sterilizer", "generator", "power")) * Y


def decision(c, big):
    base = M.project()
    o = M.options(base, c, big)
    out = ["option               dialysis h/a   gain   sterile h/a  gain"]
    s0 = sterile_hours(hours=c)
    fast = dict(base, pretreatment=(D("pretreatment_mtbf"), D("pretreatment_mttr") / 2))
    third = M.dialysis_hours(base, hours=c, trains=3)["first_pass"] - M.dialysis_hours(base, hours=c)["first_pass"]
    bigger = M.dialysis_hours(base, hours=big)["first_pass"] - M.dialysis_hours(base, hours=c)["first_pass"]
    st = {"base": s0, "third_train": s0 + third, "third_second_pass": s0, "tank": s0 + bigger,
          "repair": sterile_hours(hours=c, p=fast), "second_line": sterile_hours(hours=c, lines=2)}
    rows = []
    for i, k in enumerate(o):
        out.append(f"{k:20s} {o[k]:8.2f} {o['base'] - o[k]:9.2f} {st[k]:10.2f} {s0 - st[k]:8.2f}")
        rows.append((i, o["base"] - o[k], s0 - st[k]))
    csv("options", "i,dial,ster", rows[1:])
    # invented data: every time and gamma varied
    rng = random.Random(1405)
    n, beat, beat3, best, bestsum = 6000, 0, 0, dict.fromkeys(o, 0), dict.fromkeys(o, 0)
    lo = lambda f: f ** rng.uniform(-1, 1)                                 # noqa: E731
    sums = []
    for _ in range(n):
        q = {k: (base[k][0] * lo(3), base[k][1] * lo(3)) for k in ("first_pass", "second_pass", "pretreatment", "power")}
        q["gamma"] = math.exp(rng.uniform(math.log(.01), math.log(.2)))
        r = M.options(q, c, big)
        sums.append(r["base"])
        beat += r["second_line"] < r["third_train"]
        own3 = M.dialysis_hours(dict(q, gamma=.6 * q["gamma"]), hours=c, trains=3)["first_pass"]      # 0.03 / 0.05 of the guide
        beat3 += r["base"] - r["second_line"] > M.dialysis_hours(q, hours=c)["first_pass"] - own3
        best[min(r, key=r.get)] += 1
        pre = lambda x, **kw: M.dialysis_hours(x, hours=c, credit=False, **kw)["pretreatment"]     # noqa: E731
        half = dict(q, pretreatment=(q["pretreatment"][0], q["pretreatment"][1] / 2))
        both = {k: r[k] + pre(q) for k in r}                                # add the direct effect on the sterile service
        f = lambda **kw: M.dialysis_hours(q, **kw)["first_pass"]           # noqa: E731
        f0 = f(hours=c)
        both = {k: v + f0 for k, v in both.items()}
        both["second_line"] += pre(q, lines=2) - pre(q)
        both["repair"] += pre(half) - pre(q)
        both["third_train"] += f(hours=c, trains=3) - f0
        both["tank"] += f(hours=big) - f0
        bestsum[min(both, key=both.get)] += 1
    sums.sort()
    out += [f"{n} draws, every time x 1/3..3, gamma 0.01..0.2:",
            f"  second line beats third train (dialysis) {beat / n:.3f}; with 0.6 gamma for three trains {beat3 / n:.3f}",
            "  best for dialysis: " + " ".join(f"{k} {v / n:.2f}" for k, v in best.items() if v),
            "  best for both services: " + " ".join(f"{k} {v / n:.2f}" for k, v in bestsum.items() if v),
            f"  dialysis hours a year: 5 % {sums[n // 20]:.1f}, middle {sums[n // 2]:.1f}, 95 % {sums[-n // 20]:.1f}"]
    # repair time of the RO trains at which the third train wins
    a, b = 24.0, 2000.0
    gain = lambda t: (lambda r: r["second_line"] - r["third_train"])(M.options(dict(base, first_pass=(D("first_pass_mtbf"), t)), c, big))  # noqa: E731
    for _ in range(50):
        m = (a + b) / 2
        a, b = (a, m) if gain(m) > 0 else (m, b)
    out += [f"third train wins (dialysis) when an RO repair takes longer than {a:.0f} h = {a / 24:.1f} days"]
    # the same threshold with the hours of both services, and with the smaller common share that NUREG/CR-5485 gives for 1 of 3
    dline = o["base"] - o["second_line"]
    bline = dline + s0 - st["second_line"]
    for g3 in (base["gamma"], 0.03):
        def third_gain(t):
            p = dict(base, first_pass=(D("first_pass_mtbf"), t))
            return M.dialysis_hours(p, hours=c)["first_pass"] - M.dialysis_hours(dict(p, gamma=g3), hours=c, trains=3)["first_pass"]
        lim = []
        for k, line in ((1, dline), (2, bline)):
            lo_, hi = 10.0, 900.0
            for _ in range(50):
                m = (lo_ + hi) / 2
                lo_, hi = (m, hi) if k * third_gain(m) < line else (lo_, m)
            lim.append(lo_)
        uu = M.unit("first_pass")
        out.append(f"common share of three trains {g3}: third train gains {(M.group(1, 2, uu, .05) - M.group(1, 3, uu, g3)) * Y:.2f} h/a"
                   f" without tank, {third_gain(24):.2f} with; threshold dialysis {lim[0]:.0f} h, both services {lim[1]:.0f} h")
    pre = M.q_group("pretreatment") * Y
    tankboth = o["base"] - o["tank"] + s0 - st["tank"]
    out += [f"soft-water tank for 8 h: sterile service gains {pre * (1 - math.exp(-1)):.2f} h/a",
            f"both services: second line {bline:.2f}, double tank {tankboth:.2f}; bypass must cover {(bline - tankboth) / pre:.2f} of the pretreatment hours to equal the line"]
    write_output(__file__, "g_decision", out)
    return o, st, a


def answers():
    g = D("common_cause_fraction")
    ua, ud = M.unavailability(3000, 48), M.unavailability(20000, 12)
    qa = M.group(1, 2, ua, .08)
    out = [f"exm air: u {ua:.5f}, own {(ua * .92) ** 2:.3e}, common {.08 * ua:.3e}, group {qa:.3e} = {qa * Y:.1f} h;"
           f" dryer {ud:.3e} = {ud * Y:.2f} h; sum {(qa + ud) * Y:.1f} h; one compressor {ua * Y:.0f} h"]
    us = M.unit("sterilizer")
    p4 = M.at_least(4, 4, us)
    q4, q5, q34 = p4, M.group(4, 5, us, g), M.group(3, 4, us, g)
    out += [f"exm service: q 4 of 4 {q4:.5f}, 3 of 4 {q34:.6f}, 4 of 5 {q5:.6f};"
            f" two services of 5 days: {240 * q4:.1f} h; rest {(Y - 240) * q5:.1f} h; share of time {240 / Y:.4f}; 3 of 4 in 240 h {240 * q34:.2f} h;"
            f" 4 of 4 with common share {1 - (1 - us * (1 - g)) ** 4 * (1 - g * us):.4f}"]
    raw = D("raw_water_design_day") / 24
    tc = 12 * math.log(2 * 12 / 2)
    out += [f"exm raw: cover {tc:.1f} h, volume {raw:.3f} x cover = {raw * tc:.0f} m3; no tank 24 h/a; one day of raw water {raw * 24:.1f} m3"]
    tu = D("sterilizer_mtbf")
    out += [f"exr1: one 16 h {M.survival(16, tu):.4f}; five {M.survival(16, tu / 5):.4f}",
            f"exr2: 5 x 8760 / 12 = {5 * Y / 12:.0f} h; 1/sqrt(12) = {1 / math.sqrt(12):.2f}; {5 * Y / (12 + math.sqrt(12)):.0f} to {5 * Y / (12 - math.sqrt(12)):.0f}",
            f"exr3: t_r = {2500 * .01 / .99:.1f} h",
            f"exr5: 3u2-2u3 = {3 * us**2 - 2 * us**3:.6f}, formula {M.at_least(2, 3, us):.6f}",
            f"exr6: single controller {M.unavailability(50000, 24) * Y:.2f} h; sum {21.39 + M.unavailability(50000, 24) * Y:.1f}"]
    c = min(M.cover())
    out += [f"exr7: fixed 8 h: {8 - c:.2f} h; exponential {M.uncovered(8, c):.2f} h; fixed 5 h: 0; exponential {M.uncovered(5, c):.2f}"]
    u10 = M.unavailability(D("first_pass_mtbf"), 240)
    out += [f"exr10: u {u10:.4f}; two trains {M.group(1, 2, u10, g) * Y:.1f}; three {M.group(1, 3, u10, g) * Y:.1f}; two at 24 h {M.q_group('first_pass') * Y:.1f}"]
    ug = M.unit("generator")
    out += [f"self d: generator 2 of 3 {M.at_least(2, 3, ug):.3e}; 2 of 2 {M.at_least(2, 2, ug):.5f} = {M.at_least(2, 2, ug) * Y:.0f} h"]
    up = M.unit("second_pass")
    out += [f"self e: second pass own {(up * .95) ** 2 * Y:.2f} h, common {up * .05 * Y:.2f} h",
            f"self h: 24 h repair, cover 5.6: {math.exp(-c / 24):.2f}; 8 h {math.exp(-c / 8):.2f}; 2 h {math.exp(-c / 2):.3f}"]
    ns = [math.ceil(1 / x ** 2) for x in (.3, .1)]
    out += [f"failures for 30 % and 10 %: {ns}; one train 2500 h: {ns[0] * 2500 / Y:.1f} years, two trains {ns[0] * 1250 / Y:.1f}"]
    write_output(__file__, "z_answers", out)


def main():
    rates(), groups(), hidden(), parts()
    c, big, wt, shift = tank()
    lost = power()
    o, st, days = decision(c, big)
    answers()
    rec = lambda v, unit, note: {"value": float(f"{v:.5g}"), "unit": unit, "note": note, "tag": "computed",        # noqa: E731
                                 "source": "companion/ch33/ch33_results.py, invented failure data", "retrieved": "2026-12-25"}
    publish("ch33", {
        "dialysis_dry_hours_without_tank": rec(M.chain(M.q_group(k) for k in M.DIALYSIS) * Y, "h/a", "dialysis without water, permeate tank not credited"),
        "dialysis_dry_hours_with_tank": rec(sum(wt.values()), "h/a", "the same with the permeate tank credited"),
        "dialysis_dry_hours_second_pretreatment_line": rec(o["second_line"], "h/a", "with the tank and a second pretreatment line"),
        "sterile_reduced_hours": rec(M.chain(M.q_group(k) for k in M.STERILE) * Y, "h/a", "fewer than four sterilizers can run, tank not credited"),
        "sterile_reduced_hours_second_pretreatment_line": rec(st["second_line"], "h/a", "with a second pretreatment line; tank credited to the RO trains only"),
        "dialysis_dry_hours_with_tank_6_to_21": rec(shift, "h/a", "part of dialysis_dry_hours_with_tank between 6 and 21 h, when the stations draw water"),
        "permeate_tank_least_cover": rec(min(c), "h", "shortest time until the permeate tank is empty after production stops, design day"),
        "loads_lost_by_power_interruptions": rec(lost, "1/a", "loads interrupted by a power cut in the design year"),
    })


if __name__ == "__main__":
    main()
