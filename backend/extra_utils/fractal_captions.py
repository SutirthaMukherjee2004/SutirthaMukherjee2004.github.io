"""Puts the name and the formula, typeset, on the movies of extra_utils/fractals_opengl.py.

    python -m extra_utils.fractal_captions RENDERS FRACTALS OUTPUT [names]
"""
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw

from extra_utils import equations
from extra_utils.fractals_opengl import CURVES
from extra_utils.movies import ffmpeg

STEP = r"z &\to z^{2}+c"
C = r"c &= %s"
NEWTON = r"z &\to z-\frac{f(z)}{f'(z)}"
PLACES = ["-1.1193+0.2718", "-0.7269+0.1889", "-0.123+0.745", "0.285+0.01", "-0.8+0.156", "-0.4+0.6", "0.8"]


def stages(seconds, rows):
    return [(i * seconds, (i + 1) * seconds, *row) for i, row in enumerate(rows)]


# movie: (from, to, name, equations) for each part, in seconds
CAPTIONS = {
    "mandelbrot-zoom": [(0, 99, "Mandelbrot Set", [STEP, r"z_{0} &= 0", C % r"-0.7436+0.1318\,\mathrm{i}\ \text{(centre)}"])],
    "mandelbrot-distance": stages(10, [(f"Mandelbrot Set: {place}", [STEP, r"d &\propto \frac{|z|\,\ln|z|}{|z'|}\ \text{(distance to the edge)}"])
                                       for place in ("Seahorse Valley", "Elephant Valley", "Northern Antenna")]),
    "mandelbrot-julia": [(0, 99, "Mandelbrot and Julia Sets", [STEP, r"\text{left}&:\ z_{0}=0,\ \text{every } c", r"\text{right}&:\ \text{every } z_{0},\ c=\text{the red dot}"])],
    "mandelbrot-relatives": stages(7.5, [
        ("Burning Ship", [r"z &\to \bigl(|\operatorname{Re}z|+\mathrm{i}\,|\operatorname{Im}z|\bigr)^{2}+c"]),
        ("Tricorn", [r"z &\to \bar{z}^{2}+c"]),
        ("Celtic", [r"z &\to |\operatorname{Re}z^{2}|+\mathrm{i}\,\operatorname{Im}z^{2}+c"]),
        ("Buffalo", [r"z &\to |\operatorname{Re}z^{2}|-\mathrm{i}\,|\operatorname{Im}z^{2}|+c"])]),
    "multibrot": [(0, 99, "Multibrot Sets", [r"z &\to z^{k}+c", r"k &= 2 \ldots 7"])],
    "julia-set": [(0, 99, "Julia Set", [STEP, r"c &= r\,e^{\mathrm{i}\varphi},\quad 0.51 \le r \le 0.83"])],
    "julia-tour": stages(4, [("Julia Set", [STEP, C % (place + r"\,\mathrm{i}")]) for place in PLACES]),
    "cubic-julia": [(0, 99, "Cubic Julia Set", [r"z &\to z^{3}+c"])],
    "orbit-traps": [(0, 99, "Julia Set with Orbit Traps", [STEP, r"&\text{colour: nearest approach to a cross and a ring}"])],
    "newton-fractals": stages(5, [("Newton Fractal", [NEWTON, "f(z) &= " + f]) for f in (
        "z^{3}-1", "z^{4}-1", "z^{12}-1", "(z+2)(z+1.5)(z-0.5)(z-2)", "(z+2)(z+1.5)^{2}(z-0.5)(z-2)", r"\sin z")]),
    "snowflakes": [(0, 99, "Turtle Snowflakes", [r"&8\ \text{arms},\ 45^{\circ}\ \text{apart}"])],
}


def lsystem(file):
    """Name, axiom, rules and angle of one curve."""
    axiom, count, *rest = file.read_text().split("\n")
    code = lambda text: r"\texttt{%s}" % (text if len(text) < 47 else text[:44] + r"\ldots").replace("-", r"-{}").replace("^", r"\^{}")
    rules = [line.strip().partition(" ") for line in rest[:int(count)]]
    name = file.stem.replace("_", " ").replace("-", " ").title().replace("Ii", "II").replace("Mcworter", "McWorter").replace("Adh", "ADH")
    lines = [r"\text{axiom}&:\ " + code(axiom.strip())] + [code(a) + r" &\to " + code(b.strip()) for a, _, b in rules]
    return name, lines + [r"\text{angle}&:\ %s^{\circ}" % rest[int(count)].strip()]


def panel(title, block):
    """Title and formula on a dark, slightly transparent card, so that they can be read on every picture."""
    scale = min(1, 1100 / block.width)
    block = block.resize((round(block.width * scale), round(block.height * scale)), Image.LANCZOS)
    size = max(title.width, block.width) + 76, title.height + block.height + 100
    card = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(card).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), 24, fill=(0, 0, 0, 185))
    card.alpha_composite(title, (38, 32))
    card.alpha_composite(block, (38, title.height + 64))
    return card.resize((size[0] // 2, size[1] // 2), Image.LANCZOS)


def write(source, target, parts):
    titles = equations.pictures([equations.title(part[2]) for part in parts], 60)
    blocks = equations.pictures([r"$\begin{aligned}" + r"\\[4pt]".join(part[3]) + r"\end{aligned}$" for part in parts], 46)
    with tempfile.TemporaryDirectory() as folder:
        inputs, chain, last = [], [], "0:v"
        for number, (part, title, block) in enumerate(zip(parts, titles, blocks), 1):
            path = Path(folder) / f"{number}.png"
            panel(title, block).save(path)
            inputs += ["-i", path]
            chain.append(f"[{last}][{number}:v]overlay=28:28:enable='gte(t,{part[0]})*lt(t,{part[1]})'[v{number}]")
            last = f"v{number}"
        done = ffmpeg("-i", source, *inputs, "-filter_complex", ";".join(chain), "-map", f"[{last}]", "-c:v", "libx264",
                      "-preset", "medium", "-threads", "4", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", target)
        if done.returncode:
            raise RuntimeError(done.stderr[-500:])


def main():
    renders, fractals, out = map(Path, sys.argv[1:4])
    folder = fractals / "fractals"
    names = [*CURVES, *sorted(p.stem for p in folder.glob("*.txt") if p.stem not in CURVES)]
    captions = {**CAPTIONS, "l-system-curves": stages(2, [lsystem(folder / f"{name}.txt") for name in names])}
    for name in sys.argv[4:] or captions:
        write(renders / f"{name}.mp4", out / f"{name}.mp4", captions[name])


if __name__ == "__main__":
    main()
