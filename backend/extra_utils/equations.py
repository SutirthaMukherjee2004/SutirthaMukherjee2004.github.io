"""Typesets the names and equations of the attractors with LaTeX, as transparent pictures.

The equations are the text in extra_utils/attractors.py, so what a movie shows is what it computes.
"""
import re
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

COLOURS = {"x": "FC6255", "y": "83C167", "z": "58C4DD", "w": "F0AC5F"}  # those of the axes
POWERS = {"²": "^{2}", "³": "^{3}", "⁴": "^{4}", "⁶": "^{6}", "⁷": "^{7}", "¹⁰": "^{10}", "⁻³": "^{-3}"}
SYMBOLS = {"−": "-", "λ": r"\lambda ", "α": r"\alpha ", "β": r"\beta ", "γ": r"\gamma ", "μ": r"\mu ", "ν": r"\nu ",
           "ε": r"\varepsilon ", "π": r"\pi ", "τ": r"\tau ", "z̄": r"\bar{z}", "→": r"\;\to\;", " mod ": r"\;\bmod\;"}
# Equations that need more room or matrices.
SPECIAL = {
    "Aizawa": [r"\dot{x} &= (z-0.7)\,x-3.5\,y", r"\dot{y} &= 3.5\,x+(z-0.7)\,y",
               r"\dot{z} &= 0.6+0.95\,z-\tfrac{1}{3}z^{3}", r"&\quad-(x^{2}+y^{2})(1+0.25\,z)+0.1\,z\,x^{3}"],
    "Mackey–Glass (Delay Equation)": [r"\dot{x}(t) &= \frac{0.2\,x(t-17)}{1+x(t-17)^{10}}-0.1\,x(t)"],
    "Anishchenko–Astakhov": [r"\dot{x} &= 1.2\,x+y-x\,z", r"\dot{y} &= -x",
                             r"\dot{z} &= -0.5\,z+0.5\,x^{2}\,[\,x>0\,]"],
    "Yu–Wang": [r"\dot{x} &= 10(y-x)", r"\dot{y} &= 40\,x-2\,x\,z", r"\dot{z} &= e^{x\,y}-2.5\,z"],
    "Bedhead": [r"x &\to \sin\!\left(\tfrac{x\,y}{b}\right)y+\cos(a\,x-y)", r"y &\to x+\tfrac{1}{b}\sin y"],
    "Ikeda": [r"z &\to 1+u\,z\,\exp\!\left(\mathrm{i}\left(0.4-\tfrac{6}{1+|z|^{2}}\right)\right)"],
    "Gumowski–Mira": [r"x_{n+1} &= y_{n}+0.008\,(1-0.05\,y_{n}^{2})\,y_{n}+f(x_{n})", r"y_{n+1} &= -x_{n}+f(x_{n+1})",
                      r"f(x) &= \mu\,x+\tfrac{2(1-\mu)\,x^{2}}{1+x^{2}}"],
    "Zaslavskii": [r"x &\to x+\nu\,(1+\mu\,y+\varepsilon\mu\cos 2\pi x)\;\bmod 1",
                   r"y &\to e^{-3}\,(y+\varepsilon\cos 2\pi x)", r"&\quad \nu=\tfrac{400}{3},\;\; \mu=\tfrac{1-e^{-3}}{3}"],
    "Barnsley Fern": [r"1\%&:\;(x,y)\to(0,\;0.16\,y)", r"85\%&:\;(0.85\,x+0.04\,y,\;-0.04\,x+0.85\,y+1.6)",
                      r"7\%&:\;(0.2\,x-0.26\,y,\;0.23\,x+0.22\,y+1.6)",
                      r"7\%&:\;(-0.15\,x+0.28\,y,\;0.26\,x+0.24\,y+0.44)"],
    "Sierpinski Triangle": [r"(x,y) &\to \tfrac{1}{2}\left((x,y)+P_{k}\right)", r"P_{k} &:\text{ one of three corners, by chance}"],
    "Heighway Dragon": [r"z &\to \tfrac{1+\mathrm{i}}{2}\,z\quad\text{ or}", r"z &\to 1-\tfrac{1-\mathrm{i}}{2}\,z\quad\text{ by chance}"],
}


def typeset(line):
    """One equation of the text as LaTeX."""
    for sign, tex in {**POWERS, **SYMBOLS}.items():
        line = line.replace(sign, tex)
    line = re.sub(r"([xyzw])''", r"\\ddot{\1}", line)
    line = re.sub(r"([xyzw])'", r"\\dot{\1}", line)
    line = re.sub(r"\b(sin|cos|exp|Re)\b", lambda m: r"\operatorname{Re}" if m[1] == "Re" else "\\" + m[1], line)
    line = re.sub(r"(\d+)z/(\d+)", r"\\tfrac{\1}{\2}z", line)
    line = re.sub(r"((?:[xyz](?:\^\{\d\})?)+)/(\d+)", r"\\tfrac{\1}{\2}", line)
    line = re.sub(r"(?<=\d)(?=[xyzwabcdt(\\](?!bmod|to|;))", r"\\,", line)
    line = re.sub(r"(?<=[a-dxyzw}])(?=[xyzw](?![a-z]))", r"\\,", line)
    return re.sub(r"\s*(=|\\;\\to\\;)\s*", r" &\1 ", line, count=1)


def equations(name, text):
    """The lines of LaTeX of one attractor. What changes during the movie is shown on its own."""
    return SPECIAL.get(name) or [typeset(part) for part in re.split(r" {4,}", text) if "…" not in part]


def coloured(tex):
    """Each variable in the colour of its axis."""
    def paint(match):
        return match[0] if match[0].startswith(("\\", "{x", "\\text")) else r"{\color[HTML]{%s}%s}" % (COLOURS[match[0]], match[0])
    return re.sub(r"\\(?:text|begin|end|operatorname|color)\{[^}]*\}|\\[a-zA-Z]+|[xyzw]", paint, tex)


def pictures(sources, scale):
    """Typeset many pieces in one go. `scale` is the height of 10 points of text in pixels."""
    pages = "".join("\\noindent %s\\newpage\n" % source for source in sources)
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "a.tex").write_text(
            r"\documentclass[10pt]{article}\usepackage{amsmath,amssymb}\usepackage[T1]{fontenc}\usepackage[utf8]{inputenc}"
            r"\usepackage{lmodern}\usepackage[dvips]{xcolor}\textwidth=60cm\pagestyle{empty}"
            r"\begin{document}\color{white}" + "\n" + pages + r"\end{document}", "utf-8")
        done = subprocess.run(["latex", "-interaction=nonstopmode", "-halt-on-error", "a.tex"], cwd=folder,
                              capture_output=True, text=True, errors="replace")
        if done.returncode:
            raise RuntimeError(done.stdout[-1500:])
        subprocess.run(["dvipng", "-q*", "-D", str(round(scale * 7.227)), "-bg", "Transparent", "--truecolor", "-T", "tight",
                        "-o", "p%04d.png", "a.dvi"], cwd=folder, check=True, capture_output=True)
        found = [Image.open(path).convert("RGBA") for path in sorted(folder.glob("p*.png"))]
    assert len(found) == len(sources), (len(found), len(sources))
    return found


def title(name):
    name = name.replace("–", "--").replace("'", "\u2019")
    return r"\mbox{%s}" % name


def block(lines):
    return r"$\begin{aligned}" + r"\\[3pt]".join(coloured(line) for line in lines) + r"\end{aligned}$"
