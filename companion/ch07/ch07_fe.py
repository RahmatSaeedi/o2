"""Chapter 7: a small finite-element program (plane stress, 4-node elements).

    python companion/ch07/ch07_fe.py
Two plates under unit tension: one with a round hole, one with a sharp inner corner.
"""
from __future__ import annotations

import csv
import math
import os
import sys

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import ch07_corrosion as cor  # noqa: E402

E_MOD, NU = 200e3, 0.3
DMAT = E_MOD / (1 - NU ** 2) * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
GAUSS = 1 / math.sqrt(3)


def shape(xy, s, t):
    """Strain matrix and Jacobian of a 4-node element at the point (s, t)."""
    dn = 0.25 * np.array([[-(1 - t), (1 - t), (1 + t), -(1 + t)], [-(1 - s), -(1 + s), (1 + s), (1 - s)]])
    jac = dn @ xy
    g = np.linalg.solve(jac, dn)
    b = np.zeros((3, 8))
    b[0, 0::2], b[1, 1::2], b[2, 0::2], b[2, 1::2] = g[0], g[1], g[1], g[0]
    return b, np.linalg.det(jac)


# [start: solve]
def solve(xy, elements, fixed, load):
    """Displacements: K u = f, with the listed degrees of freedom held at zero."""
    rows, cols, vals = [], [], []
    for el in elements:
        ke = np.zeros((8, 8))
        for s in (-GAUSS, GAUSS):
            for t in (-GAUSS, GAUSS):
                b, det = shape(xy[el], s, t)
                ke += b.T @ DMAT @ b * det
        dof = np.ravel([[2 * n, 2 * n + 1] for n in el])
        rows.append(np.repeat(dof, 8)), cols.append(np.tile(dof, 8)), vals.append(ke.ravel())
    size = 2 * len(xy)
    k = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), (size, size)).tocsr()
    free = np.setdiff1d(np.arange(size), fixed)
    u = np.zeros(size)
    u[free] = spsolve(k[free][:, free], load[free])
    return u
# [end: solve]


def stress(xy, el, u, s, t):
    b, _ = shape(xy[el], s, t)
    return DMAT @ b @ np.ravel([[u[2 * n], u[2 * n + 1]] for n in el])


def grid(nr, nt, place):
    """Structured mesh: node (i, j) at place(i/nr, j/nt)."""
    xy = np.array([place(i / nr, j / nt) for i in range(nr + 1) for j in range(nt + 1)])
    q = lambda i, j: i * (nt + 1) + j                                   # noqa: E731
    return xy, [[q(i, j), q(i + 1, j), q(i + 1, j + 1), q(i, j + 1)] for i in range(nr) for j in range(nt)], q


def hole(n, radius=1.0, half=10.0):
    """Quarter of a square plate, pulled along x with unit stress; stress at the side of the hole."""
    def place(r, t):
        a = t * math.pi / 2
        inner = np.array([math.cos(a), math.sin(a)]) * radius
        outer = np.array([half, half * math.tan(a)]) if t <= 0.5 else np.array([half / math.tan(a), half])
        return inner + (outer - inner) * (math.exp(3 * r) - 1) / (math.exp(3) - 1)
    xy, els, q = grid(2 * n, 2 * n, place)
    load = np.zeros(2 * len(xy))
    for j in range(n):                                                  # edge x = half
        a, b = q(2 * n, j), q(2 * n, j + 1)
        length = abs(xy[b][1] - xy[a][1])
        load[2 * a] += length / 2
        load[2 * b] += length / 2
    fixed = [2 * k for k in range(len(xy)) if abs(xy[k][0]) < 1e-9] + \
            [2 * k + 1 for k in range(len(xy)) if abs(xy[k][1]) < 1e-9]
    u = solve(xy, els, np.array(fixed), load)
    # middle of the first two elements beside x = 0, carried on in a straight line to the edge
    one, two = els[2 * n - 1], els[4 * n - 1]
    y = [xy[q(i, 2 * n)][1] for i in range(3)]
    m1, m2 = (y[0] + y[1]) / 2, (y[1] + y[2]) / 2
    s1, s2 = stress(xy, one, u, 0, 1)[0], stress(xy, two, u, 0, 1)[0]
    return s1 + (s1 - s2) * (m1 - y[0]) / (m2 - m1), len(els)


def corner(n):
    """Square 2 x 2 without its upper right quarter; pulled up at the top; stress at the corner (1, 1)."""
    xy, idx, els = [], {}, []
    for i in range(2 * n + 1):
        for j in range(2 * n + 1):
            if i <= n or j <= n:
                idx[i, j] = len(xy)
                xy.append((i / n, j / n))
    for i in range(2 * n):
        for j in range(2 * n):
            if i < n or j < n:
                els.append([idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]])
    xy = np.array(xy)
    load = np.zeros(2 * len(xy))
    for i in range(n):
        for k in (idx[i, 2 * n], idx[i + 1, 2 * n]):
            load[2 * k + 1] += 0.5 / n
    fixed = [2 * idx[i, 0] + 1 for i in range(2 * n + 1)] + [2 * idx[0, 0]]
    u = solve(xy, els, np.array(fixed), load)
    el = [idx[n - 1, n], idx[n, n], idx[n, n + 1], idx[n - 1, n + 1]]   # element left of the corner, above it
    return stress(xy, el, u, 1, -1)[1], len(els)


def heywood(d_over_w):
    return (2 + (1 - d_over_w) ** 3) / (1 - d_over_w)


def main():
    out = ["hole, W/d = 10: Heywood's fit on the full section %.3f; very wide plate 3" % heywood(0.1)]
    sizes, rows = (3, 6, 12, 24), []
    for n in sizes:
        k, m = hole(n)
        c, mc = corner(n)
        rows.append((n, k, m, c, mc))
        out.append("n = %2d: hole %.3f with %d elements; corner %.2f with %d elements" % (n, k, m, c, mc))
    c2, mc = corner(48)
    rows.append((48, *hole(48), c2, mc))
    out.append("n = 48: hole %.3f; corner %.2f with %d" % (rows[-1][1], c2, mc))
    out.append("growth of the corner stress at each halving: "
               + ", ".join("%.3f" % (rows[i + 1][3] / rows[i][3]) for i in range(4)))
    cor.write_output(__file__, "i_fe", out)
    data = os.path.join(os.path.dirname(os.path.dirname(HERE)), "diagrams", "data")
    with open(os.path.join(data, "ch07-fe.csv"), "w", newline="\n") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["n", "hole", "corner"])
        for r in rows:
            w.writerow([r[0], "%.4f" % r[1], "%.4f" % r[3]])


if __name__ == "__main__":
    main()
