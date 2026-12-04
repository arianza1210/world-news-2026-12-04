#!/usr/bin/env python3
"""One image that sums up Friday 4 December 2026's world news.

Deterministic: no network, no randomness, no clock. Every string is measured and
goes through wrap()/fit() so nothing can overflow its box; each shrink or
truncation prints a warning line.
"""
import math
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 1024
MG = 16

BG = "#071426"
PANEL = "#0d1f33"
HAIR = "#1e3a55"
CYAN = "#6fe3d0"
AMBER = "#f2b544"
RED = "#e2574c"
TEXT = "#dbe7f2"
MUTED = "#8fa6bd"
DIM = "#5c748c"

FD = "/usr/share/fonts/truetype/dejavu/"
SANS_B = FD + "DejaVuSans-Bold.ttf"
SANS = FD + "DejaVuSans.ttf"
SERIF_B = FD + "DejaVuSerif-Bold.ttf"
SERIF = FD + "DejaVuSerif.ttf"

_cache = {}
FITS = []


def F(path, size):
    key = (path, size)
    f = _cache.get(key)
    if f is None:
        f = ImageFont.truetype(path, size)
        _cache[key] = f
    return f


def tw(text, font):
    b = font.getbbox(text)
    return b[2] - b[0]


def wrap(text, font, max_width):
    out, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if not cur or tw(trial, font) <= max_width:
            cur = trial
        else:
            out.append(cur)
            cur = word
    if cur:
        out.append(cur)
    return out


def fit(text, path, size, max_width, max_lines, label):
    """Wrap into <= max_lines, shrinking the font if needed, then truncating."""
    orig = size
    while True:
        f = F(path, size)
        lines = wrap(text, f, max_width)
        if len(lines) <= max_lines:
            break
        if size <= 6:
            lines = lines[:max_lines]
            lines[-1] = lines[-1].rstrip(",;: ") + "\u2026"
            break
        size -= 1
    if size != orig:
        FITS.append((label, orig, size))
        print("WARN fit: %-30s %dpx -> %dpx (%d line box)"
              % (label, orig, size, max_lines))
    return lines, f


def fit1(text, path, size, max_width, label):
    lines, f = fit(text, path, size, max_width, 1, label)
    return lines[0], f


def spread(d, x, y, text, font, fill, tracking=3.0, right=None):
    total = sum(tw(c, font) for c in text) + tracking * (len(text) - 1)
    if right is not None:
        x = right - total
    cx = x
    for c in text:
        d.text((cx, y), c, font=font, fill=fill, anchor="lt")
        cx += tw(c, font) + tracking
    return total


def rrect(cx, cy, w, h, deg):
    """Corners of a w*h rectangle centred on (cx, cy), rotated deg degrees."""
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
    return [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in pts]


# --------------------------------------------------------------------------- #
# Scene helper: normalized coords for scenery, pixel coords for figures.
# --------------------------------------------------------------------------- #
class Sc:
    def __init__(self, d, box):
        self.d = d
        self.x, self.y, self.w, self.h = box

    def p(self, u, v):
        return (self.x + u * self.w, self.y + v * self.h)

    def rect(self, u0, v0, u1, v1, fill, outline=None, width=1):
        self.d.rectangle([self.x + u0 * self.w, self.y + v0 * self.h,
                          self.x + u1 * self.w, self.y + v1 * self.h],
                         fill=fill, outline=outline, width=width)

    def poly(self, pts, fill, outline=None):
        self.d.polygon([self.p(u, v) for u, v in pts], fill=fill, outline=outline)

    def circ(self, u, v, r, fill, outline=None, width=1):
        cx, cy = self.p(u, v)
        rr = r * self.h
        self.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr],
                       fill=fill, outline=outline, width=width)

    def line(self, u0, v0, u1, v1, fill, width=1):
        self.d.line([self.p(u0, v0), self.p(u1, v1)], fill=fill, width=width)

    def wave(self, u0, u1, v, amp, fill, width=1):
        step = 0.02
        pts, u, k = [], u0, 0
        while u <= u1 + 1e-9:
            pts.append(self.p(u, v + (amp if k % 2 else -amp)))
            u += step
            k += 1
        self.d.line(pts, fill=fill, width=width)

    # pixel helpers: offsets from the box origin
    def prect(self, x0, y0, x1, y1, fill, outline=None, width=1):
        self.d.rectangle([self.x + x0, self.y + y0, self.x + x1, self.y + y1],
                         fill=fill, outline=outline, width=width)

    def pell(self, x0, y0, x1, y1, fill, outline=None, width=1):
        self.d.ellipse([self.x + x0, self.y + y0, self.x + x1, self.y + y1],
                       fill=fill, outline=outline, width=width)

    def ppoly(self, pts, fill, outline=None):
        self.d.polygon([(self.x + a, self.y + b) for a, b in pts],
                       fill=fill, outline=outline)

    def pline(self, x0, y0, x1, y1, fill, width=1):
        self.d.line([(self.x + x0, self.y + y0), (self.x + x1, self.y + y1)],
                    fill=fill, width=width)

    def pdot(self, x, y, r, fill):
        self.d.ellipse([self.x + x - r, self.y + y - r,
                        self.x + x + r, self.y + y + r], fill=fill)


def star(d, cx, cy, r, fill, points=5, inner=0.42, rot=-90):
    pts = []
    for i in range(points * 2):
        rad = r if i % 2 == 0 else r * inner
        a = math.radians(rot + i * 180.0 / points)
        pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    d.polygon(pts, fill=fill)


def person(S, cx, feet, hpx, body, skin, helm):
    """Small standing figure with a helmet; all sizes in pixels."""
    w = hpx * 0.26
    S.prect(cx - w * 1.05, feet - hpx * 0.45, cx - w * 0.10, feet, body)
    S.prect(cx + w * 0.10, feet - hpx * 0.45, cx + w * 1.05, feet, body)
    S.prect(cx - w * 1.25, feet - hpx * 0.84, cx + w * 1.25, feet - hpx * 0.42, body)
    S.prect(cx - w * 0.68, feet - hpx * 0.80, cx + w * 0.68, feet - hpx * 0.52,
            "#41543f")
    hr = hpx * 0.105
    cy = feet - hpx * 0.91
    S.pell(cx - hr, cy - hr, cx + hr, cy + hr, skin)
    S.pell(cx - hr * 1.55, cy - hr * 1.65, cx + hr * 1.55, cy + hr * 0.40, helm)


def mine(S, u, v, r):
    cx, cy = S.p(u, v)
    for k in range(8):
        a = math.radians(k * 45)
        S.d.line([(cx, cy), (cx + r * 1.85 * math.cos(a), cy + r * 1.85 * math.sin(a))],
                 fill="#46586b", width=3)
    S.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill="#2b3444", outline="#7d8fa2")
    S.d.ellipse([cx - r * 0.45, cy - r * 0.45, cx + r * 0.2, cy + r * 0.2], fill=RED)


def blast(S, u, v, r):
    cx, cy = S.p(u, v)
    for k in range(10):
        a = math.radians(k * 36)
        r0, r1 = r * 0.30, r * (1.0 if k % 2 else 0.55)
        S.d.polygon([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)),
                     (cx + r0 * math.cos(a + 0.36), cy + r0 * math.sin(a + 0.36)),
                     (cx + r0 * math.cos(a - 0.36), cy + r0 * math.sin(a - 0.36))],
                    fill=AMBER)
    rr = r * 0.22
    S.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill="#fff2cf")


# --------------------------------------------------------------------------- #
# The nine illustrations: flat shapes, no blur, no gradient.
# --------------------------------------------------------------------------- #
def art_gaza(S):
    """A peacekeeping force: blue helmets, a white UN-style flag, ruined town."""
    S.rect(0, 0, 1, 1, "#0b1a29")
    S.circ(0.90, 0.20, 0.12, AMBER)
    S.circ(0.93, 0.16, 0.105, "#0b1a29")
    S.rect(0, 0.58, 1, 1, "#2c2517")
    S.poly([(0, 0.58), (0.28, 0.50), (0.58, 0.60), (0.82, 0.53), (1, 0.60),
            (1, 0.70), (0, 0.70)], "#3a3120")
    for u0, u1, top in ((0.01, 0.10, 0.30), (0.11, 0.17, 0.42), (0.18, 0.27, 0.22)):
        S.rect(u0, top, u1, 0.60, "#132a3c")
    S.poly([(0.18, 0.22), (0.203, 0.11), (0.222, 0.20), (0.242, 0.13),
            (0.27, 0.22), (0.27, 0.34), (0.18, 0.34)], "#132a3c")
    for u, v in ((0.035, 0.36), (0.065, 0.48), (0.13, 0.50), (0.232, 0.28)):
        S.rect(u, v, u + 0.012, v + 0.06, AMBER)
    # the force's flag: white field, blue disc
    S.pline(S.w * 0.31, S.h * 0.04, S.w * 0.31, S.h * 0.64, "#cfdae4", 2)
    S.prect(S.w * 0.31, S.h * 0.06, S.w * 0.31 + S.h * 0.40, S.h * 0.30, "#eef3f7")
    S.pell(S.w * 0.31 + S.h * 0.09, S.h * 0.11,
           S.w * 0.31 + S.h * 0.31, S.h * 0.25, "#3f7fd6")
    # three peacekeepers, blue helmets, green webbing
    hpx = S.h * 0.64
    for i, u in enumerate((0.50, 0.64, 0.78)):
        person(S, u * S.w, S.h * (0.96 - 0.02 * i), hpx * (0.94 + 0.04 * i),
               "#2f4031", "#8a6a4a", "#3f7fd6")


def art_kyiv(S):
    """A shopping centre on fire: wide glazed front, flames, smoke columns."""
    S.rect(0, 0, 1, 1, "#0d1524")
    S.poly([(0.08, 0.44), (0.11, 0.20), (0.18, 0.02), (0.26, 0.00), (0.23, 0.16),
            (0.19, 0.44)], "#25303c")
    S.poly([(0.20, 0.44), (0.24, 0.14), (0.31, 0.03), (0.36, 0.09), (0.30, 0.24),
            (0.28, 0.44)], "#33404e")
    S.poly([(0.58, 0.44), (0.62, 0.22), (0.70, 0.08), (0.75, 0.15), (0.68, 0.30),
            (0.66, 0.44)], "#2a3542")
    S.rect(0.04, 0.40, 0.86, 0.80, "#182a42")
    S.rect(0.04, 0.40, 0.86, 0.46, "#2a405d")
    for i in range(12):
        u0 = 0.055 + i * 0.066
        lit = i % 4 != 2
        S.rect(u0, 0.48, u0 + 0.05, 0.78, AMBER if lit else "#0a111d")
    S.poly([(0.30, 0.48), (0.35, 0.66), (0.31, 0.78), (0.27, 0.56)], "#0a111d")
    S.poly([(0.62, 0.48), (0.67, 0.62), (0.63, 0.78), (0.59, 0.54)], "#0a111d")
    # fire coming off the roof
    S.poly([(0.05, 0.42), (0.09, 0.12), (0.13, 0.32), (0.17, 0.06), (0.21, 0.30),
            (0.25, 0.16), (0.29, 0.42)], RED)
    S.poly([(0.08, 0.42), (0.12, 0.24), (0.15, 0.34), (0.18, 0.18), (0.22, 0.32),
            (0.25, 0.26), (0.28, 0.42)], AMBER)
    S.rect(0, 0.80, 1, 1, "#0b1220")
    for u0, wd in ((0.42, 0.06), (0.50, 0.05), (0.58, 0.07), (0.70, 0.05),
                   (0.78, 0.06), (0.20, 0.05)):
        S.rect(u0, 0.84, u0 + wd, 0.92, "#1c2738")


def art_nvidia(S):
    """A GPU package with a route arrow running into China's flag."""
    S.rect(0, 0, 1, 1, "#0a1c1a")
    for i in range(4):
        S.line(0, 0.16 + i * 0.23, 1, 0.16 + i * 0.23, "#12332a", 2)
    # chip package, gold pins, die
    S.rect(0.05, 0.20, 0.40, 0.82, "#0f2a19")
    S.rect(0.09, 0.26, 0.36, 0.76, "#1b4a2b")
    S.rect(0.135, 0.36, 0.315, 0.66, "#0b2416")
    S.poly([(0.165, 0.42), (0.285, 0.42), (0.225, 0.56)], "#8fe07e")
    for i in range(4):
        v = 0.28 + i * 0.14
        S.rect(0.045, v, 0.085, v + 0.085, AMBER)
        S.rect(0.365, v, 0.405, v + 0.085, AMBER)
    # destination: China's flag
    S.rect(0.735, 0.14, 0.99, 0.86, "#c8342b")
    star(S.d, S.x + 0.865 * S.w, S.y + 0.40 * S.h, S.h * 0.115, "#f6d24a")
    S.pline(S.w * 0.715, S.h * 0.08, S.w * 0.715, S.h * 0.94, "#cfdae4", 3)
    # the route, drawn over the flag so it clearly lands inside it
    S.poly([(0.43, 0.40), (0.66, 0.40), (0.66, 0.28), (0.86, 0.52),
            (0.66, 0.76), (0.66, 0.64), (0.43, 0.64)], AMBER)


def art_oregon(S):
    """A courthouse, a gavel over a rifle magazine."""
    S.rect(0, 0, 1, 1, "#0b1a29")
    S.rect(0.46, 0.30, 1.0, 0.86, "#16253c")
    S.poly([(0.44, 0.30), (0.725, 0.05), (1.0, 0.30)], "#22364f")
    S.rect(0.44, 0.30, 1.0, 0.36, "#2f4a67")
    for i in range(4):
        u0 = 0.505 + i * 0.122
        S.rect(u0 - 0.007, 0.355, u0 + 0.082, 0.385, "#4b6d92")
        S.rect(u0, 0.385, u0 + 0.075, 0.78, "#3a5878")
    S.rect(0.46, 0.78, 1.0, 0.84, "#25384f")
    S.rect(0.42, 0.84, 1.0, 0.90, "#1b2b40")
    S.rect(0.40, 0.90, 1.0, 0.97, "#142234")
    # magazine with brass rounds, bottom left
    hp = S.h
    S.prect(hp * 0.10, hp * 0.60, hp * 0.62, hp * 0.95, "#2b3444")
    S.prect(hp * 0.10, hp * 0.60, hp * 0.62, hp * 0.67, "#414f63")
    for i in range(4):
        S.pdot(hp * 0.10 + hp * 0.10 + i * hp * 0.14, hp * 0.77, hp * 0.045, AMBER)
    # gavel laid across it
    S.ppoly(rrect(hp * 0.62, hp * 0.70, hp * 0.56, hp * 0.085, -42), "#b98a3f")
    S.ppoly(rrect(hp * 0.30, hp * 0.30, hp * 0.34, hp * 0.19, -42), "#d8a94e")
    S.ppoly(rrect(hp * 0.30, hp * 0.30, hp * 0.36, hp * 0.075, 48), "#e8c069")


def art_sydney(S):
    """Sydney: a hard sun over the Opera House shells and the harbour."""
    S.rect(0, 0, 1, 1, "#2a1622")
    cx, cy = S.p(0.78, 0.31)
    for i in range(10):
        a = math.radians(i * 36)
        r0, r1 = S.h * 0.215, S.h * 0.285
        S.d.polygon([(cx + r0 * math.cos(a - 0.07), cy + r0 * math.sin(a - 0.07)),
                     (cx + r1 * math.cos(a), cy + r1 * math.sin(a)),
                     (cx + r0 * math.cos(a + 0.07), cy + r0 * math.sin(a + 0.07))],
                    fill=AMBER)
    S.circ(0.78, 0.31, 0.185, AMBER)
    S.rect(0, 0.64, 1, 1, "#123a4a")
    S.poly([(0.06, 0.94), (0.11, 0.56), (0.25, 0.94)], "#e8eef2")
    S.poly([(0.18, 0.94), (0.27, 0.46), (0.41, 0.94)], "#dfe8ee")
    S.poly([(0.33, 0.94), (0.42, 0.52), (0.56, 0.94)], "#e8eef2")
    S.poly([(0.48, 0.94), (0.57, 0.44), (0.71, 0.94)], "#dfe8ee")
    S.rect(0.02, 0.92, 0.74, 0.965, "#0a1f2a")
    for i in range(6):
        S.wave(0.72 + i * 0.045, 0.98, 0.72 + i * 0.05, 0.02, "#2c7f96", 2)


def art_elnino(S):
    """A wan, hot globe and a thermometer: the UN's El Nino warning."""
    S.rect(0, 0, 1, 1, "#0a1a29")
    S.circ(0.40, 0.44, 0.34, "#123a4f", outline="#2c7f96", width=2)
    S.poly([(0.24, 0.22), (0.36, 0.28), (0.42, 0.40), (0.32, 0.44),
            (0.22, 0.34)], "#2f7d5c")
    S.poly([(0.46, 0.52), (0.58, 0.46), (0.62, 0.62), (0.48, 0.66)], "#2f7d5c")
    S.poly([(0.50, 0.20), (0.66, 0.24), (0.60, 0.32), (0.46, 0.30)], "#2f7d5c")
    for i in range(6):
        S.wave(0.02 + i * 0.075, 0.16 + i * 0.075, 0.86, 0.03, "#2c7f96", 2)
    S.rect(0.80, 0.14, 0.885, 0.70, "#9fb4c6")
    S.rect(0.823, 0.30, 0.862, 0.68, RED)
    S.circ(0.8425, 0.74, 0.095, RED)
    for i in range(3):
        S.line(0.70, 0.22 + i * 0.10, 0.785, 0.22 + i * 0.10, AMBER, 2)


def art_papua(S):
    """Unrest: flames, a crowd with raised fists, Indonesia's flag."""
    S.rect(0, 0, 1, 1, "#1a1220")
    S.poly([(0.28, 0.72), (0.34, 0.40), (0.40, 0.56), (0.47, 0.26),
            (0.54, 0.52), (0.61, 0.34), (0.69, 0.72)], RED)
    S.poly([(0.36, 0.72), (0.42, 0.48), (0.47, 0.60), (0.53, 0.42),
            (0.60, 0.62), (0.64, 0.72)], AMBER)
    S.rect(0, 0.72, 1, 1, "#120d18")
    hpx = S.h * 0.48
    for i, u in enumerate((0.10, 0.26, 0.42, 0.58, 0.74, 0.90)):
        cx = u * S.w
        S.prect(cx - S.h * 0.065, S.h * 0.72 - hpx * 0.52, cx + S.h * 0.065,
                S.h * 0.99, "#2a2030" if i % 2 else "#231a28")
        S.pell(cx - S.h * 0.048, S.h * 0.72 - hpx * 0.70, cx + S.h * 0.048,
               S.h * 0.72 - hpx * 0.52, "#3a2c3a")
    S.prect(S.w * 0.30, S.h * 0.16, S.w * 0.317, S.h * 0.54, "#3a2c3a")
    S.prect(S.w * 0.70, S.h * 0.22, S.w * 0.717, S.h * 0.56, "#3a2c3a")
    S.rect(0.02, 0.08, 0.20, 0.19, "#c8342b")
    S.rect(0.02, 0.19, 0.20, 0.30, "#eef2f5")


def art_ethiopia(S):
    """Parliament, the flag, and the amended constitution on a page."""
    S.rect(0, 0, 1, 1, "#0b1a29")
    S.rect(0.46, 0.40, 0.99, 0.86, "#16253c")
    S.poly([(0.44, 0.40), (0.725, 0.14), (1.0, 0.40)], "#22364f")
    S.rect(0.44, 0.40, 1.0, 0.46, "#2f4a67")
    for i in range(4):
        u0 = 0.505 + i * 0.115
        S.rect(u0, 0.48, u0 + 0.062, 0.84, "#3a5878")
    S.rect(0.44, 0.84, 1.0, 0.90, "#25384f")
    S.rect(0.42, 0.90, 1.0, 0.97, "#142234")
    S.rect(0.03, 0.12, 0.30, 0.26, "#2f8a4a")
    S.rect(0.03, 0.26, 0.30, 0.40, "#f0c419")
    S.rect(0.03, 0.40, 0.30, 0.54, "#c8342b")
    S.circ(0.165, 0.33, 0.055, "#1c5fa8")
    star(S.d, S.x + 0.165 * S.w, S.y + 0.33 * S.h, S.h * 0.035, "#f0c419")
    S.pline(S.w * 0.03, S.h * 0.10, S.w * 0.03, S.h * 0.92, "#cfdae4", 3)
    S.poly([(0.58, 0.60), (0.88, 0.60), (0.88, 0.96), (0.58, 0.96)], "#e8eef2")
    for i in range(4):
        S.rect(0.615, 0.68 + i * 0.06, 0.845, 0.705 + i * 0.06, "#8fa6bd")


def art_hormuz(S):
    """A tanker in the strait, mines in the water, one going off."""
    S.rect(0, 0, 1, 1, "#0d1a2a")
    S.circ(0.90, 0.16, 0.09, AMBER)
    S.rect(0, 0.46, 1, 1, "#0d2a3c")
    for i in range(4):
        S.wave(0.01, 0.99, 0.50 + i * 0.13, 0.018, "#1d5875", 2)
    # tanker: hull, red boot-topping, deck, white bridge
    S.poly([(0.03, 0.52), (0.60, 0.52), (0.565, 0.76), (0.065, 0.76)], "#232f3f")
    S.poly([(0.048, 0.60), (0.585, 0.60), (0.565, 0.72), (0.065, 0.72)], "#c8342b")
    S.rect(0.06, 0.44, 0.54, 0.53, "#43596f")
    for i in range(5):
        S.rect(0.09 + i * 0.09, 0.40, 0.14 + i * 0.09, 0.45, "#5a748d")
    S.rect(0.54, 0.28, 0.655, 0.53, "#e4ecf3")
    S.rect(0.555, 0.33, 0.640, 0.40, "#2c435d")
    S.rect(0.583, 0.17, 0.612, 0.29, "#e4ecf3")
    mine(S, 0.74, 0.86, S.h * 0.062)
    mine(S, 0.86, 0.66, S.h * 0.062)
    blast(S, 0.315, 0.44, S.h * 0.13)


# --------------------------------------------------------------------------- #
# World map
# --------------------------------------------------------------------------- #
CONTINENTS = [
    [(-168, 66), (-160, 71), (-140, 70), (-125, 70), (-110, 73), (-95, 72),
     (-80, 73), (-62, 66), (-55, 52), (-66, 45), (-70, 42), (-75, 35),
     (-81, 25), (-97, 26), (-97, 18), (-88, 16), (-83, 9), (-79, 8),
     (-84, 10), (-95, 15), (-105, 20), (-114, 28), (-124, 40), (-124, 48),
     (-135, 58), (-150, 60), (-165, 55)],
    [(-45, 60), (-30, 60), (-20, 70), (-30, 82), (-55, 82), (-58, 72)],
    [(-79, 8), (-72, 11), (-62, 11), (-52, 5), (-44, -2), (-35, -6),
     (-38, -13), (-48, -25), (-58, -35), (-62, -40), (-65, -45), (-68, -55),
     (-74, -52), (-73, -42), (-71, -30), (-70, -18), (-76, -14), (-81, -6)],
    [(-17, 15), (-10, 5), (0, 5), (9, 4), (9, -1), (12, -6), (13, -12),
     (15, -22), (18, -35), (25, -34), (32, -29), (35, -24), (40, -16),
     (41, -10), (40, -2), (43, 4), (51, 11), (43, 12), (38, 18), (34, 28),
     (32, 31), (24, 32), (10, 37), (0, 36), (-10, 31), (-17, 21)],
    [(-9, 38), (-9, 43), (-2, 43), (0, 49), (-4, 48), (2, 51), (8, 54),
     (10, 58), (5, 61), (12, 65), (15, 68), (28, 70), (40, 68), (60, 70),
     (75, 73), (90, 75), (105, 77), (120, 73), (140, 72), (160, 70),
     (170, 68), (179, 65), (179, 62), (160, 60), (155, 52), (143, 46),
     (140, 44), (130, 42), (127, 39), (122, 31), (118, 23), (110, 21),
     (108, 17), (105, 10), (100, 3), (98, 8), (97, 16), (93, 20),
     (88, 22), (80, 15), (77, 8), (72, 20), (68, 24), (62, 25), (56, 25),
     (52, 22), (48, 14), (43, 12), (39, 16), (34, 29), (32, 36), (26, 40),
     (23, 37), (15, 42), (12, 45), (3, 43), (-6, 36)],
    [(-6, 50), (-2, 51), (-1, 55), (-3, 58), (-6, 57), (-6, 54)],
    [(130, 31), (136, 35), (141, 40), (145, 44), (142, 44), (138, 37),
     (132, 34)],
    [(95, 5), (110, 1), (125, 0), (140, -2), (141, -9), (128, -8),
     (112, -8), (98, -3)],
    [(114, -22), (122, -18), (130, -12), (137, -12), (142, -11), (146, -19),
     (153, -25), (150, -37), (143, -39), (135, -35), (129, -32), (115, -34),
     (113, -26)],
    [(172, -35), (177, -40), (170, -46), (166, -45)],
    [(44, -13), (50, -16), (48, -25), (44, -20)],
]

PINS = [
    (34.5, 33.0, "1"), (30.5, 50.4, "2"), (121.0, 31.0, "3"),
    (-122.7, 44.9, "4"), (151.2, -33.9, "5"), (-150.0, 0.0, "6"),
    (140.7, -3.7, "7"), (38.7, 9.0, "8"), (57.0, 29.5, "9"),
    (-72.3, 18.5, "10"), (79.0, 21.0, "11"), (45.5, 22.0, "12"),
]


def draw_map(d, box):
    x, y, w, h = box
    d.rectangle([x, y, x + w, y + h], fill="#0a1929", outline=HAIR)
    spread(d, x + 8, y + 5, "WHERE IT HAPPENED", F(SANS_B, 9), CYAN, 2.0)
    mx, my, mw, mh = x + 4, y + 18, w - 8, h - 22

    def pr(lon, lat):
        return (mx + (lon + 180.0) / 360.0 * mw, my + (90.0 - lat) / 180.0 * mh)

    for lat in (-60, -30, 0, 30, 60):
        _, yy = pr(0, lat)
        d.line([(mx, yy), (mx + mw, yy)], fill="#12293d")
    for lon in range(-150, 180, 30):
        xx, _ = pr(lon, 0)
        d.line([(xx, my), (xx, my + mh)], fill="#12293d")
    for poly in CONTINENTS:
        d.polygon([pr(lon, lat) for lon, lat in poly],
                  fill="#1a4460", outline="#2f6d8e")
    for lon, lat, num in PINS:
        px, py = pr(lon, lat)
        r = 6.5
        d.ellipse([px - r, py - r, px + r, py + r], fill=AMBER, outline=BG)
        d.text((px, py - 0.5), num, font=F(SANS_B, 8), fill="#071426", anchor="mm")


# --------------------------------------------------------------------------- #
# Content
# --------------------------------------------------------------------------- #
HEROES = [
    ("MIDDLE EAST  \u00b7  CONFLICT", art_gaza,
     "Gaza force to enter within 60 days",
     "US-backed peacekeeping force, about 500 troops; a US general calls the mission "
     "\u2018incredibly risky\u2019.",
     "Reuters  \u00b7  AP"),
    ("EUROPE  \u00b7  CONFLICT", art_kyiv,
     "Kyiv shopping centre hit, 4 killed",
     "Russian strike wave damages the German embassy; Germany rushes IRIS-T missiles "
     "to Ukraine.",
     "Kyiv Post  \u00b7  Reuters"),
    ("GLOBAL  \u00b7  TECHNOLOGY", art_nvidia,
     "Nvidia chips smuggled to China",
     "CEO Huang grilled by a Senate committee; NSA and Big Tech warn AI threatens "
     "encryption, and crypto falls below $2tn.",
     "Reuters  \u00b7  AP"),
]

MEDIUM = [
    ("NORTH AMERICA  \u00b7  LAW", art_oregon, "Oregon court upholds gun law",
     "Measure 114's magazine limit survives; a stay on the transgender-sports ban is paused.",
     "AP  \u00b7  Reuters"),
    ("AUSTRALIA  \u00b7  CLIMATE", art_sydney, "Sydney's first heatwave of bushfire season",
     "The city swelters as the season opens early.", "ABC  \u00b7  Reuters"),
    ("GLOBAL  \u00b7  CLIMATE", art_elnino, "UN warns of strongest El Ni\u00f1o",
     "A stark 2027 warning; its climate body sets reforms after COP31 collapsed.",
     "UN  \u00b7  AP"),
    ("SOUTHEAST ASIA  \u00b7  UNREST", art_papua, "47 killed in Papua unrest",
     "Thousands flee as violence grips Indonesia's Papua region.", "Reuters  \u00b7  AFP"),
    ("AFRICA  \u00b7  POLITICS", art_ethiopia, "Ethiopia amends its constitution",
     "Parliament's first amendment makes the prime minister a president.",
     "Reuters  \u00b7  AFP"),
    ("MIDDLE EAST  \u00b7  ENERGY", art_hormuz, "Tankers hit mines in Hormuz",
     "Iran says more tankers struck naval mines; oil inches up after a 2% drop.",
     "Reuters  \u00b7  AP"),
]

NUMBERS = [
    ("500", "troops for Gaza"),
    ("4", "killed in Kyiv"),
    ("47", "killed in Papua"),
    ("134", "years for the Paris remains"),
    ("$19.7tn", "billionaire wealth"),
    ("$2tn", "crypto market value"),
]

ALSO = [
    "Rubio tells NATO that Russia is not serious about peace",
    "Israel's coalition talks hinge on two rabbis before Sunday's deadline",
    "Philippine VP Duterte takes the stand at her impeachment trial",
    "Haiti and El Salvador forces secure a base near Port-au-Prince",
    "Cubans scavenge a sunken cargo ship",
    "Paris returns remains of six people from its 1890s 'human zoo', 134 years on",
    "A 4.0 quake shakes Los Angeles days after a 5.0",
    "Mississippi redraws its Supreme Court districts",
    "Newsom names Darrell Steinberg to California's Supreme Court",
    "Trump's DOJ tells the Supreme Court voting is not a constitutional right",
    "Nobel Peace Prize committee head denied a second term",
    "Billionaire wealth hits a record $19.7tn",
    "Indonesia's rupiah falls to a record low, its central bank intervenes",
    "Nepal and India to link digital payments within weeks",
    "Four Bangladeshis executed in Saudi Arabia",
    "Modi hails India's women's reservation bill",
    "Lithuania seeks an EU ban on Russian tourists",
    "Houthi missile fired at Riyadh intercepted",
    "A small plane hits a Texas home, two killed",
    "Bangkok\u2013Beijing rail journey",
    "Seattle students walk out over Initiative 638",
]


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
def masthead(d):
    spread(d, MG, 16, "THE WORLD IN ONE DAY", F(SANS_B, 22), CYAN, 3.4)
    sources = "30 STORIES  \u00b7  9 REGIONS  \u00b7  41 SOURCES"
    s1, f1 = fit1(sources, SANS, 12, 420, "masthead sources")
    d.text((1008, 24), s1, font=f1, fill=MUTED, anchor="rt")
    # the date, measured to sit inside the margins (58px -> 903px wide)
    date, df = fit1("FRIDAY 4 DECEMBER 2026", SERIF_B, 58, 960, "date")
    d.text((MG - 1, 50), date, font=df, fill=TEXT, anchor="lt")
    # two kicker lines; the red date-check pill rides the second one
    pf = F(SANS_B, 10)
    ptxt = "DATE CHECK  4 DEC 2026"
    pw = tw(ptxt, pf) + 24
    d.rounded_rectangle([1008 - pw, 128, 1008, 150], radius=11, fill=RED)
    d.text((1008 - pw / 2, 139), ptxt, font=pf, fill="#ffffff", anchor="mm")
    k1, kf1 = fit1("Gaza force in 60 days  \u00b7  Kyiv centre hit, 4 killed  \u00b7  "
                   "Nvidia chips smuggled to China", SANS, 15, 992, "kicker 1")
    d.text((MG, 116), k1, font=kf1, fill=MUTED, anchor="lt")
    k2, kf2 = fit1("Plus Ethiopia's constitution, Papua's 47 dead, Hormuz mines, "
                   "a record $19.7tn in billionaire wealth.", SANS, 15,
                   1008 - pw - 16 - MG, "kicker 2")
    d.text((MG, 134), k2, font=kf2, fill=MUTED, anchor="lt")


def numbers_band(d, y):
    spread(d, MG, y, "IN NUMBERS", F(SANS_B, 11), CYAN, 2.6)
    tile_w = 162
    gap = (W - 2 * MG - 6 * tile_w) / 5.0
    top, hgt = y + 18, 52
    for i, (num, cap) in enumerate(NUMBERS):
        x = MG + i * (tile_w + gap)
        d.rectangle([x, top, x + tile_w, top + hgt], fill=PANEL, outline=HAIR)
        d.text((x + 10, top + 4), num, font=F(SERIF_B, 28), fill=AMBER, anchor="lt")
        cap_l, cf = fit(cap, SANS, 8, tile_w - 16, 2, "cap " + cap)
        cy = top + 38
        for line in cap_l:
            d.text((x + 10, cy), line, font=cf, fill=MUTED, anchor="lt")
            cy += 9.5


def hero_row(d, y):
    cw, ch, art_h = 324, 216, 104
    for i, (kick, art, head, body, src) in enumerate(HEROES):
        x = MG + i * (cw + 10)
        d.rectangle([x, y, x + cw, y + ch], fill=PANEL, outline=HAIR)
        art(Sc(d, (x, y, cw, art_h)))
        d.line([(x, y + art_h), (x + cw, y + art_h)], fill=HAIR)
        k, kf = fit1(kick, SANS_B, 9, cw - 24, "hero kicker")
        d.text((x + 12, y + art_h + 8), k, font=kf, fill=CYAN, anchor="lt")
        hl, hf = fit(head, SANS_B, 21, cw - 24, 2, "hero head " + head)
        cy = y + art_h + 24
        for line in hl:
            d.text((x + 12, cy), line, font=hf, fill=TEXT, anchor="lt")
            cy += 23
        bl, bf = fit(body, SANS, 10, cw - 24, 2, "hero body " + head)
        cy = y + art_h + 78
        for line in bl:
            d.text((x + 12, cy), line, font=bf, fill=MUTED, anchor="lt")
            cy += 12.5
        d.text((x + 12, y + ch - 16), src, font=F(SANS, 8), fill=DIM, anchor="lt")


def medium_grid(d, y0):
    cw, ch, art_w, art_h = 324, 106, 96, 74
    for i, (kick, art, head, body, src) in enumerate(MEDIUM):
        col, row = i % 3, i // 3
        x = MG + col * (cw + 10)
        y = y0 + row * (ch + 8)
        d.rectangle([x, y, x + cw, y + ch], fill=PANEL, outline=HAIR)
        art(Sc(d, (x + 6, y + 6, art_w, art_h)))
        d.rectangle([x + 6, y + 6, x + 6 + art_w, y + 6 + art_h], outline=HAIR)
        tx = x + art_w + 18
        twid = cw - (art_w + 18) - 10
        k, kf = fit1(kick, SANS_B, 8, twid, "med kicker")
        d.text((tx, y + 10), k, font=kf, fill=CYAN, anchor="lt")
        hl, hf = fit(head, SANS_B, 13, twid, 2, "med head " + head)
        cy = y + 24
        for line in hl:
            d.text((tx, cy), line, font=hf, fill=TEXT, anchor="lt")
            cy += 15
        bl, bf = fit(body, SANS, 8, twid, 3, "med body " + head)
        for line in bl:
            d.text((tx, cy + 1), line, font=bf, fill=MUTED, anchor="lt")
            cy += 10
        d.text((tx, y + ch - 13), src, font=F(SANS, 7), fill=DIM, anchor="lt")


def bottom_band(d, y0):
    draw_map(d, (MG, y0, 470, 210))
    x = 498
    spread(d, x, y0 + 2, "ALSO ON THE DAY", F(SANS_B, 11), CYAN, 2.6)
    cy = y0 + 18
    for i, item in enumerate(ALSO):
        d.text((x, cy), "%02d" % (i + 1), font=F(SANS_B, 9), fill=AMBER, anchor="lt")
        line, lf = fit1(item, SANS, 9, 1008 - (x + 22), "also %02d" % (i + 1))
        d.text((x + 22, cy), line, font=lf, fill=TEXT if i < 6 else MUTED, anchor="lt")
        cy += 9.5


def footer(d):
    d.line([(MG, 922), (W - MG, 922)], fill=HAIR)
    line, lf = fit1("Scenes are drawn, not photographs.  Sources: Reuters, AP, "
                    "Kyiv Post, AFP, ABC, UN.", SANS, 10, 620, "footer left")
    d.text((MG, 932), line, font=lf, fill=MUTED, anchor="lt")
    line2, lf2 = fit1("make.fun  \u00b7  news-image-20261204", SANS, 10, 260,
                      "footer brand")
    d.text((1008, 932), line2, font=lf2, fill=MUTED, anchor="rt")


def main():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    masthead(d)
    numbers_band(d, 158)
    hero_row(d, 236)
    medium_grid(d, 462)
    bottom_band(d, 692)
    footer(d)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "entry.png")
    img.save(out, "PNG", optimize=True)
    size = os.path.getsize(out)
    print("wrote %s  %d bytes  %dx%d" % (out, size, img.width, img.height))
    print("fits adjusted: %d" % len(FITS))
    if size > 1048576:
        print("ERROR: over 1 MiB")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
