"""Chapter 42: write an output whose long lines are folded to the printed width."""
import os
import sys
import textwrap

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from bookdata import write_output  # noqa: E402


def save(program, name, rows):
    out = []
    for r in rows:
        out += textwrap.wrap(r, 78, subsequent_indent="      ", drop_whitespace=False) if len(r) > 78 else [r]
    write_output(program, name, [s.rstrip() for s in out])
