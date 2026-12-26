# revised_vessel

One recalculated answer for each point of the pressure vessel, its doors, welds, supports and transport on
which the chapters disagreed. `companion/design` is the first design and is not changed; every record names
the first value and the reason for the change. The rulings and the instructions for each chapter are in
`outline/plans/rulings-vessel.md`.

    python companion/revised_vessel/revised_vessel.py
    python -m pytest companion/revised_vessel -q

Read a value with `read("revised_vessel", key)`; the keys are in `expected/handover.json`.

Inputs that are not in `companion/design`: yield stress 150 MPa (tube table opened by chapter 34) and 131 MPa
(recalled), better thickness gauge U95 0.05 mm (assumed), groove, bar arm and rim spring of the drawing
(chapter 35), frame and accessories 410 kg (assumed, chapter 39), pipe weight and slope (chapters 25 and 37),
steel at 20 C 200 GPa. The housing limits come from two papers of the maker, opened on 2026-12-25.

Checks in `test_revised_vessel.py`: the programs of chapters 34, 35, 36 and 39 on the same question, and by
another method the missing bar, the door energy, the air energy, the temperature lag and the corridor.

Not checked: the texts of ASME VIII, EN 13445 and EN 285; the guide ring and end ring (a finite-element
analysis is needed). Worked example, not released for manufacture.

Order of the runs: `revised_steam` first, then `revised_water` and `revised_vessel`, which read its published values.
The rulings were checked and corrected on 2026-12-25; the table of all first and revised values is
`outline/revised-design.md` and the final changes file by file are in `outline/plans/apply/`.
