# companion/steam: water and steam properties (IAPWS-IF97)

Source key: `iapws_if97` (IAPWS R7-97(2012)), regions 1, 2 and 4. Coefficients were extracted by
program from the release; all digits of its Tables 5, 15, 35 and 36, the triple and critical
points, and the limits of Table 44 are reproduced (`python -m pytest companion/steam`).

**Units:** pressure in kPa **absolute** (never gauge), temperature in C, `h`, `u` in kJ/kg,
`s`, `cp` in kJ/(kg K), `v` in m3/kg, `chi` (dryness) from 0 to 1.

| Function | Returns | Range |
|---|---|---|
| `p_sat(t)` | kPa absolute | 0 to 373.946 C |
| `t_sat(p)` | C | 0.6112 to 22 064 kPa |
| `liquid(p, t)` | `v, h, s, cp, u` | 0 to 350 C, `p_sat(t)` to 100 000 kPa |
| `vapour(p, t)` | `v, h, s, cp, u` | 0 to 800 C, 0 < p <= `p_sat(t)`; above 350 C, p <= 16 529 kPa |
| `saturated(p=...)` or `saturated(t=...)` | `p, t, hf, hg, hfg, vf, vg, sf, sg` | 0 to 350 C |
| `wet(p, chi)` | `p, t, chi, v, h, s, u` | saturation 0 to 350 C |
| `throttle(p1, p2, chi1=...)` or `throttle(p1, p2, t1=...)` | `p, t, superheat` (K above `t_sat(p2)`), `chi` (only when wet, else `None`), `h`, `phase` (`"liquid"`, `"wet"`, `"superheated"`) | constant enthalpy, p2 <= p1 |
| `superheat_after_throttling(p1, p2, chi1=... or t1=...)` | outlet temperature, C | `ValueError` if the outlet is not superheated |

Results are named tuples: use `state.h`, not a position. Outside the range every function raises
`ValueError` with the reason. Dry saturated steam is `chi1=1`; do not give `t1 = t_sat(p1)`.

```python
from steam import saturated, throttle      # companion/ is on the path in tests (conftest.py)

s = saturated(p=300)                       # 300 kPa absolute
print(f"{s.t:.2f} {s.hfg:.1f}")            # 133.53 2163.4
r = throttle(800, 300, chi1=1)             # dry saturated steam, 800 -> 300 kPa absolute
print(f"{r.t:.1f} {r.superheat:.1f} {r.phase}")   # 153.3 19.8 superheated
```

In a program run directly from `companion/chNN/`, put `companion/` on the path first:
`sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))`.

Not included: viscosity and conductivity (they are not in IF97), region 3 (saturated states above
350 C), region 5, metastable (subcooled) steam. Density is `1 / v`. The entropy and internal energy
of saturated liquid at the triple point (0.01 C) are zero by definition; `h` and `s` have meaning only as differences.
