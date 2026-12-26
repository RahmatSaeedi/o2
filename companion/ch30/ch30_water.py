"""Chapter 30: bacteria in the tank, heat in a dead leg, salt, sampling."""
import math


# [start: growth]
def steady_count(n_in, release, tau, g, kill=0.0):
    """Organisms per mL of a mixed tank. tau in h; g, kill in 1/h; release in 1/(mL h). None: no steady state."""
    loss = 1 / tau + kill - g
    return (n_in / tau + release) / loss if loss > 0 else None
# [end: growth]


def return_rate(surplus, usable, passed=0.0):
    """1/h: removal by a stream that leaves the tank, crosses a membrane and comes back. surplus in m3/h."""
    return (1 - passed) * surplus / usable


def salt_steady(c_in, tau, k_return):
    """Mixed tank with return of nearly salt-free water, mg/L."""
    return c_in / (1 + k_return * tau)


def salt_step(t, tau, k_return=0.0):
    """Share of a sudden change of the inlet that the tank shows after t hours."""
    fast = 1 / (1 / tau + k_return)
    return fast / tau * (1 - math.exp(-t / fast))


def follow(n_in, release, tau, g, kill, hours, n0=0.0, dt=0.01):
    """Second route: the balance in small steps (midpoint rule)."""
    f = lambda n: (n_in - n) / tau + release + (g - kill) * n                          # noqa: E731
    n = n0
    for _ in range(int(hours / dt)):
        n += dt * f(n + dt / 2 * f(n))
    return n


def rate(doubling_h):
    return math.log(2) / doubling_h


# ---- dead leg --------------------------------------------------------------
class Branch:
    """Capped branch: stirred to depth x_p by the loop, still water behind it. Lengths from the loop axis, in m."""

    def __init__(self, inner, wall, h_out=10.0, k_w=0.65, k_s=16.0, rc_w=4.1e6, rc_s=4.0e6):
        outer = inner + 2 * wall
        aw, as_ = math.pi / 4 * inner ** 2, math.pi / 4 * (outer ** 2 - inner ** 2)
        self.conduct = k_w * aw + k_s * as_                    # W m/K
        self.lateral = h_out * math.pi * outer                 # W/(m K)
        self.store = rc_w * aw + rc_s * as_                    # J/(m K)
        self.cap = h_out * math.pi / 4 * outer ** 2            # W/K
        self.m = math.sqrt(self.lateral / self.conduct)

    # [start: fin]
    def end_ratio(self, length):
        """(T_end - T_room) / (T_loop - T_room) of still water of this length, end cap without loss."""
        return 1 / math.cosh(self.m * length)
    # [end: fin]

    def with_cap(self, length):
        s = self.cap / (self.conduct * self.m)
        return 1 / (math.cosh(self.m * length) + s * math.sinh(self.m * length))

    def transient(self, length, minutes, ramp=0.0):
        """Second route: explicit steps in time and place, cap included, from a cold start."""
        n = max(6, min(30, round(length / 0.004)))
        dx = length / n
        dt = 0.4 * dx * dx * self.store / self.conduct
        x, t = [0.0] * (n + 1), 0.0
        while t < minutes * 60:
            t += dt
            new = x[:]
            new[0] = min(1.0, t / (ramp * 60)) if ramp else 1.0
            for i in range(1, n):
                new[i] = x[i] + dt / self.store * (self.conduct * (x[i - 1] - 2 * x[i] + x[i + 1]) / dx ** 2 - self.lateral * x[i])
            new[n] = x[n] + dt / (self.store * dx / 2) * (self.conduct * (x[n - 1] - x[n]) / dx
                                                          - self.lateral * dx / 2 * x[n] - self.cap * x[n])
            x = new
        return x[n]


# Austen (2005), Dublin City University: 50 mm tube, loop 78 C, room 21 C; end temperature by velocity and L/d
MEASURED = {6: {0.19: 21.74, 0.28: 24.79, 0.56: 34.35, 0.85: 53.13, 1.03: 69.56, 1.22: 76.29, 1.50: 75.97},
            4: {0.19: 28.95, 0.28: 57.30, 0.56: 74.21, 0.85: 72.61, 1.03: 72.02, 1.22: 70.76, 1.50: 74.25},
            2: {0.19: 74.00, 0.28: 77.18, 0.56: 78.21, 1.03: 78.17, 1.50: 78.84}}
PENETRATION = {6: {0.19: 2.3, 0.28: 3.2, 0.56: 4.2, 0.85: 5.0, 1.03: 5.1, 1.22: 5.5, 1.50: 5.8},
               4: {0.19: 2.2, 0.28: 3.4, 0.56: 3.8, 0.85: 3.8, 1.03: 3.8, 1.22: 3.8, 1.50: 3.9}}


def minutes_at(t, a0=600.0):
    """Time at t (C) that equals a0 seconds at 80 C, z = 10 C."""
    return a0 / 60 * 10 ** ((80 - t) / 10)


# ---- salt and samples ------------------------------------------------------
def conductivity(tds, molar_mass, molar_conductivity):
    """uS/cm at 25 C from mg/L; molar conductivity in S cm2/mol (dilute water, no interaction of ions)."""
    return tds / molar_mass * molar_conductivity


def blend(c1, c2, target):
    """Share of water 1 in a mixture with concentration `target`."""
    return (target - c2) / (c1 - c2)


def zero_limit(volume_ml, risk=0.05):
    """Organisms per 100 mL that would still give no colony with probability `risk`."""
    return -math.log(risk) / volume_ml * 100


def missed(share, samples):
    return (1 - share) ** samples
