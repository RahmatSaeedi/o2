"""Appendix B: writes the printed tables (appendices/B/_B-t-*.qmd) from companion/steam.

    python companion/appB/appB_tables.py            (writes the files; seconds)

Nobody edits those files by hand: test_appB.py compares them with this program.
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from appB_interp import P_ROWS, SUPER_P, T_ROWS, T_SUPER, error_rows, super_errors  # noqa: E402
from appB_transport import saturated_transport  # noqa: E402
from bookdata import ROOT, constant, read  # noqa: E402
from ch04.ch04_states import atmosphere, slope  # noqa: E402
from steam import p_sat, saturated, t_sat, throttle, vapour  # noqa: E402

FOLDER = os.path.join(ROOT, "appendices", "B")
P0 = constant("standard_atmosphere_pressure")
P_H, P_K = read("design", "atmospheric_pressure"), read("design", "atmospheric_pressure_kabul")
HERAT, KABUL = constant("elevation_herat"), constant("elevation_kabul")
IF97 = "[IF97]{.ltr}"
NOTE = "<!-- Written by companion/appB/appB_tables.py. Do not edit. -->\n\n"


def sig(x, n=5):
    """n significant digits, never in scientific notation."""
    if x == 0:
        return "0"
    whole = len(str(int(abs(x)))) if abs(x) >= 1 else 0
    if whole == 0:
        whole = -(len(f"{abs(x):.12f}".split(".")[1]) - len(f"{abs(x):.12f}".split(".")[1].lstrip("0")))
    text = f"{x:.{max(n - whole, 0)}f}"
    return text


def minus(text):
    return f"$-{text[1:]}$" if text.startswith("-") else text


def table(head, rows, caption, label, widths=None):
    n = len(head)
    widths = widths or [1] * n
    line = "|" + "|".join(":" + "-" * (w * 6) + ":" for w in widths) + "|"
    body = "\n".join("| " + " | ".join(r) + " |" for r in rows)
    return f"| {' | '.join(head)} |\n{line}\n{body}\n\n: {caption} {{#tbl-app-b-{label}}}\n"


def mark(text, on):
    return f"**{text}**" if on else text


def saturated_row(q, first, second, vf=True):
    return [first, second] + ([f"{q.vf:.7f}"] if vf else []) + [
        sig(q.vg), f"{q.hf:.1f}", f"{q.hfg:.1f}", f"{q.hg:.1f}", f"{q.sf:.4f}", f"{q.sg:.4f}"]


H = [r"$v_v$ $\mathrm{\frac{m^3}{kg}}$", r"$h_l$ $\mathrm{\frac{kJ}{kg}}$", r"$h_{fg}$ $\mathrm{\frac{kJ}{kg}}$",
     r"$h_v$ $\mathrm{\frac{kJ}{kg}}$", r"$s_l$ $\mathrm{\frac{kJ}{kg\,K}}$", r"$s_v$ $\mathrm{\frac{kJ}{kg\,K}}$"]
VL = r"$v_l$ $\mathrm{\frac{m^3}{kg}}$"
TH, PH, TS = r"$T$ $\mathrm{^\circ C}$", r"$P$ $\mathrm{kPa}$", r"$T_{\mathrm{sat}}$ $\mathrm{^\circ C}$"
PS = r"$P_{\mathrm{sat}}$ $\mathrm{kPa}$"


def by_temperature():
    rows = [saturated_row(q, f"{t:g}", sig(q.p)) for t in T_ROWS for q in [saturated(t=t)]]
    rows[0][3 + 1] = "0.0"
    rows[0][3 + 4] = "0.0000"
    return table([TH, PS, VL] + H, rows,
                 f"آب و بخار اشباع بر حسب دما، از {IF97}. فشار مطلق است. درون‌یابی با @eq-app-b-linear و برای "
                 r"$P_{\mathrm{sat}}$ و $v_v$ با @eq-app-b-logline", "temperature", [4, 5, 6, 5, 5, 5, 5, 5, 5])


def pressure_rows():
    return P_ROWS


def by_pressure():
    special = {P_K, P_H, P0, round(p_sat(134), 2)}
    rows = [saturated_row(q, mark(sig(p, 5) if p in special else f"{p:g}", p in special), f"{q.t:.2f}", vf=False)
            for p in pressure_rows() for q in [saturated(p=p)]]
    return table([PH, TS] + H, rows,
                 f"آب و بخار اشباع بر حسب فشار مطلق، از {IF97}. سطرهای پررنگ به ترتیب فشار جو استاندارد در کابل، در هرات و "
                 "در سطح دریا و فشار اشباع ۱۳۴ درجه‌اند. درون‌یابی با @eq-app-b-linear است، برای $v_v$ با @eq-app-b-inverse و "
                 r"در فشارهای کمتر از ۱۰۰ کیلوپاسکال، برای $T_{\mathrm{sat}}$، $h_l$، $s_l$ و $s_v$ با خط راست بر حسب $\ln P$",
                 "pressure", [5, 5, 5, 5, 5, 5, 5, 5])


def exposure():
    temps = sorted([115, 121.1] + list(range(116, 141)))
    rows = [[mark(f"{t:g}", t in (121.1, 134)), f"{q.p:.1f}", f"{slope(t):.2f}", f"{q.p - P0:.1f}", f"{q.p - P_H:.1f}",
             f"{q.p - P_K:.1f}", f"{q.vg:.4f}", f"{q.hfg:.1f}"] for t in temps for q in [saturated(t=t)]]
    return table([TH, PS, r"$\frac{\mathrm dP_{\mathrm{sat}}}{\mathrm dT}$ $\mathrm{\frac{kPa}{K}}$",
                  r"$P_g$ سطح دریا", r"$P_g$ هرات", r"$P_g$ کابل", H[0], H[2]], rows,
                 "ویژگی‌های بخار اشباع از ۱۱۵ تا ۱۴۰ درجه، با گام یک درجه. این جدول معیار چرخه استریل‌سازی نیست. فشار نسبی از "
                 "@eq-app-b-gauge با جو استاندارد و شیب از @eq-app-b-clapeyron است. همه فشارها بر حسب کیلوپاسکال‌اند و بخار "
                 "بدون هوا فرض شده است", "exposure")


GAUGES = [-90, -80, -70, -60, -50, -40, -20, 0, 20, 50, 100, 150, 200, 213.45, 222.62, 250, 300, 350, 400, 500, 600, 700, 800]


def gauges():
    rows = []
    for g in GAUGES:
        row = [minus(f"{g:g}")]
        for atm in (P_H, P_K):
            p = g + atm
            row += [f"{p:.2f}", f"{t_sat(p):.1f}"] if p > 0.62 else ["—", "—"]
        rows.append(row)
    return table([r"$P_g$ $\mathrm{kPa}$", r"$P$ هرات", r"$T_{\mathrm{sat}}$ هرات", r"$P$ کابل",
                  r"$T_{\mathrm{sat}}$ کابل"], rows,
                 "از عدد فشارسنج به فشار مطلق (کیلوپاسکال) و دمای اشباع (درجه سلسیوس)، از @eq-app-b-gauge با جو استاندارد. "
                 "خط تیره یعنی چنین فشاری در آن شهر ممکن نیست", "gauge")


def altitude():
    rows = []
    names = {HERAT: "هرات، ۹۲۰", KABUL: "کابل، ۱۷۹۱"}
    for z in sorted(list(range(0, 3001, 250)) + [HERAT, KABUL]):
        p = atmosphere(z)
        t = t_sat(p)
        rows.append([f"**{names[z]}**" if z in names else f"{z:g}", f"{p:.2f}", f"{t:.2f}", f"{slope(t):.2f}",
                     f"{p_sat(121.1) - p:.1f}", f"{p_sat(134) - p:.1f}"])
    return table([r"$z_e$ ($\mathrm m$)", r"$P_{\mathrm{atm}}$ ($\mathrm{kPa}$)", r"$T_{\mathrm{sat}}$ ($\mathrm{^\circ C}$)",
                  r"$\mathrm dP_{\mathrm{sat}}/\mathrm dT$ ($\mathrm{kPa/K}$)", r"$P_g$ برای ۱۲۱٫۱", r"$P_g$ برای ۱۳۴"], rows,
                 "ارتفاع محل، فشار جو استاندارد از @eq-app-b-atmosphere، دمای جوش آب در ظرف روباز و فشار نسبی لازم "
                 r"($\mathrm{kPa}$) برای بخار ۱۲۱٫۱ و ۱۳۴ درجه", "altitude", [6, 5, 5, 6, 5, 5])


def superheated(prop, digits, caption, label):
    ps = SUPER_P[1:]
    rows = [["$T_{\\mathrm{sat}}$"] + [f"{t_sat(p):.2f}" for p in ps]]
    f = (lambda x: sig(x, 5) if x >= 1 else f"{x:.4f}") if prop == "v" else (lambda x: f"{x:.{digits}f}")
    rows.append(["**اشباع**"] + [f"**{f(getattr(vapour(p, t_sat(p)), prop))}**" for p in ps])
    rows += [[f"{t}"] + [f(getattr(vapour(p, t), prop)) if t > t_sat(p) else "—" for p in ps] for t in T_SUPER]
    return table(["$T$"] + [f"{p}" for p in ps], rows, caption, label, [6] + [5] * len(ps))


def superheated_all():
    tail = r"؛ سر ستون‌ها فشار مطلق بر حسب $\mathrm{kPa}$ است. $T$ بر حسب درجه سلسیوس است و خط تیره یعنی مایع"
    return "\n".join([
        superheated("v", 4, r"حجم ویژه بخار فوق‌گرم ($\mathrm{m^3/kg}$)" + tail, "super-v"),
        superheated("h", 1, r"آنتالپی ویژه بخار فوق‌گرم ($\mathrm{kJ/kg}$)" + tail, "super-h"),
        superheated("s", 4, r"آنتروپی ویژه بخار فوق‌گرم ($\mathrm{kJ/(kg\,K)}$)" + tail, "super-s"),
        superheated("cp", 3, r"ظرفیت گرمایی ویژه بخار فوق‌گرم، $c_p$ ($\mathrm{kJ/(kg\,K)}$)" + tail,
                    "super-cp")])


def throttled():
    downs = [(500, "500"), (400, "400"), (round(p_sat(134), 2), "304.20"), (P0, "سطح دریا"), (P_H, "هرات"), (P_K, "کابل")]
    ups = [300, 304.2, 400, 500, 650, 800, 1000]
    dry, wet_ = [], []
    for p1 in ups:
        a, b = ([f"{p1:.2f}" if p1 == 304.2 else f"{p1}"] for _ in range(2))
        for p2, _ in downs:
            if p2 >= p1 or p2 == 304.2 and p1 == 300:
                a.append("—")
                b.append("—")
            else:
                a.append(f"{throttle(p1, p2, chi1=1).t:.1f}")
                b.append(f"{throttle(p1, p2, chi1=0).chi:.4f}")
        dry.append(a)
        wet_.append(b)
    head = [r"$P_1$"] + [n for _, n in downs]
    return "\n".join([
        table(head, dry, "دمای خروجی شیر (درجه سلسیوس)، وقتی بخار اشباع خشک ($\\chi=1$) از $P_1$ تا $P_2$ دچار اختناق می‌شود، از "
              "@eq-app-b-throttle. "
              "سر ستون‌ها $P_2$ است. فشارها مطلق و بر حسب کیلوپاسکال‌اند. سه ستون آخر فشار جو استاندارد همان محل است. "
              "خط تیره یعنی $P_2$ از $P_1$ کمتر نیست", "throttle"),
        table(head, wet_, "کسر جرمی آب چگالیده اشباع که پس از اختناق از $P_1$ به $P_2$ بخار می‌شود، از @eq-app-b-flash. سر ستون‌ها $P_2$ است. "
              "فشارها مطلق و بر حسب کیلوپاسکال‌اند و خط تیره یعنی $P_2$ از $P_1$ کمتر نیست", "flash")])


def project():
    d = lambda k: read("design", k)                      # noqa: E731
    points = [("مولد بخار", d("generator_pressure")), ("مولد، کمترین فشار پذیرفته در اوج کوتاه مصرف", d("generator_pressure_low")),
              ("پس از شیر کاهنده فشار، طرح نخست", d("sterilizer_supply_pressure")),
              ("پس از شیر کاهنده فشار، طرح بازنگری‌شده", read("revised_steam", "sterilizer_supply_pressure")),
              ("نقطه تنظیم تماس، طرح بازنگری‌شده", p_sat(read("revised_steam", "operating_set_point"))),
              ("مرحله تماس، ۱۳۴ درجه", p_sat(134)), ("بیشترین فشار در هر تپ بخار", d("pulse_high_pressure")), ("تخلیه به جو، هرات", P_H), ("تخلیه به جو، کابل", P_K),
              ("کمترین فشار در هر تخلیه هوا", d("pulse_low_pressure"))]
    rows = [[n, f"{p:.2f}", minus(f"{p - P_H:.2f}"), minus(f"{p - P_K:.2f}"), f"{q.t:.2f}", f"{1 / q.vg:.4f}", f"{q.hf:.1f}",
             f"{q.hfg:.1f}"] for n, p in points for q in [saturated(p=p)]]
    return table(["نقطه", PH, r"$P_g$ هرات", r"$P_g$ کابل", TS, r"$\rho_v$ $\mathrm{\frac{kg}{m^3}}$", H[1], H[2]], rows,
                 "فشارهای پروژه بیمارستان و حالت اشباع در هر کدام. فشار نسبی از @eq-app-b-gauge و چگالی از "
                 r"$\rho_v=1/v_v$ است. فشار جو هرات و کابل از @eq-app-b-atmosphere است. فشارهای دیگر در @sec-ch19، @sec-ch22، "
                 "@sec-ch23 و @sec-ch25 برگزیده شده‌اند", "project", [15, 5, 5, 5, 5, 5, 5, 5])


def transport():
    liq, vap = [], []
    for t in [0.01, 5, 10, 15, 20, 25, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 134, 150, 160, 170, 180, 200]:
        (rho, cp, mu, nu, k, pr), _ = saturated_transport(t)
        liq.append([f"{t:g}", f"{rho:.1f}", f"{cp:.3f}", f"{mu * 1e3:.4f}", f"{nu * 1e6:.4f}", f"{k:.4f}", f"{pr:.2f}"])
    for t in [30, 50, 80, 90, 100, 110, 120, 134, 140, 150, 160, 170, 180, 200]:
        _, (rho, cp, mu, nu, k, pr) = saturated_transport(t)
        vap.append([f"{t:g}", f"{rho:.4f}", f"{cp:.3f}", f"{mu * 1e6:.2f}", f"{nu * 1e6:.2f}", f"{k * 1e3:.2f}", f"{pr:.3f}"])
    src = r"چگالی، ظرفیت گرمایی ویژه، گرانروی، رسانندگی گرمایی و دو ستون @eq-app-b-prandtl"
    cp = r"$c_p$ $\mathrm{\frac{kJ}{kg\,K}}$"
    rho = r"$\rho$ $\mathrm{\frac{kg}{m^3}}$"
    return "\n".join([
        table([TH, rho, cp, r"$\mu$ $\mathrm{mPa\,s}$", r"$\nu$ $10^{-6}\,\mathrm{\frac{m^2}{s}}$",
               r"$k$ $\mathrm{\frac{W}{m\,K}}$", r"$\mathrm{Pr}$"], liq, "آب مایع اشباع: " + src, "liquid"),
        table([TH, rho, cp, r"$\mu$ $\mathrm{\mu Pa\,s}$", r"$\nu$ $10^{-6}\,\mathrm{\frac{m^2}{s}}$",
               r"$k$ $\mathrm{\frac{mW}{m\,K}}$", r"$\mathrm{Pr}$"], vap, "بخار اشباع خشک: " + src, "vapour")])


def errors():
    """Largest interpolation error between neighbouring rows, from appB_interp.error_rows."""
    small = error_rows([t for t in T_ROWS if 110 <= t <= 150], [p for p in P_ROWS if 200 <= p <= 400])
    names = [(r"$P_{\mathrm{sat}}$ از $T$", r"$\ln P$ بر حسب $1/T$"), (r"$v_v$ از $T$", r"$\ln v$ بر حسب $1/T$"),
             (r"$h_l$ از $T$", ""), (r"$h_{fg}$ از $T$", ""), (r"$h_v$ از $T$", ""),
             (r"$T_{\mathrm{sat}}$ از $P$ ($\mathrm K$)", r"$T$ بر حسب $\ln P$"),
             (r"$v_v$ از $P$", r"$v$ بر حسب $1/P$"), (r"$h_l$ از $P$", r"$h$ بر حسب $\ln P$"),
             (r"$h_{fg}$ از $P$", r"$h$ بر حسب $\ln P$")]
    e = lambda x: "کمتر از $0.01$" if abs(x[0]) < .01 else f"{abs(x[0]):.2f}"          # noqa: E731
    rows = [[n, e(a), e(c), better or "—", e(b) if b else "—"]
            for (n, better), (_, a, b), (_, c, _) in zip(names, error_rows(), small)]
    better = {"v": r"$v$ بر حسب $1/P$", "h": "—", "s": r"$s$ بر حسب $\ln P$", "cp": "—"}
    rows += [[f"فوق‌گرم، ${n.replace('cp', 'c_p')}$ از $P$", e(a), "—", better[n], e(b) if better[n] != "—" else "—"] for n, a, b in super_errors()]
    return table(["کمیت", "خطای خط راست", "همان خطا، نزدیک ۱۳۴ درجه", "مختصات بهتر", "خطا در مختصات بهتر"], rows,
                 "بزرگ‌ترین خطای درون‌یابی میان دو سطر همسایه جدول‌های این پیوست، بر حسب درصد مقدار و برای دما بر حسب کلوین. "
                 "ستون‌های دوم و پنجم برای همه سطرهای چاپ‌شده است ($h_l$ از $T$ از ۵ درجه، چون $h_l$ در $0.01$ درجه صفر است). ستون "
                 "سوم برای ۱۱۰ تا ۱۵۰ درجه یا ۲۰۰ تا ۴۰۰ کیلوپاسکال است. خطاها از مقدارهای گردنشده حساب شده‌اند. گرد کردن "
                 "عددهای چاپی هم خطایی می‌افزاید: در $v$ بخار فوق‌گرم تا حدود $0.03$ درصد", "errors", [6, 4, 5, 6, 5])


TABLES = {"a-temperature": by_temperature, "b-pressure": by_pressure, "c-exposure": exposure, "d-gauge": gauges,
          "e-altitude": altitude, "f-superheated": superheated_all, "g-throttle": throttled, "h-project": project,
          "i-transport": transport, "j-errors": errors}


def path(name):
    return os.path.join(FOLDER, f"_B-t-{name}.qmd")


def main():
    os.makedirs(FOLDER, exist_ok=True)
    for name, make in TABLES.items():
        with open(path(name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(NOTE + make())
        print("wrote", os.path.basename(path(name)))


if __name__ == "__main__":
    main()
