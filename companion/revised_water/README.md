# Revised values of the water side

`companion/design` is the first design; its values stay as they are. This folder holds the
values that replace some of them, each with the first value and the reason in its note.
The decisions and the instructions for the chapters are in `outline/plans/rulings-water.md`.

    python companion/revised_water/revised_water.py
    python -m pytest companion/revised_water -q

Read a value by name; a key without suffix is Herat (or both cities), `_kabul` is Kabul:

    from bookdata import read
    read("revised_water", "first_pass_feed_pressure_winter")

The program uses the models of chapters 12, 14, 27, 28, 29 and 30 and the read pump curve of
chapter 29. The tests use other routes: the march of companion/design, hand formulas, a
stream-by-stream water balance and small simulations.

Limits. The well analysis, failure rates and prices are teaching values. The film model for
silica has not been tested on the 4-inch element. The pump with 23 stages is the read curve
of 19 stages scaled by the number of stages; the maker's own curve decides. No value here
says that a plant or its water is ready for patients.

Order of the runs: `revised_steam` first, then `revised_water` and `revised_vessel`, which read its published values.
The rulings were checked and corrected on 2026-12-25; the table of all first and revised values is
`outline/revised-design.md` and the final changes file by file are in `outline/plans/apply/`.
