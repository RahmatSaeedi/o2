"""Chapter 19: steam of one cycle at 134 C, from the energy balance of each admission.

    python companion/ch19/ch19_cycle.py

Equations: m_s = m_f + m_c (mass) and
           m_c (h_in - h_l) = m2 u2 - m1 u1 - m_f h_in + Q (energy).
The inputs are the assumed values of companion/design; everything else is calculated again here.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bookdata import publish, read, write_output          # noqa: E402
from steam import saturated, wet                          # noqa: E402


def D(key):
    return read("design", key)


# [start: admission]
def admission(volume, p1, p2, h_in, heat):
    """Steam (kg) that fills the space and steam that condenses, from p1 to p2 (kPa absolute)."""
    s1, s2 = saturated(p=p1), saturated(p=p2)
    m1, m2 = volume / s1.vg, volume / s2.vg
    u1, u2 = s1.hg - p1 * s1.vg, s2.hg - p2 * s2.vg
    fill = m2 - m1
    condensed = (m2 * u2 - m1 * u1 - fill * h_in + heat) / (h_in - s2.hf)
    return fill, condensed
# [end: admission]


def inputs(**change):
    """The assumed inputs of the project, with changes for a sensitivity test."""
    x = dict(volume=D("chamber_volume"), units=D("chamber_units"), steel=D("load_steel_per_unit"),
             textile=D("load_textile_per_unit"), carriage=D("load_carriage_mass"),
             cs=D("steel_heat_capacity"), ct=D("textile_heat_capacity"), door=2 * D("door_mass"),
             t0=D("room_temperature"), td0=D("door_start_temperature"), share=D("pulse_approach_fraction"),
             keep=D("retained_condensate_fraction"), low=D("pulse_low_pressure"), high=D("pulse_high_pressure"),
             n=D("vacuum_pulses"), p_supply=D("sterilizer_supply_pressure"), chi=D("supply_dryness"),
             t_exp=D("exposure_temperature"), last_from="low", share_door=None)
    x.update(change)
    return x


def cycle(**change):
    """All admissions. `last_from`: pressure before heating, "low" (project) or "high" (no fourth evacuation)."""
    x = inputs(**change)
    c_load = (x["units"] * x["steel"] + x["carriage"]) * x["cs"] + x["units"] * x["textile"] * x["ct"]
    c_door = x["door"] * x["cs"]
    h_in = wet(x["p_supply"], x["chi"]).h
    p_exp = saturated(t=x["t_exp"]).p
    t_load, t_door, rows = x["t0"], x["td0"], []
    steps = [(x["low"], x["high"], x["share"])] * x["n"]
    steps.append((x["low"] if x["last_from"] == "low" else x["high"], p_exp, 1.0))
    for k, (p1, p2, share) in enumerate(steps):
        s2 = saturated(p=p2)
        sd = share if share == 1 or x["share_door"] is None else x["share_door"]
        up_load, up_door = share * (s2.t - t_load), sd * max(0.0, s2.t - t_door)   # a hotter door takes no steam
        q_load, q_door = c_load * up_load, c_door * up_door
        t_load, t_door = t_load + up_load, t_door + up_door
        fill, cond = admission(x["volume"], p1, p2, h_in, q_load + q_door)
        rows.append(dict(p1=p1, p2=p2, fill=fill, cond=cond, steam=fill + cond, q_load=q_load, q_door=q_door,
                         t_load=t_load, t_door=t_door))
        evacuated_again = k < x["n"] - 1 or (k == x["n"] - 1 and x["last_from"] == "low")
        if evacuated_again:
            drop = x["keep"] * cond * s2.hfg / (c_load + c_door) if c_load + c_door else 0.0
            t_load, t_door = t_load - drop, t_door - drop
            rows[-1]["drop"] = drop
    return dict(rows=rows, c_load=c_load, c_door=c_door, h_in=h_in, p_exp=p_exp,
                steam=sum(r["steam"] for r in rows), fill=sum(r["fill"] for r in rows),
                cond=sum(r["cond"] for r in rows), q_load=sum(r["q_load"] for r in rows),
                q_door=sum(r["q_door"] for r in rows))


def jacket():
    """Heat loss (kW) of the hot sterilizer and its steady steam flow (kg/h)."""
    t, t0 = D("exposure_temperature"), D("room_temperature")
    r1 = (D("jacket_inside_diameter") + 2 * D("jacket_wall_nominal")) / 2000
    r2 = r1 + D("jacket_insulation_thickness") / 1000
    length = D("chamber_inside_length") / 1000
    r_ins = math.log(r2 / r1) / (2 * math.pi * D("insulation_conductivity") * length)
    r_air = 1 / (D("outside_film_coefficient") * 2 * math.pi * r2 * length)
    side = (t - t0) / (r_ins + r_air) / 1000
    area = 2 * math.pi / 4 * (D("door_gasket_diameter") / 1000) ** 2
    doors = D("door_loss_coefficient") * area * (t - t0) / 1000
    h_in = wet(D("sterilizer_supply_pressure"), D("supply_dryness")).h
    flow = (side + doors) * 3600 / (h_in - saturated(t=t).hf)
    return dict(r1=r1, r2=r2, r_ins=r_ins, r_air=r_air, side=side, doors=doors, area=area, loss=side + doors, flow=flow)


def night(hours):
    """Machine switched off: temperature (C), steam (kg) to heat it again, steam (kg) to keep it hot."""
    j, t, t0 = jacket(), D("exposure_temperature"), D("room_temperature")
    heat_capacity = (D("chamber_shell_mass") + D("jacket_shell_mass") + 2 * D("door_mass")) * D("steel_heat_capacity")
    tau = heat_capacity * (t - t0) / j["loss"] / 3600                                    # h
    dh = wet(D("sterilizer_supply_pressure"), D("supply_dryness")).h - saturated(t=t).hf
    now = t0 + (t - t0) * math.exp(-hours / tau)
    return dict(tau=tau, t=now, reheat=heat_capacity * (t - now) / dh, hold=j["flow"] * hours, capacity=heat_capacity)


def admission_small_steps(volume, p1, p2, h_in, heat, n=400):
    """Second route: the condensate of each small step leaves at the pressure of that step, not at p2."""
    total = 0.0
    p = [p1 + (p2 - p1) * i / n for i in range(n + 1)]
    for a, b in zip(p, p[1:]):
        total += sum(admission(volume, a, b, h_in, heat / n))
    return total


def main():
    c = cycle()
    s = saturated(p=150)
    lines = ["THE PROJECT CYCLE", f"C_load {c['c_load']:.2f} kJ/K  C_door {c['c_door']:.2f} kJ/K  h_in {c['h_in']:.2f} kJ/kg"]
    for i in (10, 150, c["p_exp"]):
        q = saturated(p=i)
        lines.append(f"p {i:7.2f} kPa: t {q.t:.3f} vg {q.vg:.4f} hg {q.hg:.2f} hf {q.hf:.2f} ug {q.hg - i * q.vg:.2f}")
    for r in c["rows"]:
        lines.append(f"{r['p1']:5.0f}->{r['p2']:5.1f}: fill {r['fill']:.4f} cond {r['cond']:.4f} steam {r['steam']:.4f} kg"
                     f"  T {r['t_load']:.2f} {r['t_door']:.2f}")
        lines.append(f"      heat load {r['q_load']:.0f}, doors {r['q_door']:.0f} kJ, cooling after {r.get('drop', 0):.2f} K")
    lines.append(f"chamber steam {c['steam']:.4f}  fill {c['fill']:.4f}  condensed {c['cond']:.4f} kg")
    lines.append(f"heat to load {c['q_load']:.0f} kJ, to doors {c['q_door']:.0f} kJ")
    j = jacket()
    occ = D("sterilizer_occupied_time")
    lines += [f"jacket: r1 {j['r1']:.4f} r2 {j['r2']:.4f} m, R {j['r_ins']:.4f} + {j['r_air']:.4f} K/W",
              f"  side {j['side'] * 1000:.1f} W, doors {j['doors'] * 1000:.1f} W, flow {j['flow']:.4f} kg/h",
              f"  in {occ:.0f} min {j['flow'] * occ / 60:.3f} kg, in 4 min {j['flow'] * 4 / 60:.4f} kg",
              f"all steam {c['steam'] + j['flow'] * occ / 60:.4f} kg"]
    write_output(__file__, "a_cycle", lines)

    lines = ["TEST OF THE LAST ADMISSION (three evacuations in the timetable)"]
    hi = cycle(last_from="high")
    r = hi["rows"][-1]
    lines += [f"heating from 10 kPa (project)  {c['rows'][-1]['steam']:.3f} kg, chamber {c['steam']:.3f} kg",
              f"heating from 150 kPa           {r['steam']:.3f} kg, chamber {hi['steam']:.3f} kg"
              f" ({100 * (1 - hi['steam'] / c['steam']):.1f} % less)", "",
              "ONE INPUT CHANGED: chamber steam kg, first pulse kg, largest flow kg/h"]
    cases = [("as in the project", {}), ("steel 4 kg/unit", dict(steel=4)), ("steel 12 kg/unit", dict(steel=12)),
             ("share 0.5", dict(share=.5)), ("share 0.9", dict(share=.9)),
             ("doors start at 60 C", dict(td0=60)), ("doors start at 110 C", dict(td0=110)), ("doors start at 118 C", dict(td0=118)),
             ("doors only: share 0.59", dict(share_door=.59)), ("doors only: share 0.37", dict(share_door=.37)),
             ("doors only: share 0.29", dict(share_door=.29)),
             ("doors half the mass", dict(door=D("door_mass"))),
             ("no doors", dict(door=0)), ("empty chamber with doors", dict(units=0, carriage=0)),
             ("retained 0.1", dict(keep=.1)), ("retained 0.4", dict(keep=.4)),
             ("dryness 0.90", dict(chi=.90)), ("dryness 1.00", dict(chi=1.0)),
             ("pulse to 120 kPa", dict(high=120)), ("pulse to 200 kPa", dict(high=200)),
             ("2 pulses", dict(n=2)), ("4 pulses", dict(n=4))]
    for name, ch in cases:
        q = cycle(**ch)
        m1 = q["rows"][0]["steam"]
        lines.append(f"{name:26s} {q['steam']:7.3f} {m1:7.3f} {m1 / 1.5 * 60 + j['flow']:7.1f}")
    lines += ["", "SECOND ROUTE: condensate leaves at the pressure of the moment"]
    for r in c["rows"]:
        two = admission_small_steps(D("chamber_volume"), r["p1"], r["p2"], c["h_in"], r["q_load"] + r["q_door"])
        lines.append(f"{r['p1']:5.0f}->{r['p2']:5.1f}: {r['steam']:.4f} and {two:.4f} kg ({100 * (two / r['steam'] - 1):+.2f} %)")
    lines += ["", "SWITCHED OFF: hours, temperature C, steam to reheat kg, steam to keep hot kg"]
    for h in (3, 7, 13.2, 24, 168):
        q = night(h)
        lines.append(f"  {h:6.1f} {q['t']:6.1f} {q['reheat']:6.1f} {q['hold']:6.1f}")
    lines.append(f"  heat capacity {q['capacity']:.1f} kJ/K, time constant {q['tau']:.1f} h")
    write_output(__file__, "b_tests", lines)


if __name__ == "__main__":
    main()
