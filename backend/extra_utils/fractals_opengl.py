"""Renders the fractals and shaders of the Movies page with OpenGL, without a screen.

    pip install moderngl
    python -m extra_utils.fractals_opengl OUTPUT_FOLDER FRACTALS_REPO OPENGL_REPO [name ...]

The mathematics is that of github.com/SutirthaMukherjee2004/Fractals (newtonfrac.py, mandelbrot.py and
framework.py, julia.py, snowflakes.py, L-systems_merged.py). The other movies run the shaders of the OpenGL repository as they are; several
of those were written by others, who are credited on the page. Two Mandelbrot shaders there (mbrot*.glsl, by Inigo
Quilez) may not be shown on any website and are left out: the MANDELBROT_... shaders, RELATIVES,
MULTIBROT and TRAP are written for this file instead.
"""
import colorsys
import math
import re
import subprocess
import sys
from pathlib import Path

import moderngl
import numpy as np
from imageio_ffmpeg import get_ffmpeg_exe

SIZE, FPS = (1280, 720), 30
VERTEX = "#version 430\nin vec2 p; void main() { gl_Position = vec4(p, 0, 1); }"
# What Shadertoy gives to every shader.
HEAD = """#version 430
uniform vec3 iResolution; uniform float iTime, iTimeDelta; uniform int iFrame; uniform vec4 iMouse;
uniform sampler2D iChannel0, iChannel1, iChannel2, iChannel3; out vec4 pixel_out;
"""
# Four samples a pixel, for smooth edges.
MAIN = """
void main() {
    vec4 sum = vec4(0), one;
    for (int i = 0; i < 4; i++) {
        mainImage(one, gl_FragCoord.xy + vec2(i % 2, i / 2) * 0.5 - 0.25);
        sum += clamp(one, 0.0, 1.0);
    }
    pixel_out = vec4(sum.rgb / 4.0, 1);
}"""
ONE_SAMPLE = "\nvoid main() { vec4 c = vec4(0); mainImage(c, gl_FragCoord.xy); pixel_out = vec4(clamp(c.rgb, 0.0, 1.0), 1); }"
BUFFER = "\nvoid main() { vec4 c = vec4(0); mainImage(c, gl_FragCoord.xy); pixel_out = c; }"

# newtonfrac.py: x -> x - f/f', coloured by the root that is reached and by the number of steps.
NEWTON = """
const float PI = 3.14159265;
vec2 mul(vec2 a, vec2 b) { return vec2(a.x*b.x - a.y*b.y, a.x*b.y + a.y*b.x); }
vec2 div(vec2 a, vec2 b) { return vec2(dot(a, b), a.y*b.x - a.x*b.y) / dot(b, b); }
vec2 power(vec2 z, int n) { vec2 r = vec2(1, 0); for (int i = 0; i < n; i++) r = mul(r, z); return r; }
vec2 ratio(vec2 z, int f) {                           // f / f'
    if (f < 3) {                                      // z^3 - 1, z^4 - 1, z^12 - 1
        int n = f == 0 ? 3 : f == 1 ? 4 : 12;
        vec2 p = power(z, n - 1);
        return div(mul(p, z) - vec2(1, 0), float(n) * p);
    }
    if (f == 5) {                                     // sin z
        float s = sin(2.0*z.x), c = cos(2.0*z.x), y = clamp(2.0*z.y, -30.0, 30.0);
        return vec2(s, sinh(y)) / (c + cosh(y));      // tan z
    }
    float double_root = f == 4 ? 2.0 : 1.0;           // (z+2)(z+1.5)^m(z-0.5)(z-2)
    vec2 s = div(vec2(1, 0), z + vec2(2, 0)) + double_root * div(vec2(1, 0), z + vec2(1.5, 0))
           + div(vec2(1, 0), z - vec2(0.5, 0)) + div(vec2(1, 0), z - vec2(2, 0));
    return div(vec2(1, 0), s);
}
float root(vec2 z, int f) {                           // 0..1, one value for each root
    if (f < 3) { float n = f == 0 ? 3.0 : f == 1 ? 4.0 : 12.0; return mod(round(atan(z.y, z.x) / (2.0*PI) * n), n) / n; }
    if (f == 5) return fract(round(z.x / PI) * 0.381966);
    return z.x < -1.75 ? 0.0 : z.x < 0.0 ? 0.25 : z.x < 1.25 ? 0.5 : 0.75;
}
void mainImage(out vec4 c, vec2 pixel) {
    const float SHOW = 5.0;
    int f = int(iTime / SHOW) % 6;
    float t = fract(iTime / SHOW), a = 0.5 * (t - 0.5);
    float width = (f == 5 ? 3.2 : 2.1) * exp(-(f == 2 ? 0.3 : 1.5) * smoothstep(0.0, 1.0, t));
    vec2 centre = f == 5 ? vec2(PI/2.0, 0) : f > 2 ? vec2(-0.45, 0) : vec2(0);
    vec2 q = (2.0*pixel - iResolution.xy) / iResolution.y * width;
    vec2 z = centre + (f > 2 ? q : mat2(cos(a), -sin(a), sin(a), cos(a)) * q);
    float steps = 0.0;
    for (int i = 0; i < 90; i++) {
        vec2 d = ratio(z, f);
        z -= d;
        float e = length(d);
        if (e < 1e-4) { steps += 1.0 - clamp(log(1e-4 / max(e, 1e-12)) / 9.2, 0.0, 1.0); break; }
        steps += 1.0;
    }
    float light = clamp(1.3 - 0.31 * log(1.0 + 0.55 * steps), 0.05, 1.0);
    vec3 hue = 0.55 + 0.45 * cos(2.0*PI * (root(z, f) + vec3(0.62, 0.30, 0.02)));
    c = vec4(hue * light * smoothstep(0.0, 0.06, t) * smoothstep(1.0, 0.94, t), 1);
}"""

# mandelbrot.py with the sine-wave palette of framework.py; double precision for the deep zoom.
MANDELBROT = """
void mainImage(out vec4 c, vec2 pixel) {
    double m = 1.5 * exp(-0.62 * max(iTime - 1.0, 0.0));
    dvec2 centre = dvec2(-0.743643887037151LF, 0.131825904205330LF);
    centre = mix(dvec2(-0.75LF, 0.0LF), centre, 1.0LF - m / 1.5LF);
    dvec2 k = centre + dvec2((2.0*pixel - iResolution.xy) / iResolution.y) * m, z = k;
    int top = 220 + int(55.0 * iTime), i = 1;
    for (; i < top; i++) {
        double x = z.x*z.x, y = z.y*z.y;
        if (x + y > 256.0LF) break;
        z = dvec2(x - y + k.x, 2.0LF*z.x*z.y + k.y);
    }
    float n = float(i) + 1.0 - log2(0.5 * log2(max(float(dot(z, z)), 2.0)));
    c = vec4(i == top ? vec3(0) : 0.5 + 0.5 * sin(6.28318 * n / vec3(150, 118, 86) + vec3(4.1, 4.6, 5.3)), 1);
}"""

# z -> z^k + c while k grows from 2 to 7, with the edge of the main bulb: c = z - z^k where |k z^(k-1)| = 1.
MULTIBROT = """
vec2 power(vec2 z, float k) { float a = k * atan(z.y, z.x); return pow(length(z), k) * vec2(cos(a), sin(a)); }
void mainImage(out vec4 c, vec2 pixel) {
    float s = iTime / 5.0, k = 2.0 + floor(s) + smoothstep(0.45, 1.0, fract(s));
    vec2 p = (2.0*pixel - iResolution.xy) / iResolution.y * 1.35 - vec2(0.55 * exp(2.0 - k), 0), z = p;
    float n = 0.0, trap = 9.0;
    for (; n < 90.0 && dot(z, z) < 400.0; n++) { z = power(z, k) + p; trap = min(trap, length(z)); }
    vec3 inside = vec3(0.02, 0.03, 0.08) + 0.35 * trap * vec3(0.5, 0.8, 1.0);
    float m = n + 1.0 - log(log(max(length(z), 2.0)) / log(20.0)) / log(k);
    c.rgb = n > 89.0 ? inside : 0.5 + 0.5 * cos(0.9 * sqrt(max(m, 0.0)) * 2.4 + vec3(3.4, 2.6, 1.9));
    float r = pow(k, -1.0 / (k - 1.0)), near = 9.0;
    vec2 old = vec2(r - pow(r, k), 0);
    for (int i = 1; i <= 64; i++) {
        float a = 6.2831853 * float(i) / 64.0;
        vec2 e = r * vec2(cos(a), sin(a)), q = e - power(e, k), d = q - old;
        near = min(near, length(p - old - d * clamp(dot(p - old, d) / dot(d, d), 0.0, 1.0)));
        old = q;
    }
    float glow = smoothstep(0.4, 0.15, abs(fract(s) - 0.3)) ;
    c.rgb = mix(c.rgb, vec3(1.0, 0.8, 0.35), glow * smoothstep(0.012, 0.004, near));
}"""

# The Mandelbrot set shaded by the distance to its edge, |z| log|z| / |z'|, on dives to three places.
MANDELBROT_DISTANCE = """
void mainImage(out vec4 c, vec2 pixel) {
    const float SHOW = 10.0;
    int place = int(iTime / SHOW) % 3;
    float t = fract(iTime / SHOW);
    dvec2 goal = place == 0 ? dvec2(-0.77568377LF, 0.13646737LF)            // seahorse valley
               : place == 1 ? dvec2(0.2925755LF, -0.0149977LF)              // elephant valley
               :              dvec2(-0.10109636384562LF, 0.95628651080914LF); // the northern antenna
    double m = 1.35 * exp(-(place == 0 ? 8.6 : place == 1 ? 7.0 : 9.0) * smoothstep(0.0, 1.0, t));
    dvec2 k = goal + (dvec2(-0.6LF, 0.0LF) - goal) * (m / 1.35LF) + dvec2((2.0*pixel - iResolution.xy) / iResolution.y) * m;
    dvec2 z = dvec2(0), dz = dvec2(0);
    int i = 0, top = 300 + int(1100.0 * t);
    for (; i < top; i++) {
        dz = 2.0LF * dvec2(z.x*dz.x - z.y*dz.y, z.x*dz.y + z.y*dz.x) + dvec2(1, 0);
        double x = z.x*z.x, y = z.y*z.y;
        z = dvec2(x - y + k.x, 2.0LF*z.x*z.y + k.y);
        if (x + y > 1e4LF) break;
    }
    if (i == top) { c = vec4(0.01, 0.012, 0.03, 1); return; }
    float r = float(length(z)), far = r * log(r) / float(length(dz)) / float(m);
    float n = float(i) + 1.0 - log2(log(r) / log(100.0));
    float edge = pow(clamp(12.0 * far, 0.0, 1.0), 0.32);
    vec3 paint = 0.5 + 0.5 * cos(0.55 * sqrt(n) + (place == 0 ? vec3(3.3, 2.4, 1.2) : place == 1 ? vec3(0.4, 1.4, 2.6) : vec3(2.2, 0.7, 0.1)));
    c = vec4(mix(vec3(1.0, 0.95, 0.85) * 0.95, paint * (0.35 + 0.65*edge), smoothstep(0.0, 0.55, edge)), 1);
    c.rgb *= smoothstep(0.0, 0.05, t) * smoothstep(1.0, 0.95, t);
}"""

# Every point c of the Mandelbrot set (left) has a Julia set (right); c walks round the main bulbs.
MANDELBROT_JULIA = """
vec2 square(vec2 z) { return vec2(z.x*z.x - z.y*z.y, 2.0*z.x*z.y); }
vec3 paint(vec2 z, vec2 k, vec3 tone) {
    float n = 0.0, trap = 9.0;
    for (; n < 260.0 && dot(z, z) < 400.0; n++) { z = square(z) + k; trap = min(trap, length(z)); }
    if (n > 259.0) return tone * 0.45 * sqrt(trap) + vec3(0.01, 0.01, 0.03);
    n += 1.0 - log2(log(length(z)) / log(20.0));
    return 0.5 + 0.5 * cos(1.15 * sqrt(max(n, 0.0)) * 1.7 + 3.4 + tone * 2.6);
}
void mainImage(out vec4 c, vec2 pixel) {
    float t = iTime * 6.2831853 / 30.0, a = t + 0.35 * sin(2.0*t);
    vec2 e = vec2(cos(a), sin(a)), k = 1.025 * (0.5 * e - 0.25 * square(e)) + vec2(0.006, 0);
    vec2 p = (2.0*pixel - iResolution.xy) / iResolution.y;
    bool left = p.x < -0.0;
    if (left) {
        vec2 q = (p + vec2(0.89, 0)) * 1.32 - vec2(0.62, 0);
        c.rgb = paint(vec2(0), q, vec3(0.2, 0.6, 1.0));
        float d = length(q - k);
        c.rgb = mix(c.rgb, vec3(1), smoothstep(0.034, 0.026, d));
        c.rgb = mix(c.rgb, vec3(1.0, 0.25, 0.1), smoothstep(0.024, 0.016, d));
    } else c.rgb = paint((p - vec2(0.89, 0)) * 1.42, k, vec3(1.0, 0.55, 0.15));
    c.rgb *= smoothstep(0.0, 0.006, abs(p.x));
}"""

# The relatives of the Mandelbrot set: absolute values or a conjugate inside z^2 + c.
RELATIVES = """
void mainImage(out vec4 c, vec2 pixel) {
    const float SHOW = 7.5;
    int which = int(iTime / SHOW) % 4;
    float t = fract(iTime / SHOW), go = smoothstep(0.15, 1.0, t);
    if (which == 0) pixel.y = iResolution.y - pixel.y;   // the ship is drawn with y pointing down
    vec2 home = which == 0 ? vec2(-0.45, -0.5) : which == 1 ? vec2(-0.25, 0) : which == 2 ? vec2(-0.5, 0) : vec2(-0.55, 0);
    dvec2 goal = which == 0 ? dvec2(-1.7625LF, -0.028LF)  : which == 1 ? dvec2(-1.4078LF, 0.0LF)
               : which == 2 ? dvec2(-1.7567LF, 0.0LF) : dvec2(-1.7552LF, 0.0LF);
    double m = 1.55 * exp(-(which == 0 ? 3.7 : 4.0) * go);
    dvec2 k = goal + (dvec2(home) - goal) * (m / 1.55LF) + dvec2((2.0*pixel - iResolution.xy) / iResolution.y) * m, z = k;
    z = dvec2(0);
    float n = 0.0, trap = 9.0;
    for (; n < 420.0; n++) {
        double x = z.x*z.x - z.y*z.y, y = 2.0LF*z.x*z.y;
        if (which == 0) y = abs(y);               // Burning Ship
        else if (which == 1) y = -y;              // Tricorn
        else if (which == 2) x = abs(x);          // Celtic
        else { x = abs(x); y = -abs(y); }         // Buffalo
        z = dvec2(x + k.x, y + k.y);
        float r = float(dot(z, z));
        trap = min(trap, r);
        if (r > 400.0) break;
    }
    float s = n + 1.0 - log2(log(float(length(z))) / log(20.0));
    vec3 tone = which == 0 ? vec3(0.1, 0.9, 1.9) : which == 1 ? vec3(2.9, 2.0, 0.9) : which == 2 ? vec3(1.6, 0.6, 2.4) : vec3(0.3, 1.8, 2.6);
    c.rgb = n > 419.0 ? vec3(0.02, 0.02, 0.05) + 0.25 * sqrt(trap) * (0.5 + 0.5 * cos(tone)) : 0.5 - 0.5 * cos(0.75 * sqrt(max(s, 0.0)) * 2.2 - tone);
    c.rgb *= smoothstep(0.0, 0.05, t) * smoothstep(1.0, 0.95, t);
}"""

# julia.py: the Julia set of c = -1.1193 + 0.2718i, then a walk to others that are well known.
JULIA = """
const vec2 PLACES[7] = vec2[7](vec2(-1.1193, 0.2718), vec2(-0.7269, 0.1889), vec2(-0.123, 0.745), vec2(0.285, 0.01),
                               vec2(-0.8, 0.156), vec2(-0.4, 0.6), vec2(0.0, 0.8));
vec3 viridis(float t) {       // a polynomial close to the colours of Matplotlib, which julia.py uses
    const vec3 a = vec3(0.2777, 0.0054, 0.3341), b = vec3(0.1051, 1.4046, 1.3846), c = vec3(-0.3309, 0.2148, 0.0951),
               d = vec3(-4.6342, -5.7991, -19.3324), e = vec3(6.2283, 14.1799, 56.6906), f = vec3(4.7764, -13.7451, -65.3530),
               g = vec3(-5.4355, 4.6459, 26.3124);
    return a + t*(b + t*(c + t*(d + t*(e + t*(f + t*g)))));
}
void mainImage(out vec4 c, vec2 pixel) {
    float s = iTime / 4.0, part = smoothstep(0.55, 1.0, fract(s));
    vec2 k = mix(PLACES[int(s) % 7], PLACES[(int(s) + 1) % 7], part);
    float a = 0.12 * sin(iTime * 0.45), scale = 1.12 - 0.22 * sin(3.14159 * fract(s));
    vec2 z = mat2(cos(a), -sin(a), sin(a), cos(a)) * (2.0*pixel - iResolution.xy) / iResolution.y * scale;
    float n = 0.0, near = 9.0;
    for (; n < 512.0 && dot(z, z) < 256.0; n++) { z = vec2(z.x*z.x - z.y*z.y, 2.0*z.x*z.y) + k; near = min(near, length(z)); }
    if (n > 511.0) { c = vec4(viridis(1.0) * (0.35 + 0.9 * sqrt(near)), 1); return; }
    n += 1.0 - log2(log(length(z)) / log(16.0));
    c = vec4(viridis(clamp(pow(max(n, 0.0) / 130.0, 0.42), 0.0, 1.0)), 1);
}"""

# A Julia set coloured by how close each orbit comes to a turning cross and to a ring.
TRAP = """
void mainImage(out vec4 c, vec2 pixel) {
    float t = iTime * 6.2831853 / 24.0;
    vec2 z = (2.0*pixel - iResolution.xy) / iResolution.y * (0.85 + 0.45 * cos(t)) + vec2(0.18, 0.05) * (1.0 - cos(t));
    vec2 k = vec2(-0.76, 0.15) + 0.03 * vec2(cos(2.0*t), sin(t));
    float cross_ = 9.0, ring = 9.0, n = 0.0;
    mat2 turn = mat2(cos(t), -sin(t), sin(t), cos(t));
    for (; n < 180.0 && dot(z, z) < 16.0; n++) {
        z = vec2(z.x*z.x - z.y*z.y, 2.0*z.x*z.y) + k;
        vec2 q = abs(turn * z);
        cross_ = min(cross_, min(q.x, q.y));
        ring = min(ring, abs(length(z - vec2(0.3, 0.0)) - 0.28));
    }
    c.rgb = vec3(1.0, 0.62, 0.25) * exp(-26.0 * cross_) + vec3(0.2, 0.65, 1.0) * exp(-15.0 * ring)
          + vec3(0.30, 0.05, 0.35) * sqrt(n / 180.0);
}"""

# mobius_spiral.glsl and Random_Anisotropy.glsl call these; the files that held them are not in the repository.
BOXES = """
float hash21(vec2 p) { return fract(sin(dot(p, vec2(27.619, 57.583))) * 43758.5453); }
float sBoxS(vec2 p, vec2 b, float r) { vec2 d = abs(p) - b + r; return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)) - r; }
"""
SHAPES = """
float hash12(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
vec2 hash22(vec2 p) { return vec2(hash12(p), hash12(p + 19.19)); }
vec3 palette(float t, vec3 a, vec3 b, vec3 c, vec3 d) { return a + b*cos(6.2831853*(c*t + d)); }
float Length(vec2 p) { return length(p); }
float sdSegment(vec2 p, vec2 a, vec2 b) {
    vec2 q = p - a, d = b - a; return length(q - d*clamp(dot(q, d) / max(dot(d, d), 1e-6), 0.0, 1.0)); }
float sdBox(vec2 p, vec2 b) { vec2 d = abs(p) - b; return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0); }
float sdRhombus(vec2 p, vec2 b) { p = abs(p); return (p.x*b.y + p.y*b.x - b.x*b.y) / max(length(b), 1e-3); }
float polygon(vec2 p, float n, float r) {
    float a = 6.2831853 / n, b = atan(p.x, p.y); return cos(floor(0.5 + b/a)*a - b) * length(p) - r; }
float sdEquilateralTriangle(vec2 p) { return polygon(p, 3.0, 0.25); }
float sdTriangle(vec2 p, vec2 a, vec2 b, vec2 c) {
    float d = min(sdSegment(p, a, b), min(sdSegment(p, b, c), sdSegment(p, c, a)));
    vec3 s = vec3((b.x-a.x)*(p.y-a.y) - (b.y-a.y)*(p.x-a.x), (c.x-b.x)*(p.y-b.y) - (c.y-b.y)*(p.x-b.x),
                  (a.x-c.x)*(p.y-c.y) - (a.y-c.y)*(p.x-c.x));
    return all(greaterThan(s, vec3(0))) || all(lessThan(s, vec3(0))) ? -d : d; }
float sdHexagram(vec2 p, float r) { return min(polygon(p, 3.0, r), polygon(-p, 3.0, r)); }
float sdRoundedX(vec2 p, float w, float r) { p = abs(p); return length(p - min(p.x + p.y, w)*0.5) - r; }
float sdCross(vec2 p, vec2 b, float r) { return min(sdBox(p, b), sdBox(p, b.yx)) + 0.2*r; }
float sdHorseshoe(vec2 p, vec2 c, float r, vec2 w) {
    float ring = abs(length(p) - r); return p.y > 0.0 ? ring - 0.04 : length(vec2(abs(abs(p.x) - r), p.y)) - 0.04; }
"""


class Movie:
    """Sends frames from the graphics card's memory to an .mp4."""

    def __init__(self, path, size=SIZE):
        self.gl = moderngl.create_standalone_context(backend="egl")
        self.target = self.gl.simple_framebuffer(size)
        self.target.use()
        self.pipe = subprocess.Popen(
            [get_ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % size,
             "-r", str(FPS), "-i", "-", "-vf", "vflip", "-c:v", "libx264", "-preset", "medium", "-crf", "21",
             "-maxrate", "6M", "-bufsize", "12M", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)],
            stdin=subprocess.PIPE)

    def frame(self):
        self.pipe.stdin.write(self.target.read(components=3))

    def close(self):
        self.pipe.stdin.close()
        if self.pipe.wait():
            raise RuntimeError("the movie could not be written")


def shader_movie(path, shader, seconds, size=SIZE, smooth=True, speed=1, hold=1, buffers=(), channels="", grid=None,
                 steps=1):
    """Run a Shadertoy program. `buffers` are (source, channels) that draw into the textures A, B, C and D before the
    picture; a letter of `channels` names the texture of iChannel0, 1, ... (n: noise, m: music, -: nothing)."""
    movie = Movie(path, size)
    gl, grid = movie.gl, grid or size
    corners = gl.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4"))
    noise = np.random.default_rng(1).integers(0, 256, (256, 256, 4), dtype="u1")
    textures = {"n": gl.texture((256, 256), 4, noise.tobytes()), "m": gl.texture((512, 2), 1, dtype="f4"),
                "-": gl.texture((256, 3), 4, bytes(3072))}
    textures["m"].repeat_x = textures["m"].repeat_y = False
    pairs = {}
    for letter, _ in zip("ABCD", buffers):
        pairs[letter] = [gl.texture(grid, 4, dtype="f4") for _ in range(2)]
        for texture in pairs[letter]:
            texture.repeat_x = texture.repeat_y = False
            gl.framebuffer([texture]).clear()

    def compile_pass(source, ending, letters, resolution):
        source = re.sub(r"(?mi)^#\s*ichannel.*$", "", source)
        program = gl.program(vertex_shader=VERTEX, fragment_shader=HEAD + source + ending)
        give(program, iResolution=(*resolution, 1), iTimeDelta=1 / FPS,
             **{f"iChannel{i}": i for i in range(len(letters))})
        return program, gl.vertex_array(program, corners, "p"), letters

    def give(program, **values):
        for name, value in values.items():
            if name in program:  # a shader keeps only the uniforms it uses
                program[name] = value

    def draw(job, target, now, count):
        program, screen, letters = job
        for unit, letter in enumerate(letters):
            (pairs[letter][0] if letter in pairs else textures[letter]).use(unit)
        give(program, iTime=now, iFrame=count)
        target.use()
        screen.render(moderngl.TRIANGLE_STRIP)

    jobs = [compile_pass(source, BUFFER, letters, grid) for source, letters in buffers]
    picture = compile_pass(shader, MAIN if smooth else ONE_SAMPLE, channels, size)
    count = 0
    for index in range(round(seconds * FPS)):
        now = index // hold * hold / FPS * speed
        pitch = np.linspace(0, 1, 512)
        beat = math.exp(-3 * (now * 1.6 % 1)) * 0.35 + 0.12 * math.sin(now * 0.9) + 0.4
        spectrum = beat * np.exp(-1.6 * pitch) * (1 + 0.25 * np.sin(40 * pitch + 5 * now))
        textures["m"].write(np.stack([spectrum, 0.5 + 0.2 * np.sin(60 * pitch + 9 * now)]).astype("f4").tobytes())
        if index % hold == 0:
            for _ in range(steps if jobs else 0):
                for letter, job in zip("ABCD", jobs):
                    draw(job, gl.framebuffer([pairs[letter][1]]), now, count)
                    pairs[letter].reverse()
                count += 1
            draw(picture, movie.target, now, count)
        movie.frame()
    movie.close()


def curve(path, steps):
    """The points of an L-system file (axiom, number of rules, rules, angle), as L-systems_merged.py draws them."""
    lines = path.read_text().split("\n")
    sentence, count = lines[0].strip(), int(lines[1])
    rules = dict(line.split(" ")[:2] for line in lines[2:2 + count])
    turn = math.radians(int(lines[2 + count]))
    for _ in range(steps):
        sentence = "".join(rules.get(char, char) for char in sentence)
    place, theta, saved, pairs = 0j, math.pi / 2, [], []
    for char in sentence:
        if char == "F":
            after = place + complex(math.cos(theta), math.sin(theta))
            pairs += [place, after]
            place = after
        elif char in "+-":
            theta -= turn if char == "+" else -turn
        elif char == "[":
            saved.append((place, theta))
        elif char == "]":
            place, theta = saved.pop()
    points = np.array(pairs)
    points -= (points.real.max() + points.real.min()) / 2 + 1j * (points.imag.max() + points.imag.min()) / 2
    points *= 0.92 / max(points.imag.max(), points.real.max() * SIZE[1] / SIZE[0])
    return points


CURVES = {"plant": 6, "dragon-curve": 13, "koch-snowflake": 5, "hilbert-curve": 6, "tree": 5, "krishna-anklets": 5,
          "peano-gosper-curve": 4, "sierpinski-arrowhead": 8, "pentaplexity": 4, "levy-curve": 13,
          "quadratic-snowflake": 5, "crystal": 5}
MAX_LINES = 60000  # the curves not named above grow until they have about this many


def growth(path):
    steps = 1
    while steps < 12 and len(curve(path, steps + 1)) < 2 * MAX_LINES:
        steps += 1
    return steps


def curves_movie(path, folder, seconds=2):
    movie = Movie(path)
    program = movie.gl.program(
        vertex_shader="#version 430\nin vec2 p; in vec3 c; out vec3 v; void main() { v = c; gl_Position = vec4(p, 0, 1); }",
        fragment_shader="#version 430\nin vec3 v; out vec4 color; void main() { color = vec4(v, 1); }")
    movie.gl.line_width = 2.5
    smooth = movie.gl.framebuffer([movie.gl.renderbuffer(SIZE, samples=4)])
    names = [*CURVES, *sorted(p.stem for p in folder.glob("*.txt") if p.stem not in CURVES)]
    for name in names:
        file = folder / f"{name}.txt"
        points = curve(file, CURVES.get(name) or growth(file))
        hues = np.linspace(0, 2, len(points) // 2)
        colours = np.repeat([colorsys.hsv_to_rgb(h % 1, 0.85, 1) for h in hues], 2, axis=0)
        data = np.column_stack([points.real * SIZE[1] / SIZE[0], points.imag, colours]).astype("f4")
        lines = movie.gl.vertex_array(program, [(movie.gl.buffer(data), "2f 3f", "p", "c")])
        frames = seconds * FPS
        for index in range(frames):
            part = min(1, (index + 1) / (0.75 * frames))
            smooth.clear()
            smooth.use()
            lines.render(moderngl.LINES, vertices=2 * max(1, round(len(points) / 2 * part ** 2)))
            movie.gl.copy_framebuffer(movie.target, smooth)
            movie.frame()
    movie.close()


def snowflakes(rng, count=20):
    """The twenty snowflakes of snowflakes.py: the same walk of the turtle, as pairs of points with a colour."""
    colours = {"white": (1, 1, 1), "blue": (0, 0, 1), "purple": (0.63, 0.13, 0.94), "grey": (0.75, 0.75, 0.75),
               "magenta": (1, 0, 1)}
    names, rows = list(colours), []

    def line(length, colour):
        nonlocal place
        after = place + length * complex(math.cos(heading), math.sin(heading))
        rows.extend([(place, colour), (after, colour)])
        place = after

    turn = math.radians(45)
    for _ in range(count):
        place, heading, size = complex(*rng.integers(-200, 201, 2)), 0.0, rng.integers(1, 5)
        place += 10 * size
        heading += turn
        colour = colours[names[rng.integers(len(names))]]
        for _ in range(8):
            for _ in range(3):
                for _ in range(3):
                    line(10 * size / 3, colour)
                    line(-10 * size / 3, colour)
                    heading -= turn
                heading += 2 * turn
                line(-10 * size / 3, colour)
                heading += turn
            heading -= 2 * turn
            line(10 * size, colour)
            heading += turn
    return rows


def snowflakes_movie(path, seconds=20):
    movie = Movie(path)
    program = movie.gl.program(
        vertex_shader="#version 430\nin vec2 p; in vec3 c; out vec3 v; void main() { v = c; gl_Position = vec4(p, 0, 1); }",
        fragment_shader="#version 430\nin vec3 v; out vec4 color; void main() { color = vec4(v, 1); }")
    movie.gl.line_width = 2.5
    smooth = movie.gl.framebuffer([movie.gl.renderbuffer(SIZE, samples=4)])
    rows = snowflakes(np.random.default_rng(8))
    points = np.array([p for p, _ in rows])
    points = points - (points.real.max() + points.real.min()) / 2 - 1j * (points.imag.max() + points.imag.min()) / 2
    points = points * 0.95 / points.imag.max()
    data = np.column_stack([points.real * SIZE[1] / SIZE[0], points.imag, [c for _, c in rows]]).astype("f4")
    lines = movie.gl.vertex_array(program, [(movie.gl.buffer(data.tobytes()), "2f 3f", "p", "c")])
    for index in range(seconds * FPS):
        smooth.clear(0, 1, 1)  # the cyan window
        smooth.use()
        lines.render(moderngl.LINES, vertices=2 * max(1, round(len(rows) / 2 * min(1, index / (0.85 * seconds * FPS)))))
        movie.gl.copy_framebuffer(movie.target, smooth)
        movie.frame()
    movie.close()


def main():
    out, fractals, opengl = map(Path, sys.argv[1:4])
    more, programs = opengl / "opengl/More_programs", opengl / "opengl/programs"
    sandbox, multistep = opengl / "opengl/fluid sandbox", opengl / "opengl/multistep_fluid"
    common = (sandbox / "Common.glsl").read_text()

    def run(file, seconds, before="", **options):
        return lambda path: shader_movie(path, before + file.read_text(), seconds, **options)

    def passes(folder, channels, before=""):
        return [(before + (folder / f"Buffer{letter}.glsl").read_text(), used) for letter, used in zip("ABCD", channels)]

    jobs = {
        "newton-fractals": lambda path: shader_movie(path, NEWTON, 30),
        "mandelbrot-zoom": lambda path: shader_movie(path, MANDELBROT, 32),
        "multibrot": lambda path: shader_movie(path, MULTIBROT, 25, smooth=False),
        "mandelbrot-distance": lambda path: shader_movie(path, MANDELBROT_DISTANCE, 30),
        "mandelbrot-julia": lambda path: shader_movie(path, MANDELBROT_JULIA, 30),
        "mandelbrot-relatives": lambda path: shader_movie(path, RELATIVES, 30),
        "julia-tour": lambda path: shader_movie(path, JULIA, 28),
        "snowflakes": snowflakes_movie,
        "orbit-traps": lambda path: shader_movie(path, TRAP, 24),
        "julia-set": run(more / "fractal1.glsl", 6 * math.pi),
        "cubic-julia": run(more / "fractal2.glsl", 6 * math.pi, channels="m"),
        "l-system-curves": lambda path: curves_movie(path, fractals / "fractals"),
        "neon-rings": run(programs / "fragment_shader.glsl", 20),
        "neon-kaleidoscope": run(more / "random art.glsl", 20),
        "mobius-spiral": run(programs / "mobius_spiral.glsl", 24, BOXES, channels="n", smooth=False),
        "car-terrain": run(programs / "Car_terrain.glsl", 24, smooth=False),
        "voronoi-shapes": run(programs / "Random_Anisotropy.glsl", 28, SHAPES, smooth=False, speed=2, size=(960, 540)),
        "vortex-street": run(more / "vortex.glsl", 20, smooth=False),
        "noise": run(more / "noise.glsl", 8, smooth=False, hold=3, size=(640, 360)),
        "fluid-sandbox": run(sandbox / "image.glsl", 26, common, smooth=False, channels="A-CD", steps=4,
                             buffers=passes(sandbox, ["A-CD", "A", "AB-D", "ABC"], common)),
        "multistep-fluid": run(multistep / "image.glsl", 24, smooth=False, channels="D", steps=2, grid=(640, 360),
                               buffers=passes(multistep, ["DA", "A", "BC", "CA"])),
    }
    for name in sys.argv[4:] or jobs:
        jobs[name](out / f"{name}.mp4")


if __name__ == "__main__":
    main()
