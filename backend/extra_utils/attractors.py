"""The attractors shown on the Movies page: the equations, and a check that each one is chaotic.

    python -m extra_utils.attractors        prints the largest Lyapunov exponent of every system

A system is its name, the equations as text, the right-hand sides, a safe time step and a starting point.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np


def chua(x, y, z):
    diode = -0.714 * x + 0.5 * (-1.143 + 0.714) * (abs(x + 1) - abs(x - 1))
    return 15.6 * (y - x - diode), x - y + z, -28 * y


def torus(p):
    """A forced oscillator (x, speed, phase of the force) wound round a ring, one turn for each period."""
    x, y, phase = p
    x, y = x / abs(x).max(), y / abs(y).max()
    return np.array([(2.2 + x) * np.cos(phase), (2.2 + x) * np.sin(phase), y])


def flat(p):
    return p[:3]


CLASSIC = [
    ("Lorenz", "x' = 10(y − x)    y' = x(28 − z) − y    z' = xy − 8z/3",
     lambda x, y, z: (10 * (y - x), x * (28 - z) - y, x * y - 8 * z / 3), 0.004, (1, 1, 20)),
    ("Rössler", "x' = −y − z    y' = x + 0.2y    z' = 0.2 + z(x − 5.7)",
     lambda x, y, z: (-y - z, x + 0.2 * y, 0.2 + z * (x - 5.7)), 0.01, (1, 1, 0)),
    ("Chen", "x' = 35(y − x)    y' = −7x − xz + 28y    z' = xy − 3z",
     lambda x, y, z: (35 * (y - x), -7 * x - x * z + 28 * y, x * y - 3 * z), 0.0018, (1, 1, 20)),
    ("Thomas", "x' = sin y − 0.18x    y' = sin z − 0.18y    z' = sin x − 0.18z",
     lambda x, y, z: (np.sin(y) - 0.18 * x, np.sin(z) - 0.18 * y, np.sin(x) - 0.18 * z), 0.05, (1, 0, 0.5)),
    ("Aizawa", "x' = (z − 0.7)x − 3.5y    y' = 3.5x + (z − 0.7)y    z' = 0.6 + 0.95z − z³/3 − (x² + y²)(1 + 0.25z) + 0.1zx³",
     lambda x, y, z: ((z - 0.7) * x - 3.5 * y, 3.5 * x + (z - 0.7) * y,
                      0.6 + 0.95 * z - z**3 / 3 - (x * x + y * y) * (1 + 0.25 * z) + 0.1 * z * x**3),
     0.01, (0.1, 0, 0)),
    ("Halvorsen", "x' = −1.4x − 4y − 4z − y²    y' = −1.4y − 4z − 4x − z²    z' = −1.4z − 4x − 4y − x²",
     lambda x, y, z: (-1.4 * x - 4 * y - 4 * z - y * y, -1.4 * y - 4 * z - 4 * x - z * z,
                      -1.4 * z - 4 * x - 4 * y - x * x), 0.004, (-1.5, -1.4, 0.3)),
    ("Dadras", "x' = y − 3x + 2.7yz    y' = 1.7y − xz + z    z' = 2xy − 9z",
     lambda x, y, z: (y - 3 * x + 2.7 * y * z, 1.7 * y - x * z + z, 2 * x * y - 9 * z), 0.005, (1.1, 2.1, -2)),
    ("Four-Wing", "x' = 0.2x + yz    y' = 0.01x − 0.4y − xz    z' = −z − xy",
     lambda x, y, z: (0.2 * x + y * z, 0.01 * x - 0.4 * y - x * z, -z - x * y), 0.04, (1.3, -0.2, 0.1)),
    ("Rabinovich–Fabrikant", "x' = y(z − 1 + x²) + 0.1x    y' = x(3z + 1 − x²) + 0.1y    z' = −2z(0.14 + xy)",
     lambda x, y, z: (y * (z - 1 + x * x) + 0.1 * x, x * (3 * z + 1 - x * x) + 0.1 * y, -2 * z * (0.14 + x * y)),
     0.008, (-1, 0, 0.5)),
    ("Arneodo", "x' = y    y' = z    z' = 5.5x − 3.5y − z − x³",
     lambda x, y, z: (y, z, 5.5 * x - 3.5 * y - z - x**3), 0.01, (0.2, 0.2, -0.7)),
    ("Chua", "x' = 15.6(y − x − f(x))    y' = x − y + z    z' = −28y    f(x) = −0.714x − 0.2145(|x + 1| − |x − 1|)",
     chua, 0.0065, (0.7, 0, 0)),
]
MORE = [
    ("Lü", "x' = 36(y − x)    y' = −xz + 20y    z' = xy − 3z",
     lambda x, y, z: (36 * (y - x), -x * z + 20 * y, x * y - 3 * z), 0.0018, (1, 1, 20)),
    ("Liu", "x' = 10(y − x)    y' = 40x − xz    z' = 4x² − 2.5z",
     lambda x, y, z: (10 * (y - x), 40 * x - x * z, 4 * x * x - 2.5 * z), 0.002, (1, 1, 20)),
    ("Dequan Li", "x' = 40(y − x) + 0.16xz    y' = 55x + 20y − xz    z' = 11z/6 + xy − 0.65x²",
     lambda x, y, z: (40 * (y - x) + 0.16 * x * z, 55 * x + 20 * y - x * z, 11 / 6 * z + x * y - 0.65 * x * x),
     0.0005, (0.35, 0, -0.16)),
    ("Chen–Lee", "x' = 5x − yz    y' = −10y + xz    z' = −0.38z + xy/3",
     lambda x, y, z: (5 * x - y * z, -10 * y + x * z, -0.38 * z + x * y / 3), 0.004, (1, 0, 4.5)),
    ("Lorenz 1984", "x' = −y² − z² − x/4 + 2    y' = xy − 4xz − y + 1    z' = 4xy + xz − z",
     lambda x, y, z: (-y * y - z * z - x / 4 + 2, x * y - 4 * x * z - y + 1, 4 * x * y + x * z - z),
     0.01, (0.5, 0.5, 0.5)),
    ("Burke–Shaw", "x' = −10(x + y)    y' = −y − 10xz    z' = 10xy + 4.272",
     lambda x, y, z: (-10 * (x + y), -y - 10 * x * z, 10 * x * y + 4.272), 0.005, (0.6, 0, 0)),
    ("Shimizu–Morioka", "x' = y    y' = x(1 − z) − 0.75y    z' = x² − 0.45z",
     lambda x, y, z: (y, x * (1 - z) - 0.75 * y, x * x - 0.45 * z), 0.02, (0.1, 0, 1)),
    ("Rucklidge", "x' = −2x + 6.7y − yz    y' = x    z' = −z + y²",
     lambda x, y, z: (-2 * x + 6.7 * y - y * z, x, -z + y * y), 0.01, (1, 0, 4.5)),
    ("Newton–Leipnik", "x' = −0.4x + y + 10yz    y' = −x − 0.4y + 5xz    z' = 0.175z − 5xy",
     lambda x, y, z: (-0.4 * x + y + 10 * y * z, -x - 0.4 * y + 5 * x * z, 0.175 * z - 5 * x * y),
     0.01, (0.349, 0, -0.16)),
    ("Moore–Spiegel", "x' = y    y' = z    z' = −z − (20x² − 14)y − 6x",
     lambda x, y, z: (y, z, -z - (20 * x * x - 14) * y - 6 * x), 0.003, (0.1, 0.1, 0.1)),
    ("Rikitake Dynamo", "x' = −2x + yz    y' = −2y + x(z − 5)    z' = 1 − xy",
     lambda x, y, z: (-2 * x + y * z, -2 * y + x * (z - 5), 1 - x * y), 0.008, (1, 1, 2)),
    ("Sakarya", "x' = −x + y + yz    y' = −x − y + 0.4xz    z' = z − 0.3xy",
     lambda x, y, z: (-x + y + y * z, -x - y + 0.4 * x * z, z - 0.3 * x * y), 0.005, (1, -1, 1)),
    ("Bouali", "x' = x(4 − y) + 0.3z    y' = −y(1 − x²)    z' = −x(1.5 − z) − 0.05z",
     lambda x, y, z: (x * (4 - y) + 0.3 * z, -y * (1 - x * x), -x * (1.5 - z) - 0.05 * z), 0.004, (1, 0.1, 0.1)),
    ("Yu–Wang", "x' = 10(y − x)    y' = 40x − 2xz    z' = exp(xy) − 2.5z",
     lambda x, y, z: (10 * (y - x), 40 * x - 2 * x * z, np.exp(x * y) - 2.5 * z), 0.001, (2.2, 2.4, 28)),
    ("Finance", "x' = 4.999x + z + xy    y' = −0.2y − x²    z' = −x − 1.1z",
     lambda x, y, z: (4.999 * x + z + x * y, -0.2 * y - x * x, -x - 1.1 * z), 0.01, (0.1, 0.2, 0.3)),
    ("Anishchenko–Astakhov", "x' = 1.2x + y − xz    y' = −x    z' = −0.5z + 0.5x² (x > 0)",
     lambda x, y, z: (1.2 * x + y - x * z, -x, -0.5 * z + 0.5 * x * x * (x > 0)), 0.01, (0.5, 0.5, 0.5)),
    ("Genesio–Tesi", "x' = y    y' = z    z' = −x − 1.1y − 0.44z + x²",
     lambda x, y, z: (y, z, -x - 1.1 * y - 0.44 * z + x * x), 0.02, (0.1, 0.1, 0.1)),
    ("Coullet", "x' = y    y' = z    z' = 0.8x − 1.1y − 0.45z − x³",
     lambda x, y, z: (y, z, 0.8 * x - 1.1 * y - 0.45 * z - x**3), 0.02, (0.1, 0.1, 0)),
    ("Hindmarsh–Rose Neuron", "x' = y − x³ + 3x² − z + 3.25    y' = 1 − 5x² − y    z' = 0.005(4x + 6.4 − z)",
     lambda x, y, z: (y - x**3 + 3 * x * x - z + 3.25, 1 - 5 * x * x - y, 0.005 * (4 * x + 6.4 - z)),
     0.02, (-1, -5, 3)),
    ("Forced Duffing Oscillator", "x'' = x − x³ − 0.25x' + 0.3 cos t",
     lambda x, y, t: (y, x - x**3 - 0.25 * y + 0.3 * np.cos(t), np.ones_like(t)), 0.03, (0.5, 0, 0), torus),
    ("Ueda (Japanese Attractor)", "x'' = −x³ − 0.05x' + 7.5 cos t",
     lambda x, y, t: (y, -x**3 - 0.05 * y + 7.5 * np.cos(t), np.ones_like(t)), 0.01, (2.5, 0, 0), torus),
    ("Forced Van der Pol Oscillator", "x'' = 3(1 − x²)x' − x + 5 cos 1.788t",
     lambda x, y, t: (y, 3 * (1 - x * x) * y - x + 5 * np.cos(t), np.full_like(t, 1.788)), 0.006, (1, 0, 0), torus),
    ("Hyperchaotic Rössler", "x' = −y − z    y' = x + 0.25y + w    z' = 3 + xz    w' = −0.5z + 0.05w",
     lambda x, y, z, w: (-y - z, x + 0.25 * y + w, 3 + x * z, -0.5 * z + 0.05 * w), 0.005, (-10, -6, 0, 10), flat),
    ("Lorenz–Stenflo", "x' = y − x + 1.5w    y' = x(26 − z) − y    z' = xy − 0.7z    w' = −x − w",
     lambda x, y, z, w: (y - x + 1.5 * w, x * (26 - z) - y, x * y - 0.7 * z, -x - w), 0.01, (1, 1, 1, 1), flat),
]

SPROTT = [  # J. C. Sprott's simplest chaotic flows, cases B to S (case A has no attractor)
    ("B", "x' = yz    y' = x − y    z' = 1 − xy",
     lambda x, y, z: (y * z, x - y, 1 - x * y)),
    ("C", "x' = yz    y' = x − y    z' = 1 − x²",
     lambda x, y, z: (y * z, x - y, 1 - x * x)),
    ("D", "x' = −y    y' = x + z    z' = xz + 3y²",
     lambda x, y, z: (-y, x + z, x * z + 3 * y * y)),
    ("E", "x' = yz    y' = x² − y    z' = 1 − 4x",
     lambda x, y, z: (y * z, x * x - y, 1 - 4 * x)),
    ("F", "x' = y + z    y' = −x + 0.5y    z' = x² − z",
     lambda x, y, z: (y + z, -x + 0.5 * y, x * x - z)),
    ("G", "x' = 0.4x + z    y' = xz − y    z' = −x + y",
     lambda x, y, z: (0.4 * x + z, x * z - y, -x + y)),
    ("H", "x' = −y + z²    y' = x + 0.5y    z' = x − z",
     lambda x, y, z: (-y + z * z, x + 0.5 * y, x - z)),
    ("I", "x' = −0.2y    y' = x + z    z' = x + y² − z",
     lambda x, y, z: (-0.2 * y, x + z, x + y * y - z)),
    ("J", "x' = 2z    y' = −2y + z    z' = −x + y + y²",
     lambda x, y, z: (2 * z, -2 * y + z, -x + y + y * y)),
    ("K", "x' = xy − z    y' = x − y    z' = x + 0.3z",
     lambda x, y, z: (x * y - z, x - y, x + 0.3 * z)),
    ("L", "x' = y + 3.9z    y' = 0.9x² − y    z' = 1 − x",
     lambda x, y, z: (y + 3.9 * z, 0.9 * x * x - y, 1 - x)),
    ("M", "x' = −z    y' = −x² − y    z' = 1.7 + 1.7x + y",
     lambda x, y, z: (-z, -x * x - y, 1.7 + 1.7 * x + y)),
    ("N", "x' = −2y    y' = x + z²    z' = 1 + y − 2z",
     lambda x, y, z: (-2 * y, x + z * z, 1 + y - 2 * z)),
    ("O", "x' = y    y' = x − z    z' = x + xz + 2.7y",
     lambda x, y, z: (y, x - z, x + x * z + 2.7 * y)),
    ("P", "x' = 2.7y + z    y' = −x + y²    z' = x + y",
     lambda x, y, z: (2.7 * y + z, -x + y * y, x + y)),
    ("Q", "x' = −z    y' = x − y    z' = 3.1x + y² + 0.5z",
     lambda x, y, z: (-z, x - y, 3.1 * x + y * y + 0.5 * z)),
    ("R", "x' = 0.9 − y    y' = 0.4 + z    z' = xy − z",
     lambda x, y, z: (0.9 - y, 0.4 + z, x * y - z)),
    ("S", "x' = −x − 4y    y' = x + z²    z' = 1 + x",
     lambda x, y, z: (-x - 4 * y, x + z * z, 1 + x)),
]
SPROTT = [("Sprott " + name, text, flow, 0.015, (0.05, 0.05, 0.05)) for name, text, flow in SPROTT]


def ikeda(x, y, u):
    t = 0.4 - 6 / (1 + x * x + y * y)
    return 1 + u * (x * np.cos(t) - y * np.sin(t)), u * (x * np.sin(t) + y * np.cos(t))


def gumowski(x, y, m):
    f = lambda v: m * v + 2 * (1 - m) * v * v / (1 + v * v)
    new = y + 0.008 * (1 - 0.05 * y * y) * y + f(x)
    return new, -x + f(new)


def icon(degree):
    def step(x, y, l, a, b, g):
        z = x + 1j * y
        z = (l + a * abs(z) ** 2 + b * (z**degree).real) * z + g * np.conj(z) ** (degree - 1)
        return z.real, z.imag
    return step


def affine(rows, chances):
    """An iterated function system: at every step each point takes one of the maps by chance."""
    rows, edges, rng = np.array(rows, float), np.cumsum(chances), np.random.default_rng(5)

    def step(x, y, _):
        a, b, c, d, e, f = rows[np.searchsorted(edges, rng.random(x.shape) * edges[-1])].T
        return a * x + b * y + e, c * x + d * y + f
    return step


def kaplan(x, y, a):
    return (2 * x + 1e-9 * np.sin(1e6 * y)) % 1, a * y + np.cos(4 * np.pi * x)


def zaslavskii(x, y, e):
    m = (1 - np.exp(-3)) / 3
    force = e * np.cos(2 * np.pi * x)
    return (x + 400 / 3 * (1 + m * y + m * force)) % 1, np.exp(-3) * (y + force)


# name, equations, the map (x, y, parameters), the parameters at the start and at the end of the scene, start point
MAPS = [
    ("Hénon", "x → 1 − 1.4x² + y    y → bx    b = 0.05 … 0.3", lambda x, y, a, b: (1 - a * x * x + y, b * x), (1.4, 0.05), (1.4, 0.3), 0.1),
    ("Lozi", "x → 1 − 1.7|x| + y    y → bx    b = 0.1 … 0.5", lambda x, y, a, b: (1 - a * abs(x) + y, b * x), (1.7, 0.1), (1.7, 0.5), 0.1),
    ("Clifford", "x → sin ay + c cos ax    y → sin bx + d cos by",
     lambda x, y, a, b, c, d: (np.sin(a * y) + c * np.cos(a * x), np.sin(b * x) + d * np.cos(b * y)),
     (-1.4, 1.6, 1.0, 0.7), (-1.7, 1.75, 0.8, 1.1), 0.1),
    ("De Jong", "x → sin ay − cos bx    y → sin cx − cos dy",
     lambda x, y, a, b, c, d: (np.sin(a * y) - np.cos(b * x), np.sin(c * x) - np.cos(d * y)),
     (1.4, -2.3, 2.4, -2.1), (1.65, -2.05, 2.1, -1.8), 0.1),
    ("Svensson", "x → d sin ax − sin by    y → c cos ax + cos by",
     lambda x, y, a, b, c, d: (d * np.sin(a * x) - np.sin(b * y), c * np.cos(a * x) + np.cos(b * y)),
     (1.5, -1.8, 1.6, 0.9), (1.4, -2.1, 1.3, 1.2), 0.1),
    ("Bedhead", "x → y sin(xy/b) + cos(ax − y)    y → x + sin(y)/b",
     lambda x, y, a, b: (np.sin(x * y / b) * y + np.cos(a * x - y), x + np.sin(y) / b), (-0.67, -0.7975), (-0.71, -0.8475), 1),
    ("Fractal Dream", "x → sin by + c sin bx    y → sin ax + d sin ay",
     lambda x, y, a, b, c, d: (np.sin(b * y) + c * np.sin(b * x), np.sin(a * x) + d * np.sin(a * y)),
     (-0.967, 2.880, 0.765, 0.745), (-1.05, 2.85, 0.8, 0.75), 0.1),
    ("Ikeda", "z → 1 + u z exp(i(0.4 − 6/(1 + |z|²)))", ikeda, (0.84,), (0.9,), 0.1),
    ("Tinkerbell", "x → x² − y² + ax − 0.6013y    y → 2xy + 2x + 0.5y    a = 0.84 … 0.9",
     lambda x, y, a: (x * x - y * y + a * x - 0.6013 * y, 2 * x * y + 2 * x + 0.5 * y), (0.84,), (0.9,), (-0.72, -0.64)),
    ("Gumowski–Mira", "x → y + 0.008(1 − 0.05y²)y + f(x)    y → −x + f(x)    f(x) = μx + 2(1 − μ)x²/(1 + x²)", gumowski, (-0.496,), (-0.48,), 0.1),
    ("Duffing Map (Holmes)", "x → y    y → −bx + 2.75y − y³    b = −0.1 … 0.2",
     lambda x, y, a, b: (y, -b * x + a * y - y**3), (2.75, -0.1), (2.75, 0.2), 0.1),
    ("Burgers Map", "x → ax − y²    y → 1.75y + xy    a = 0.85 … 0.75",
     lambda x, y, a, b: (a * x - y * y, b * y + x * y), (0.85, 1.75), (0.75, 1.75), (-0.1, 0.1)),
    ("Delayed Logistic Map", "x → ax(1 − y)    y → x    a = 2.05 … 2.27",
     lambda x, y, a: (a * x * (1 - y), x), (2.05,), (2.27,), 0.5),  # a smooth ring that breaks up into chaos
    ("Kaplan–Yorke", "x → 2x mod 1    y → ay + cos 4πx    a = 0.6 … 0.2", kaplan, (0.6,), (0.2,), (0.13, 0.1)),
    ("Zaslavskii", "x → x + ν(1 + μy + με cos 2πx) mod 1    y → e⁻³(y + ε cos 2πx)    ε = 0.1 … 0.3", zaslavskii, (0.1,), (0.3,), 0.1),
    ("Symmetric Icon: Emperor's Cloak", "z → (λ + α|z|²)z + γ z̄⁴", icon(5), (-1.9, 1.806, 0, 1), (-1.806, 1.806, 0, 1), 0.01),
    ("Symmetric Icon: Trampoline", "z → (λ + α|z|² + β Re z³)z + γ z̄²", icon(3), (1.5, -1, 0.1, -0.82), (1.56, -1, 0.1, -0.82), 0.01),
    ("Symmetric Icon: Mayan Bracelet", "z → (λ + α|z|² + β Re z⁷)z + γ z̄⁶", icon(7), (-2.08, 1, -0.1, 0.25), (-2.08, 1, -0.1, 0.167), 0.01),
    ("Symmetric Icon: Pentagon", "z → (λ + α|z|²)z + γ z̄⁴", icon(5), (2.65, -2, 0, -0.5), (2.6, -2, 0, -0.5), 0.01),
]
# These settle on a fractal by chance, whatever the start: attractors, though not chaotic flows.
CHANCE = [
    ("Barnsley Fern", "one of four affine maps, by chance",
     affine([(0, 0, 0, 0.16, 0, 0), (0.85, 0.04, -0.04, 0.85, 0, 1.6), (0.2, -0.26, 0.23, 0.22, 0, 1.6),
             (-0.15, 0.28, 0.26, 0.24, 0, 0.44)], (1, 85, 7, 7)), (0,), (0,), 0.1),
    ("Sierpinski Triangle", "halfway to one of three corners, by chance",
     affine([(0.5, 0, 0, 0.5, 0, 0), (0.5, 0, 0, 0.5, 0.5, 0), (0.5, 0, 0, 0.5, 0.25, 0.433)], (1, 1, 1)), (0,), (0,), 0.1),
    ("Heighway Dragon", "one of two turns by 45°, by chance",
     affine([(0.5, -0.5, 0.5, 0.5, 0, 0), (-0.5, -0.5, 0.5, -0.5, 1, 0)], (1, 1)), (0,), (0,), 0.1),
]


def mackey_glass(paths, steps, start=0.9, delay=170, step=0.1, every=4, settle=6000):
    """x' = 0.2 x(t - 17) / (1 + x(t - 17)^10) - 0.1 x, drawn as x(t), x(t - 17/2), x(t - 17)."""
    past = [start + 0.1 * np.random.default_rng(2).random(paths)] * (delay + 1)
    kept = []
    for index in range(settle + steps * every):
        late, now = past[-1 - delay], past[-1]
        past.append(now + step * (0.2 * late / (1 + late**10) - 0.1 * now))
        if index >= settle and (index - settle) % every == 0:
            kept.append((past[-1], past[-1 - delay // 2], past[-1 - delay]))
    return np.array(kept).transpose(2, 0, 1)


MACKEY_GLASS = ("Mackey–Glass (Delay Equation)", "x' = 0.2 x(t − 17) / (1 + x(t − 17)¹⁰) − 0.1x", mackey_glass)


def advance(flow, point, step):
    rate = lambda p: np.array(flow(*p))
    a = rate(point)
    b = rate(point + step / 2 * a)
    c = rate(point + step / 2 * b)
    return point + step / 6 * (a + 2 * b + 2 * c + rate(point + step * c))


def exponent(advance_once, point, steps, unit, settle):
    """The mean growth rate of a tiny separation (Benettin), averaged over neighbouring starts."""
    for _ in range(settle):
        point = advance_once(point)
    apart, total = 1e-8, 0
    other = point + apart / np.sqrt(len(point))
    for _ in range(steps):
        point, other = advance_once(point), advance_once(other)
        gap = np.linalg.norm(other - point, axis=0)
        total = total + np.log(gap / apart)
        other = point + (other - point) * apart / gap
    return float(np.nanmedian(total / steps / unit)), point


def check(job):
    """One line of the report. A system is given by its place in the lists: functions cannot be sent to a process."""
    kind, index = job
    noise = np.random.default_rng(1)
    with np.errstate(all="ignore"):
        if kind == "flow":
            name, _, flow, step, start, *_ = (CLASSIC + MORE + SPROTT)[index]
            point = np.array(start, float)[:, None] + noise.normal(0, 0.02, (len(start), 8))
            rate, last = exponent(lambda p: advance(flow, p, step), point, round(300 / step**0.7), step, 8000)
        else:
            name, _, move, *ends, start = MAPS[index // 2]
            point = np.broadcast_to(np.array(start, float).reshape(-1, 1), (2, 8)) + noise.normal(0, 0.004, (2, 8))
            rate, last = exponent(lambda p: np.array(move(*p, *ends[index % 2])), point, 4000, 1, 2000)
    stay = np.isfinite(last).all(0).sum()
    return f"{name:32s} {rate:8.4f}  {stay}/8 stay {'' if rate > 0.004 and stay == 8 else '   <-- not chaotic'}"


def main():
    jobs = [("flow", i) for i in range(len(CLASSIC + MORE + SPROTT))] + [("map", i) for i in range(2 * len(MAPS))]
    with ProcessPoolExecutor() as pool:
        print(*pool.map(check, jobs), sep="\n")


if __name__ == "__main__":
    main()
