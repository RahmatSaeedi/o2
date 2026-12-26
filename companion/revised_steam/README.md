# revised_steam

Revised values for steam supply, sterilizer cycle, fleet, generators and energy.

`companion/design` is the first design and stays as it is. This program recalculates the values
that the chapters showed to be too weak, or that answered another question, and publishes them
as `revised_steam`. The reasons and the instructions for each chapter are in
`outline/plans/rulings-steam.md`.

    python companion/revised_steam/revised_steam.py          # about 20 s
    python -m pytest companion/revised_steam -q

A chapter program reads a value with `read("revised_steam", "cycle_time")`. Each note names the
first value and the reason for the change. Values tagged `assumed` are choices or unchecked
inputs (for example the discharge coefficient of the relief valve). None of them says that a
machine, a cycle or steam is ready for patients: only tests on the real machine by qualified
people do that.

Order of the runs: `revised_steam` first, then `revised_water` and `revised_vessel`, which read its published values.
The rulings were checked and corrected on 2026-12-25; the table of all first and revised values is
`outline/revised-design.md` and the final changes file by file are in `outline/plans/apply/`.
