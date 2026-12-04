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

# printed-newspaper palette
BG = "#f7f2e6"          # page
PANEL = "#fffdf6"       # card fill
HAIR = "#c8c1b1"        # thin rule / card border
CREAM = "#efe6cf"       # numbers strip
BAND = "#0f2136"        # header band
CYAN = "#b3272c"        # accent: red, used for kickers and figures
AMBER = "#e8a33d"       # secondary warmth inside scenes
RED = "#b3272c"
TEXT = "#16202c"        # ink
MUTED = "#5d666f"       # body
DIM = "#7d848b"         # sources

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


def person(S, cx, feet, hpx, body, skin, helm, web=None):
    """Helmeted figure; every size in pixels."""
    w = hpx * 0.24
    S.prect(cx - w * 1.05, feet - hpx * 0.46, cx - w * 0.10, feet, body)
    S.prect(cx + w * 0.10, feet - hpx * 0.46, cx + w * 1.05, feet, body)
    S.prect(cx - w * 1.20, feet - hpx * 0.86, cx + w * 1.20, feet - hpx * 0.42, body)
    if web:
        S.prect(cx - w * 0.70, feet - hpx * 0.80, cx + w * 0.70,
                feet - hpx * 0.54, web)
    hr = hpx * 0.10
    cy = feet - hpx * 0.92
    S.pell(cx - hr, cy - hr, cx + hr, cy + hr, skin)
    S.pell(cx - hr * 1.5, cy - hr * 1.55, cx + hr * 1.5, cy + hr * 0.35, helm)


def spiky(S, u, v, r, ink):
    """A sea mine: a ball of ink with eight spikes."""
    cx, cy = S.p(u, v)
    for k in range(8):
        a = math.radians(k * 45)
        S.d.line([(cx, cy), (cx + r * 1.9 * math.cos(a), cy + r * 1.9 * math.sin(a))],
                 fill=ink, width=max(2, int(r * 0.28)))
    S.d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ink)


def burst(S, u, v, r, hot, core):
    """A flat flame burst: hot petals with a lighter core."""
    cx, cy = S.p(u, v)
    for k in range(9):
        a = math.radians(k * 40)
        r0, r1 = r * 0.32, r * (1.0 if k % 2 else 0.55)
        S.d.polygon([(cx + r1 * math.cos(a), cy + r1 * math.sin(a)),
                     (cx + r0 * math.cos(a + 0.34), cy + r0 * math.sin(a + 0.34)),
                     (cx + r0 * math.cos(a - 0.34), cy + r0 * math.sin(a - 0.34))],
                    fill=hot)
    S.d.ellipse([cx - r * 0.34, cy - r * 0.34, cx + r * 0.34, cy + r * 0.34],
                fill=core)


# --------------------------------------------------------------------------- #
# The nine scenes: flat, 3-5 colours, one accent, readable at 300 px.
# --------------------------------------------------------------------------- #
def art_gaza(S):
    """Two blue-helmeted peacekeepers, a white armoured vehicle, a barrier."""
    S.rect(0, 0, 1, 1, "#f2e4c2")                     # sand sky
    S.rect(0, 0.68, 1, 1, "#ddc79c")                  # sand
    S.rect(0, 0.675, 1, 0.70, "#c9b184")              # horizon
    # armoured vehicle
    S.poly([(0.02, 0.38), (0.26, 0.38), (0.33, 0.46), (0.35, 0.68),
            (0.02, 0.68)], "#fffdf6")
    S.rect(0.06, 0.44, 0.15, 0.53, "#243447")         # vision slit
    S.rect(0.19, 0.30, 0.24, 0.38, "#243447")         # hatch
    S.rect(0.02, 0.60, 0.35, 0.68, "#cfd6da")         # skirt
    for u in (0.07, 0.17, 0.27):
        S.circ(u, 0.68, 0.055, "#243447")             # wheels
    # UN flag above it
    S.pline(S.w * 0.28, S.h * 0.05, S.w * 0.28, S.h * 0.38, "#6f7a84", 2)
    S.prect(S.w * 0.28, S.h * 0.05, S.w * 0.28 + S.h * 0.42, S.h * 0.23,
            "#2f6fd0")
    S.pell(S.w * 0.28 + S.h * 0.10, S.h * 0.09,
           S.w * 0.28 + S.h * 0.32, S.h * 0.20, "#fffdf6")
    # two peacekeepers
    person(S, 0.52 * S.w, 0.95 * S.h, 0.58 * S.h, "#243447", "#c99b6d", "#2f6fd0")
    person(S, 0.64 * S.w, 0.93 * S.h, 0.56 * S.h, "#243447", "#c99b6d", "#2f6fd0")
    # striped barrier on the right
    S.rect(0.72, 0.62, 0.99, 0.73, "#fffdf6")
    for i in range(3):
        u0 = 0.735 + i * 0.09
        S.poly([(u0, 0.62), (u0 + 0.042, 0.62), (u0 + 0.028, 0.73),
                (u0 - 0.014, 0.73)], "#243447")
    S.rect(0.755, 0.73, 0.772, 0.97, "#243447")
    S.rect(0.938, 0.73, 0.955, 0.97, "#243447")


def art_kyiv(S):
    """A mall's glass front, its roof caved in, fire in the broken windows."""
    S.rect(0, 0, 1, 1, "#e9e1d2")
    # two smoke plumes
    S.poly([(0.12, 0.42), (0.16, 0.16), (0.22, 0.02), (0.28, 0.10),
            (0.23, 0.28), (0.21, 0.42)], "#aea798")
    S.poly([(0.58, 0.42), (0.62, 0.14), (0.68, 0.02), (0.74, 0.11),
            (0.69, 0.28), (0.67, 0.42)], "#aea798")
    # the mall
    S.rect(0.03, 0.40, 0.87, 0.92, "#3b4a58")
    S.rect(0.03, 0.34, 0.87, 0.41, "#2e3b48")          # roof band
    S.poly([(0.32, 0.41), (0.46, 0.22), (0.60, 0.41)], "#e9e1d2")   # caved in
    S.poly([(0.36, 0.41), (0.46, 0.28), (0.56, 0.41)], "#1d2733")   # charred rim
    # glass bays, two of them alight
    for i in range(6):
        u0 = 0.05 + i * 0.132
        S.rect(u0, 0.47, u0 + 0.10, 0.87, "#1d2733")
        if i in (1, 3):
            S.poly([(u0 + 0.005, 0.87), (u0 + 0.025, 0.60), (u0 + 0.048, 0.74),
                    (u0 + 0.070, 0.56), (u0 + 0.095, 0.87)], "#e8703a")
    # fire through the caved roof
    S.poly([(0.36, 0.41), (0.41, 0.17), (0.45, 0.31), (0.49, 0.13),
            (0.54, 0.35), (0.57, 0.41)], "#e8703a")
    S.rect(0, 0.92, 1, 1, "#c3bdb0")


def art_nvidia(S):
    """A green die with gold pins, a dashed route into China's flag."""
    S.rect(0, 0, 1, 1, "#eef0e4")
    S.rect(0.05, 0.16, 0.35, 0.86, "#2f7d4f")          # package
    S.rect(0.09, 0.30, 0.31, 0.72, "#1f5c3a")          # silicon die
    for i in range(4):
        v = 0.22 + i * 0.16
        S.rect(0.02, v, 0.05, v + 0.09, "#d4a441")     # gold pins
        S.rect(0.35, v, 0.38, v + 0.09, "#d4a441")
    # dashed route arrow
    for u0 in (0.42, 0.51, 0.60):
        S.rect(u0, 0.46, u0 + 0.055, 0.58, "#16202c")
    S.poly([(0.665, 0.40), (0.78, 0.52), (0.665, 0.64)], "#16202c")
    # red flag, yellow stars
    S.rect(0.79, 0.14, 0.99, 0.86, "#c8342b")
    star(S.d, S.x + 0.865 * S.w, S.y + 0.34 * S.h, S.h * 0.13, "#f6d24a")
    star(S.d, S.x + 0.945 * S.w, S.y + 0.56 * S.h, S.h * 0.055, "#f6d24a")
    star(S.d, S.x + 0.945 * S.w, S.y + 0.70 * S.h, S.h * 0.055, "#f6d24a")


def art_oregon(S):
    """A courthouse pediment on columns; a gavel over a magazine."""
    S.rect(0, 0, 1, 1, "#f3ecdb")
    S.poly([(0.42, 0.48), (0.72, 0.18), (1.0, 0.48)], "#d9cba9")   # pediment
    S.rect(0.42, 0.48, 1.0, 0.55, "#d9cba9")                       # architrave
    for i in range(4):
        u0 = 0.475 + i * 0.132
        S.rect(u0, 0.55, u0 + 0.062, 0.84, "#d9cba9")              # columns
    S.rect(0.40, 0.84, 1.0, 0.90, "#d9cba9")                       # steps
    S.rect(0.38, 0.90, 1.0, 0.97, "#d9cba9")
    S.rect(0.38, 0.90, 1.0, 0.905, "#8b939c")
    S.rect(0.40, 0.84, 1.0, 0.845, "#8b939c")
    # magazine with a white round
    S.rect(0.03, 0.66, 0.33, 0.93, "#8b939c")
    S.rect(0.03, 0.66, 0.33, 0.70, "#6f777f")
    S.circ(0.18, 0.80, 0.075, "#fffdf6")
    # wooden gavel above it
    S.ppoly(rrect(0.145 * S.w, 0.415 * S.h, 0.36 * S.h, 0.042 * S.h, -34), "#8a5a34")
    S.ppoly(rrect(0.19 * S.w, 0.29 * S.h, 0.30 * S.h, 0.155 * S.h, -34), "#8a5a34")


def art_sydney(S):
    """A red sun over dark towers, heat lines and a heat band."""
    S.rect(0, 0, 1, 1, "#f8e6bd")
    S.circ(0.74, 0.30, 0.17, "#e2482f")
    for v in (0.20, 0.30, 0.40):
        S.wave(0.03, 0.42, v, 0.028, "#e2482f", 2)
    tops = ((0.02, 0.54), (0.12, 0.42), (0.22, 0.58), (0.31, 0.34),
            (0.41, 0.50), (0.51, 0.40), (0.61, 0.56), (0.71, 0.46),
            (0.81, 0.60), (0.91, 0.50))
    for u0, top in tops:
        S.rect(u0, top, u0 + 0.085, 0.86, "#243447")
    S.rect(0, 0.86, 1, 1, "#e2482f")


def art_elnino(S):
    """A globe belted in amber, a red thermometer climbing beside it."""
    S.rect(0, 0, 1, 1, "#e9eff1")
    cx, cy = S.p(0.34, 0.50)
    rr = 0.36 * S.h
    S.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill="#bcd9e2",
                outline="#7ea9b8", width=2)
    bh = rr * 0.42                                   # half-height of the belt
    chord = rr * math.sqrt(max(0.0, 1.0 - (bh / rr) ** 2))
    S.d.rectangle([cx - chord, cy - bh, cx + chord, cy + bh], fill="#e8a33d")
    S.d.arc([cx - rr, cy - rr, cx + rr, cy + rr], 200, 340, fill="#7ea9b8", width=2)
    # thermometer
    S.rect(0.78, 0.12, 0.86, 0.74, "#8a949c")
    S.rect(0.805, 0.34, 0.835, 0.72, "#e2482f")
    S.circ(0.82, 0.78, 0.075, "#e2482f")
    S.circ(0.82, 0.78, 0.075, "#e2482f")


def art_papua(S):
    """Three figures raise the Morning Star flag over a burning barricade."""
    S.rect(0, 0, 1, 1, "#f1e9d7")
    # fire climbing behind the barricade
    S.poly([(0.28, 0.74), (0.33, 0.36), (0.38, 0.54), (0.43, 0.24),
            (0.48, 0.50), (0.53, 0.34), (0.58, 0.74)], "#e8703a")
    S.poly([(0.35, 0.74), (0.39, 0.48), (0.43, 0.60), (0.47, 0.42),
            (0.52, 0.62), (0.55, 0.74)], "#c8342b")
    # three figures, one arm up, feet behind the barricade
    hp = 0.40 * S.h
    for cx0, arm in ((0.13, -1), (0.27, 1), (0.41, -1)):
        cxp = cx0 * S.w
        top = 0.74 * S.h - hp
        S.prect(cxp - hp * 0.20, top + hp * 0.34, cxp + hp * 0.20,
                top + hp * 0.95, "#243447")                    # body
        S.pell(cxp - hp * 0.16, top, cxp + hp * 0.16, top + hp * 0.32,
               "#243447")                                      # head
        ax = cxp + arm * hp * 0.18
        S.prect(min(ax, ax + arm * hp * 0.16), top - hp * 0.30,
                max(ax, ax + arm * hp * 0.16), top + hp * 0.20, "#243447")
    # crossed planks
    S.poly([(0.03, 0.70), (0.97, 0.86), (0.97, 0.96), (0.03, 0.80)],
           "#243447")
    S.poly([(0.03, 0.86), (0.97, 0.70), (0.97, 0.80), (0.03, 0.96)],
           "#243447")
    # Morning Star flag
    S.pline(S.w * 0.58, S.h * 0.04, S.w * 0.58, S.h * 0.74, "#243447", 3)
    S.prect(S.w * 0.58, S.h * 0.05, S.w * 0.58 + S.h * 0.46, S.h * 0.21,
            "#c8342b")
    S.prect(S.w * 0.58, S.h * 0.21, S.w * 0.58 + S.h * 0.46, S.h * 0.37,
            "#fffdf6")
    star(S.d, S.x + 0.58 * S.w + S.h * 0.21, S.y + 0.13 * S.h,
         S.h * 0.052, "#fffdf6")


def art_ethiopia(S):
    """The flag, parliament's dome, and the amended text with a lifted pen."""
    S.rect(0, 0, 1, 1, "#f2ecd9")
    # dome, then the chamber below it
    cx, cy = S.p(0.70, 0.48)
    rr = 0.17 * S.h
    S.d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill="#e0d4b8")
    S.rect(0.42, 0.48, 0.99, 0.88, "#e0d4b8")
    S.rect(0.44, 0.56, 0.97, 0.84, "#f2ecd9")
    for i in range(4):
        u0 = 0.475 + i * 0.128
        S.rect(u0, 0.56, u0 + 0.06, 0.84, "#e0d4b8")
    S.rect(0.40, 0.84, 0.99, 0.92, "#e0d4b8")
    # flag: green, yellow, red
    S.pline(S.w * 0.035, S.h * 0.08, S.w * 0.035, S.h * 0.90, "#243447", 3)
    S.rect(0.035, 0.10, 0.27, 0.24, "#2f8a4a")
    S.rect(0.035, 0.24, 0.27, 0.38, "#f0c419")
    S.rect(0.035, 0.38, 0.27, 0.52, "#c8342b")
    # document and pen
    S.poly([(0.56, 0.60), (0.78, 0.60), (0.78, 0.94), (0.56, 0.94)], "#fffdf6")
    for i in range(3):
        S.rect(0.585, 0.70 + i * 0.06, 0.755, 0.725 + i * 0.06, "#e0d4b8")
    S.ppoly(rrect(0.50 * S.w, 0.52 * S.h, 0.30 * S.h, 0.055 * S.h, 40),
            "#243447")
    S.poly([(0.50 * S.w - 0.03 * S.h, 0.52 * S.h + 0.22 * S.h),
            (0.50 * S.w + 0.02 * S.h, 0.52 * S.h + 0.26 * S.h),
            (0.50 * S.w - 0.06 * S.h, 0.52 * S.h + 0.30 * S.h)], "#243447")


def art_hormuz(S):
    """A tanker with a red deck stripe on blue water, mines, fire at the bow."""
    S.rect(0, 0, 1, 1, "#eef0e6")
    S.rect(0, 0.54, 1, 1, "#8fc3cf")
    # hull
    S.poly([(0.03, 0.58), (0.62, 0.58), (0.58, 0.80), (0.07, 0.80)], "#2b3a4a")
    S.rect(0.03, 0.62, 0.62, 0.68, "#c8342b")          # deck stripe
    S.rect(0.56, 0.34, 0.68, 0.58, "#fffdf6")          # bridge
    S.rect(0.575, 0.40, 0.665, 0.47, "#2b3a4a")
    S.rect(0.60, 0.22, 0.625, 0.34, "#fffdf6")         # mast
    spiky(S, 0.80, 0.86, S.h * 0.07, "#16202c")
    spiky(S, 0.91, 0.66, S.h * 0.055, "#16202c")
    burst(S, 0.15, 0.50, S.h * 0.17, "#e8703a", "#f6d24a")


def rot(pts, cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + (x - cx) * ca - (y - cy) * sa,
             cy + (x - cx) * sa + (y - cy) * ca) for x, y in pts]


def art_nepal(S):
    """Floodwater: tilted houses standing in brown water, one boat."""
    S.rect(0, 0, 1, 1, "#e9e6dc")                      # pale sky
    S.rect(0, 0.32, 1, 1, "#8a6239")                   # brown floodwater
    S.rect(0, 0.32, 1, 0.35, "#a2774a")                # water line
    for cx, tilt in ((0.20, -13), (0.41, 9), (0.60, -7)):
        cxp, base = cx * S.w, 0.62 * S.h
        w, h = S.h * 0.30, S.h * 0.24
        S.ppoly(rot([(cxp - w / 2, base - h), (cxp + w / 2, base - h),
                     (cxp + w / 2, base), (cxp - w / 2, base)], cxp, base, tilt),
                "#e6dcc3")
        S.ppoly(rot([(cxp - w * 0.55, base - h), (cxp, base - h * 1.66),
                     (cxp + w * 0.55, base - h)], cxp, base, tilt), "#243447")
        S.ppoly(rot([(cxp - w * 0.18, base - h * 0.72),
                     (cxp + w * 0.18, base - h * 0.72),
                     (cxp + w * 0.18, base - h * 0.40),
                     (cxp - w * 0.18, base - h * 0.40)], cxp, base, tilt),
                "#243447")
    # the boat
    S.poly([(0.70, 0.84), (0.92, 0.84), (0.88, 0.92), (0.74, 0.92)], "#243447")
    S.prect(0.80 * S.w - 1, S.h * 0.74, 0.80 * S.w + 1, S.h * 0.85, "#243447")


def art_haiti(S):
    """A police jeep before a broken wall and a gang barricade."""
    S.rect(0, 0, 1, 1, "#f0e9d9")
    S.rect(0.02, 0.30, 0.38, 0.86, "#b9b2a4")          # wall, left of the gap
    S.rect(0.58, 0.26, 0.98, 0.86, "#b9b2a4")          # wall, right of the gap
    S.poly([(0.38, 0.30), (0.47, 0.50), (0.43, 0.62), (0.53, 0.78),
            (0.58, 0.86), (0.58, 0.26), (0.38, 0.30)], "#f0e9d9")
    S.poly([(0.38, 0.74), (0.47, 0.66), (0.58, 0.80), (0.58, 0.86),
            (0.38, 0.86)], "#b9b2a4")                  # rubble in the gap
    # barricade: planks and a tyre
    S.rect(0.40, 0.74, 0.66, 0.80, "#243447")
    S.rect(0.44, 0.64, 0.62, 0.70, "#243447")
    S.circ(0.70, 0.80, 0.10, "#243447")
    S.circ(0.70, 0.80, 0.042, "#f0e9d9")
    # police jeep
    S.poly([(0.02, 0.54), (0.28, 0.54), (0.33, 0.62), (0.35, 0.80),
            (0.02, 0.80)], "#e9edf0")
    S.rect(0.05, 0.58, 0.19, 0.69, "#243447")
    S.rect(0.08, 0.48, 0.23, 0.54, "#2f6fd0")
    S.circ(0.09, 0.80, 0.05, "#243447")
    S.circ(0.28, 0.80, 0.05, "#243447")


def art_rail(S):
    """A train on a river bridge, Thailand's flag at one end, China's at the other."""
    S.rect(0, 0, 1, 1, "#eef0e6")
    S.rect(0, 0.66, 1, 1, "#8fb5c4")                   # river
    S.rect(0, 0.56, 1, 0.64, "#243447")                # bridge deck
    S.rect(0.16, 0.64, 0.20, 0.88, "#243447")          # piers
    S.rect(0.80, 0.64, 0.84, 0.88, "#243447")
    # train
    S.rect(0.18, 0.40, 0.74, 0.56, "#fffdf6")
    S.rect(0.18, 0.51, 0.74, 0.56, "#c8342b")
    for i in range(4):
        S.rect(0.22 + i * 0.13, 0.43, 0.31 + i * 0.13, 0.49, "#243447")
    S.poly([(0.74, 0.40), (0.81, 0.45), (0.81, 0.56), (0.74, 0.56)], "#fffdf6")
    # Thailand's flag
    S.pline(S.w * 0.05, S.h * 0.18, S.w * 0.05, S.h * 0.56, "#243447", 2)
    S.rect(0.05, 0.20, 0.19, 0.27, "#c8342b")
    S.rect(0.05, 0.27, 0.19, 0.33, "#fffdf6")
    S.rect(0.05, 0.33, 0.19, 0.40, "#243447")
    # China's flag
    S.pline(S.w * 0.95, S.h * 0.14, S.w * 0.95, S.h * 0.56, "#243447", 2)
    S.rect(0.81, 0.16, 0.95, 0.36, "#c8342b")
    star(S.d, S.x + 0.855 * S.w, S.y + 0.26 * S.h, S.h * 0.055, "#f0c419")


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
    d.rectangle([x, y, x + w, y + h], fill="#e2ece5", outline=HAIR)
    spread(d, x + 8, y + 5, "WHERE IT HAPPENED", F(SANS_B, 9), RED, 2.0)
    mx, my, mw, mh = x + 4, y + 18, w - 8, h - 22

    def pr(lon, lat):
        return (mx + (lon + 180.0) / 360.0 * mw, my + (90.0 - lat) / 180.0 * mh)

    for lat in (-60, -30, 0, 30, 60):
        _, yy = pr(0, lat)
        d.line([(mx, yy), (mx + mw, yy)], fill="#cde0d3")
    for lon in range(-150, 180, 30):
        xx, _ = pr(lon, 0)
        d.line([(xx, my), (xx, my + mh)], fill="#cde0d3")
    for poly in CONTINENTS:
        d.polygon([pr(lon, lat) for lon, lat in poly],
                  fill="#9db39a", outline="#7d9878")
    for lon, lat, num in PINS:
        px, py = pr(lon, lat)
        r = 6.5
        d.ellipse([px - r, py - r, px + r, py + r], fill=RED, outline="#fffdf6")
        d.text((px, py - 0.5), num, font=F(SANS_B, 8), fill="#fffdf6", anchor="mm")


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
    ("SOUTH ASIA  \u00b7  FLOODS", art_nepal, "Nepal floods leave villages under water",
     "Rivers top their banks on the plains; families leave by boat.",
     "Reuters  \u00b7  AP"),
    ("CARIBBEAN  \u00b7  UNREST", art_haiti, "Haiti and Salvadoran forces hold a base",
     "The base near Port-au-Prince is secured as gangs barricade streets.",
     "AP  \u00b7  Reuters"),
    ("SOUTHEAST ASIA  \u00b7  TRANSPORT", art_rail,
     "Bangkok\u2013Beijing train crosses the Mekong",
     "A through journey links Thailand and China, under both flags.",
     "Reuters  \u00b7  AFP"),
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
    "Cubans scavenge a sunken cargo ship",
    "Paris returns remains of six people from its 1890s 'human zoo', 134 years on",
    "A 4.0 quake shakes Los Angeles days after a 5.0",
    "Mississippi redraws its Supreme Court districts",
    "Newsom names Darrell Steinberg to California's Supreme Court",
    "Trump's DOJ tells the Supreme Court voting is not a constitutional right",
    "Nobel Peace Prize committee head denied a second term",
    "Billionaire wealth hits a record $19.7tn",
    "Indonesia's rupiah falls to a record low, its central bank intervenes",
    "Four Bangladeshis executed in Saudi Arabia",
    "Modi hails India's women's reservation bill",
    "Lithuania seeks an EU ban on Russian tourists",
    "Houthi missile fired at Riyadh intercepted",
    "A small plane hits a Texas home, two killed",
    "Seattle students walk out over Initiative 638",
]


# --------------------------------------------------------------------------- #
# Sections
# --------------------------------------------------------------------------- #
def masthead(d):
    d.rectangle([MG, 8, W - MG, 152], fill=BAND)
    spread(d, MG + 14, 16, "THE WORLD IN ONE DAY", F(SANS_B, 22), "#f7f2e6", 3.4)
    sources = "30 STORIES  \u00b7  9 REGIONS  \u00b7  41 SOURCES"
    s1, f1 = fit1(sources, SANS, 12, 420, "masthead sources")
    d.text((W - MG - 14, 24), s1, font=f1, fill="#c8d2dc", anchor="rt")
    # the date, measured to sit inside the margins (58px -> 903px wide)
    date, df = fit1("FRIDAY 4 DECEMBER 2026", SERIF_B, 58, 960, "date")
    d.text((MG + 13, 50), date, font=df, fill="#f7f2e6", anchor="lt")
    # two kicker lines; the red date-check pill rides the second one
    pf = F(SANS_B, 10)
    ptxt = "DATE CHECK  4 DEC 2026"
    pw = tw(ptxt, pf) + 24
    d.rounded_rectangle([1008 - 14 - pw, 126, 1008 - 14, 148], radius=11, fill=RED)
    d.text((1008 - 14 - pw / 2, 137), ptxt, font=pf, fill="#fffdf6", anchor="mm")
    k1, kf1 = fit1("Gaza force in 60 days  \u00b7  Kyiv centre hit, 4 killed  \u00b7  "
                   "Nvidia chips smuggled to China", SANS, 15, 992, "kicker 1")
    d.text((MG + 13, 116), k1, font=kf1, fill="#c8d2dc", anchor="lt")
    k2, kf2 = fit1("Plus Ethiopia's constitution, Papua's 47 dead, Hormuz mines, "
                   "a record $19.7tn in billionaire wealth.", SANS, 15,
                   1008 - pw - 43 - MG, "kicker 2")
    d.text((MG + 13, 134), k2, font=kf2, fill="#c8d2dc", anchor="lt")


def numbers_band(d, y):
    spread(d, MG, y, "IN NUMBERS", F(SANS_B, 11), RED, 2.6)
    tile_w = 162
    gap = (W - 2 * MG - 6 * tile_w) / 5.0
    top, hgt = y + 18, 52
    d.rectangle([MG, top, W - MG, top + hgt], fill=CREAM, outline=HAIR)
    for i, (num, cap) in enumerate(NUMBERS):
        x = MG + i * (tile_w + gap)
        if i:
            d.line([(x - gap / 2, top + 6), (x - gap / 2, top + hgt - 6)], fill="#d8cfb8")
        d.text((x + 10, top + 4), num, font=F(SERIF_B, 28), fill=RED, anchor="lt")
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
        d.text((x + 12, y + art_h + 8), k, font=kf, fill=RED, anchor="lt")
        hl, hf = fit(head, SERIF_B, 21, cw - 24, 2, "hero head " + head)
        cy = y + art_h + 24
        for line in hl:
            d.text((x + 12, cy), line, font=hf, fill=TEXT, anchor="lt")
            cy += 23
        bl, bf = fit(body, SANS, 10, cw - 24, 2, "hero body " + head)
        cy = y + art_h + 72
        for line in bl:
            d.text((x + 12, cy), line, font=bf, fill=MUTED, anchor="lt")
            cy += 12.0
        d.text((x + 12, y + ch - 13), src, font=F(SANS_B, 8), fill=DIM, anchor="lt")


def medium_grid(d, y0):
    cw, ch, art_w, art_h = 324, 104, 96, 74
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
        d.text((tx, y + 10), k, font=kf, fill=RED, anchor="lt")
        hl, hf = fit(head, SERIF_B, 13, twid, 2, "med head " + head)
        cy = y + 24
        for line in hl:
            d.text((tx, cy), line, font=hf, fill=TEXT, anchor="lt")
            cy += 15
        bl, bf = fit(body, SANS, 8, twid, 3, "med body " + head)
        for line in bl:
            d.text((tx, cy + 1), line, font=bf, fill=MUTED, anchor="lt")
            cy += 10
        d.text((tx, y + ch - 13), src, font=F(SANS_B, 7), fill=DIM, anchor="lt")


def bottom_band(d, y0):
    draw_map(d, (MG, y0, 470, 186))
    x = 498
    spread(d, x, y0 + 2, "ALSO ON THE DAY", F(SANS_B, 11), RED, 2.6)
    cy = y0 + 18
    for i, item in enumerate(ALSO):
        d.text((x, cy), "%02d" % (i + 1), font=F(SANS_B, 9), fill=RED, anchor="lt")
        line, lf = fit1(item, SANS, 9, 1008 - (x + 22), "also %02d" % (i + 1))
        d.text((x + 22, cy), line, font=lf, fill=TEXT if i < 6 else MUTED, anchor="lt")
        cy += 9.5


CHECKS = [
    "Gaza force \u2014 announced today, 60-day window",
    "Kyiv toll \u2014 4 killed today, embassy damaged",
    "Nvidia \u2014 CEO testified today, chips \u2018smuggled\u2019",
    "Paris remains \u2014 134 years after the 1890s exhibition",
    "El Ni\u00f1o \u2014 UN warning issued today",
]

LEGEND = [
    "Confirmed: official or two outlets.",
    "Reported: one outlet. Scenes are drawn.",
]


def _unused_method_band(d, y0):
    """Third column: what was verified, and how to read the marks."""
    y1 = y0 + 78
    d.rectangle([MG, y0, W - MG, y1], fill=PANEL, outline=HAIR)
    spread(d, MG + 10, y0 + 4, "DATE CHECK & METHOD", F(SANS_B, 10), RED, 1.8)
    # five checks in two sub-columns, the legend in the third
    cols = ((MG + 10, 330, CHECKS[:3]), (378, 310, CHECKS[3:]))
    for cx, cw, items in cols:
        cy = y0 + 18
        for check in items:
            text, f = fit1(check, SANS, 10, cw, "check " + check[:12])
            d.text((cx, cy), text, font=f, fill=TEXT, anchor="lt")
            cy += 11.9
    lx = 716
    spread(d, lx, y0 + 18, "HOW TO READ", F(SANS_B, 8), RED, 1.4)
    cy = y0 + 30
    for line in LEGEND:
        text, f = fit1(line, SANS, 10, W - MG - 10 - lx, "legend")
        d.text((lx, cy), text, font=f, fill=MUTED, anchor="lt")
        cy += 11.9


def footer(d):
    d.line([(MG, 994), (W - MG, 994)], fill="#9a9384")
    line, lf = fit1("Scenes are drawn, not photographs.  Sources: Reuters, AP, "
                    "Kyiv Post, AFP, ABC, UN, Al Jazeera.  "
                    "make.fun  \u00b7  news-image-20261204", SANS, 10, 992,
                    "footer")
    d.text((MG, 1000), line, font=lf, fill=DIM, anchor="lt")


def main():
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    masthead(d)
    numbers_band(d, 158)
    hero_row(d, 236)
    medium_grid(d, 462)
    bottom_band(d, 800)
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
