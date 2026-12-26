"""Chapter 43, plant side: generator pressure trace, drain, membranes, permeate leak, softener."""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(os.path.dirname(HERE), "design")]
import steam                                    # noqa: E402
from bookdata import read, write_output         # noqa: E402
from design_membrane import temperature_factor  # noqa: E402
from design_site import WATER, langelier        # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
D = lambda key: read("design", key)             # noqa: E731


def save(name, head, rows):
    with open(os.path.join(DATA, name + ".csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(head + "\n" + "\n".join(",".join(f"{x:.5g}" for x in r) for r in rows) + "\n")


# ---------------------------------------------------------------- generator pressure
def demand(t, starts):
    """Steam flow (kg/h) at minute t to machines whose first evacuation begins at `starts`."""
    m, q = D("steam_pulse_masses"), 0.0
    for s in starts:
        x = t - s
        for k in range(3):
            if 4 * k + 2.5 <= x < 4 * k + 4:
                q += m[k] / 1.5 * 60
        if 12 <= x < 17:
            q += D("steam_heating_mass") / 5 * 60
    return q


def storage():
    """kg of steam that the water of both generators gives per kPa of pressure fall, near 800 kPa."""
    a, b = steam.saturated(p=790), steam.saturated(p=800)
    return 2 * D("generator_water_content") * (b.hf - a.hf) / 10 / b.hfg


def trace(starts, heaters=2, minutes=60, dt=0.1):
    """Pressure of the two generators: heat balance of the stored water. Heaters stop at 800 kPa."""
    p, out, water = 800.0, [], 2 * D("generator_water_content")
    base = D("steam_line_condensate") + 4 * D("jacket_steam_flow")
    for i in range(int(minutes / dt) + 1):
        t = i * dt
        out.append((t, p))
        lo, hi = steam.saturated(p=p - 5), steam.saturated(p=p + 5)
        slope = water * (hi.hf - lo.hf) / 10 / ((lo.hfg + hi.hfg) / 2)       # kg per kPa
        make = heaters * D("generator_capacity") if p < 800 else 0.0
        p = min(800.0, p + (make - base - demand(t + dt / 2, starts)) / 60 * dt / slope)
    return out


SPACED, TOGETHER = [0, 10, 20, 30], [0, 0, 20, 30]


# ---------------------------------------------------------------- drain
def manning(d, slope, n=0.012):
    """Full round pipe by gravity, m3/h."""
    return 3600 / n * math.pi / 4 * d * d * (d / 4) ** (2 / 3) * math.sqrt(slope)


def fullest(d, slope, n=0.012):
    """Largest Manning flow of a round pipe, over the depth: (m3/h, depth over diameter, times the full pipe)."""
    best = (0.0, 0.0)
    for i in range(200, 629):
        a = i / 100                                  # wetted angle, rad
        area, wet = d * d / 8 * (a - math.sin(a)), d * a / 2
        q = 3600 / n * area * (area / wet) ** (2 / 3) * math.sqrt(slope)
        best = max(best, (q, (1 - math.cos(a / 2)) / 2))
    return best[0], best[1], best[0] / manning(d, slope, n)


def drain():
    wash = math.pi / 4 * D("filter_diameter") ** 2 * 35
    cool = D("exhaust_cooling_water_per_cycle") / 1000 / D("exhaust_time") * 60
    pumps = 4 * D("vacuum_pump_fresh_water") * 60 / 1000
    return dict(backwash=wash, concentrate=D("first_pass_concentrate_flow"), pumps=pumps, cooling=cool,
                pipe=manning(0.1, 0.01))


def viscosity(t):
    """Water, Pa s (short recalled formula, 1 percent between 0 and 100 C)."""
    return 2.414e-5 * 10 ** (247.8 / (t + 273.15 - 140))


# ---------------------------------------------------------------- membranes with a state for every element
PI = D("softened_osmotic_pressure") / D("softened_tds")


def march(feed, tds, pressure, t, aged_a, aged_b, extra_drop, leak, back=0.05):
    """First-pass train 2:1 x 3; lists of 6 states along the flow. leak: feed m3/h into the permeate of stage 1."""
    tcf, area = temperature_factor(t), D("membrane_element_area")
    a0, b0 = D("membrane_water_permeability"), D("membrane_salt_permeability")
    q, c, p, perm, salt, rows = feed, tds, pressure, 0.0, 0.0, []
    for i in range(6):
        n = 2 if i < 3 else 1
        qe, y, j = q / n, 0.1, 20.0
        for _ in range(9):
            mean = c * -math.log(1 - y) / y
            drop = extra_drop[i] * 0.012 * (qe * (1 - y / 2)) ** 1.7
            wall, bb = math.exp(0.7 * y) * mean, b0 * tcf * aged_b[i]
            for _ in range(2):
                cp = bb * wall / (j + bb)
                j = max(a0 * tcf * aged_a[i] * (p - drop / 2 - back - PI * (wall - cp)), 0.01)
            y = min(max(j * area / 1000 / qe, 1e-4), 0.6)
            j = y * qe * 1000 / area
        made = j * area / 1000 * n
        lost = leak if i == 1 else 0.0
        rows.append(dict(flow=made / n, tds=cp, feed=c, drop=drop))
        perm, salt = perm + made + lost, salt + made * cp + lost * c
        c = (q * c - made * cp - lost * c) / (q - made - lost)
        q, p = q - made - lost, p - drop
    return dict(permeate=perm, tds=salt / perm, rows=rows, drop1=sum(r["drop"] for r in rows[:3]),
                drop2=sum(r["drop"] for r in rows[3:]), out_tds=c, pressure=pressure)


HEALTHY = dict(aged_a=[0.8] * 6, aged_b=[1.5] * 6, extra_drop=[1.0] * 6, leak=0.0)


def run(t=10.0, **state):
    """The controller holds permeate and feed flow; the pressure is what it must become."""
    s = dict(HEALTHY, **state)
    lo, hi = 0.1, 4.0
    for _ in range(26):
        mid = (lo + hi) / 2
        r = march(D("first_pass_pump_flow"), D("first_pass_feed_tds"), mid, t, **s)
        lo, hi = (mid, hi) if r["permeate"] < D("first_pass_permeate_flow") else (lo, mid)
    return r


def normal(r, t):
    """Apparent A and B of the whole train at 25 C from plant readings only."""
    qf, qp, cf = D("first_pass_pump_flow"), r["permeate"], D("first_pass_feed_tds")
    y, tcf, area = qp / qf, temperature_factor(t), 9 * D("membrane_element_area")
    mean = cf * -math.log(1 - y) / y
    ndp = r["pressure"] - (r["drop1"] + r["drop2"]) / 2 - 0.05 - PI * (mean - r["tds"])
    j = qp * 1000 / area
    return j / tcf / ndp, j * r["tds"] / (tcf * (mean - r["tds"])), ndp


def cases():
    a, b = 0.8, 1.5
    return [
        ("summer, healthy", 26.0, {}),
        ("winter, healthy", 10.0, {}),
        ("first stage fouled", 10.0, dict(aged_a=[a * .5, a * .6, a * .7, a, a, a], extra_drop=[3, 2.5, 2, 1, 1, 1])),
        ("last stage scaled", 10.0, dict(aged_a=[a, a, a, a, a * .6, a * .3], aged_b=[b, b, b, b, 1.5 * b, 2 * b],
                                         extra_drop=[1, 1, 1, 1, 2, 3])),
        ("oxidised by chlorine", 10.0, dict(aged_a=[1.3 * a] * 6, aged_b=[5 * b, 4 * b, 3 * b, 3 * b, 3 * b, 3 * b])),
        ("O-ring leaks 0.04 m3/h", 10.0, dict(leak=0.04)),
    ]


def signatures():
    ref = run(10.0)
    a0, b0, _ = normal(ref, 10.0)
    out = []
    for name, t, state in cases():
        r = run(t, **state)
        a, b, ndp = normal(r, t)
        out.append((name, r["pressure"], r["tds"], a / a0, b / b0, r["drop1"] / ref["drop1"], r["drop2"] / ref["drop2"], ndp))
    return out


def probe(leak, aged_b=None):
    """TDS sampled along the permeate tube of ONE first-stage housing, from the closed (feed) end."""
    r = run(10.0, leak=leak, aged_b=aged_b or HEALTHY["aged_b"])
    out, q, s = [], 0.0, 0.0
    for i, e in enumerate(r["rows"][:3]):
        if i == 1 and leak:                          # O-ring between elements 1 and 2
            q, s = q + leak, s + leak * e["feed"]
        for k in range(1, 6):
            out.append((i + k / 5, (s + e["flow"] * e["tds"] * k / 5) / (q + e["flow"] * k / 5)))
        q, s = q + e["flow"], s + e["flow"] * e["tds"]
    return out


def leak_from_salt(q, c, c0, c_in):
    return q * (c - c0) / (c_in - c0)


# ---------------------------------------------------------------- softener
def generator_water(permeate_tds):
    x = D("blowdown_fraction")
    feed = permeate_tds * D("feed_water_tds") / D("first_pass_permeate_tds")
    return feed, feed * (1 + x) / x


def days_to_limit(start, end, limit=500.0):
    """Salt balance of the generator water with constant blowdown: time constant and days until `limit`."""
    tau = 2 * D("generator_water_content") / D("blowdown_design_day")
    return tau, tau * math.log((end - start) / (end - limit))


def softener(health=0.8):
    """Volume between regenerations as set, as the tired resin allows, and the bad share."""
    per_m3 = D("raw_hardness") - D("softener_leakage")
    ready = D("softener_resin_volume") * D("resin_working_capacity") / per_m3
    return ready, health * ready, 1 - health


def index(hardness, base=None):
    """Langelier index of the concentrate when the softened water keeps `hardness`."""
    w, y = dict(WATER["herat"]), D("first_pass_recovery")
    full = D("raw_hardness")
    w = {k: v / (1 - y) for k, v in w.items()}
    w["calcium"] *= hardness / full
    return langelier(w, D("raw_tds") / (1 - y), D("raw_ph") - math.log10(1 - y), 25)


def main():
    out = [f"storage {storage():.4f} kg/kPa"]
    for tag, starts, n in (("spaced", SPACED, 2), ("together", TOGETHER, 2), ("one heater", SPACED, 1)):
        tr = trace(starts, n)
        save("ch43-trace-" + tag.replace(" ", ""), "t,p", tr[::2])
        out.append(f"{tag:11s} lowest {min(p for _, p in tr):6.1f} kPa at minute {min(tr, key=lambda x: x[1])[0]:.1f}")
    base = D("steam_line_condensate") + 4 * D("jacket_steam_flow")
    out += [f"recovery with {n} heaters {(n * 40 - base) / 60 / storage():.1f} kPa/min" for n in (2, 1)]
    d = drain()
    out += [f"{k:12s} {v:8.3f} m3/h" for k, v in d.items()]
    steady = d["concentrate"] + d["pumps"] + d["backwash"]
    out += [f"backwash with pumps and concentrate {steady:.2f}, with one exhaust {steady + d['cooling']:.2f}, "
            f"night {d['backwash'] + d['concentrate']:.2f}"]
    q, depth, ratio = fullest(0.1, 0.01)
    out += [f"fullest flow {q:.2f} m3/h at depth {depth:.2f}, {ratio:.3f} times the full pipe",
            "fullest at n 0.010 0.011 0.012 0.013: " + " ".join(f"{fullest(0.1, 0.01, n)[0]:.1f}" for n in (.010, .011, .012, .013)),
            f"water left over in the exhaust {1000 * (steady + d['cooling'] - q) * D('exhaust_time') / 60:.0f} L"]
    write_output(__file__, "e_trace", out)
    r = run(10.0)
    out = [f"check: pressure {r['pressure']:.4f} MPa, TDS {r['tds']:.3f}, drop {r['drop1'] + r['drop2']:.4f}",
           "case                     MPa    TDS   A/A0   B/B0  dp1/dp1o dp2/dp2o NDP"]
    out += [f"{s[0]:23s} {s[1]:.3f} {s[2]:6.1f} {s[3]:6.2f} {s[4]:6.2f} {s[5]:6.2f} {s[6]:6.2f} {s[7]:6.3f}" for s in signatures()]
    L = run(10.0, leak=0.04)
    out += [f"feed at the leak {L['rows'][1]['feed']:.1f} mg/L; leak by balance "
            f"{leak_from_salt(1.2, L['tds'], r['tds'], L['rows'][1]['feed']):.4f} m3/h"]
    h1 = lambda z: (sum(e["flow"] * e["tds"] for e in z["rows"][:3]) / sum(e["flow"] for e in z["rows"][:3]),
                    sum(e["flow"] for e in z["rows"][:3]))                 # noqa: E731
    c1, q1 = h1(L)
    c3 = sum(e["flow"] * e["tds"] for e in L["rows"][3:]) / sum(e["flow"] for e in L["rows"][3:])
    q3 = sum(e["flow"] for e in L["rows"][3:])
    bad = (q1 * c1 + 0.04 * L["rows"][1]["feed"]) / (q1 + 0.04)
    out += [f"housing 1 {q1 + .04:.4f} m3/h {bad:.1f}; housing 2 {q1:.4f} {c1:.1f}; housing 3 {q3:.4f} {c3:.1f} mg/L"]
    save("ch43-probe", "x,ok,leak,ox", [(a[0], a[1], b[1], c[1]) for a, b, c in
         zip(probe(0), probe(0.04), probe(0, cases()[4][2]["aged_b"]))])
    out += [f"probe {x:.1f} {y:.1f}" for x, y in probe(0.04)]
    out += [f"generator water at permeate {c:.1f}: feed {generator_water(c)[0]:.1f}, water {generator_water(c)[1]:.0f} mg/L"
            for c in (D("first_pass_permeate_tds"), r["tds"], L["tds"])]
    healthy, leaky = generator_water(r["tds"])[1], generator_water(L["tds"])
    tau, days = days_to_limit(healthy, leaky[1])
    need = leaky[0] / (500 - leaky[0])
    out += [f"time constant {tau:.2f} d; limit 500 after {days:.2f} d",
            f"blowdown share that holds 500: {need:.4f}, {need / D('blowdown_fraction'):.2f} times"]
    out += [f"salt passage, first NDP: {s[0]:23s} {s[4] / s[3]:.2f}" for s in signatures()]
    out += [f"viscosity ratio 10 to 26 C {viscosity(10) / viscosity(26):.3f}, power 0.3: {(viscosity(10) / viscosity(26)) ** 0.3:.3f}"]
    write_output(__file__, "f_membrane", out)
    a, b, s = softener()
    out = [f"set volume {a:.2f} m3, real {b:.2f} m3, bad share {s:.2f}, bad volume {a - b:.2f} m3"]
    out += [f"one run lasts {24 * a / D('softened_water_design_day'):.1f} h on the design day"]
    out += [f"index at hardness {h:.0f}: {index(h):.2f}" for h in (5, 27, 100, D("raw_hardness"))]
    out += [f"{n} random samples find it with chance {1 - (1 - s) ** n:.3f}" for n in (1, 5, 10, 14)]
    write_output(__file__, "g_softener", out)
    save("ch43-softener", "v,h", [(v / 10, 5 if v / 10 < b else D("raw_hardness")) for v in range(0, 571)])


if __name__ == "__main__":
    main()
