#!/usr/bin/env python3
"""Cutest Dog Picture Showdown -- entry picture generator.

Draws one AI-generated picture of a golden retriever puppy in a sunny
garden, entirely in code, and writes it to /output/entry.png.

The picture is a small story: a golden puppy sits in the grass on a bright
morning, head tilted just a little, big sparkly eyes looking up at a
butterfly fluttering past, tongue out in a happy pant. Its red ball lies
forgotten in the grass beside it, and little wildflowers dot the lawn.

Everything here is pure Python standard library. The grader sandbox is a
python:3.13-slim image, so no Pillow or numpy is available; this file ships
its own tiny scanline rasterizer (filled ellipses, smooth blob polygons,
thick polylines, soft alpha blends) and its own PNG encoder (zlib +
struct). The picture is drawn at 2x supersampling and averaged down to
1024x1024 for smooth edges.

Deterministic: no randomness, no clock, no network, no files read. Two runs
produce byte-identical output.
"""

import math
import os
import struct
import sys
import zlib

# ---------------------------------------------------------------------------
# Picture geometry
# ---------------------------------------------------------------------------

OUT_W = 1024
OUT_H = 1024
SS = 2                       # supersampling factor
W = OUT_W * SS               # working canvas width
H = OUT_H * SS               # working canvas height

# ---------------------------------------------------------------------------
# Palette -- sunny garden, warm golds, soft sky
# ---------------------------------------------------------------------------

SKY_TOP = (178, 216, 244)       # sky, top of frame
SKY_BOT = (255, 240, 214)       # sky, near the horizon
SUN_GLOW = (255, 250, 214)      # sunlight wash
CLOUD = (255, 255, 255)         # clouds
GRASS_TOP = (158, 205, 122)     # lawn, far edge
GRASS_BOT = (108, 172, 92)      # lawn, near edge
GRASS_DARK = (84, 148, 74)      # grass blades / shadow
FUR = (233, 179, 108)           # golden fur
FUR_DARK = (198, 141, 68)       # floppy ears, shading
FUR_LIGHT = (250, 222, 170)     # cream muzzle, chest, forehead
FUR_PALE = (255, 238, 205)      # palest fur, inner ear
EAR_INNER = (232, 178, 128)     # inner ear
EYE_BROWN = (94, 58, 30)        # eye outline / dark brown
EYE_IRIS = (146, 92, 42)        # iris
NOSE = (62, 42, 32)             # nose, mouth lines
TONGUE = (240, 138, 158)        # tongue
TONGUE_DARK = (214, 104, 126)   # tongue groove
BLUSH = (246, 160, 160)         # cheek blush
COLLAR = (206, 62, 54)          # red collar
COLLAR_DARK = (168, 44, 40)     # collar shading
TAG = (242, 196, 84)            # gold tag
TAG_DARK = (198, 148, 52)
BALL = (226, 72, 58)            # red ball
BALL_DARK = (188, 48, 42)
BALL_LIGHT = (245, 120, 100)
BUTTERFLY = (250, 168, 62)      # butterfly wings
BUTTERFLY_DARK = (214, 120, 40)
INK = (74, 52, 32)              # outlines, antennae
WHITE = (255, 255, 255)
FLOWER_WHITE = (255, 255, 250)
FLOWER_YELLOW = (252, 214, 90)
FLOWER_PINK = (248, 170, 200)
SHADOW = (70, 110, 60)          # lawn shadow under the puppy


def mix(a, b, t):
    """Blend colour a towards colour b by t (0..1); returns an RGB tuple."""
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


# ---------------------------------------------------------------------------
# Canvas: a list of bytearray rows, RGB. All drawing is in logical
# 1024x1024 coordinates and scaled by SS inside the primitives.
# ---------------------------------------------------------------------------

class Canvas:
    def __init__(self):
        self.w = W
        self.h = H
        self.rows = [bytearray(W * 3) for _ in range(H)]

    def _sx(self, x):
        return int(round(x * SS))

    def _sy(self, y):
        return int(round(y * SS))

    def span(self, y, x0, x1, colour):
        """Fill one horizontal run [x0, x1) on scaled row y (raw pixels)."""
        if y < 0 or y >= self.h:
            return
        x0 = clamp(x0, 0, self.w)
        x1 = clamp(x1, 0, self.w)
        if x1 <= x0:
            return
        row = self.rows[y]
        r, g, b = colour
        row[x0 * 3:x1 * 3] = bytes((r, g, b)) * (x1 - x0)

    def span_alpha(self, y, x0, x1, colour, alpha):
        """Fill a run, blending with what is already there."""
        if y < 0 or y >= self.h or alpha <= 0:
            return
        x0 = clamp(x0, 0, self.w)
        x1 = clamp(x1, 0, self.w)
        if x1 <= x0:
            return
        row = self.rows[y]
        r, g, b = colour
        for x in range(x0, x1):
            i = x * 3
            row[i] = int(round(row[i] + (r - row[i]) * alpha))
            row[i + 1] = int(round(row[i + 1] + (g - row[i + 1]) * alpha))
            row[i + 2] = int(round(row[i + 2] + (b - row[i + 2]) * alpha))

    def vgrad(self, y0, y1, top, bottom):
        """Vertical gradient fill of logical rows y0..y1 (exclusive of y1)."""
        for y in range(max(0, self._sy(y0)), min(self.h, self._sy(y1))):
            t = (y - self._sy(y0)) / max(1, (self._sy(y1) - self._sy(y0) - 1))
            self.span(y, 0, self.w, mix(top, bottom, t))

    def rect(self, x0, y0, x1, y1, colour):
        for y in range(max(0, self._sy(y0)), min(self.h, self._sy(y1))):
            self.span(y, self._sx(x0), self._sx(x1), colour)

    def ellipse(self, cx, cy, rx, ry, colour):
        """Filled ellipse, scanline by scanline (logical coords)."""
        if rx <= 0 or ry <= 0:
            return
        cx, cy, rx, ry = self._sx(cx), self._sy(cy), self._sx(rx), self._sy(ry)
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self.span(y, int(cx - dx), int(cx + dx) + 1, colour)

    def ellipse_alpha(self, cx, cy, rx, ry, colour, alpha):
        if rx <= 0 or ry <= 0:
            return
        cx, cy, rx, ry = self._sx(cx), self._sy(cy), self._sx(rx), self._sy(ry)
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            dx = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
            self.span_alpha(y, int(cx - dx), int(cx + dx) + 1, colour, alpha)

    def disc(self, cx, cy, r, colour):
        self.ellipse(cx, cy, r, r, colour)

    def disc_alpha(self, cx, cy, r, colour, alpha):
        self.ellipse_alpha(cx, cy, r, r, colour, alpha)

    # -- polygons -------------------------------------------------------
    def polygon(self, points, colour):
        """Filled polygon from logical (x, y) points, scanline fill."""
        pts = [(self._sx(x), self._sy(y)) for x, y in points]
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y_min, y_max = max(0, min(ys)), min(self.h - 1, max(ys))
        n = len(pts)
        for y in range(y_min, y_max + 1):
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if y0 == y1:
                    continue
                if (y0 <= y < y1) or (y1 <= y < y0):
                    xs.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            if len(xs) < 2:
                continue
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(y, int(xs[k]), int(xs[k + 1]) + 1, colour)

    def blob(self, points, colour, steps=14):
        """Filled smooth closed blob through the given control points.

        Catmull-Rom spline sampling, then a polygon fill.
        """
        pts = list(points)
        n = len(pts)
        if n < 3:
            return
        curve = []
        for i in range(n):
            p0 = pts[(i - 1) % n]
            p1 = pts[i]
            p2 = pts[(i + 1) % n]
            p3 = pts[(i + 2) % n]
            for s in range(steps):
                t = s / steps
                t2, t3 = t * t, t * t * t
                x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                           + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2
                           + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
                y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                           + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2
                           + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
                curve.append((x, y))
        self.polygon(curve, colour)

    # -- lines ----------------------------------------------------------
    def thick_line(self, x0, y0, x1, y1, width, colour):
        """A line with round caps, drawn as a chain of discs."""
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * SS) + 2
        for i in range(steps + 1):
            t = i / steps
            self.disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                      width / 2.0, colour)

    def polyline(self, points, width, colour):
        for a, b in zip(points, points[1:]):
            self.thick_line(a[0], a[1], b[0], b[1], width, colour)


# ---------------------------------------------------------------------------
# Scene pieces
# ---------------------------------------------------------------------------

def draw_sky(c):
    c.vgrad(0, 890, SKY_TOP, SKY_BOT)
    # soft sunlight wash tucked into the top-left corner
    c.ellipse_alpha(60, 40, 150, 100, SUN_GLOW, 0.4)
    # clouds: clusters of soft white ellipses
    for cx, cy, s in ((150, 210, 1.0), (830, 130, 0.85), (700, 300, 0.6),
                      (300, 120, 0.55)):
        c.ellipse_alpha(cx, cy, 90 * s, 30 * s, CLOUD, 0.9)
        c.ellipse_alpha(cx - 55 * s, cy + 12 * s, 60 * s, 24 * s, CLOUD, 0.9)
        c.ellipse_alpha(cx + 60 * s, cy + 12 * s, 64 * s, 24 * s, CLOUD, 0.9)


def draw_butterfly(c):
    # fluttering past, top right -- the puppy is watching it
    bx, by = 838, 238
    # far wings (darker), then near wings
    c.blob([(bx - 52, by - 34), (bx - 22, by - 52), (bx - 6, by - 18),
            (bx - 14, by + 6), (bx - 44, by - 2)], BUTTERFLY_DARK)
    c.blob([(bx + 52, by - 34), (bx + 22, by - 52), (bx + 6, by - 18),
            (bx + 14, by + 6), (bx + 44, by - 2)], BUTTERFLY_DARK)
    c.blob([(bx - 46, by - 26), (bx - 20, by - 44), (bx - 8, by - 14),
            (bx - 14, by + 2), (bx - 38, by - 2)], BUTTERFLY)
    c.blob([(bx + 46, by - 26), (bx + 20, by - 44), (bx + 8, by - 14),
            (bx + 14, by + 2), (bx + 38, by - 2)], BUTTERFLY)
    # lower wings
    c.blob([(bx - 40, by + 6), (bx - 12, by + 4), (bx - 10, by + 30),
            (bx - 30, by + 38), (bx - 44, by + 22)], BUTTERFLY)
    c.blob([(bx + 40, by + 6), (bx + 12, by + 4), (bx + 10, by + 30),
            (bx + 30, by + 38), (bx + 44, by + 22)], BUTTERFLY)
    # body + antennae
    c.ellipse(bx, by + 2, 6, 20, INK)
    c.thick_line(bx - 3, by - 16, bx - 14, by - 38, 2.5, INK)
    c.thick_line(bx + 3, by - 16, bx + 14, by - 38, 2.5, INK)
    c.disc(bx - 14, by - 38, 3, INK)
    c.disc(bx + 14, by - 38, 3, INK)


def draw_grass(c):
    c.vgrad(880, 1024, GRASS_TOP, GRASS_BOT)
    # horizon soft edge
    c.ellipse_alpha(512, 884, 560, 14, GRASS_TOP, 0.5)
    # lawn shadow under the puppy
    c.ellipse_alpha(512, 1002, 310, 30, SHADOW, 0.35)
    # grass blades, scattered
    for x, y, h in ((120, 930, 22), (210, 985, 18), (300, 905, 20),
                    (700, 910, 22), (790, 985, 18), (880, 920, 20),
                    (950, 990, 16), (60, 1000, 18), (420, 1005, 16),
                    (640, 1010, 16)):
        c.polygon([(x - 4, y), (x, y - h), (x + 4, y)], GRASS_DARK)


def draw_flower(c, x, y, petal, centre, s=1.0):
    for k in range(5):
        ang = k * 2 * math.pi / 5 - math.pi / 2
        px = x + 11 * s * math.cos(ang)
        py = y + 11 * s * math.sin(ang)
        c.disc(px, py, 7 * s, petal)
    c.disc(x, y, 6 * s, centre)


def draw_flowers(c):
    draw_flower(c, 130, 958, FLOWER_WHITE, FLOWER_YELLOW, 0.9)
    draw_flower(c, 905, 948, FLOWER_PINK, FLOWER_YELLOW, 1.0)
    draw_flower(c, 962, 995, FLOWER_WHITE, FLOWER_YELLOW, 0.8)
    draw_flower(c, 78, 1002, FLOWER_PINK, FLOWER_YELLOW, 0.85)
    draw_flower(c, 255, 1000, FLOWER_WHITE, FLOWER_YELLOW, 0.75)


def draw_ball(c):
    # the puppy's forgotten red ball, bottom left in the grass
    bx, by, r = 178, 928, 54
    c.disc(bx, by, r + 4, BALL_DARK)
    c.disc(bx, by, r, BALL)
    c.ellipse(bx - 16, by - 18, 20, 12, BALL_LIGHT)
    # white band around the middle
    c.ellipse(bx, by + 2, r - 2, 10, WHITE)
    # re-cover the band's ends so it reads as a painted stripe
    c.polygon([(bx - r, by - 12), (bx - r + 14, by - 12),
               (bx - r + 14, by + 16), (bx - r, by + 16)], BALL)
    c.polygon([(bx + r - 14, by - 12), (bx + r, by - 12),
               (bx + r, by + 16), (bx + r - 14, by + 16)], BALL)


def draw_ears(c):
    # floppy ears drooping down BESIDE the head, not hidden behind it
    c.blob([(300, 300), (252, 380), (250, 510), (282, 610), (340, 624),
            (380, 560), (388, 450), (378, 350), (342, 296)], FUR_DARK)
    c.blob([(312, 332), (282, 400), (284, 500), (306, 568), (344, 568),
            (362, 470), (358, 380)], EAR_INNER)
    # right ear, a touch higher -- the little head tilt
    c.blob([(724, 286), (772, 366), (774, 496), (742, 596), (684, 610),
            (644, 546), (636, 436), (646, 336), (682, 282)], FUR_DARK)
    c.blob([(712, 318), (742, 386), (740, 486), (718, 554), (680, 554),
            (662, 456), (666, 366)], EAR_INNER)


def draw_body(c):
    # chest and shoulders, sitting in the grass; top tucks under the head
    c.ellipse(512, 890, 285, 240, FUR)
    # soft shading on the body's lower edge
    c.ellipse_alpha(512, 1000, 260, 90, FUR_DARK, 0.25)
    # cream chest patch
    c.ellipse(512, 905, 168, 150, FUR_LIGHT)
    c.ellipse_alpha(512, 905, 168, 150, FUR_PALE, 0.35)


def draw_collar(c):
    # red collar across the neck, sitting on the body, with a gold tag
    c.polygon([(380, 690), (644, 690), (652, 726), (372, 726)], COLLAR)
    c.polygon([(380, 714), (644, 714), (652, 726), (372, 726)], COLLAR_DARK)
    c.disc(566, 750, 28, TAG_DARK)
    c.disc(566, 748, 25, TAG)
    c.disc(566, 748, 7, TAG_DARK)
    c.disc(566, 748, 3, WHITE)


def draw_paws(c):
    for px in (414, 610):
        c.ellipse(px, 972, 78, 52, FUR_LIGHT)
        c.ellipse_alpha(px, 972, 78, 52, FUR_PALE, 0.3)
        # toe lines
        c.thick_line(px - 22, 956, px - 22, 992, 4, FUR_DARK)
        c.thick_line(px + 22, 956, px + 22, 992, 4, FUR_DARK)


def draw_head(c):
    # the big golden head
    c.ellipse(512, 470, 216, 196, FUR)
    # soft light on the forehead
    c.ellipse_alpha(512, 372, 96, 62, FUR_LIGHT, 0.55)
    # cheek fluff
    c.ellipse(398, 566, 46, 40, FUR_LIGHT)
    c.ellipse(626, 566, 46, 40, FUR_LIGHT)
    # forehead tuft -- three little spikes
    c.polygon([(472, 292), (486, 252), (500, 290)], FUR)
    c.polygon([(498, 288), (514, 244), (530, 288)], FUR)
    c.polygon([(526, 290), (542, 252), (556, 292)], FUR)


def draw_eye(c, cx, cy, mirror=False):
    # big round puppy eye with a sparkle
    c.ellipse(cx, cy, 38, 43, EYE_BROWN)
    c.ellipse(cx, cy, 29, 34, EYE_IRIS)
    c.ellipse(cx, cy + 2, 17, 21, (30, 18, 12))
    sx = cx - 11 if not mirror else cx + 11
    c.disc(sx, cy - 14, 9, WHITE)
    c.disc(cx + (10 if not mirror else -10), cy + 14, 4, WHITE)
    # cream eyebrow arc above -- gentle flat arch, friendly not stern
    c.polyline([(cx - 36, cy - 52), (cx - 12, cy - 62),
                (cx + 12, cy - 62), (cx + 36, cy - 52)],
               7, FUR_LIGHT)


def draw_face(c):
    # eyes, looking up towards the butterfly
    draw_eye(c, 424, 452)
    draw_eye(c, 600, 452, mirror=True)
    # muzzle
    c.ellipse(512, 566, 136, 88, FUR_LIGHT)
    c.ellipse_alpha(512, 566, 136, 88, FUR_PALE, 0.3)
    # nose -- wide rounded triangle
    c.blob([(458, 520), (512, 508), (566, 520), (576, 546),
            (548, 576), (512, 582), (476, 576), (448, 546)], NOSE)
    c.ellipse(488, 528, 15, 9, WHITE)
    c.ellipse_alpha(488, 528, 15, 9, WHITE, 0.75)
    # philtrum + smile
    c.thick_line(512, 582, 512, 616, 5, NOSE)
    c.polyline([(512, 616), (478, 640), (444, 634)], 5, NOSE)
    c.polyline([(512, 616), (546, 640), (580, 634)], 5, NOSE)
    # happy tongue hanging out
    c.blob([(478, 628), (512, 620), (546, 628), (552, 668),
            (538, 700), (512, 706), (486, 700), (472, 668)], TONGUE)
    c.thick_line(512, 636, 512, 692, 4, TONGUE_DARK)
    # blush cheeks
    c.ellipse_alpha(362, 556, 32, 19, BLUSH, 0.55)
    c.ellipse_alpha(662, 556, 32, 19, BLUSH, 0.55)


def draw_picture():
    c = Canvas()
    draw_sky(c)
    draw_butterfly(c)
    draw_grass(c)
    draw_ball(c)
    draw_flowers(c)
    draw_body(c)
    draw_collar(c)
    draw_paws(c)
    draw_ears(c)
    draw_head(c)
    draw_face(c)
    return c


# ---------------------------------------------------------------------------
# Downsample + PNG encode
# ---------------------------------------------------------------------------

def downsample(c):
    """Average each SSxSS block into one output pixel (RGB bytes)."""
    rows = []
    for oy in range(OUT_H):
        row = bytearray(OUT_W * 3)
        for ox in range(OUT_W):
            r = g = b = 0
            for dy in range(SS):
                src = c.rows[oy * SS + dy]
                base = ox * SS * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += src[i]
                    g += src[i + 1]
                    b += src[i + 2]
            n = SS * SS
            o = ox * 3
            row[o] = (r + n // 2) // n
            row[o + 1] = (g + n // 2) // n
            row[o + 2] = (b + n // 2) // n
        rows.append(bytes(row))
    return rows


def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(rows):
    ihdr = struct.pack(">IIBBBBB", OUT_W, OUT_H, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + row for row in rows)
    return (b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(raw, 9))
            + _chunk(b"IEND", b""))


def main():
    canvas = draw_picture()
    png = encode_png(downsample(canvas))
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    try:
        parent = os.path.dirname(out)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(out, "wb") as f:
            f.write(png)
    except OSError:
        out = "entry.png"
        with open(out, "wb") as f:
            f.write(png)
    print(f"wrote {out} ({len(png)} bytes, {OUT_W}x{OUT_H})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
