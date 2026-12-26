"""Water and steam properties from IAPWS-IF97, regions 1, 2 and 4.

Source key: iapws_if97 (IAPWS R7-97(2012)). Every coefficient below was extracted by
program from Tables 2, 10, 11 and 34 of the release; test_if97.py proves the result
with the release's own verification tables.

Units everywhere: pressure kPa ABSOLUTE, temperature degrees Celsius, h and u kJ/kg,
s and cp kJ/(kg K), v m3/kg, dryness chi 0..1 (mass of vapour / total mass).
"""
import math
from typing import NamedTuple, Optional

_R = 0.461526        # kJ/(kg K), Eq. (1)
_T0 = 273.15         # K at 0 C
T_CRIT = 647.096 - _T0   # C, Eq. (2)
P_CRIT = 22064.0         # kPa, Eq. (3)
T_MAX_SAT = 350.0        # C; above it saturated states need region 3
T_MAX_VAPOUR = 800.0     # C
P_MAX_LIQUID = 100000.0  # kPa
_EDGE = 1e-6   # relative slack, so that vapour(p, t_sat(p)) and liquid(p, t_sat(p)) work

_REGION1 = (
    (0, -2, 0.14632971213167),
    (0, -1, -0.84548187169114),
    (0, 0, -0.37563603672040e1),
    (0, 1, 0.33855169168385e1),
    (0, 2, -0.95791963387872),
    (0, 3, 0.15772038513228),
    (0, 4, -0.16616417199501e-1),
    (0, 5, 0.81214629983568e-3),
    (1, -9, 0.28319080123804e-3),
    (1, -7, -0.60706301565874e-3),
    (1, -1, -0.18990068218419e-1),
    (1, 0, -0.32529748770505e-1),
    (1, 1, -0.21841717175414e-1),
    (1, 3, -0.52838357969930e-4),
    (2, -3, -0.47184321073267e-3),
    (2, 0, -0.30001780793026e-3),
    (2, 1, 0.47661393906987e-4),
    (2, 3, -0.44141845330846e-5),
    (2, 17, -0.72694996297594e-15),
    (3, -4, -0.31679644845054e-4),
    (3, 0, -0.28270797985312e-5),
    (3, 6, -0.85205128120103e-9),
    (4, -5, -0.22425281908000e-5),
    (4, -2, -0.65171222895601e-6),
    (4, 10, -0.14341729937924e-12),
    (5, -8, -0.40516996860117e-6),
    (8, -11, -0.12734301741641e-8),
    (8, -6, -0.17424871230634e-9),
    (21, -29, -0.68762131295531e-18),
    (23, -31, 0.14478307828521e-19),
    (29, -38, 0.26335781662795e-22),
    (30, -39, -0.11947622640071e-22),
    (31, -40, 0.18228094581404e-23),
    (32, -41, -0.93537087292458e-25),
)

_REGION2_IDEAL = (
    (0, -0.96927686500217e1),
    (1, 0.10086655968018e2),
    (-5, -0.56087911283020e-2),
    (-4, 0.71452738081455e-1),
    (-3, -0.40710498223928),
    (-2, 0.14240819171444e1),
    (-1, -0.43839511319450e1),
    (2, -0.28408632460772),
    (3, 0.21268463753307e-1),
)

_REGION2_RESIDUAL = (
    (1, 0, -0.17731742473213e-2),
    (1, 1, -0.17834862292358e-1),
    (1, 2, -0.45996013696365e-1),
    (1, 3, -0.57581259083432e-1),
    (1, 6, -0.50325278727930e-1),
    (2, 1, -0.33032641670203e-4),
    (2, 2, -0.18948987516315e-3),
    (2, 4, -0.39392777243355e-2),
    (2, 7, -0.43797295650573e-1),
    (2, 36, -0.26674547914087e-4),
    (3, 0, 0.20481737692309e-7),
    (3, 1, 0.43870667284435e-6),
    (3, 3, -0.32277677238570e-4),
    (3, 6, -0.15033924542148e-2),
    (3, 35, -0.40668253562649e-1),
    (4, 1, -0.78847309559367e-9),
    (4, 2, 0.12790717852285e-7),
    (4, 3, 0.48225372718507e-6),
    (5, 7, 0.22922076337661e-5),
    (6, 3, -0.16714766451061e-10),
    (6, 16, -0.21171472321355e-2),
    (6, 35, -0.23895741934104e2),
    (7, 0, -0.59059564324270e-17),
    (7, 11, -0.12621808899101e-5),
    (7, 25, -0.38946842435739e-1),
    (8, 8, 0.11256211360459e-10),
    (8, 36, -0.82311340897998e1),
    (9, 13, 0.19809712802088e-7),
    (10, 4, 0.10406965210174e-18),
    (10, 10, -0.10234747095929e-12),
    (10, 14, -0.10018179379511e-8),
    (16, 29, -0.80882908646985e-10),
    (16, 50, 0.10693031879409),
    (18, 57, -0.33662250574171),
    (20, 20, 0.89185845355421e-24),
    (20, 35, 0.30629316876232e-12),
    (20, 48, -0.42002467698208e-5),
    (21, 21, -0.59056029685639e-25),
    (22, 53, 0.37826947613457e-5),
    (23, 39, -0.12768608934681e-14),
    (24, 26, 0.73087610595061e-28),
    (24, 40, 0.55414715350778e-16),
    (24, 58, -0.94369707241210e-6),
)

_REGION4 = (
    0.11670521452767e4,
    -0.72421316703206e6,
    -0.17073846940092e2,
    0.12020824702470e5,
    -0.32325550322333e7,
    0.14915108613530e2,
    -0.48232657361591e4,
    0.40511340542057e6,
    -0.23855557567849,
    0.65017534844798e3,
)


class State(NamedTuple):
    """Single-phase state: v m3/kg, h kJ/kg, s kJ/(kg K), cp kJ/(kg K), u kJ/kg."""
    v: float
    h: float
    s: float
    cp: float
    u: float


class Saturated(NamedTuple):
    """Both sides of the saturation line; f = liquid, g = vapour, hfg = hg - hf."""
    p: float
    t: float
    hf: float
    hg: float
    hfg: float
    vf: float
    vg: float
    sf: float
    sg: float


class Wet(NamedTuple):
    """Mixture of saturated liquid and vapour with dryness chi."""
    p: float
    t: float
    chi: float
    v: float
    h: float
    s: float
    u: float


class Throttled(NamedTuple):
    """State after throttling at constant h. superheat = t - t_sat(p) in K.

    phase is 'liquid', 'wet' or 'superheated'; chi is None unless phase is 'wet'.
    """
    p: float
    t: float
    superheat: float
    chi: Optional[float]
    h: float
    phase: str


def _number(name, x):
    x = float(x)
    if not math.isfinite(x):
        raise ValueError(f"{name} must be a finite number, got {x}")
    return x


# --- basic equations in the release's own units (MPa, K) ---------------------------------

def _region1(p, T):
    """Eq. (7) and Table 3. Returns (State, speed of sound in m/s)."""
    pi, tau = p / 16.53, 1386.0 / T
    a, b = 7.1 - pi, tau - 1.222
    g = gp = gpp = gt = gtt = gpt = 0.0
    for i, j, n in _REGION1:
        ai, bj = a ** i, b ** j
        g += n * ai * bj
        gp -= n * i * a ** (i - 1) * bj
        gpp += n * i * (i - 1) * a ** (i - 2) * bj
        gt += n * ai * j * b ** (j - 1)
        gtt += n * ai * j * (j - 1) * b ** (j - 2)
        gpt -= n * i * a ** (i - 1) * j * b ** (j - 1)
    rt = _R * T
    state = State(v=rt * pi * gp / (p * 1000), h=rt * tau * gt, s=_R * (tau * gt - g),
                  cp=-_R * tau ** 2 * gtt, u=rt * (tau * gt - pi * gp))
    w2 = 1000 * rt * gp ** 2 / ((gp - tau * gpt) ** 2 / (tau ** 2 * gtt) - gpp)
    return state, math.sqrt(w2)


def _region2(p, T):
    """Eqs. (15) to (17) and Table 12. Returns (State, speed of sound in m/s)."""
    pi, tau = p, 540.0 / T
    g, gt, gtt = math.log(pi), 0.0, 0.0
    for j, n in _REGION2_IDEAL:
        g += n * tau ** j
        gt += n * j * tau ** (j - 1)
        gtt += n * j * (j - 1) * tau ** (j - 2)
    b = tau - 0.5
    rp = rpp = rpt = 0.0
    for i, j, n in _REGION2_RESIDUAL:
        pii, bj = pi ** i, b ** j
        g += n * pii * bj
        rp += n * i * pi ** (i - 1) * bj
        rpp += n * i * (i - 1) * pi ** (i - 2) * bj
        gt += n * pii * j * b ** (j - 1)
        gtt += n * pii * j * (j - 1) * b ** (j - 2)
        rpt += n * i * pi ** (i - 1) * j * b ** (j - 1)
    rt = _R * T
    pigp = 1 + pi * rp
    state = State(v=rt * pigp / (p * 1000), h=rt * tau * gt, s=_R * (tau * gt - g),
                  cp=-_R * tau ** 2 * gtt, u=rt * (tau * gt - pigp))
    w2 = 1000 * rt * pigp ** 2 / (
        (1 - pi ** 2 * rpp) + (pigp - tau * pi * rpt) ** 2 / (tau ** 2 * gtt))
    return state, math.sqrt(w2)


def _region4_p(T):
    """Eq. (30): saturation pressure in MPa."""
    n = (None,) + _REGION4
    th = T + n[9] / (T - n[10])
    a = th ** 2 + n[1] * th + n[2]
    b = n[3] * th ** 2 + n[4] * th + n[5]
    c = n[6] * th ** 2 + n[7] * th + n[8]
    return (2 * c / (-b + math.sqrt(b * b - 4 * a * c))) ** 4


def _region4_T(p):
    """Eq. (31): saturation temperature in K."""
    n = (None,) + _REGION4
    be = p ** 0.25
    e = be ** 2 + n[3] * be + n[6]
    f = n[1] * be ** 2 + n[4] * be + n[7]
    g = n[2] * be ** 2 + n[5] * be + n[8]
    d = 2 * g / (-f - math.sqrt(f * f - 4 * e * g))
    return (n[10] + d - math.sqrt((n[10] + d) ** 2 - 4 * (n[9] + n[10] * d))) / 2


# --- public functions (kPa absolute, C) --------------------------------------------------

P_MIN_SAT = _region4_p(_T0) * 1000   # kPa at 0 C


def p_sat(t):
    """Saturation pressure, kPa absolute, at t in C (0 to 373.946 C)."""
    t = _number("t", t)
    if not 0 <= t <= T_CRIT + 1e-9:
        raise ValueError(f"p_sat: t = {t} C is outside 0 to {T_CRIT:.3f} C")
    return _region4_p(t + _T0) * 1000


def t_sat(p):
    """Saturation temperature, C, at p in kPa absolute (0.6112 to 22064 kPa)."""
    p = _number("p", p)
    if not P_MIN_SAT * (1 - 1e-9) <= p <= P_CRIT * (1 + 1e-9):
        raise ValueError(f"t_sat: p = {p} kPa (absolute) is outside "
                         f"{P_MIN_SAT:.4f} to {P_CRIT:.0f} kPa")
    return max(0.0, _region4_T(p / 1000) - _T0)


def liquid(p, t):
    """Liquid water (region 1): 0 to 350 C, from p_sat(t) to 100 000 kPa absolute."""
    p, t = _number("p", p), _number("t", t)
    if not 0 <= t <= T_MAX_SAT:
        raise ValueError(f"liquid: t = {t} C is outside 0 to {T_MAX_SAT:.0f} C")
    if p > P_MAX_LIQUID:
        raise ValueError(f"liquid: p = {p} kPa is above {P_MAX_LIQUID:.0f} kPa")
    ps = p_sat(t)
    if p < ps * (1 - _EDGE):
        raise ValueError(f"liquid: at t = {t} C water is not liquid at p = {p} kPa (absolute); "
                         f"p_sat = {ps:.4f} kPa")
    return _region1(p / 1000, t + _T0)[0]


def vapour(p, t):
    """Saturated or superheated steam (region 2): 0 to 800 C, 0 < p <= p_sat(t).

    Above 350 C the pressure limit stays at p_sat(350 C) = 16 529 kPa.
    """
    p, t = _number("p", p), _number("t", t)
    if not 0 <= t <= T_MAX_VAPOUR:
        raise ValueError(f"vapour: t = {t} C is outside 0 to {T_MAX_VAPOUR:.0f} C")
    if p <= 0:
        raise ValueError(f"vapour: p = {p} kPa must be positive (absolute pressure)")
    limit = p_sat(min(t, T_MAX_SAT))
    if p > limit * (1 + _EDGE):
        raise ValueError(f"vapour: at t = {t} C the pressure must not exceed {limit:.4f} kPa "
                         f"(absolute), got {p} kPa")
    return _region2(p / 1000, t + _T0)[0]


def saturated(*, p=None, t=None):
    """Saturated liquid and vapour; give exactly one of p (kPa absolute) or t (C), 0 to 350 C."""
    if (p is None) == (t is None):
        raise ValueError("saturated: give exactly one of p= or t=")
    if p is None:
        t = _number("t", t)
        p = p_sat(t)
    else:
        p = _number("p", p)
        t = t_sat(p)
    if t > T_MAX_SAT + 1e-6:
        raise ValueError(f"saturated: t = {t:.3f} C is above {T_MAX_SAT:.0f} C (region 3, not included)")
    f, g = _region1(p / 1000, t + _T0)[0], _region2(p / 1000, t + _T0)[0]
    return Saturated(p, t, f.h, g.h, g.h - f.h, f.v, g.v, f.s, g.s)


def wet(p, chi):
    """Wet steam at p (kPa absolute) with dryness fraction chi from 0 to 1."""
    chi = _number("chi", chi)
    if not 0 <= chi <= 1:
        raise ValueError(f"wet: chi = {chi} is outside 0 to 1")
    q = saturated(p=p)
    v = q.vf + chi * (q.vg - q.vf)
    h = q.hf + chi * q.hfg
    return Wet(q.p, q.t, chi, v, h, q.sf + chi * (q.sg - q.sf), h - q.p * v)


def _t_from_h(h, prop, p, lo, hi):
    """Bisection for t with prop(p, t).h = h; h rises with t."""
    for _ in range(100):
        mid = (lo + hi) / 2
        if prop(p, mid).h < h:
            lo = mid
        else:
            hi = mid
    return (lo + hi) / 2


def throttle(p1, p2, *, chi1=None, t1=None):
    """Throttling from p1 to p2 (kPa absolute) at constant enthalpy.

    Give the inlet as chi1 (dryness, 1 = dry saturated) or as t1 in C (superheated steam
    or liquid; at t_sat(p1) itself the state is not defined by t1, so use chi1).
    Kinetic energy and heat loss are neglected.
    """
    p1, p2 = _number("p1", p1), _number("p2", p2)
    if p2 > p1:
        raise ValueError(f"throttle: p2 = {p2} kPa is above p1 = {p1} kPa")
    if (chi1 is None) == (t1 is None):
        raise ValueError("throttle: give exactly one of chi1= or t1=")
    if chi1 is not None:
        h = wet(p1, chi1).h
    else:
        t1 = _number("t1", t1)
        ts1 = t_sat(p1) if p1 <= P_CRIT else math.inf
        if abs(t1 - ts1) < 1e-6:
            raise ValueError("throttle: t1 equals t_sat(p1); give chi1 instead")
        h = (vapour if t1 > ts1 else liquid)(p1, t1).h
    q = saturated(p=p2)
    if h > q.hg:
        top = vapour(p2, T_MAX_VAPOUR).h
        if h > top:
            raise ValueError("throttle: the outlet is above 800 C")
        t = _t_from_h(h, vapour, p2, q.t, T_MAX_VAPOUR)
        return Throttled(p2, t, t - q.t, None, h, "superheated")
    if h >= q.hf:
        return Throttled(p2, q.t, 0.0, (h - q.hf) / q.hfg, h, "wet")
    if h < liquid(p2, 0).h:
        raise ValueError("throttle: the outlet is below 0 C")
    t = _t_from_h(h, liquid, p2, 0.0, q.t)
    return Throttled(p2, t, t - q.t, None, h, "liquid")


def superheat_after_throttling(p1, p2, *, chi1=None, t1=None):
    """Outlet temperature in C when the throttled steam is superheated; otherwise ValueError."""
    r = throttle(p1, p2, chi1=chi1, t1=t1)
    if r.phase != "superheated":
        raise ValueError(f"the outlet is {r.phase}, not superheated: t = {r.t:.3f} C, chi = {r.chi}")
    return r.t
