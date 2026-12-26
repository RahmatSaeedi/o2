"""The Herat equipment moved to Kabul: what the lower air pressure does, what the other water does, one cause at a time."""
import functools
import math

import ch45_model as M
import steam
from bookdata import constant, read, write_output
from design_membrane import temperature_factor
from design_site import silica_solubility

d = functools.lru_cache(None)(lambda k: read("design", k))
k = functools.lru_cache(None)(lambda key: read("design", key + "_kabul"))
G = constant("standard_gravity")


def set_points():
    """Absolute pressures of the cycle; gauge set-points that belong to Herat, copied to Kabul."""
    rows = []
    for name in ("exposure_pressure", "pulse_high_pressure", "pulse_low_pressure"):
        p = d(name)
        gauge = p - d("atmospheric_pressure")
        copied = gauge + k("atmospheric_pressure")
        rows.append((name, p, gauge, copied, p - k("atmospheric_pressure"), steam.t_sat(copied)))
    return rows


def lethal(t):
    return 10 ** ((t - constant("lethality_reference_temperature")) / constant("lethality_reference_z_value"))


def suction(t, p_atm):
    """(P_atm - P_sat) / (rho g), m of water: what the air gives to the suction of the feed pump."""
    w = steam.liquid(max(p_atm, steam.p_sat(t) + 0.01), t)
    return (p_atm - steam.p_sat(t)) * 1000 * w.v / G


def feed_temperature(p_atm, wanted):
    lo, hi = 60.0, 96.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if suction(mid, p_atm) > wanted else (lo, mid)
    return lo


def pump_down(p_atm, capacity=60.0):
    """min, for the first evacuation with a constant suction volume flow (m3/h)."""
    return d("chamber_volume") / capacity * math.log(p_atm / d("pulse_low_pressure")) * 60


EXCESS = 1.12                 # kPa, lowest pressure of the pump above P_sat of the entering water (chapter 21)
LINE, LEAK = 0.0067, 0.13     # relative loss of the DN50 line; leak, kPa/min (chapter 21)
THROUGH = 8.0                 # L/min of water through a pump of 60 m3/h, fresh and returned (chapter 21)


def ring_pressure(water, size=60.0):
    """Lowest pressure (kPa) of a liquid-ring pump of `size` m3/h with fresh water of `water` C; all motor power goes to the water."""
    fresh = d("vacuum_pump_fresh_water")
    rise = d("vacuum_pump_power") * 60 / (fresh * 4.186)
    return steam.p_sat(water + (1 - fresh / (THROUGH * size / 60)) * rise) + EXCESS


def pump_needed(water, p_atm, size=60.0, real=False):
    """Nominal suction flow (m3/h) for the first evacuation; `real` adds the leak and the loss of the line."""
    v, t, lo, pu = d("chamber_volume"), d("evacuation_time"), d("pulse_low_pressure"), ring_pressure(water, size)
    x = 0.0
    if real:
        x, pu = LINE, pu / (1 - LINE) + LEAK * v / (size / 60 * (1 - LINE))
    return v / t * math.log((p_atm - pu) / (lo - pu)) * 60 / (1 - x)


def pump_size(water, p_atm):
    """The size (m3/h) that just fits its own need, with leak and line: the water through the pump grows with the size."""
    s = 60.0
    for _ in range(30):
        s = pump_needed(water, p_atm, s, real=True)
    return s


def coldest(kabul=True):
    """Winter temperature (C) at which the 19 impellers give just the head that the first pass needs."""
    base, lo, hi = M.run(), 5.0, 8.0
    have = HEAD_19[1 if kabul else 0]
    for _ in range(12):
        mid = (lo + hi) / 2
        b = M.run("kabul" if kabul else "herat", change={"raw_water_temperature_winter": mid}, fixed=base)
        need = (b["first_pass_feed_pressure_winter"] - d("pump_suction_pressure")) * 1e6 * steam.liquid(101.325, mid).v / G
        lo, hi = (mid, hi) if need > have else (lo, mid)
    return hi


def motor_factor(z, table=((1500, 0.97), (2000, 0.94))):
    (a, x), (b, y) = table
    return x + (y - x) * (z - a) / (b - a)


def recovery(si, t, polar=None):
    limit = 1 - (polar or d("design_polarisation_factor")) * si / silica_solubility(t)
    return limit, math.floor(limit * 20) / 20


def causes():
    base = M.run()
    si, tw, ts = k("raw_silica"), k("raw_water_temperature_winter"), k("raw_water_temperature_summer")
    t = {"raw_water_temperature_winter": tw, "raw_water_temperature_summer": ts}
    return {"Herat": base,
            "elevation": M.run(elevation=k("site_elevation"), fixed=base),
            "temperature": M.run(change=t, fixed=base),
            "silica": M.run(change={"raw_silica": si}, fixed=base),
            "ions": M.run(water="kabul", fixed=base),
            "Kabul": M.run("kabul", fixed=base)}


SHOW = ("first_pass_recovery", "first_pass_feed_flow", "carbon_contact_time_real", "softener_regenerations_design_day",
        "raw_water_design_day", "first_pass_feed_pressure_winter")


def filter_need(site=""):
    r = k if site else d
    return r("first_pass_feed_flow") + r("softened_water_process_design_day") / 16 * d("process_water_peak_factor")


def checks():
    """(item, what is required, what is installed) in Herat and in Kabul; required <= installed is good."""
    area = math.pi / 4 * d("filter_diameter") ** 2
    contact = d("carbon_contact_time") / 60 * 1000
    vac = 60.0                                                # m3/h, the size named with vacuum_pump_power
    lift = lambda p: p - d("pump_suction_pressure")           # noqa: E731
    same = {
        "sterilizers, units/d": (d("units_design_day"), 4 * d("cycles_per_sterilizer_day") * d("units_per_cycle")),
        "RO train, m3/d in 18 h": (d("permeate_design_day"), 18 * d("first_pass_permeate_flow")),
        "second pass, m3/h": (d("dialysis_loop_flow"), d("second_pass_permeate_flow")),
        "tanks, m3 usable": (d("tank_balancing_volume") + d("tank_reserve_volume"), d("permeate_tank_volume") * d("tank_usable_fraction")),
        "chamber wall, MPa outside": (d("chamber_design_external_pressure"), d("chamber_allowed_external_pressure"))}
    out = {n: (a, a, b) for n, (a, b) in same.items()}
    out["door force, kN"] = (d("door_load_operating"), k("door_load_operating"), d("door_load_design"))
    out["vacuum pump, m3/h"] = (d("vacuum_pump_capacity_needed"), k("vacuum_pump_capacity_needed"), vac)
    out["same, summer water, line and leak"] = (pump_size(26, d("atmospheric_pressure")), pump_size(22, k("atmospheric_pressure")), vac)
    out["filter, m3/h"] = (filter_need(), filter_need("k"), area * d("filter_velocity"))
    out["carbon, L"] = (d("first_pass_feed_flow") * contact, k("first_pass_feed_flow") * contact, d("carbon_volume_total"))
    c = d("resin_working_capacity") * d("softener_resin_volume") / 1000
    out["softener, kg/d at one regeneration"] = (d("hardness_load_design_day"), k("hardness_load_design_day"), c)
    head = lambda p, t: lift(p) * 1e6 * steam.liquid(101.325, t).v / G      # noqa: E731
    out["high-pressure pump, m of head"] = (head(d("first_pass_feed_pressure_winter"), 10.0), head(k("first_pass_feed_pressure_winter"), 8.0),
                                            *HEAD_19)
    out["steam generators, kg/h"] = (d("generator_margin") * d("steam_peak_quarter_hour"),) * 2 + (d("generators_duty") * d("generator_capacity"),)
    return {n: r if len(r) == 4 else (*r, r[2]) for n, r in out.items()}


def power():
    """Hydraulic kW of the high-pressure pump, Herat and Kabul."""
    return [r("first_pass_pump_flow") * (r("first_pass_feed_pressure_winter") - d("pump_suction_pressure")) / 3.6 for r in (d, k)]


HEAD_19 = (113.1, 112.0)      # m, 19 impellers at 1.9 and 2.0 m3/h, read from the maker's booklet (chapter 29)


def studio_pump(z, si, hard, tw):
    """The membrane program with the water of the third town; head that the pump must give at 1.9 m3/h."""
    b = M.run(change={"raw_silica": si, "raw_water_temperature_winter": tw}, elevation=z, fixed=M.run(),
              water=M.harder(hard / d("raw_hardness")))
    p = b["first_pass_feed_pressure_winter"]
    return dict(pressure=p, head=(p - d("pump_suction_pressure")) * 1e6 * steam.liquid(101.325, tw).v / G, raw_program=b["raw_water_design_day"])


def studio():
    """Third town of the design studio: 2550 m, its own water; only formulas that the reader has."""
    from design_base import atmosphere_kpa
    z, si, hard, tw = 2550.0, 18.0, 150.0, 6.0
    p = atmosphere_kpa(z)
    lim, y = recovery(si, tw)
    feed = d("first_pass_permeate_flow") / y
    soft = d("permeate_design_day") / y - d("second_pass_concentrate_design_day") + d("softened_water_process_design_day")
    regen = soft * hard / 1000 / (d("resin_working_capacity") * d("softener_resin_volume") / 1000)
    raw = soft * (1 + 7 * hard / 1000 / d("resin_working_capacity")) + d("filter_backwash_design_day")
    return dict(p=p, gauge=d("exposure_pressure") - p, copied=steam.t_sat(d("exposure_pressure_gauge") + p),
                boil=steam.t_sat(p), suction=suction(90, p), t_feed=feed_temperature(p, suction(90, d("atmospheric_pressure"))),
                solubility=silica_solubility(tw), limit=lim, recovery=y, feed=feed, contact=d("carbon_volume_total") / 1000 / feed * 60,
                soft=soft, regen=regen, raw=raw, tcf=temperature_factor(d("raw_water_temperature_winter")) / temperature_factor(tw),
                motor=motor_factor(z, ((2500, 0.90), (3000, 0.86))), **studio_pump(z, si, hard, tw), door=(d("exposure_pressure") - p) * math.pi / 4,
                pressure_10=studio_pump(z, si, hard, 10.0)["pressure"], ring=ring_pressure(20, 80), vacuum=pump_needed(20, p, 80))


def revised():
    """The first pump and the first beds against the REVISED design (chapters 27 to 29): only reads and divides."""
    w = functools.partial(read, "revised_water")
    head = lambda p, t: (p - d("pump_suction_pressure")) * 1e6 * steam.liquid(101.325, t).v / G      # noqa: E731
    need = head(w("first_pass_feed_pressure_winter"), 10.0), head(w("first_pass_feed_pressure_winter_kabul"), 8.0)
    y, back = w("first_winter_recovery_kabul"), d("second_pass_permeate_flow") * (1 / d("second_pass_recovery") - 1)
    bed = w("carbon_volume_total") / 1000 * 60
    first = d("chamber_shell_mass") + d("jacket_shell_mass") + 2 * d("door_mass")
    dh = d("supply_enthalpy") - steam.saturated(p=d("exposure_pressure")).hf
    wall = read("revised_vessel", "chamber_allowed_external_pressure_yield") / checks()["chamber wall, MPa outside"][0]
    door = 300.0 / (steam.p_sat(read("revised_steam", "operating_set_point")) - d("atmospheric_pressure"))
    return dict(wall=wall, door=door, need=need, first_pump=[a / b for a, b in zip(HEAD_19, need)], margin=w("high_pressure_pump_margin_kabul"),
                contact=bed / (d("first_pass_permeate_flow") / y - back),
                contact_off=bed / (w("permeate_flow_second_pass_off_kabul") / w("recovery_second_pass_off_kabul")),
                ring_steam=(DRAWN_MASS - first) * d("steel_heat_capacity") * (d("exposure_temperature") - d("room_temperature")) / dh)


DRAWN_MASS = 1401.0           # kg, all parts of the pressure vessel on the drawings (chapter 35)


def main():
    out = ["A  set-point: absolute, gauge Herat, copied gauge gives in Kabul, right gauge in Kabul, T_sat of the copy"]
    out += [f"   {n:22s}" + "".join(f"{x:9.2f}" for x in r) for n, *r in set_points()]
    tc = set_points()[0][5]
    out += [f"   lethal rate {lethal(134):.2f} -> {lethal(tc):.2f}, ratio {lethal(tc) / lethal(134):.3f}; "
            f"4 min: {4 * lethal(134):.1f} -> {4 * lethal(tc):.1f}"]
    h, q = suction(90, d("atmospheric_pressure")), suction(90, k("atmospheric_pressure"))
    out += [f"B  suction from the air at 90 C: {h:.2f} m, {q:.2f} m, lost {h - q:.2f} m; same suction at {feed_temperature(k('atmospheric_pressure'), h):.1f} C"]
    out += [f"   P_sat(90) {steam.p_sat(90):.2f} kPa, density {1 / steam.liquid(101.325, 90).v:.1f}",
            f"C  first evacuation at 60 m3/h: {pump_down(d('atmospheric_pressure')):.2f} and {pump_down(k('atmospheric_pressure')):.2f} min",
            f"   P_sat of the seal water at 26 and 22 C: {steam.p_sat(26):.2f}, {steam.p_sat(22):.2f} kPa; 10 kPa at {steam.t_sat(10):.1f} C",
            f"D  motor factor at 40 C, 1791 m: {motor_factor(1791):.3f}"]
    out += ["E  causes: recovery, feed m3/h, contact min, regenerations/d, raw m3/d, pressure MPa"]
    out += [f"   {n:12s}" + "".join(f"{b[s]:9.4g}" for s in SHOW) for n, b in causes().items()]
    out += ["F  required Herat, required Kabul, installed, installed/required"]
    out += [f"   {n:42s}{a:8.4g}{b:8.4g}{c:8.4g}{c / a:7.3f}{e / b:7.3f}" for n, (a, b, c, e) in checks().items()]
    out += ["   high-pressure pump, hydraulic kW: %.3f and %.3f" % tuple(power())]
    pa, pk = d("atmospheric_pressure"), k("atmospheric_pressure")
    out += ["   vacuum pump: water C, air kPa, lowest kPa, needed m3/h, with line and leak"]
    out += [f"      {n:24s}{ring_pressure(w, s):6.2f}{pump_needed(w, p, s):7.1f}{pump_needed(w, p, s, True):7.1f}"
            for n, w, p, s in (("Herat, 60", 26, pa, 60), ("only altitude, 60", 26, pk, 60), ("Kabul, 60", 22, pk, 60),
                               ("Herat, 80", 26, pa, 80), ("Kabul, 80", 22, pk, 80))]
    out += [f"   coldest water for the 19 impellers: Kabul {coldest():.1f} C, Herat {coldest(False):.1f} C"]
    out += ["G  recovery for the silica of the Kabul basin report (8 C)"]
    for si in (21.0, 25.4, 28.0, 30.0, 34.0):
        lim, y = recovery(si, 8.0)
        out += [f"   {si:5.1f} mg/L: limit {lim:.3f}, step {y:.2f}, contact {290 / 1200 * y * 60:.2f} min, carbon for 10 min {1200 / y / 6:.0f} L"]
    out += ["H  studio"] + [f"   {a:12s}{b:.4g}" for a, b in studio().items()]
    r = revised()
    out += ["I  first list against the revised design",
            "   head with 1:1:1: Herat {:.1f}, Kabul {:.1f} m; 19 impellers {:.3f} and {:.3f}".format(*r["need"], *r["first_pump"]),
            f"   about 23 impellers in Kabul: margin {r['margin']:.3f}",
            f"   340 L in Kabul: recovery 0.55 {r['contact']:.1f} min; second pass off {r['contact_off']:.1f} min",
            f"   cold start, all metal of the drawings hot: {r['ring_steam']:.1f} kg more for each machine"]
    out += [f"   ratio for the wall with yielding counted {r['wall']:.2f}, for the door lock at the revised set-point {r['door']:.2f}"]
    write_output(__file__, "c_kabul", M.fold(out))


if __name__ == "__main__":
    main()
