"""Renders the attractors of extra_utils/attractors.py with OpenGL, without a screen: thin clean lines on black,
the name and the equations typeset beside them.

    pip install moderngl pillow          (and LaTeX with dvipng)
    python -m extra_utils.attractors_opengl OUTPUT_FOLDER [strange-attractors] [more-attractors] [sprott-attractors]
                                                          [map-attractors]
"""
import math
import re
import subprocess
import sys
import unicodedata
from functools import lru_cache
from pathlib import Path

import moderngl
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from extra_utils import attractors as systems
from extra_utils import equations
from extra_utils.fractals_opengl import FPS, SIZE, Movie

ASPECT = SIZE[1] / SIZE[0]
FINE = 2  # everything is drawn this many times larger and then averaged: smooth edges
PATHS, SHOWN, STEPS = 36, 12, 4200
UPWARDS = {"Dadras": 0, "Arneodo": 0, "Chua": 0, "Coullet": 0, "Moore–Spiegel": 0}  # the axis that points up; else z
STRETCHED = {"Chua", "Hindmarsh–Rose Neuron", "Moore–Spiegel", "Yu–Wang"}  # flat ones: each axis has its own scale
FILLING = {"Hénon", "Lozi", "Kaplan–Yorke", "Zaslavskii", "Tinkerbell"}  # maps whose axes get their own scales
AXES = ("x", "y", "z")
# Pairs of colours; the paths of one attractor go from the first to the second.
PAIRS = [("1C8FC4", "8FE0F0"), ("FC6255", "F9C74F"), ("2FB99A", "A6E88A"), ("9A6FD0", "6FC8F0"), ("F08C3A", "FFE066"),
         ("5FB548", "D9E86A"), ("E0457B", "FFA98F"), ("29ABCA", "83C167"), ("E65A4C", "F0AC5F"), ("4C7DF0", "B08CF0")]
# The parameters of the maps that change, by their place.
CHANGING = {"Hénon": {"b": 1}, "Lozi": {"b": 1}, "Clifford": "abcd", "De Jong": "abcd", "Svensson": "abcd", "Bedhead": "ab",
            "Fractal Dream": "abcd", "Ikeda": "u", "Tinkerbell": "a", "Gumowski–Mira": "μ", "Duffing Map (Holmes)": {"b": 1},
            "Burgers Map": {"a": 0}, "Delayed Logistic Map": "a", "Kaplan–Yorke": "a", "Zaslavskii": "ε",
            "Symmetric Icon: Emperor's Cloak": {"λ": 0, "α": 1, "γ": 3}, "Symmetric Icon: Trampoline": "λαβγ",
            "Symmetric Icon: Mayan Bracelet": "λαβγ", "Symmetric Icon: Pentagon": {"λ": 0, "α": 1, "γ": 3}}

LINE_VERTEX = """#version 430
uniform mat3 turn; uniform float head, aspect, size; uniform vec2 at;
in vec3 p; in float step_; in vec3 colour; out vec4 ink;
void main() {
    vec3 q = turn * p;
    float w = 1.0 - 0.22 * q.z;
    gl_Position = vec4((q.x * size + at.x * w) * aspect, q.y * size + at.y * w, -q.z * 0.4 * w, w);
    float age = min(1.0, exp((step_ - head) / 500.0)), near = smoothstep(-1.1, 1.0, q.z);
    ink = vec4(colour * mix(0.74, 1.0, age) * mix(0.68, 1.0, near), 1);
}"""
LINE_GEOMETRY = """#version 430
layout(lines) in; layout(triangle_strip, max_vertices = 4) out;
uniform vec2 pixels; uniform float width; in vec4 ink[]; out vec4 paint;
void main() {
    vec4 a = gl_in[0].gl_Position, b = gl_in[1].gl_Position;
    vec2 along = (b.xy / b.w - a.xy / a.w) * pixels;
    float far = length(along); if (far < 1e-4) return;
    along /= far; vec2 side = vec2(-along.y, along.x) * width / pixels, on = along * width * 0.4 / pixels;
    paint = ink[0]; gl_Position = vec4(a.xy + (side - on) * a.w, a.zw); EmitVertex();
    gl_Position = vec4(a.xy - (side + on) * a.w, a.zw); EmitVertex();
    paint = ink[1]; gl_Position = vec4(b.xy + (side + on) * b.w, b.zw); EmitVertex();
    gl_Position = vec4(b.xy - (side - on) * b.w, b.zw); EmitVertex(); EndPrimitive();
}"""
PAINT = "#version 430\nin vec4 paint; out vec4 c; void main() { c = paint; }"
HEAD_VERTEX = """#version 430
uniform float dot; in vec3 p, colour; out vec4 paint;
void main() { gl_Position = vec4(p, 1); gl_PointSize = dot; paint = vec4(colour, 1); }"""
HEAD_FRAGMENT = """#version 430
in vec4 paint; out vec4 c;
void main() { if (length(gl_PointCoord - 0.5) > 0.5) discard; c = paint; }"""
DOT_VERTEX = """#version 430
in vec2 p; in float speed; uniform vec3 slow, quick; out vec4 paint;
void main() { gl_Position = vec4(p, 0, 1); paint = vec4(mix(slow, quick, speed), 1); }"""
SCREEN_VERTEX = "#version 430\nin vec2 p; out vec2 uv; void main() { uv = p * 0.5 + 0.5; gl_Position = vec4(p, 0, 1); }"
COUNTED = """#version 430
uniform sampler2D sums; uniform float usual; in vec2 uv; out vec4 c;
void main() { vec4 s = texture(sums, uv); c = vec4(s.a > 0.0 ? s.rgb / s.a * min(1.0, 0.45 + s.a / usual) : vec3(0), 1); }"""
FINISH = """#version 430
uniform sampler2D image; uniform float show; in vec2 uv; out vec4 c;
void main() { c = vec4(texture(image, uv).rgb * show, 1); }"""
LABEL_VERTEX = """#version 430
uniform vec4 box; in vec2 p; out vec2 uv;
void main() { uv = vec2(p.x, -p.y) * 0.5 + 0.5; gl_Position = vec4(box.xy + p * box.zw, 0, 1); }"""
LABEL = """#version 430
uniform sampler2D word; uniform float show; in vec2 uv; out vec4 c;
void main() { c = texture(word, uv); c.a *= show; }"""


def rgb(code):
    return np.array([int(code[i:i + 2], 16) / 255 for i in (0, 2, 4)])


@lru_cache(maxsize=None)
def font(name, size):
    path = subprocess.run(["kpsewhich", f"{name}.pfb"], capture_output=True, text=True, check=True).stdout.strip()
    return ImageFont.truetype(path, size)


def orbits(flow, step, start, view=None):
    """PATHS neighbouring starts, followed once they have settled, kept often enough to look smooth."""
    point = np.array(start, float)[:, None] + np.random.default_rng(3).normal(0, 0.02, (len(start), PATHS))
    run, kept = lambda p: systems.advance(flow, p, step), []
    with np.errstate(all="ignore"):
        for _ in range(8000):
            point = run(point)
        trial = [point]
        for _ in range(1500):
            trial.append(run(trial[-1]))
        trial = np.array(trial)
        extent = np.ptp(np.nanpercentile(trial, (1, 99), (0, 2)), axis=0)
        moves = np.nanpercentile(np.linalg.norm(np.diff(trial, axis=0) / extent[:, None], axis=1), 80)
        every = max(1, min(12, round(0.022 / moves)))
        for index in range(STEPS * every):
            point = run(point)
            if index % every == 0:
                kept.append(point)
    path = np.array(kept).transpose(1, 2, 0)
    path = path[:, np.isfinite(path).all((0, 2)) & (abs(path).max((0, 2)) < 1e4)]
    assert path.shape[1] > PATHS // 2, "the orbits escape"
    return (view(path) if view else path).transpose(1, 2, 0)



class Words:
    """The typeset text of one scene."""

    def __init__(self, rows):
        found = equations.pictures([equations.title(row[0]) for row in rows], 34 * FINE)
        self.titles = found
        self.blocks = equations.pictures([equations.block(equations.equations(row[0], row[1])) for row in rows], 25 * FINE)
        self.axes = equations.pictures([equations.block([name]) for name in AXES], 24 * FINE)


class Stage:
    """The black screen: draws large, averages, and puts the words on top."""

    def __init__(self, path):
        self.movie = Movie(path)
        gl = self.gl = self.movie.gl
        self.size = SIZE[0] * FINE, SIZE[1] * FINE
        self.image, self.sums = gl.texture(self.size, 4), gl.texture(self.size, 4, dtype="f4")
        self.canvas = gl.framebuffer([self.image], gl.depth_renderbuffer(self.size))
        self.counter = gl.framebuffer([self.sums])
        self.corners = gl.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4"))
        self.finish, self.counted = [gl.program(vertex_shader=SCREEN_VERTEX, fragment_shader=f) for f in (FINISH, COUNTED)]
        self.label = gl.program(vertex_shader=LABEL_VERTEX, fragment_shader=LABEL)
        self.finish_screen, self.count_screen, self.label_screen = [
            gl.vertex_array(p, self.corners, "p") for p in (self.finish, self.counted, self.label)]

    def begin(self):
        self.canvas.use()
        self.canvas.clear()

    def word(self, picture):
        texture = self.gl.texture(picture.size, 4, picture.tobytes())
        texture.repeat_x = texture.repeat_y = False
        texture.build_mipmaps()
        return texture

    def show(self, part, words, length=0.06):
        """`words` are (texture, left, top, factor) in pixels of the finished picture; centred with negative factor."""
        show = max(0, min(1, part / length, (1 - part) / length))
        gl = self.gl
        gl.disable(moderngl.DEPTH_TEST | moderngl.BLEND)
        self.movie.target.use()
        self.image.use(0)
        self.finish["show"] = show
        self.finish_screen.render(moderngl.TRIANGLE_STRIP)
        gl.enable(moderngl.BLEND)
        gl.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.label["show"] = show
        for texture, left, top, factor in words:
            width, height = (n * abs(factor) / FINE for n in texture.size)
            x, y = (left, top) if factor < 0 else (left + width / 2, top + height / 2)
            self.label["box"] = 2 * x / SIZE[0] - 1, 1 - 2 * y / SIZE[1], width / SIZE[0], height / SIZE[1]
            texture.use(0)
            self.label_screen.render(moderngl.TRIANGLE_STRIP)
        self.movie.frame()


def beside(stage, words, index, count):
    """The name and the equations at the top left, and the number of the scene when there are several."""
    title, block = stage.word(words.titles[index]), stage.word(words.blocks[index])
    note = Image.new("RGBA", (200 * FINE, 30 * FINE), (255, 255, 255, 0))
    ImageDraw.Draw(note).text((200 * FINE, 4), f"{index + 1} / {count}", (136, 136, 136, 255), font("lmr10", 18 * FINE), anchor="ra")
    top = 40 + title.height / FINE + 26
    factor = min(1, 455 * FINE / block.width)
    number = [(stage.word(note), SIZE[0] - 244, SIZE[1] - 48, 1)] if count > 1 else []
    return [(title, 44, 40, 1), (block, 46, top, factor), *number], \
        top + block.height * factor / FINE + 24


class Shape:
    """One attractor: paths that start close together and grow, while the camera walks round."""

    def __init__(self, stage, programs, name, lines, pair, named):
        gl = stage.gl
        self.stage, (self.line, self.dot) = stage, programs
        low, high = np.percentile(lines, 0.3, (0, 1)), np.percentile(lines, 99.7, (0, 1))
        lines, half = lines - (low + high) / 2, (high - low) / 2
        if name in STRETCHED:
            lines, half = lines / half * np.array([1, 0.55, 0.75]), np.array([1, 0.55, 0.75])
        shift = 2 - UPWARDS.get(name, 2)  # the chosen axis becomes z, which points up
        lines, half = np.roll(lines, shift, axis=2), np.roll(half, shift)
        self.names = np.roll(np.arange(3), shift) if named else []
        # The paths without rare, far excursions are shown, so that everything stays in the picture.
        reach = np.linalg.norm(lines, axis=2).max(1)
        calm = np.argsort(reach)[:SHOWN]
        scale = reach[calm[-1]] / 1.04
        lines, half = lines[calm] / scale, half / scale
        self.lines, self.count, self.steps = lines, *lines.shape[:2]
        mix = np.linspace(0, 1, self.count)[:, None]
        self.colours = rgb(pair[0]) * (1 - mix) + rgb(pair[1]) * mix
        steps = np.broadcast_to(np.arange(self.steps), (self.count, self.steps))
        colours = np.broadcast_to(self.colours[:, None], (self.count, self.steps, 3))
        first = (np.arange(self.steps - 1)[:, None] + np.arange(self.count) * self.steps).reshape(-1)  # by time
        layout = "3f 1f 3f", "p", "step_", "colour"
        self.shape = gl.vertex_array(self.line, [(gl.buffer(np.dstack([lines, steps, colours]).astype("f4").tobytes()), *layout)],
                                     gl.buffer(np.column_stack([first, first + 1]).astype("i4").tobytes()))
        # The axes stand on the floor below the attractor.
        self.ends = np.diag(half * 0.92) + [0, 0, -half[2] * 1.02]
        self.ends[2] = [0, 0, half[2] * 1.12]
        starts = np.array([[-half[0] * 0.92, 0, -half[2] * 1.02], [0, -half[1] * 0.92, -half[2] * 1.02], [0, 0, -half[2] * 1.02]])
        axes = np.stack([starts, self.ends], 1).reshape(-1, 3)
        self.axes = gl.vertex_array(self.line, [(gl.buffer(np.column_stack(
            [axes, np.full(6, -1e6), np.full((6, 3), 0.5)]).astype("f4").tobytes()), *layout)])
        self.dots = gl.buffer(reserve=self.count * 24, dynamic=True)
        self.heads = gl.vertex_array(self.dot, [(self.dots, "3f 3f", "p", "colour")])

    def project(self, points):
        q = points @ self.turn.T
        w = 1 - 0.22 * q[:, 2]
        return np.column_stack([(q[:, 0] * self.size / w + self.at[0]) * ASPECT, q[:, 1] * self.size / w + self.at[1]])

    def draw(self, part, size, at, spin=1.9):
        a, b, line, gl = 0.5 + spin * part, 0.36, self.line, self.stage.gl
        across = np.array([math.cos(a), math.sin(a), 0])
        away = np.array([-math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), -math.sin(b)])
        self.turn, self.size, self.at = np.array([across, np.cross(across, away), -away]), size, at
        head = min(self.steps - 2, 30 + part * 1.04 * (self.steps - 32))
        line["turn"].write(self.turn.T.astype("f4").tobytes())
        line["head"], line["size"], line["at"] = head, size, at
        gl.enable(moderngl.DEPTH_TEST | moderngl.PROGRAM_POINT_SIZE)
        line["width"] = 0.6 * FINE
        self.axes.render(moderngl.LINES)
        line["width"] = 0.85 * FINE
        self.shape.render(moderngl.LINES, vertices=2 * self.count * int(head))
        gl.disable(moderngl.DEPTH_TEST)
        places = self.project(self.lines[:, int(head)])
        self.dot["dot"] = 9 * FINE
        self.dots.write(np.column_stack([places, np.zeros(self.count), 0.45 + 0.55 * self.colours]).astype("f4").tobytes())
        self.heads.render(moderngl.POINTS)

    def axis_names(self, pictures):
        ends = self.project(self.ends * 1.1 + np.array([[0, 0, 0.1 * -self.ends[0, 2]], [0, 0, 0.1 * -self.ends[1, 2]], [0, 0, 0]]))
        return [(pictures[name], (x + 1) / 2 * SIZE[0], (1 - y) / 2 * SIZE[1], -0.8) for name, (x, y) in zip(self.names, ends)]


def flows_movie(path, rows, seconds, only=None):
    stage, words = Stage(path), Words(rows)
    line = stage.gl.program(vertex_shader=LINE_VERTEX, geometry_shader=LINE_GEOMETRY, fragment_shader=PAINT)
    line["aspect"], line["pixels"] = ASPECT, (stage.size[0] / 2, stage.size[1] / 2)
    programs = line, stage.gl.program(vertex_shader=HEAD_VERTEX, fragment_shader=HEAD_FRAGMENT)
    letters = [stage.word(picture) for picture in words.axes]
    for index, (name, _, *rest) in enumerate(rows):
        if only and index + 1 not in only:
            continue
        lines = rest[0](PATHS, STEPS) if len(rest) == 1 else orbits(*rest)
        named = len(rest) > 1 and (len(rest) < 4 or rest[3] is systems.flat)
        shape = Shape(stage, programs, name, lines, PAIRS[index % len(PAIRS)], named)
        fixed, _ = beside(stage, words, index, 1 if only and len(only) == 1 else len(rows))
        for frame in range(round(seconds * FPS)):
            part = frame / (seconds * FPS)
            stage.begin()
            shape.draw(part, 0.78, (0.62, 0.02))
            stage.show(part, fixed + shape.axis_names(letters))
    stage.movie.close()


def ticking(places, values):
    """The changing parameters as a picture, for example "a = 1.400"."""
    picture = Image.new("RGBA", (460 * FINE, 80 * FINE), (255, 255, 255, 0))
    draw, x, y = ImageDraw.Draw(picture), 0, 30 * FINE
    for number, (letter, place) in enumerate(places):
        if number == 2:
            x, y = 0, 66 * FINE
        draw.text((x, y), letter, "#F7D96F", font("lmmi10", 26 * FINE), anchor="ls")
        value = f"= {values[place]:.3f}".replace("-", "−")
        draw.text((x + 22 * FINE, y), value, "white", font("lmr10", 25 * FINE), anchor="ls")
        x += 175 * FINE
    return picture


def maps_movie(path, seconds=4.5, seeds=2500, iterations=120, only=None):
    """Every map changes its parameters as it runs; the fractals of chance are drawn point by point."""
    rows = systems.MAPS + systems.CHANCE
    stage, words = Stage(path), Words(rows)
    program = stage.gl.program(vertex_shader=DOT_VERTEX, fragment_shader=PAINT)
    rng = np.random.default_rng(4)

    def iterate(step, x, y, values, times):
        kept = []
        with np.errstate(all="ignore"):
            for _ in range(times):
                new = step(x, y, *values)
                kept.append((*new, np.hypot(new[0] - x, new[1] - y)))
                x, y = new
        return np.array(kept), x, y

    for index, (name, _, step, first, last, start) in enumerate(rows):
        if only and index + 1 not in only:
            continue
        start = np.broadcast_to(np.array(start, float).reshape(-1, 1), (2, seeds)) + rng.normal(0, 0.004, (2, seeds))
        boxes = []
        for values in (first, last):
            cloud, x, y = iterate(step, *start, values, 600)
            good = cloud[300:, :2].transpose(1, 0, 2).reshape(2, -1)
            good = good[:, np.isfinite(good).all(0)]
            boxes.append((np.percentile(good, 0.1, 1), np.percentile(good, 99.9, 1)))
        low, high = np.minimum(boxes[0][0], boxes[1][0]), np.maximum(boxes[0][1], boxes[1][1])
        room = np.array([1.08 / ASPECT, 1.62]) / (high - low)
        scale = room if name in FILLING else np.full(2, room.min())
        program["slow"], program["quick"] = [tuple(rgb(code)) for code in PAIRS[index % len(PAIRS)]]
        fixed, below = beside(stage, words, index, 1 if only and len(only) == 1 else len(rows))
        places = CHANGING.get(name, {})
        places = list(places.items() if isinstance(places, dict) else zip(places, range(9)))
        cloud, x, y = iterate(step, *start, first, 400)
        frames, fastest, drift = round(seconds * FPS), np.nanpercentile(cloud[300:, 2], 97), first != last
        usual = None
        for frame in range(frames):
            part = frame / frames
            values = tuple(a + (b - a) * (0.5 - 0.5 * math.cos(math.pi * part)) for a, b in zip(first, last))
            # A little noise and time to settle, or the points stay together after a periodic window.
            if drift:
                x, y = x + rng.normal(0, 1e-3, seeds), y + rng.normal(0, 1e-3, seeds)
                _, x, y = iterate(step, x, y, values, 25)
            if drift or not frame:
                cloud, x, y = iterate(step, x, y, values, iterations)
                full = cloud
            cloud = full
            lost = ~(np.isfinite(x) & np.isfinite(y) & (abs(x) + abs(y) < 1e4))
            if lost.any() and not lost.all():
                spare = rng.choice(np.flatnonzero(~lost), lost.sum())
                x, y = np.where(lost, 0, x), np.where(lost, 0, y)
                x[lost], y[lost] = x[spare], y[spare]
            place = (cloud[:, :2].transpose(0, 2, 1).reshape(-1, 2) - (low + high) / 2) * scale
            place[:, 0] = place[:, 0] * ASPECT + 0.36
            place = np.clip(np.nan_to_num(place, nan=9), -9, 9)
            speeds = np.nan_to_num(np.clip(cloud[:, 2].reshape(-1) / fastest, 0, 1))
            if not drift:
                drawn = round(300 * (len(place) / 300) ** min(1, part / 0.85))
                place, speeds = place[:drawn], speeds[:drawn]
            if usual is None or frame % 5 == 0 or not drift:  # how many points a lit pixel usually gets
                cells = np.unique((np.clip(place, -1, 1) * [stage.size[0] / 4, stage.size[1] / 4]).astype("i4"), axis=0)
                thick = 2 if len(cells) < 5000 else 1  # a map that is only a line
                usual = max(1.0, 0.5 * len(place) / len(cells) / (FINE * FINE / 2))
            gl = stage.gl
            stage.counter.use()
            stage.counter.clear()
            gl.disable(moderngl.DEPTH_TEST)
            gl.enable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
            gl.disable(moderngl.PROGRAM_POINT_SIZE)
            gl.point_size = FINE * thick
            gl.blend_func = moderngl.ONE, moderngl.ONE
            data = gl.buffer(np.column_stack([place, speeds]).astype("f4").tobytes())
            shape = gl.vertex_array(program, [(data, "2f 1f", "p", "speed")])
            shape.render(moderngl.POINTS)
            stage.begin()
            gl.disable(moderngl.BLEND)
            stage.sums.use(0)
            stage.counted["usual"] = usual * FINE * FINE
            stage.count_screen.render(moderngl.TRIANGLE_STRIP)
            live = [(stage.word(ticking(places, values)), 46, below, 1)] if places else []
            stage.show(part, fixed + live)
            for thing in (shape, data, *(item[0] for item in live)):
                thing.release()
    stage.movie.close()


JOBS = {
    "strange-attractors": (flows_movie, systems.CLASSIC, 5),
    "more-attractors": (flows_movie, systems.MORE + [systems.MACKEY_GLASS], 4),
    "sprott-attractors": (flows_movie, systems.SPROTT, 4),
    "map-attractors": (maps_movie,),
}


def slug(name):
    plain = unicodedata.normalize("NFKD", name.replace("–", "-")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", plain.lower().replace("'", "")).strip("-")


def one(out, name, number, seconds=6):
    """A single system in a movie of its own."""
    movie, rows = (maps_movie, systems.MAPS + systems.CHANCE) if name == "map-attractors" else JOBS[name][:2]
    path = out / f"{slug(rows[number - 1][0])}.mp4"
    if movie is maps_movie:
        movie(path, seconds, only=[number])
    else:
        movie(path, rows, seconds, only=[number])


def main():
    """OUT [NAME ...] makes the long movies; OUT NAME:3 the third system of one alone."""
    out = Path(sys.argv[1])
    for name in sys.argv[2:] or JOBS:
        if ":" in name:
            one(out, name.split(":")[0], int(name.split(":")[1]))
            continue
        movie, *settings = JOBS[name]
        movie(out / f"{name}.mp4", *settings)


if __name__ == "__main__":
    main()
