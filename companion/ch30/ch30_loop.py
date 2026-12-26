"""Chapter 30: hydraulics of the rinse loop, its pump and its temperature."""
import math

from ch30_tank import d
from ch06.ch06_flow import water

G = 9.80665
TUBES = (16.0, 22.1, 34.8, 47.5, 60.2)       # inside diameter, mm


# [start: tube]
def choose(draw, u_min, u_max=1.5, tubes=TUBES):
    """Smallest tube in which draw + return flow stays below u_max. Returns d (mm), return flow, supply flow (m3/h)."""
    for dia in tubes:
        area = math.pi / 4 * (dia / 1000) ** 2
        back = u_min * area * 3600
        if (draw + back) / 3600 / area <= u_max:
            return dia, back, draw + back
# [end: tube]


def swamee(re, rel):
    return 64 / re if re < 2300 else 0.25 / math.log10(rel / 3.7 + 5.74 / re ** 0.9) ** 2


def line(q, dia_mm, length, t):
    """q in m3/h -> velocity, Reynolds number, f, pressure drop (kPa), wall shear stress (Pa)."""
    rho, mu = water(t)[:2]
    dia = dia_mm / 1000
    u = q / 3600 / (math.pi / 4 * dia * dia)
    re = rho * u * dia / mu
    f = swamee(re, 1.5e-6 / dia)
    return u, re, f, f * length / dia * rho * u * u / 2 / 1000, f * rho * u * u / 8


def head(pressure_kpa, rho=998.0):
    return pressure_kpa * 1000 / rho / G


def npsha(p_atm, p_vap, rho, height, loss):
    return (p_atm - p_vap) * 1000 / rho / G + height - loss


class Pump:
    """H = s^2 H0 - a V^2, V in m3/h (chapter 6)."""

    def __init__(self, h0=31.0, duty=(4.0545, 25.983)):
        self.h0, self.a = h0, (h0 - duty[1]) / duty[0] ** 2

    def head(self, q, s=1.0):
        return s * s * self.h0 - self.a * q * q

    def speed(self, q, h):
        return math.sqrt((h + self.a * q * q) / self.h0)


def loop():
    """Design numbers of the rinse loop, as in the project: supply flow assumed along the whole length."""
    t, length, pe = d("permeate_tank_temperature_winter"), d("rinse_loop_length"), d("loop_end_pressure")
    dia, back, supply = choose(d("rinse_peak_draw"), d("loop_minimum_velocity"))
    u, re, f, dp, tau = line(supply, dia, length, t)
    h = head(dp + pe)
    power = supply / 3600 * 998 * G * h / d("small_pump_efficiency") / 1000
    return dict(dia=dia, back=back, supply=supply, u=u, re=re, f=f, dp=dp, tau=tau, head=h, power=power,
                volume=math.pi / 4 * (dia / 1000) ** 2 * length * 1000, t=t, length=length, pe=pe)


def states(half=60.0, pump=None):
    """Three states with the users at mid-length: name, supply, return, dp supply, dp return, head needed, valve Kv."""
    L = loop()
    pump = pump or Pump(duty=(L["supply"], L["head"]))
    out = []
    for name, draw in (("peak draw", d("rinse_peak_draw")), ("one washer", 1.0), ("no draw", 0.0)):
        qs = L["back"] + draw
        a, b = line(qs, L["dia"], half, L["t"]), line(L["back"], L["dia"], half, L["t"])
        h = head(L["pe"] + a[3])
        drop = L["pe"] - b[3]
        out.append(dict(name=name, supply=qs, ret=L["back"], us=a[0], ur=b[0], dps=a[3], dpr=b[3], head=h, valve=drop,
                        kv=L["back"] / math.sqrt(drop / 100), speed=pump.speed(qs, h),
                        hydraulic=qs / 3600 * (L["pe"] + a[3])))
    return out


def fixed_speed(half=60.0, pump=None):
    """No draw, full speed. The valve still holds the pressure before itself, so the user pressure rises.
    Returns flow (m3/h), velocity (m/s), pressure at the users (kPa)."""
    L = loop()
    pump = pump or Pump(duty=(L["supply"], L["head"]))
    valve = L["pe"] - line(L["back"], L["dia"], half, L["t"])[3]          # set point of the back-pressure valve
    lo, hi = 0.1, 9.0
    for _ in range(80):
        q = (lo + hi) / 2
        need = head(valve + 2 * line(q, L["dia"], half, L["t"])[3])
        lo, hi = (q, hi) if pump.head(q) > need else (lo, q)
    u, _, _, drop, _ = line(q, L["dia"], half, L["t"])
    return q, u, valve + drop


def steel_mass(length):
    """kg of the 34.8 mm tube with a wall of 1.65 mm."""
    return math.pi * (0.01905 ** 2 - 0.0174 ** 2) * length * d("steel_density")


# ---- heat ------------------------------------------------------------------
def insulated_loss(r1, r2, k, h_out):
    """W/(m K) of an insulated tube."""
    return 1 / (math.log(r2 / r1) / (2 * math.pi * k) + 1 / (h_out * 2 * math.pi * r2))


def warm_up(power, capacity, ua, t0, t1, ambient):
    """Seconds to go from t0 to t1: C dT/dt = P - UA (T - Ta)."""
    tau, top = capacity / ua, ambient + power / ua
    return tau * math.log((top - t0) / (top - t1))
