"""Draws the sheets of appendix D to scale: sizes come from ch35_chamber and appD_data, never from the pen.

    python companion/appD/appD_sheets.py          # -> diagrams/appD-*.tex
    python tools/build_diagrams.py "appD-*"       # -> PDF and SVG
"""
from __future__ import annotations

import math
import os

import appD_data as D
from appD_data import C

DIAG = os.path.join(os.path.dirname(os.path.dirname(D.HERE)), "diagrams")
W, TB = 154.0, 25.0                # mm on paper: width of the frame, height of the title block
REV = "B"
STYLES = r"""\input{_preamble}
\newcommand{\T}[1]{\babelsublr{#1}}
\newcommand{\IT}[1]{\tikz[baseline=(q.base)]\node[circle, draw=cInk, fill=white, line width=0.4pt, inner sep=0.3pt, minimum size=3.7mm, font=\scriptsize, text=cInk] (q) {\T{#1}};}
\tikzset{lab/.style={font=\scriptsize, text=cInk, align=center, inner sep=1pt},
  dl/.style={lab, fill=white}, big/.style={lab, font=\footnotesize\bfseries},
  dm/.style={{Stealth[length=1.5mm]}-{Stealth[length=1.5mm]}, line width=0.35pt, draw=cInkB}, ext/.style={draw=cInkB, line width=0.25pt}, ld/.style={draw=cInkB, line width=0.35pt},
  shell/.style={draw=c1, fill=c1!30, line width=0.45pt}, jack/.style={draw=c2, fill=c2!30, line width=0.45pt},
  ring/.style={draw=cInk, fill=cInkB!28, line width=0.5pt}, door/.style={draw=c4, fill=c4!22, line width=0.5pt},
  lbar/.style={draw=c3!80!black, fill=c3!35, line width=0.5pt}, gask/.style={draw=c5, fill=c5!60, line width=0.4pt},
  red/.style={draw=c5, line width=1.3pt}, hid/.style={draw=cInkB, line width=0.4pt, dash pattern=on 2.2pt off 1.5pt},
  axis/.style={draw=cInkB, line width=0.35pt, dash pattern=on 7pt off 2pt on 1.5pt off 2pt}, thinl/.style={draw=cInk, line width=0.5pt},
  bal/.style={circle, draw=cInk, fill=white, line width=0.5pt, inner sep=0pt, minimum size=4.8mm, font=\scriptsize}}
\begin{document}
\babelsublr{\begin{tikzpicture}[font=\scriptsize, x=1mm, y=1mm]
"""
END = "\\end{tikzpicture}}\n\\end{document}\n"


def n(x):
    return f"{x:.3f}"


class Sheet:
    """Collects TikZ. A view maps model mm to paper mm: (ox + s x, oy + s y)."""

    def __init__(self):
        self.out, self.v = [], (0.0, 0.0, 1.0)

    def view(self, ox, oy, s):
        self.v = (ox, oy, s)

    def p(self, x, y):
        ox, oy, s = self.v
        return f"({n(ox + s * x)},{n(oy + s * y)})"

    def add(self, text):
        self.out.append(text)

    def poly(self, style, pts, close=True):
        self.add(rf"\draw[{style}] " + "--".join(self.p(*q) for q in pts) + ("--cycle;" if close else ";"))

    def rect(self, style, x1, y1, x2, y2):
        self.add(rf"\draw[{style}] {self.p(x1, y1)} rectangle {self.p(x2, y2)};")

    def circ(self, style, x, y, r):
        self.add(rf"\draw[{style}] {self.p(x, y)} circle ({n(r * self.v[2])});")

    def arc(self, style, x, y, r, a1, a2):
        a, b = math.radians(a1), 0
        self.add(rf"\draw[{style}] {self.p(x + r * math.cos(a), y + r * math.sin(a))} arc[start angle={n(a1)}, "
                 rf"end angle={n(a2)}, radius={n(r * self.v[2])}];")

    def lab(self, x, y, text, opt="", style="lab"):
        self.add(rf"\node[{style}{', ' + opt if opt else ''}] at {self.p(x, y)} {{{text}}};")

    def num(self, x, y, text, opt="", style="dl"):
        self.lab(x, y, rf"\T{{{text}}}", opt, style)

    def dim(self, p1, p2, text, at=0.5, opt=""):
        """Dimension line; the number sits on the line at the fraction `at`."""
        self.add(rf"\draw[dm] {self.p(*p1)}--{self.p(*p2)};")
        self.num(p1[0] + at * (p2[0] - p1[0]), p1[1] + at * (p2[1] - p1[1]), text, opt)

    def dimout(self, p1, p2, text, opt):
        """Short dimension: the number stands beside the line."""
        self.add(rf"\draw[dm] {self.p(*p1)}--{self.p(*p2)};")
        self.num((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2, text, opt + (", yshift=0.5mm" if opt.startswith("anchor=south") else ""), "lab")

    def lead(self, a, b, text, opt, persian=True):
        self.add(rf"\draw[ld] {self.p(*a)}--{self.p(*b)};")
        self.lab(b[0], b[1], text if persian else rf"\T{{{text}}}", opt)

    def balloon(self, a, b, k):
        self.add(rf"\draw[ld] {self.p(*a)}--{self.p(*b)};")
        self.add(rf"\node[bal] at {self.p(*b)} {{\T{{{k}}}}};")

    def frame(self, height, number, title, page, scale, bar, mass, only=""):
        """Border and title block. `bar`: (model length, paper scale) of the scale bar; `only`: the view it is true for."""
        key = number.replace("CH-950-", "")
        related = rf"\T{{{', '.join(D.related(key)).replace('01, 02, 03', '01--03')}}}" if key in D.RELATED else "همه"
        self.v = (0, 0, 1)
        self.add(rf"\draw[cInk, line width=0.9pt] (0,0) rectangle ({W},{n(height)});")
        self.add(rf"\draw[cInk, line width=0.7pt] (0,{TB})--({W},{TB});")
        self.add(rf"\fill[c5!12] (0.2,{TB - 6}) rectangle ({W - 0.2},{TB - 0.2}); \draw[cInk, line width=0.4pt] (0,{TB - 6})--({W},{TB - 6});")
        self.lab(W / 2, TB - 3, r"مثال آموزشی؛ برای ساخت منتشر نشده است. از روی شکل اندازه نگیرید.", "", "big")
        cells = [(0, 44, "نوار مقیاس" + (f" ({only})" if only else ""), ""), (44, 62, "جرم (کیلوگرم)", rf"\T{{{mass}}}"), (62, 76, "یکا", r"\T{mm}"),
                 (76, 91, "بازنگری", rf"\T{{\textbf{{{REV}}}}}"), (91, 118, "شماره", rf"\T{{\textbf{{{number}}}}}"), (118, W, "عنوان", title)]
        lower = [(0, 44, "مقیاس چاپ اصلی", scale), (44, 76, "برگه‌های وابسته", related), (76, 91, "ردیف", page),
                 (91, 118, "وارسی", "امضا نشده"), (118, W, "تأیید مهندس دارای صلاحیت", "امضا نشده")]
        for row, y in ((cells, TB - 6), (lower, (TB - 6) / 2)):
            for x1, x2, head, body in row:
                self.add(rf"\draw[cInk, line width=0.4pt] ({x1},{n(y)}) rectangle ({x2},{n(y - (TB - 6) / 2)});")
                self.add(rf"\node[lab, font=\tiny, text=cInkB, anchor=north east] at ({x2 - 0.6},{n(y - 0.4)}) {{{head}}};")
                if body:
                    self.add(rf"\node[lab, anchor=south] at ({n((x1 + x2) / 2)},{n(y - (TB - 6) / 2 + 0.7)}) {{{body}}};")
        length, s = bar
        y, x0 = TB - 6 - 5.6, 5.0
        for i in range(4):
            fill = "cInk" if i % 2 == 0 else "white"
            self.add(rf"\draw[cInk, fill={fill}, line width=0.3pt] ({n(x0 + i * length * s / 4)},{n(y)}) rectangle ({n(x0 + (i + 1) * length * s / 4)},{n(y + 1.1)});")
        self.add(rf"\node[lab, font=\tiny, anchor=north] at ({n(x0)},{n(y)}) {{\T{{0}}}}; \node[lab, font=\tiny, anchor=north] at ({n(x0 + length * s)},{n(y)}) {{\T{{{length}}}}};")

    def save(self, name):
        with open(os.path.join(DIAG, f"appD-{name}.tex"), "w", encoding="utf-8", newline="\n") as fh:
            fh.write("% Written by companion/appD/appD_sheets.py: change the program, not this file\n" + STYLES
                     + "\n".join(self.out) + "\n" + END)


RI, RO, RJ, RJO = C.DI / 2, C.DI / 2 + C.T, C.DJ / 2, C.DJ / 2 + C.TJ
A_IN, A_OUT = C.DG / 2 - D.GROOVE_W / 2, C.DG / 2 + D.GROOVE_W / 2
CIN = C.R_RING - C.COLLAR_B                     # inner radius of the collar
DOOR_BACK = 1 + C.TD                            # z of the back of the door plate (gap 1.0)


def ring_section(s, sx, sy, off, shim=0.0):
    """End ring cut through a window; sx = +1: outside of the chamber to the right."""
    q = lambda x, r: (off + sx * x, sy * r)     # noqa: E731
    t = C.RING_T
    s.poly("ring", [q(*c) for c in ((0, RI), (-t - 15, RI), (-t - 15, RO), (-t, RO), (-t, RJ), (-t - 15, RJ), (-t - 15, RJO), (-t, RJO),
                                    (-t, C.R_RING), (28, C.R_RING), (28, CIN), (0, CIN), (0, A_OUT), (-D.GROOVE_D, A_OUT),
                                    (-D.GROOVE_D, A_IN), (0, A_IN))])
    s.poly("ring", [q(*c) for c in ((C.L1 + shim, CIN), (C.COLLAR_L, CIN), (C.COLLAR_L, C.R_RING), (C.L1 + shim, C.R_RING))])


def sheet1():
    s = Sheet()
    s.view(76, 118, 0.08)
    half = C.L_IN / 2
    zx = lambda z: half - z                     # noqa: E731   z from datum A (sterile side, right)
    for sy in (1, -1):
        s.rect("shell", -600, sy * RI, 600, sy * RO)
        s.rect("jack", -600, sy * RJ, 600, sy * RJO)
        for sx in (1, -1):
            ring_section(s, sx, sy, sx * half)
            s.rect("gask", sx * (half - 13), sy * A_IN, sx * (half + 1), sy * A_OUT)
            s.rect("door", sx * (half + 1 + 30 + 31), sy * 465, sx * (half + 1 + 80), sy * 525)
    for sx in (1, -1):
        s.rect("door", sx * (half + 1), -525, sx * (half + DOOR_BACK), 525)
        for a, b in ((160, 558), (-558, -160), (-20, 20)):
            s.rect("lbar", sx * (half + DOOR_BACK), a, sx * (half + DOOR_BACK + 30), b)
    s.add(rf"\draw[axis] {s.p(-830, 0)}--{s.p(830, 0)};")
    for tag, v in D.NOZZLES.items():
        x, w = zx(v[3]), D.outside(tag) / 2
        base = RO if v[4] == "chamber" else RJO
        if v[2] in (0, 180):
            sy = 1 if v[2] == 0 else -1
            s.rect("thinl, fill=white", x - w, sy * base, x + w, sy * 640)
            s.add(rf"\draw[axis] {s.p(x, sy * 430)}--{s.p(x, sy * 700)};")
            if sy > 0:
                s.num(x, 735, tag, "", "lab")
            else:
                s.num(x, -660, tag, "anchor=north", "dl")
    s.circ("thinl, fill=white", zx(675), 0, D.outside("N6") / 2)
    s.lead((zx(675) + 15, 15), (110, 90), "N6: 675", "anchor=south west", False)
    # ordinate dimensions from datum A, above
    s.add(rf"\draw[ext] {s.p(half, 480)}--{s.p(half, 905)};")
    for k, tag in enumerate(("N5", "N1", "N3", "N4")):
        x, y = zx(D.NOZZLES[tag][3]), 800 + 0 * k
        s.add(rf"\draw[ext] {s.p(x, 765)}--{s.p(x, 815)};")
        s.num(x, 820, str(D.NOZZLES[tag][3]), "anchor=south", "lab")
    s.num(half, 905, "0", "anchor=south", "lab")
    s.lab(half + 25, 850, r"فاصله از سطح \T{A}", "anchor=west", "dl")
    s.add(rf"\draw[-{{Stealth[length=1.5mm]}}, cInkB, line width=0.35pt] {s.p(half, 890)}--{s.p(half - 160, 890)};")
    # overall
    top = 1010
    s.add(rf"\draw[ext] {s.p(-765, 565)}--{s.p(-765, top + 20)} {s.p(765, 565)}--{s.p(765, top + 20)};")
    s.dim((-765, top), (765, top), f"{C.L_IN + 2 * C.COLLAR_L:.0f}")
    s.dim((-half, -230), (half, -230), r"{%.0f} $\pm$ 1" % C.L_IN, 0.4)
    s.dim((330, -RI), (330, RI), r"\O\ 950 $\pm$ 0.5", 0.68)
    s.dim((-150, -RJ), (-150, RJ), r"\O\ 1046", 0.68)
    s.dim((-420, -640), (-420, 0), "640", 0.6)
    # supports: the loading side stands on the floor, a plate of 8 mm on the other side
    for side, foot in (("loading", -714), ("sterile", -706)):
        x = zx(D.SADDLES[side])
        s.rect("thinl, fill=cFill", x - 40, -RJO - 2, x + 40, foot)
    x2 = zx(D.SADDLES["sterile"])
    s.rect("thinl, fill=cInkB!50", x2 - 60, -706, x2 + 60, -714)
    s.add(rf"\draw[cInk, line width=0.9pt] {s.p(-800, -714)}--{s.p(800, -714)};")
    s.lead((x2 + 50, -710), (x2 + 130, -640), r"ورق به ضخامت \T{8}", "anchor=west")
    for tag, y in (("N2", -790), ("N8", -870)):
        x = zx(D.NOZZLES[tag][3])
        s.add(rf"\draw[ext] {s.p(x, -735)}--{s.p(x, y - 15)};")
        s.dim((x, y), (half, y), str(D.NOZZLES[tag][3]), 0.45)
    s.add(rf"\draw[ext] {s.p(half, -565)}--{s.p(half, -1125)};")
    for side, y in (("loading", -950), ("sterile", -950)):
        x = zx(D.SADDLES[side])
        s.add(rf"\draw[ext] {s.p(x, -714)}--{s.p(x, y - 15)};")
    xl = zx(D.SADDLES["loading"])
    s.dim((xl, -950), (x2, -950), "800")
    s.dim((x2, -950), (half, -950), "165")
    # flow of the floor
    s.add(rf"\draw[flow, line width=0.6pt] {s.p(60, -400)}--{s.p(-380, -404)};")
    s.lab(-160, -372, r"شیب کف ۱ به ۱۰۰", "")
    s.num(640, 250, "A", "draw=cInk", "dl")
    s.add(rf"\draw[ld] {s.p(655, 250)}--{s.p(half, 250)};")
    s.num(-600, 0, "B", "draw=cInk", "dl")
    s.lab(-520, 330, r"سمت بارگذاری")
    s.lab(530, 330, r"سمت استریل")
    for k, a, b in ((1, (40, 479), (10, 280)), (2, (640, -500), (545, -120)), (3, (90, 525), (60, 640)), (4, (690, 60), (545, 100)),
                    (5, (747, 490), (860, 440)), (6, (720, 330), (860, 290)), (7, (xl, -620), (xl + 130, -620)), (8, (668, 500), (530, 420))):
        s.balloon(a, b, k)
    s.view(0, 0, 1)
    s.frame(203, "CH-950-01", "چیدمان کلی", r"۱ از ۱۰", r"\T{1 : 12.5}", (400, 0.08), "1410")
    s.save("01")


def sheet2():
    s = Sheet()
    k = 0.041
    s.view(18, 126, k)
    s.rect("shell, fill=c1!10", 0, 0, 3010, 1200)
    s.add(rf"\draw[cInk, line width=1.2pt] {s.p(0, 0)}--{s.p(0, 1200)} {s.p(3010, 0)}--{s.p(3010, 1200)};")
    s.num(0, 1215, "W1", "anchor=south", "lab"); s.num(3010, 1215, "W1", "anchor=south", "lab")
    for tag, v in D.NOZZLES.items():
        if v[4] != "chamber":
            continue
        x, y = 3010 * ((v[2] - 120) % 360) / 360, D.Z_LOAD - v[3]
        s.circ("thinl, fill=white", x, y, D.outside(tag) / 2 + C.ROOT)
        s.add(rf"\draw[axis] {s.p(x - 70, y)}--{s.p(x + 70, y)} {s.p(x, y - 70)}--{s.p(x, y + 70)};")
        s.num(x + 75, y, tag, "anchor=west", "lab")
    left = {"N5": 1000, "N1": 800, "N6": 600, "N3": 400, "N4": 215, "N2": 130}
    for tag, y in left.items():
        real = D.Z_LOAD - D.NOZZLES[tag][3]
        s.add(rf"\draw[ext] {s.p(0, real)}--{s.p(-45, y)};")
        s.num(-45, y, f"{tag}: {real:.0f}", "anchor=east", "lab")
    s.lab(-45, 1110, r"فاصله از لبه\\سمت بارگذاری", "anchor=east")
    for i, (x, t) in enumerate(((502, "502"), (1254, "1254"), (2006, "2006"), (3010, r"3010 $\pm$ 2"))):
        y = -110 - 110 * i
        s.add(rf"\draw[ext] {s.p(x, 0)}--{s.p(x, y - 15)};")
        s.dim((0, y), (x, y), t, 0.6)
    s.add(rf"\draw[ext] {s.p(0, 0)}--{s.p(0, -455)};")
    s.dim((3090, 0), (3090, 1200), r"1200 $\pm$ 1", 0.5, "rotate=90")
    s.lab(1500, 1215, r"لبه سمت استریل", "anchor=south"); s.lab(1630, 8, r"لبه سمت بارگذاری", "anchor=south")
    s.add(rf"\draw[flow, line width=0.6pt] {s.p(950, 1060)}--{s.p(1400, 1060)};")
    s.lab(1175, 1068, r"جهت نورد", "anchor=south")
    s.lab(760, 780, r"دید از سمت بیرون،\\طول روی ورق تخت")
    # detail of the seam
    s.view(12, 62, 1.5)
    s.poly("shell", [(0, 0), (26, 0), (26 - 8 * math.tan(math.radians(30)), 8), (0, 8)])
    s.poly("shell", [(54, 0), (28, 0), (28 + 8 * math.tan(math.radians(30)), 8), (54, 8)])
    s.add(rf"\draw[axis] {s.p(27, -4)}--{s.p(27, 14)};")
    s.dimout((5, 0), (5, 8), "8", "anchor=west")
    s.add(rf"\draw[ext] {s.p(26, 0)}--{s.p(26, -5)} {s.p(28, 0)}--{s.p(28, -5)};")
    s.num(27, -5, "2", "anchor=north", "lab")
    s.num(27, 14, r"60\textdegree", "anchor=south", "lab")
    s.lab(27, 23, r"درز \T{W1}، پیش از جوش؛ پخ از سمت بیرون", "")
    s.lab(5, -5, r"درون محفظه", "anchor=west")
    # shape after rolling
    s.view(122, 68, 0.043)
    s.circ("draw=c1, line width=1.2pt", 0, 0, RI + 4)
    s.add(rf"\draw[axis] {s.p(-560, 0)}--{s.p(560, 0)} {s.p(0, -560)}--{s.p(0, 560)};")
    a = math.radians(90 - 120)
    s.add(rf"\fill[cInk] {s.p(479 * math.cos(a), 479 * math.sin(a))} circle (0.7);")
    s.num(479 * math.cos(a) + 40, 479 * math.sin(a) - 20, r"W1, 120\textdegree", "anchor=west", "lab")
    s.dim((-RI * .8, -RI * .6), (RI * .8, RI * .6), r"\O\ 950 $\pm$ 0.5", 0.35)
    s.lab(0, 600, r"پس از نورد، دید از سمت بارگذاری", "anchor=south")
    s.arc("-{Stealth[length=1.5mm]}, cInkB, line width=0.4pt", 0, 0, 330, 90, 45)
    s.lab(190, 340, "زاویه", "")
    s.view(0, 0, 1)
    s.lab(77, 41, r"پس از پرداخت، ضخامت در هیچ نقطه کمتر از \T{7.4} نباشد. ناگردی \T{$w_0\leq$ 1.9}؛ با شابلون هم وارسی شود.")
    s.lab(77, 36, r"سوراخ‌ها پس از نورد بریده شوند. قطر سوراخ در ریشه: \T{N2: 84}؛ بقیه: \T{44.6}.")
    s.lab(77, 31, r"نشانه‌گذاری با متر نواری روی بدنه نوردشده: طول‌های جدول نشانه‌گذاری، نه طول‌های این برگه.")
    s.frame(187, "CH-950-02", "نقشه گسترده بدنه", r"۲ از ۱۰", r"\T{1 : 24}", (800, k), "231", "فقط ورق تخت")
    s.save("02")


def sheet3():
    s = Sheet()
    # front view
    s.view(38, 170, 0.047)
    s.circ("ring, fill=cInkB!28", 0, 0, C.R_RING); s.circ("ring, fill=cInkB!14", 0, 0, CIN); s.circ("thinl, fill=white", 0, 0, RI)
    s.circ("gask, fill=none, line width=1.6pt, draw=c5!60", 0, 0, 500)
    for i in range(12):
        s.add(rf"\draw[hid, rotate around={{{30 * i}:{s.p(0, 0)}}}] {s.p(CIN, -21)}--{s.p(C.R_RING, -21)} {s.p(CIN, 21)}--{s.p(C.R_RING, 21)};")
    s.add(rf"\draw[axis] {s.p(-620, 0)}--{s.p(620, 0)} {s.p(0, -620)}--{s.p(0, 620)};")
    s.dim((-RI * .8, -RI * .6), (RI * .8, RI * .6), r"\O\ 950 $\pm$ 0.5", 0.3)
    s.lab(0, -650, r"دید از سمت در؛ خط‌چین: ۱۲ پنجره،\\با فاصله زاویه‌ای \T{30\textdegree}", "anchor=north")
    # window seen along the radius
    s.view(112, 145, 0.5)
    s.rect("ring", -21 - 25, 0, 21 + 25, C.COLLAR_L)
    shim = 4.0                                      # drawn thickness of the shim; the real one is open
    s.rect("thinl, fill=white", -21, 28, 21, C.L1 + shim)
    s.rect("thinl, fill=c3!60!black", -21, C.L1, 21, C.L1 + shim)
    s.rect("lbar", -20, DOOR_BACK, 20, DOOR_BACK + 30)
    s.add(rf"\draw[red] {s.p(-21, C.L1 + shim)}--{s.p(21, C.L1 + shim)};")
    s.dimout((-21, 100), (21, 100), "42", "anchor=south")
    s.add(rf"\draw[ext] {s.p(-21, C.L1 + shim)}--{s.p(-21, 104)} {s.p(21, C.L1 + shim)}--{s.p(21, 104)};")
    s.add(rf"\draw[ext] {s.p(21, 28)}--{s.p(60, 28)} {s.p(21, C.L1 + shim)}--{s.p(60, C.L1 + shim)};")
    s.dimout((56, 28), (56, C.L1 + shim), "33 + $t_s$", "anchor=west")
    s.lab(0, 46, r"زبانه \IT{6}")
    s.lab(0, -4, r"یک پنجره، دید در راستای شعاع", "anchor=north")
    # section
    k = 0.5
    s.view(75, 65 - k * 475, k)
    ring_section(s, 1, 1, 0, shim)
    s.rect("thinl, fill=c3!60!black", C.L1, CIN, C.L1 + shim, C.R_RING)
    s.lead((C.L1 + 2, CIN + 3), (72, 512), r"لایی تنظیم \IT{9}، ضخامت \T{$t_s$}: باز", "anchor=west")
    s.add(rf"\draw[red] {s.p(0, RI)}--{s.p(0, A_IN)} {s.p(0, A_OUT)}--{s.p(0, CIN)} {s.p(C.L1 + shim, CIN)}--{s.p(C.L1 + shim, C.R_RING)};")
    s.add(rf"\draw[axis] {s.p(45, 522)}--{s.p(45, 566)};")
    for x, y0, y1 in ((-75, 527, 591), (-60, 560, 580), (0, 530, 613), (28, 560, 580), (C.L1, 560, 591), (C.L1 + shim, 560, 602), (90, 560, 613)):
        s.add(rf"\draw[ext] {s.p(x, y0)}--{s.p(x, y1)};")
    s.dimout((-60, 576), (0, 576), r"60 +2/$-$1.5", "anchor=south"); s.dimout((0, 576), (28, 576), "28", "anchor=south")
    s.dimout((-75, 587), (-60, 587), "15", "anchor=south"); s.dimout((0, 587), (C.L1, 587), r"\textbf{61.0 $\pm$ 0.1}", "anchor=south")
    s.dimout((0, 598), (C.L1 + shim, 598), "61.0 + $t_s$", "anchor=south"); s.dimout((0, 609), (90, 609), "90", "anchor=south")
    s.add(rf"\draw[ext] {s.p(90, 530)}--{s.p(104, 530)} {s.p(90, 560)}--{s.p(104, 560)};")
    s.num(105, 530, r"\O\ 1060", "anchor=west", "lab"); s.num(105, 560, r"\O\ 1120", "anchor=west", "lab")
    for y, t, yy in ((483, r"\O\ 966", 484), (523, r"\O\ 1046", 519), (527, r"\O\ 1054", 531)):
        s.add(rf"\draw[ext] {s.p(-75, y)}--{s.p(-84, yy)};"); s.num(-84, yy, t, "anchor=east", "lab")
    s.num(-37, 473, r"\O\ 950 $\pm$ 0.5", "anchor=north", "lab")
    s.add(rf"\draw[ld] {s.p(-8, 500)}--{s.p(16, 490)};")
    s.lab(17, 487, r"شیار واشر: پهنا \T{12.5}، عمق \T{16}،\\قطر میانی \T{\O\ 1000}", "anchor=west")
    s.num(20, 515, "A", "draw=cInk", "dl"); s.add(rf"\draw[ld] {s.p(16.5, 515)}--{s.p(0, 515)};")
    s.lab(-37, 545, r"حلقه انتهایی \IT{2}")
    s.view(0, 0, 1)
    s.lab(77, 56, r"خط سرخ: پس از جوش‌های \T{W2} تا \T{W7}، در یک بار بستن تراشیده شود. تختی \T{0.2}.")
    s.lab(77, 51, r"سطح سرخ پنجره در فاصله \T{61.0 + $t_s$} تراشیده می‌شود (گام ۸). ضخامت لایی، \T{$t_s$}، هنوز باز است.")
    s.lab(77, 46, r"فاصله \T{61.0 $\pm$ 0.1} پس از سوار کردن لایی، تا روی لایی اندازه گرفته می‌شود (گام ۱۰).")
    s.lab(77, 41, r"تفاوت جای تماس ۱۲ زبانه، با لایی و زبانه همان پنجره، حداکثر \T{0.03}.")
    s.lab(77, 36, r"ماده خام: حلقه آهنگری‌شده \T{316L}، حدود \T{404} کیلوگرم. دو قطعه، قرینه یکدیگر.")
    s.lab(77, 31, r"شعاع گوشه پنجره‌ها و شیار واشر: باز؛ تحلیل عددی باید آن را بدهد.")
    s.frame(205, "CH-950-03", "حلقه انتهایی", r"۳ از ۱۰", r"نما \T{1 : 21}، برش \T{1 : 2}", (40, k), "202", "فقط برش")
    s.save("03")


def sheet41():
    s = Sheet()
    s.view(46, 165, 0.062)
    s.circ("door, fill=c4!38", 0, 0, 525); s.circ("door, fill=c4!12", 0, 0, 465)
    for i in range(12):
        s.add(rf"\draw[lbar, rotate around={{{30 * i}:{s.p(0, 0)}}}] {s.p(158, -20)} rectangle {s.p(558, 20)};")
    s.circ("thinl, fill=white", 0, 0, 125)
    s.circ("draw=c5, line width=0.6pt, dash pattern=on 3pt off 2pt", 0, 0, 500)
    s.add(rf"\draw[axis] {s.p(-590, 0)}--{s.p(590, 0)} {s.p(0, -590)}--{s.p(0, 590)};")
    s.add(rf"\draw[ext] {s.p(-525, 0)}--{s.p(-525, -650)} {s.p(525, 0)}--{s.p(525, -650)};")
    s.dim((-525, -625), (525, -625), r"\O\ 1050 $\pm$ 0.5")
    s.lead((0, 0), (640, 260), r"جای محرک: شعاع کمتر از \T{125}", "anchor=west")
    s.lead((555 * math.cos(math.radians(30)), 555 * math.sin(math.radians(30))), (560, 400), r"12 $\times$ 30\textdegree", "anchor=west", False)
    s.lead((500 * math.cos(math.radians(-45)), 500 * math.sin(math.radians(-45))), (520, -480), r"دایره واشر \T{\O\ 1000}", "anchor=west")
    s.lead((495 * math.cos(math.radians(12)), 495 * math.sin(math.radians(12))), (640, 150), r"حلقه راهنما \IT{5}", "anchor=west")
    s.lead((300 * math.cos(math.radians(-15)), 300 * math.sin(math.radians(-15))), (640, -100), r"ورق در \IT{4}", "anchor=west")
    s.lead((250 * math.cos(math.radians(-30)), 250 * math.sin(math.radians(-30))), (620, -260), r"زبانه \IT{6}", "anchor=west")
    # section through a bar
    k = 0.5
    s.view(28, 57 - k * 445, k)
    s.rect("door", 1, 445, 31, 525); s.rect("door, fill=c4!38", 62, 465, 81, 525); s.rect("lbar", 31, 445, 61, 530)
    s.add(rf"\draw[red] {s.p(1, 480)}--{s.p(1, 525)};")
    for x, y0, y1 in ((1, 525, 557), (31, 525, 557), (61, 530, 545), (81, 525, 557)):
        s.add(rf"\draw[ext] {s.p(x, y0)}--{s.p(x, y1)};")
    s.dimout((1, 552), (31, 552), r"30 $\pm$ 0.1", "anchor=south"); s.dimout((31, 552), (81, 552), "50", "anchor=south")
    s.dimout((31, 540), (61, 540), r"30 $\pm$ 0.1", "anchor=south")
    s.add(rf"\draw[ext] {s.p(81, 465)}--{s.p(97, 465)} {s.p(81, 525)}--{s.p(97, 525)};")
    s.dimout((93, 465), (93, 525), "60", "anchor=west")
    s.add(rf"\draw[ext] {s.p(62, 465)}--{s.p(62, 432)} {s.p(31, 445)}--{s.p(31, 432)};")
    s.dimout((31, 436), (62, 436), r"31 +0/$-$0.2", "anchor=north")
    s.lead((1, 500), (-4, 500), r"تختی \T{0.2}\\\T{Ra 0.8}", "anchor=east")
    s.lab(46, 455, r"\IT{6}"); s.lab(16, 455, r"\IT{4}"); s.lab(71, 495, r"\IT{5}")
    s.lab(40, 574, r"برش از وسط یک زبانه", "anchor=south")
    # section between bars: ring welded to plate
    s.view(100, 57 - k * 445, k)
    s.rect("door", 1, 445, 31, 525); s.rect("door, fill=c4!38", 31, 465, 81, 525)
    s.add(rf"\fill[cInk] {s.p(31, 465)}--{s.p(36, 465)}--{s.p(31, 460)}--cycle;")
    s.circ("draw=c5, line width=0.9pt, dash pattern=on 2pt off 1.2pt", 31, 525, 5)
    s.lead((34, 529), (40, 541), r"جای \T{W25}: باز، پرسش ۱۳", "anchor=south west"); s.lab(16, 455, r"\IT{4}"); s.lab(56, 495, r"\IT{5}"); s.lead((33, 463), (48, 454), "W24: 5", "anchor=west", False)
    s.lab(40, 574, r"برش میان دو زبانه", "anchor=south")
    s.view(0, 0, 1)
    s.lab(77, 42, r"سطح آب‌بندی (خط سرخ پیوسته) پس از جوش \T{W24} و \T{W25} تراشیده شود. ماده خام ورق در: \T{35}، قطر \T{1060}.")
    s.lab(77, 37, r"پرسش باز: تنش پل حلقه راهنما، بخش پیوسته حلقه روی شیارها، \T{129 MPa} است؛ حد \T{115} است.")
    s.lab(77, 32, r"دو لبه بیرونی در قطر \T{1050} هم‌سطح‌اند، پس جوش گوشه \T{W25} گوشه‌ای برای نشستن ندارد. شعاع گوشه‌ها، لولا و محرک: باز.")
    s.frame(204, "CH-950-04-1", "در و حلقه راهنما", r"۴ از ۱۰", r"نما \T{1 : 16}، برش \T{1 : 2}", (40, k), r"207 + 67", "فقط برش")
    s.save("04-1")


def sheet42():
    s = Sheet()
    k = 0.27
    # two positions of a bar along the radius
    for oy, tip, name in ((156, 558, r"بسته"), (118, 525, r"باز")):
        s.view(-12, oy, k)
        s.rect("door", 80, 0, 525, 30)
        s.rect("lbar", tip - 400, 30, tip, 60)
        s.rect("door, fill=c4!38", 465, 61, 525, 80)
        s.poly("ring", [(475, 0), (475, -25), (560, -25), (560, 28), (530, 28), (530, -1), (506, -1), (506, -16), (494, -16), (494, -1), (475, -1)])
        s.rect("ring", 530, 61, 560, 89)
        s.add(rf"\draw[ext] {s.p(tip - 400, 60)}--{s.p(tip - 400, 98)} {s.p(tip, 60)}--{s.p(tip, 98)};")
        s.num(tip - 400, 98, f"R {tip - 400}", "anchor=south", "lab"); s.num(tip, 98, f"R {tip}", "anchor=south", "lab")
        s.lab(290, 45, r"زبانه \IT{6}")
        s.lab(330, 72, rf"زبانه {name}", "anchor=south", "big")
        s.lab(320, 15, r"ورق در \IT{4}")
    # the bar
    s.view(12, 93, 0.2)
    s.rect("lbar", 0, 0, 400, 40); s.rect("lbar", 0, -45, 400, -15)
    s.add(rf"\draw[draw=c1, line width=1.6pt] {s.p(372, -15)}--{s.p(400, -15)};")
    s.add(rf"\draw[ext] {s.p(0, 40)}--{s.p(0, 72)} {s.p(400, 40)}--{s.p(400, 72)} {s.p(372, -15)}--{s.p(372, 60)};")
    s.dim((0, 62), (400, 62), "400", 0.4)
    s.dimout((412, 0), (412, 40), "40", "anchor=west"); s.dimout((412, -45), (412, -15), r"30 $\pm$ 0.1", "anchor=west")
    s.lab(200, 20, r"از رو"); s.lab(200, -30, r"از پهلو")
    s.lead((386, -15), (440, 66), r"طول تماس با لایی: \T{28}", "anchor=west")
    # shim behind the bearing face
    s.view(30, 47, 0.75)
    s.rect("ring", 4, 0, 34, 26); s.rect("thinl, fill=c3!60!black", 0, 0, 4, 26); s.rect("lbar", -30, 2, 0, 24)
    s.lead((2, 23), (8, 31), r"لایی تنظیم \IT{9}، ضخامت باز", "anchor=south")
    s.lab(-15, 13, r"زبانه \IT{6}"); s.lab(19, 13, r"حلقه \IT{2}")
    s.lab(4, -3, r"لایی میان زبانه و پنجره", "anchor=north")
    # gasket in the groove, in and out
    for ox, out, name in ((80, 0, r"واشر عقب‌رفته"), (122, 3, r"بیشترین کورس")):
        s.view(ox, 47, 1.0)
        s.poly("ring", [(-14, 0), (20, 0), (20, 28), (-14, 28)])
        s.rect("thinl, fill=white", 4, 7.75, 20, 20.25)
        x = 20 - 13 + out
        s.rect("gask", x, 8, x + 13, 20)
        s.add(rf"\draw[red] {s.p(20, 0)}--{s.p(20, 7.75)} {s.p(20, 20.25)}--{s.p(20, 28)};")
        s.lab(5, -2, name + r" \IT{8}", "anchor=north")
        if out == 0:
            s.dimout((4, 31), (20, 31), "16", "anchor=south")
            s.dimout((-3, 7.75), (-3, 20.25), "12.5", "anchor=east")
        else:
            s.add(rf"\draw[ext] {s.p(20, 28)}--{s.p(20, 33)} {s.p(23, 20)}--{s.p(23, 33)};")
            s.num(21.5, 33, "3", "anchor=south", "lab")
            s.dimout((x, 5), (x + 13, 5), "13", "anchor=north")
    s.view(0, 0, 1)
    s.lab(77, 34, r"هر زبانه و هر لایی شماره پنجره خود را دارد. ضخامت لایی در مونتاژ انتخاب می‌شود. حد تعویض: ساییدگی \T{0.2}.")
    s.lab(77, 29, r"جنس لایی و لاستیک واشر و نیروی اصطکاک آن: باز. پهنای واشر کمی کمتر از \T{12.5}.")
    s.frame(191, "CH-950-04-2", "زبانه، لایی و واشر", r"۵ از ۱۰", r"\T{1 : 3.7}، زبانه \T{1 : 5}، واشر \T{1 : 1}", (100, k), r"\T{3.8}", "فقط دو برش بالا")
    s.save("04-2")


def polar(r, theta):
    a = math.radians(90 - theta)
    return r * math.cos(a), r * math.sin(a)


def sheet51():
    s = Sheet()
    s.view(77, 113, 0.088)
    r = RJO
    a1, a2 = 270 - D.SADDLE_HALF, 270 + D.SADDLE_HALF
    s.circ("draw=c2, line width=1.1pt", 0, 0, RJ + 2)
    s.circ("draw=c1, line width=1.5pt", 0, 0, RI + 4)
    x1, y1 = r * math.cos(math.radians(a1)), r * math.sin(math.radians(a1))
    s.add(rf"\draw[thinl, fill=cFill] {s.p(x1, -706)}--{s.p(x1, y1)} arc[start angle={a1}, end angle={a2}, radius={n(r * 0.088)}]--{s.p(-x1, -706)}--{s.p(-300, -706)}--{s.p(-220, -570)}--{s.p(220, -570)}--{s.p(300, -706)}--cycle;")
    s.circ("draw=c2, line width=1.1pt", 0, 0, RJ + 2)
    s.add(rf"\draw[axis] {s.p(-760, 0)}--{s.p(760, 0)} {s.p(0, -760)}--{s.p(0, 760)};")
    groups = {}
    for tag, v in D.NOZZLES.items():
        groups.setdefault(v[2], []).append(tag)
    for th, tags in groups.items():
        for tag in tags:
            w = D.outside(tag) / 2
            base = RO if D.NOZZLES[tag][4] == "chamber" else RJO
            c, sn = math.cos(math.radians(90 - th)), math.sin(math.radians(90 - th))
            pts = [(q * c - u * sn, q * sn + u * c) for q, u in ((base, -w), (640, -w), (640, w), (base, w))]
            s.poly("thinl, fill=white", pts)
        x, y = polar(790 if th == 0 else 775 if th == 180 else 740, th)
        s.lab(x, y, rf"\T{{{', '.join(tags)}}}\\\T{{{th}\textdegree}}", "fill=white")
    for tag, th in (("W1", 120), ("W4", 60), ("W5", 240)):
        rr = 479 if tag == "W1" else 525
        x, y = polar(rr, th)
        s.add(rf"\fill[c5] {s.p(x, y)} circle (0.9);")
        xx, yy = polar(330 if tag == "W1" else 650, th)
        s.lead((x, y), (xx, yy), rf"{tag}, {th}\textdegree", "fill=white", False)
    s.arc("-{Stealth[length=1.8mm]}, cInkB, line width=0.6pt", 0, 0, 260, 90, 40)
    s.lab(0, 150, r"زاویه از بالا،\\در جهت عقربه‌های ساعت", "fill=white")
    s.lab(0, -140, r"ضخامت محفظه \T{8}\\ضخامت ژاکت بخار \T{4}\\فاصله دو دیواره \T{40}", "fill=white")
    for sd in (-1, 1):
        s.arc("dm", 0, 0, 600, 270, 270 + sd * D.SADDLE_HALF)
    xx, yy = polar(600, 180 + 35)
    s.lab(xx, yy, r"\T{53\textdegree}", "fill=white")
    xx, yy = polar(600, 180 - 35)
    s.lab(xx, yy, r"\T{53\textdegree}", "fill=white")
    s.add(rf"\draw[cInk, line width=0.9pt] {s.p(-620, -708)}--{s.p(-130, -708)} {s.p(130, -708)}--{s.p(620, -708)};")
    s.view(0, 0, 1)
    s.lab(77, 36, r"دید از سمت بارگذاری. رواداری زاویه \T{0.5\textdegree}. هیچ نازل یا پایه‌ای روی درز نیست.")
    s.lab(77, 31, r"پایه سمت بارگذاری ثابت است. پایه سمت استریل روی سوراخ کشیده می‌لغزد.")
    s.frame(187, "CH-950-05-1", "جهت نازل‌ها و درزها", r"۶ از ۱۰", r"\T{1 : 11}", (400, 0.088), r"\textemdash")
    s.save("05-1")


def sheet52():
    s = Sheet()
    k = 0.058
    flat = C.plate_length(C.DJ, C.TJ) / 2
    for half, oy, seams, title in (("upper", 115, ("W5", "W4"), r"نیمه بالا، از \T{240\textdegree} تا \T{60\textdegree}"),
                                   ("lower", 32, ("W4", "W5"), r"نیمه پایین، از \T{60\textdegree} تا \T{240\textdegree}")):
        s.view(24, oy + 6, k)
        s.rect("jack, fill=c2!10", 0, 0, flat, 1200)
        s.num(0, 1215, seams[0], "anchor=south", "lab"); s.num(flat, 1215, seams[1], "anchor=south", "lab")
        s.lab(flat / 2, 1215, title, "anchor=south", "big")
        xs = {}
        for tag, v in D.NOZZLES.items():
            h, seam = D.jacket_half(v[2])
            if h != half:
                continue
            x, y = D.arc(v[2], seam, D.JACKET["flat"]), D.Z_LOAD - v[3]
            xs.setdefault(round(x), []).append(tag)
            s.circ("thinl, fill=white", x, y, D.outside(tag) / 2)
            s.add(rf"\draw[axis] {s.p(x - 55, y)}--{s.p(x + 55, y)} {s.p(x, y - 55)}--{s.p(x, y + 55)};")
            s.num(x + 58, y, f"{tag}: {y:.0f}", "anchor=west", "lab")
        s.add(rf"\draw[ext] {s.p(0, 0)}--{s.p(0, -20)};")
        for x in xs:
            s.add(rf"\draw[ext] {s.p(x, 0)}--{s.p(x, -25)};")
            s.num(x, -28, str(x), "anchor=north", "lab")
        s.num(0, -28, "0", "anchor=north", "lab")
        s.dim((flat + 90, 0), (flat + 90, 1200), r"1200 $\pm$ 1", 0.5, "rotate=90")
        s.add(rf"\draw[ext] {s.p(flat, 0)}--{s.p(flat, -25)};"); s.num(flat, -28, f"{flat:.0f}", "anchor=north", "lab")
        s.lab(-30, 600, r"\rotatebox{90}{از لبه سمت بارگذاری}", "anchor=east")
        if half == "lower":
            for z in D.SADDLES.values():
                y = D.Z_LOAD - z
                x0 = D.arc(180 - D.SADDLE_HALF, 60, D.JACKET["flat"]); x1 = D.arc(180 + D.SADDLE_HALF, 60, D.JACKET["flat"])
                s.rect("hid, draw=cInk", x0, y - 40, x1, y + 40)
            s.lab(330, D.Z_LOAD - 165, r"جای ورق واسط پایه، \T{W26, W27}")
        else:
            s.lab(400, 330, r"دید از سمت بیرون.\\محور سوراخ‌ها؛ اندازه و\\شکل سوراخ: یادداشت ۹")
    s.frame(202, "CH-950-05-2", "دو نیمه ژاکت بخار", r"۷ از ۱۰", r"\T{1 : 17}", (400, k), r"2 $\times$ 63")
    s.save("05-2")


def sheet6():
    s = Sheet()
    k = 0.62

    def neck(ox, oy, tag, name):
        w, b = D.outside(tag) / 2, D.NOZZLES[tag][5] / 2
        s.view(ox, oy, k)
        chamber = D.NOZZLES[tag][4] == "chamber"
        ext = w + 22
        if chamber:
            for sx in (1, -1):
                s.poly("shell", [(sx * ext, 0), (sx * (w + 2), 0), (sx * (w + 2 + 8 * math.tan(math.radians(30))), 8), (sx * ext, 8)])
                s.poly("ring, fill=cInkB!60", [(sx * w, 0), (sx * (w + 2), 0), (sx * (w + 2 + 8 * math.tan(math.radians(30))), 8), (sx * w, 13)])
                s.rect("jack", sx * ext, 48, sx * (w + 0.5), 52)
                s.poly("ring, fill=cInkB!60", [(sx * w, 52), (sx * w, 56), (sx * (w + 4), 52)])
                s.rect("ring", sx * b, 0, sx * w, 76)
        else:
            for sx in (1, -1):
                s.rect("jack", sx * ext, 48, sx * (w + 0.5), 52)
                s.poly("ring, fill=cInkB!60", [(sx * w, 52), (sx * w, 56), (sx * (w + 4), 52)])
                s.rect("ring", sx * b, 48, sx * w, 76)
        s.add(rf"\draw[axis] {s.p(0, -8 if chamber else 40)}--{s.p(0, 84)};")
        s.add(rf"\draw[ext] {s.p(-w, 76)}--{s.p(-w, 93)} {s.p(w, 76)}--{s.p(w, 93)};")
        s.dimout((-w, 90), (w, 90), rf"\O\ {2 * w:g}", "anchor=south")
        s.dimout((-b, 66), (b, 66), rf"\O\ {2 * b:g}", "anchor=south, inner sep=0.5pt")
        s.lab(0, 104, name, "anchor=south", "big")
        return w, ext
    w, ext = neck(45, 107, "N2", r"\T{N2}")
    s.dimout((ext - 5, 8), (ext - 5, 48), "40", "anchor=west"); s.dimout((-ext + 5, 0), (-ext + 5, 8), "8", "anchor=east")
    s.lead((w - 4, 0), (w + 8, -12), r"هم‌سطح با کف، سنگ‌خورده", "anchor=west")
    s.lead((-w, 11), (-w - 12, 26), r"گوشه \T{5}", "anchor=south")
    w, ext = neck(118, 107, "N1", r"\T{N1, N3, N4, N5, N6}")
    s.dimout((ext - 5, 8), (ext - 5, 48), "40", "anchor=west")
    neck(45, 30, "N7", r"\T{N7, N8, N9}")
    neck(118, 30, "N10", r"\T{N10}")
    s.view(0, 0, 1)
    s.lab(77, 49, r"سر همه گلوها در شعاع \T{640} از محور است. طول گلو هنگام جا زدن ژاکت: پرسش باز، یادداشت ۹.")
    s.lab(77, 44, r"دیواره \T{7} در \T{N1, N3--N6}: در بازنگری بعدی \T{8} (پرسش ۱۵). اندازه \T{N7--N10}: از حافظه؛ با جدول لوله وارسی شود.")
    s.lab(77, 39, r"سر گلو تا قطر لوله تراشیده شود؛ نوع اتصال با سازنده لوله: باز.")
    s.frame(180, "CH-950-06", "جزئیات نازل‌ها", r"۸ از ۱۰", r"\T{1 : 1.6}", (40, k), r"9.3")
    s.save("06")


def symbol(s, tip, x, y, d, below="", above="", name="", around=False, size=""):
    """American style: below the line = arrow side. (x, y) is the kink; the line runs to x + d."""
    s.add(rf"\draw[-{{Stealth[length=1.6mm]}}, cInk, line width=0.6pt] ({n(x)},{n(y)})--({n(tip[0])},{n(tip[1])});")
    s.add(rf"\draw[cInk, line width=0.6pt] ({n(x)},{n(y)})--({n(x + d)},{n(y)});")
    m = x + d / 2 - 2
    if "V" in below:
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(m)},{n(y)})--++(-1.9,-3.3) ({n(m)},{n(y)})--++(1.9,-3.3);")
    if "H" in below:                                  # single bevel
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(m)},{n(y)})--++(0,-3.3) ({n(m)},{n(y)})--++(2.6,-3.3);")
    if "F" in below:
        q = m - (5 if "H" in below else 0)
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(q)},{n(y)})--++(0,-3)--++(3,3);")
        s.add(rf"\node[lab, anchor=east] at ({n(q - 0.3)},{n(y - 1.7)}) {{\T{{{size}}}}};")
    if "F" in above:
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(m)},{n(y)})--++(0,3)--++(3,-3);")
        s.add(rf"\node[lab, anchor=east] at ({n(m - 0.3)},{n(y + 1.7)}) {{\T{{{size}}}}};")
    if "B" in above:
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(m - 1.8)},{n(y)}) arc[start angle=180, end angle=0, radius=1.8];")
    if "S" in above:
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(m - 2)},{n(y)}) rectangle ({n(m + 2)},{n(y + 1.5)});")
    if around:
        s.add(rf"\draw[cInk, line width=0.6pt] ({n(x)},{n(y)}) circle (1.0);")
    s.add(rf"\node[lab, anchor=south] at ({n(x + d - 4)},{n(y + 0.3)}) {{\T{{{name}}}}};")


def sheet7():
    s = Sheet()
    t30 = math.tan(math.radians(30))
    k = 1.25
    # a) shell seams
    s.view(8, 152, k)
    s.poly("shell", [(0, 0), (22, 0), (22 - 8 * t30, 8), (0, 8)]); s.poly("ring", [(24, 0), (46, 0), (46, 8), (24 + 8 * t30, 8)])
    s.poly("ring, fill=cInkB!60", [(22, 0), (24, 0), (24 + 8 * t30, 8), (22 - 8 * t30, 8)])
    s.add(rf"\fill[cInkB!80] {s.p(21, 0)} arc[start angle=180, end angle=360, radius={2 * k}]--cycle;")
    s.dimout((4, 0), (4, 8), "8", "anchor=west"); s.num(23, 11.5, r"60\textdegree", "", "lab"); s.num(23, -3, "2", "anchor=north", "lab")
    s.lab(23, -8, r"درز محفظه؛ پایین شکل، سمت درونی است", "anchor=north")
    symbol(s, (8 + 26.5 * k, 152 + 8.3 * k), 46, 172, 24, "V", "B", "W1--W3")
    # b) jacket seams
    s.view(88, 152, k)
    s.poly("jack", [(0, 0), (22, 0), (22 - 4 * t30, 4), (0, 4)]); s.poly("ring", [(24, 0), (46, 0), (46, 4), (24 + 4 * t30, 4)])
    s.poly("ring, fill=cInkB!60", [(22, 0), (24, 0), (24 + 4 * t30, 4), (22 - 4 * t30, 4)])
    s.rect("lbar", 10, -3, 36, 0)
    s.dimout((4, 0), (4, 4), "4", "anchor=west")
    s.lead((13, -1.5), (6, -6), r"تسمه پشت درز", "anchor=north"); s.num(23, 7.5, r"60\textdegree", "", "lab")
    s.lab(34, -8, r"ژاکت بخار", "anchor=north")
    symbol(s, (88 + 24.5 * k, 152 + 4.3 * k), 124, 172, 26, "V", "S", "W4--W7")
    # c) neck to shell
    s.view(8, 97, k)
    s.poly("shell", [(0, 0), (22, 0), (22 - 8 * t30, 8), (0, 8)]); s.rect("ring", 24, 0, 37, 26)
    s.poly("ring, fill=cInkB!60", [(22, 0), (24, 0), (24, 8), (22 - 8 * t30, 8)]); s.poly("ring, fill=cInkB!85", [(24, 8), (24, 13), (18, 8)])
    s.add(rf"\draw[axis] {s.p(44, -4)}--{s.p(44, 27)};")
    s.dimout((4, 0), (4, 8), "8", "anchor=west"); s.dimout((24, 22), (37, 22), "7 / 13", "anchor=south, inner sep=0.5pt")
    s.lab(23, -5, r"نازل به محفظه", "anchor=north")
    symbol(s, (8 + 21 * k, 97 + 10.5 * k), 25, 122, -19, "HF", "", "", True, "5")
    s.num(-4 + 4, 23, "W8--W13", "anchor=south west", "lab")
    # d) neck to jacket
    s.view(88, 97, k)
    s.rect("jack", 0, 8, 23, 12); s.rect("ring", 24, 0, 31, 26); s.poly("ring, fill=cInkB!85", [(24, 12), (24, 16), (20, 12)])
    s.add(rf"\draw[axis] {s.p(42, -4)}--{s.p(42, 27)};")
    s.lab(20, -5, r"نازل به ژاکت بخار", "anchor=north")
    symbol(s, (88 + 22 * k, 97 + 14 * k), 105, 124, -16, "F", "", "", True, "?")
    s.num(0, 25, "W14--W23", "anchor=south west", "lab")
    # e) guide ring
    s.view(8, 52, 0.36)
    s.rect("door", 0, 0, 90, 30); s.rect("door, fill=c4!38", 30, 30, 90, 80)
    s.poly("ring, fill=cInkB!85", [(30, 30), (30, 37), (23, 30)]);
    s.circ("draw=c5, line width=0.9pt, dash pattern=on 2pt off 1.2pt", 90, 30, 9)
    s.lead((98, 27), (112, 12), r"جای \T{W25}: باز،\\پرسش ۱۳", "anchor=west")
    s.lab(55, -8, r"حلقه راهنما به ورق در", "anchor=north")
    symbol(s, (8 + 26 * .36, 52 + 34 * .36), 13, 78, -10, "F", "", "", False, "5")
    s.num(-6, 75, "W24", "anchor=south west", "lab")
    # f) pad
    s.view(88, 58, 0.55)
    s.rect("jack", 0, 0, 90, 7); s.rect("thinl, fill=cFill", 12, -9, 78, 0); s.rect("thinl, fill=cFill", 38, -26, 52, -9)
    s.poly("ring, fill=cInkB!85", [(12, 0), (12, -6), (6, 0)]); s.poly("ring, fill=cInkB!85", [(78, 0), (78, -6), (84, 0)])
    s.lab(34, -18, r"پایه", "anchor=east"); s.lab(28, -29, r"ورق واسط پایه به ژاکت", "anchor=north")
    symbol(s, (88 + 82 * .55, 58 - 4 * .55), 143, 47, -18, "F", "", "", True, "?")
    s.num(67, -19, "W26, W27", "anchor=south west", "lab")
    s.view(0, 0, 1)
    s.lab(77, 33, r"شیوه نماد آمریکایی: شکل زیر خط، سمت پیکان است؛ شکل بالای خط، سمت دیگر. دایره: جوش دور تا دور.")
    s.lab(77, 28.5, r"علامت پرسش: اندازه حساب نشده است. هیچ جوشی پیش از دستورالعمل صلاحیت‌یافته اجرا نشود.")
    s.frame(184, "CH-950-07", "جزئیات جوش", r"۹ از ۱۰", r"نمادین", (20, k), r"\textemdash", "فقط چهار شکل بالا")
    s.save("07")


def fig_mark():
    """Why the length on the flat plate is not the length on the rolled shell."""
    s = Sheet()
    s.view(0, 0, 0.06)
    s.circ("draw=c1, fill=c1!25, line width=0.5pt", 0, 0, 480); s.circ("draw=c1, fill=white, line width=0.5pt", 0, 0, 400)
    s.circ("draw=c1, line width=0.5pt, dash pattern=on 3pt off 2pt", 0, 0, 440)
    x, y = polar(480, 120)
    s.add(rf"\draw[cInk, line width=1.2pt] {s.p(*polar(400, 120))}--{s.p(x, y)};"); s.num(*polar(395, 120), "W1", "anchor=east", "lab")
    s.add(rf"\draw[-{{Stealth[length=2mm]}}, c2, line width=1pt] {s.p(*polar(520, 120))} arc[start angle=-30, end angle=-270, radius={n(520 * .06)}];")
    s.add(rf"\draw[axis] {s.p(0, 0)}--{s.p(0, 640)}; \draw[axis, draw=c5] {s.p(0, 0)}--{s.p(*polar(640, -10))};")
    s.num(0, 650, r"N1, 0\textdegree", "anchor=south west", "lab")
    s.lab(*polar(655, -11), r"نشانه نادرست،\\\T{2\textdegree} پیش از جای درست", "anchor=south east")
    s.lab(-560, -100, r"متر نواری روی\\سطح بیرونی", "anchor=east")
    s.lab(0, -70, r"خط‌چین: سطح میانی،\\محیط \T{3009.6}")
    s.lab(0, -210, r"سطح بیرونی،\\محیط \T{3034.8}")
    s.lab(0, -640, r"ضخامت و زاویه خطا بزرگ‌نمایی شده‌اند", "")
    s.save("mark")


def fig_fit():
    """Upper jacket half on its way along two directions; full necks N1 and N6 in the frame of the chamber."""
    s = Sheet()
    tip, w, shift = 640, 20.3, 340               # the half just before it reaches the necks
    for ox, d in ((36, D.UPPER), (112, D.TURNED)):
        s.view(ox, 40, 0.043)
        s.circ("draw=c1, fill=c1!8, line width=1.3pt", 0, 0, 479)
        for th in (0, 270):
            c, sn = math.cos(math.radians(90 - th)), math.sin(math.radians(90 - th))
            s.poly("thinl, fill=cInkB!28", [(q * c - u * sn, q * sn + u * c) for q, u in ((483, -w), (tip, -w), (tip, w), (483, w))])
        dx, dy = polar(shift, d)
        s.arc("draw=c2, line width=1.3pt", dx, dy, 525, 30, 210)
        a, b = polar(740, d), polar(560, d)
        s.add(rf"\draw[flow, line width=0.9pt] {s.p(dx + a[0], dy + a[1])}--{s.p(dx + b[0], dy + b[1])};")
        s.add(rf"\draw[axis] {s.p(*polar(960, d))}--{s.p(*polar(250, d + 180))};")
        m = polar(1, d)                               # path of the far corners, seen from the half
        for q in ((w, tip), (-tip, -w)):
            s.add(rf"\draw[c5, line width=0.9pt, dash pattern=on 3pt off 2pt] {s.p(q[0] - 200 * m[0], q[1] - 200 * m[1])}--{s.p(q[0] + shift * m[0], q[1] + shift * m[1])};")
        s.num(-40, 600, "N1", "anchor=east", "lab"); s.num(-545, 40, "N6", "anchor=south", "lab")
        s.lab(0, 0, r"محفظه")
        s.lab(0, -640, rf"راستای \T{{{d:.0f}\textdegree}}", "", "big")
    s.save("fit")


def main():
    for f in (sheet1, sheet2, sheet3, sheet41, sheet42, sheet51, sheet52, sheet6, sheet7, fig_mark, fig_fit):
        f()


if __name__ == "__main__":
    main()
