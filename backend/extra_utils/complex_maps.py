"""The movies of complex functions on the Movies page, drawn with Manim (https://www.manim.community).

    manim -qh --fps 30 extra_utils/complex_maps.py Square        one of them; -a makes all

The plane carries a grid. Every point z of it walks in a straight line to f(z), stays there, and walks back.
Manim is only needed to make the movies, not to run the website, so it is not in requirements.txt.
"""
import numpy as np
from manim import (BLUE, DOWN, GREEN, GREY_B, LEFT, ORANGE, PINK, RED, TEAL, UL, UP, WHITE, YELLOW, BackgroundRectangle,
                   Circle, ComplexPlane, Create, Dot, FadeIn, FadeOut, MathTex, Scene, TexTemplate, UpdateFromAlphaFunc,
                   VGroup, VMobject, Write, interpolate_color, rate_functions)

FONT = TexTemplate(documentclass=r"\documentclass[12pt]{article}",
                   preamble=r"\usepackage{amsmath}\usepackage{amssymb}\pagestyle{empty}")
NAME = "#ff8fb1"
FAR = 60  # points beyond this are pulled back to it: 1/z sends 0 to infinity


def near(w):
    size = np.abs(w)
    return np.where(size > FAR, w * FAR / np.maximum(size, 1e-9), w)


class Line(VMobject):
    """A curve z(t) of the grid that remembers where its points start and where f sends them."""

    def __init__(self, points, f, color, width=2.2):
        super().__init__(stroke_color=color, stroke_width=width)
        points = np.asarray(points, dtype=complex)
        with np.errstate(all="ignore"):
            self.start, self.end = points, near(np.nan_to_num(f(points), nan=FAR, posinf=FAR, neginf=-FAR))


def lines_of(points, f, color, width=2.2):
    """The curve, cut where f jumps: at a pole, and where it was cut to be defined at all."""
    whole = Line(points, f, color, width)
    cuts = np.flatnonzero(np.abs(np.diff(whole.end)) > FAR / 4) + 1
    for a, b in zip([0, *cuts], [*cuts, len(whole.start)]):
        if b - a > 1:
            piece = whole.copy()
            piece.start, piece.end = whole.start[a:b], whole.end[a:b]
            yield piece


class Map(Scene):
    formula = ""
    unit = 1.0                 # size of 1 on the screen, whose height is 8
    reach = (7.2, 4.2)         # half width and half height of the grid
    step = 0.5
    marks = {"1": 1, "i": 1j}  # points that are followed
    polar = None               # (smallest radius, largest radius, rings, rays): circles and rays instead of squares
    seconds = 5

    def f(self, z):
        raise NotImplementedError

    def curves(self):
        """(points, colour) of every line of the grid."""
        if self.polar:
            low, high, rings, rays = self.polar
            turn = np.linspace(-np.pi + 1e-6, np.pi - 1e-6, 500)
            for k, r in enumerate(np.linspace(low, high, rings)):
                yield r * np.exp(1j * turn), interpolate_color(YELLOW, RED, k / max(1, rings - 1))
            for k, angle in enumerate(np.linspace(-np.pi + 1e-6, np.pi - 1e-6, rays)):
                yield np.geomspace(low, high, 300) * np.exp(1j * angle), interpolate_color(TEAL, BLUE, k / (rays - 1))
            return
        w, h = self.reach
        # A hair beside the axes, where some functions are not defined.
        for x in np.arange(-w, w + 1e-9, self.step):
            yield x + 1e-5 + 1j * np.linspace(-h, h, 700), interpolate_color(BLUE, TEAL, (x + w) / (2 * w))
        for y in np.arange(-h, h + 1e-9, self.step):
            yield np.linspace(-w, w, 1100) + 1j * (y + 1e-5), interpolate_color(YELLOW, ORANGE, (y + h) / (2 * h))

    def place(self, line, share):
        w = (1 - share) * line.start + share * line.end
        line.set_points_as_corners(np.stack([w.real, w.imag, 0 * w.real], axis=1) * self.unit)

    def plane(self):
        plane = ComplexPlane(x_range=(-7.5 / self.unit, 7.5 / self.unit), y_range=(-4.5 / self.unit, 4.5 / self.unit),
                             x_length=15, y_length=9, background_line_style={"stroke_opacity": 0},
                             axis_config={"stroke_color": GREY_B, "stroke_width": 1.5, "stroke_opacity": .7})
        numbers = [n for n in range(-int(7 / self.unit), int(7 / self.unit) + 1) if n and n % max(1, round(1 / self.unit)) == 0]
        labels = VGroup(*(MathTex(str(n), font_size=22, color=GREY_B, tex_template=FONT)
                          .next_to(plane.n2p(n), DOWN, buff=.12) for n in numbers))
        return VGroup(plane, labels)

    def title(self, text):
        words = MathTex(text, font_size=46, color=WHITE, tex_template=FONT).to_corner(UL, buff=.35)
        return VGroup(BackgroundRectangle(words, color="#000000", fill_opacity=.88, buff=.18), words).set_z_index(10)

    def walk(self, lines, there, seconds, extra=()):
        def go(line, alpha):
            self.place(line, alpha if there else 1 - alpha)
        self.play(*(UpdateFromAlphaFunc(line, go) for line in lines), *extra, run_time=seconds,
                  rate_func=rate_functions.ease_in_out_cubic)

    def followed(self):
        """Dots with their names, which walk like the grid."""
        dots = []
        for name, z in self.marks.items():
            target = complex(self.f(np.array([z], dtype=complex))[0])
            dot = Dot(radius=.085, color=NAME).set_z_index(6)
            label = MathTex(name, font_size=40, color=NAME, tex_template=FONT)
            both = VGroup(dot, VGroup(BackgroundRectangle(label, color="#000000", fill_opacity=.7, buff=.04), label)).set_z_index(6)
            both.start, both.end = z, target
            dots.append(both)
        return dots

    def put(self, mark, share):
        w = ((1 - share) * mark.start + share * mark.end) * self.unit
        mark[0].move_to([w.real, w.imag, 0])
        mark[1].next_to(mark[0], UP + LEFT, buff=.06)

    def construct(self):
        lines = [line for points, color in self.curves() for line in lines_of(points, self.f, color)]
        for line in lines:
            self.place(line, 0)
        marks = self.followed()
        for mark in marks:
            self.put(mark, 0)
        self.add(self.plane())
        title = self.title(self.formula)
        self.play(*(Create(line) for line in lines), Write(title), run_time=2)
        if marks:
            self.play(*(FadeIn(mark) for mark in marks), run_time=.4)
        self.wait(.4)
        for there in (True, False):
            self.walk(lines, there, self.seconds, [UpdateFromAlphaFunc(mark, lambda m, a, there=there: self.put(m, a if there else 1 - a))
                                                   for mark in marks])
            self.wait(1.6 if there else .8)


class Square(Map):
    formula, unit, reach, step = r"z \;\mapsto\; z^2", 1.0, (3, 3), .25
    marks = {"1": 1, "i": 1j, "-1": -1}

    def f(self, z):
        return z ** 2


class Cube(Map):
    formula, unit, reach, step = r"z \;\mapsto\; z^3", 1.0, (2, 2), .2
    marks = {"1": 1, "i": 1j, "-1": -1}

    def f(self, z):
        return z ** 3


class SquareRoot(Map):
    formula, polar, unit = r"z \;\mapsto\; \sqrt{z}", (.05, 4, 17, 33), 1.0
    marks = {"1": 1, "i": 1j, "4": 4}

    def f(self, z):
        return np.sqrt(z)


class Inverse(Map):
    formula, unit, reach, step = r"z \;\mapsto\; \frac{1}{z}", 1.6, (4.5, 2.5), .25
    marks = {"1": 1, "i": 1j, "2": 2}

    def f(self, z):
        return 1 / z


class Exponential(Map):
    formula, unit, reach, step = r"z \;\mapsto\; e^{z}", 1.0, (3, np.pi), np.pi / 12
    marks = {"0": 0, "1": 1, r"i\pi": 1j * np.pi}

    def f(self, z):
        return np.exp(z)


class Logarithm(Map):
    formula, polar, unit = r"z \;\mapsto\; \log z", (.05, 4, 17, 33), 1.0
    marks = {"1": 1, "i": 1j, "e": np.e}

    def f(self, z):
        return np.log(z)


class Sine(Map):
    formula, unit, reach, step = r"z \;\mapsto\; \sin z", 1.35, (np.pi, 2), np.pi / 16
    marks = {"0": 0, r"\tfrac{\pi}{2}": np.pi / 2, "i": 1j}

    def f(self, z):
        return np.sin(z)


class Tangent(Map):
    formula, unit, reach, step = r"z \;\mapsto\; \tan z", 1.7, (np.pi / 2 - .02, 2), np.pi / 24
    marks = {"0": 0, r"\tfrac{\pi}{4}": np.pi / 4, "i": 1j}

    def f(self, z):
        return np.tan(z)


class Cayley(Map):
    """The upper half plane becomes the inside of the unit circle."""

    formula, unit = r"z \;\mapsto\; \frac{z - i}{z + i}", 2.2
    marks = {"0": 0, "i": 1j, "1": 1}

    def curves(self):
        for x in np.linspace(-6, 6, 49):
            yield x + 1j * np.geomspace(1e-4, 3000, 900), interpolate_color(BLUE, TEAL, (x + 6) / 12)
        for y in np.linspace(0, 6, 25):
            yield 3000 * np.sinh(np.linspace(-9, 9, 1801)) / np.sinh(9) + 1j * y, interpolate_color(YELLOW, ORANGE, y / 6)

    def f(self, z):
        return (z - 1j) / (z + 1j)


class Joukowski(Map):
    """Circles through 1 become wings with a sharp edge."""

    formula, unit = r"z \;\mapsto\; \frac{1}{2}\Big(z + \frac{1}{z}\Big)", 2.1
    marks = {"1": 1}
    centre = -.12 + .14j

    def curves(self):
        turn, radius = np.linspace(0, 2 * np.pi, 700), abs(1 - self.centre)
        for k, r in enumerate(np.geomspace(1, 3.2, 14)):
            yield self.centre + radius * r * np.exp(1j * turn), WHITE if not k else interpolate_color(YELLOW, RED, k / 13)
        for k, angle in enumerate(np.linspace(0, 2 * np.pi, 36, endpoint=False)):
            yield self.centre + radius * np.geomspace(1, 3.2, 200) * np.exp(1j * angle), interpolate_color(TEAL, BLUE, k / 35)

    def f(self, z):
        return (z + 1 / z) / 2


class Cubic(Map):
    """Circles round 0 wind three times round 0 when they are large: z³ − 1 has three roots."""

    formula, unit, polar = r"z \;\mapsto\; z^3 - 1", 1.0, (.05, 1.7, 18, 37)
    marks = {"1": 1, r"\omega": np.exp(2j * np.pi / 3), r"\omega^2": np.exp(-2j * np.pi / 3)}

    def f(self, z):
        return z ** 3 - 1


def zeta(points):
    import mpmath
    return np.array([complex(mpmath.zeta(complex(s))) for s in points])


class Zeta(Map):
    """First where the sum converges, Re s > 1, then its only smooth continuation to the left."""

    formula, unit = r"s \;\mapsto\; \zeta(s) = \sum_{n=1}^{\infty} \frac{1}{n^s}", 1.5
    marks = {}

    def f(self, z):
        return zeta(z)

    def half(self, columns, x_range, colours):
        far = 9
        for k, x in enumerate(columns):
            yield x + 1j * far * np.sinh(np.linspace(-5, 5, 1100)) / np.sinh(5), interpolate_color(*colours[0], k / max(1, len(columns) - 1))
        for y in np.arange(-far, far + .1, .5):
            if y:
                yield np.linspace(*x_range, 300) + 1j * y, interpolate_color(*colours[1], (y + far) / (2 * far))

    def construct(self):
        right = [Line(p, self.f, c) for p, c in self.half(np.arange(1.25, 5.1, .25), (1.02, 5), ((BLUE, TEAL), (YELLOW, ORANGE)))]
        left = [Line(p, self.f, c, 1.8) for p, c in self.half(np.arange(-2, 1, .25), (-2, .98), ((PINK, PINK), (GREEN, GREEN)))]
        for line in right:
            self.place(line, 0)
        self.add(self.plane())
        title = self.title(self.formula + r",\quad \mathrm{Re}\,s > 1")
        self.play(*(Create(line) for line in right), Write(title), run_time=2)
        self.wait(.4)
        self.walk(right, True, 5)
        self.wait(1)
        more = self.title(r"\zeta(s) \text{ continued to } \mathrm{Re}\,s < 1")
        for line in left:
            self.place(line, 1)
        self.play(FadeOut(title), FadeIn(more), *(Create(line) for line in left), run_time=3)
        self.wait(1.4)
        self.walk(right + left, False, 5)
        self.wait(.8)


class CriticalLine(Map):
    """ζ(½ + it) passes through 0 again and again; the values of t where it does are the famous zeros."""

    formula, unit = r"t \;\mapsto\; \zeta\big(\tfrac{1}{2} + it\big)", 1.45
    until = 50
    zeros = (14.134725, 21.022040, 25.010858, 30.424876, 32.935062, 37.586178, 40.918719, 43.327073, 48.005151, 49.773832)

    def construct(self):
        t = np.linspace(0, self.until, 5000)
        w = zeta(.5 + 1j * t) - 1  # drawn 1 to the left of the middle
        points = np.stack([w.real, w.imag, 0 * t], axis=1) * self.unit
        self.add(self.plane().shift(LEFT * self.unit))
        curve = VMobject(stroke_width=3).set_points_as_corners(points[:2])
        dot = Dot(points[0], radius=.08, color=YELLOW).set_z_index(5)
        ring = Circle(radius=.14, color=PINK, stroke_width=4).move_to(LEFT * self.unit).set_z_index(4)
        title = self.title(self.formula)
        self.play(Write(title), FadeIn(dot), FadeIn(ring), run_time=1.2)
        pieces = VGroup()
        self.add(pieces)
        edges = [0, *np.searchsorted(t, self.zeros), len(t) - 1]
        told = None
        for number, (a, b) in enumerate(zip(edges, edges[1:])):
            piece = VMobject(stroke_width=3, stroke_color=interpolate_color(BLUE, YELLOW, number / (len(edges) - 2)))
            pieces.add(piece)

            def draw(p, alpha, a=a, b=b):
                end = max(a + 2, int(a + alpha * (b - a)) + 1)
                p.set_points_as_corners(points[a:end])
                dot.move_to(points[end - 1])
            self.play(UpdateFromAlphaFunc(piece, draw), run_time=max(.8, 14 * (b - a) / len(t)), rate_func=rate_functions.linear)
            if number < len(self.zeros):
                news = MathTex(rf"\zeta\big(\tfrac12 + {self.zeros[number]:.3f}\,i\big) = 0", font_size=34, color=PINK, tex_template=FONT)
                news = VGroup(BackgroundRectangle(news, color="#000000", fill_opacity=.88, buff=.12), news).to_corner(DOWN + LEFT, buff=.35).set_z_index(10)
                self.play(FadeIn(news), *([FadeOut(told)] if told else []), run_time=.3)
                told = news
        self.wait(1.5)
