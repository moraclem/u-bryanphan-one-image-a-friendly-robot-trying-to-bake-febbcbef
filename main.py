#!/usr/bin/env python3
"""Tiny Robot, Giant Sagging Loaf.

A tiny flour-dusted kitchen robot leans hard to counterbalance a giant
lopsided sourdough loaf that sags far to one side. Everything is drawn
procedurally with the standard library only: a small scanline rasterizer
paints soft shaded shapes into an RGB buffer, then a hand-written PNG
encoder writes /output/entry.png at exactly 1024x1024.
"""

import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def put(x, y, r, g, b, a=1.0):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if a >= 1.0:
            buf[i] = clamp(r)
            buf[i + 1] = clamp(g)
            buf[i + 2] = clamp(b)
        else:
            buf[i] = clamp(buf[i] * (1 - a) + r * a)
            buf[i + 1] = clamp(buf[i + 1] * (1 - a) + g * a)
            buf[i + 2] = clamp(buf[i + 2] * (1 - a) + b * a)


def mix(c1, c2, t):
    return (c1[0] + (c2[0] - c1[0]) * t,
            c1[1] + (c2[1] - c1[1]) * t,
            c1[2] + (c2[2] - c1[2]) * t)


def shade(base, light, dark, u, v):
    """Two-stop shading: u,v in [-1,1], light falls from upper left."""
    t = 0.5 - 0.38 * u - 0.42 * v
    if t < 0.5:
        return mix(light, base, t * 2)
    return mix(base, dark, (t - 0.5) * 2)


def ellipse(cx, cy, rx, ry, color, rot=0.0, alpha=1.0, soft=0.0, gfn=None):
    """Filled ellipse; color may be a tuple or fn(u, v) -> tuple.

    gfn(x, y) shades in canvas space instead, so overlapping parts of one
    object share a single light and their union shows no seams.
    """
    ca, sa = math.cos(rot), math.sin(rot)
    reach = max(rx, ry) + 3
    x0, x1 = int(cx - reach), int(cx + reach) + 1
    y0, y1 = int(cy - reach), int(cy + reach) + 1
    fn = color if callable(color) else None
    for y in range(max(0, y0), min(H, y1)):
        dy = y - cy
        for x in range(max(0, x0), min(W, x1)):
            dx = x - cx
            lx = (dx * ca + dy * sa) / rx
            ly = (-dx * sa + dy * ca) / ry
            d = lx * lx + ly * ly
            if d <= 1.0:
                a = alpha
                if soft and d > 1.0 - soft:
                    a = alpha * (1.0 - d) / soft
                c = gfn(x, y) if gfn else fn(lx, ly) if fn else color
                put(x, y, c[0], c[1], c[2], a)


def capsule(x1, y1, x2, y2, r, color, alpha=1.0):
    """Thick rounded line segment."""
    x0 = int(min(x1, x2) - r - 2)
    x3 = int(max(x1, x2) + r + 3)
    y0 = int(min(y1, y2) - r - 2)
    y3 = int(max(y1, y2) + r + 3)
    vx, vy = x2 - x1, y2 - y1
    length2 = vx * vx + vy * vy or 1.0
    fn = color if callable(color) else None
    for y in range(max(0, y0), min(H, y3)):
        for x in range(max(0, x0), min(W, x3)):
            t = ((x - x1) * vx + (y - y1) * vy) / length2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            px, py = x1 + t * vx, y1 + t * vy
            d2 = (x - px) ** 2 + (y - py) ** 2
            if d2 <= r * r:
                edge = math.sqrt(d2) / r
                a = alpha * (1.0 if edge < 0.92 else (1.0 - edge) / 0.08)
                c = fn(t, edge) if fn else color
                put(x, y, c[0], c[1], c[2], a)


def poly(points, color, alpha=1.0):
    """Scanline polygon fill."""
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) / (y2 - y1) * (x2 - x1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[i])), min(W, int(nodes[i + 1]) + 1)):
                put(x, y, color[0], color[1], color[2], alpha)


def arc(cx, cy, rx, ry, a0, a1, r, color, alpha=1.0, steps=40):
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], r, color, alpha)
        prev = p


class Rng:
    """Tiny deterministic generator so every run paints the same scene."""

    def __init__(self, seed):
        self.s = seed & 0xFFFFFFFF

    def next(self):
        self.s = (self.s * 1664525 + 1013904223) & 0xFFFFFFFF
        return self.s / 4294967296.0

    def between(self, lo, hi):
        return lo + (hi - lo) * self.next()


# ---------------------------------------------------------------- palette
CREAM = (252, 238, 214)
PEACH = (244, 205, 160)
WALL_DARK = (222, 170, 120)
WOOD = (166, 106, 62)
WOOD_DARK = (128, 76, 42)
CRUST = (196, 116, 44)
CRUST_LIGHT = (240, 178, 92)
CRUST_DARK = (128, 66, 26)
CRUMB = (250, 226, 178)
STEEL = (168, 196, 205)
STEEL_LIGHT = (224, 240, 244)
STEEL_DARK = (96, 128, 142)
INK = (52, 40, 38)
FLOUR = (255, 252, 246)
PINK = (244, 150, 140)
TEAL = (64, 150, 148)
RED = (214, 84, 70)


def paint_background():
    for y in range(H):
        t = y / H
        base = mix(CREAM, PEACH, min(1.0, t * 1.25))
        for x in range(W):
            glow = math.exp(-(((x - 250) / 520.0) ** 2 + ((y - 240) / 460.0) ** 2))
            vig = 1.0 - 0.16 * (((x - 512) / 720.0) ** 2 + ((y - 500) / 720.0) ** 2)
            r = (base[0] + 26 * glow) * vig
            g = (base[1] + 20 * glow) * vig
            b = (base[2] + 8 * glow) * vig
            i = (y * W + x) * 3
            buf[i] = clamp(r)
            buf[i + 1] = clamp(g)
            buf[i + 2] = clamp(b)
    # arched window, upper left, kept quiet so the loaf owns the frame
    ellipse(196, 238, 128, 168, (120, 84, 58))
    ellipse(196, 238, 112, 152, lambda u, v: mix((168, 214, 232), (226, 242, 240), 0.5 - 0.5 * v))
    ellipse(150, 176, 40, 40, (255, 226, 140))
    ellipse(150, 176, 58, 58, (255, 236, 170), alpha=0.35, soft=0.8)
    capsule(196, 92, 196, 384, 7, (120, 84, 58))
    capsule(88, 252, 304, 252, 7, (120, 84, 58))
    ellipse(252, 150, 44, 17, FLOUR, alpha=0.85, soft=0.5)
    ellipse(128, 316, 52, 19, FLOUR, alpha=0.8, soft=0.5)
    # a small shelf with two jars, upper right, low contrast
    capsule(796, 168, 982, 168, 9, WOOD_DARK)
    for jx, jc in ((838, TEAL), (916, RED)):
        ellipse(jx, 128, 30, 40, lambda u, v, c=jc: shade(c, mix(c, FLOUR, 0.55), mix(c, INK, 0.4), u, v))
        capsule(jx - 24, 92, jx + 24, 92, 8, WOOD)
    # wooden counter the robot stands on
    poly([(0, 856), (W, 856), (W, H), (0, H)], WOOD)
    for y in range(856, H):
        t = (y - 856) / (H - 856)
        c = mix((188, 128, 78), WOOD_DARK, t)
        for x in range(W):
            plank = 0.94 + 0.06 * math.sin(x / 170.0 + (y // 42))
            i = (y * W + x) * 3
            buf[i] = clamp(c[0] * plank)
            buf[i + 1] = clamp(c[1] * plank)
            buf[i + 2] = clamp(c[2] * plank)
    capsule(0, 856, W, 856, 5, (96, 58, 34))
    for px in (128, 384, 640, 896):
        capsule(px, 862, px - 46, H, 3, (110, 68, 40), alpha=0.7)
    # soft contact shadow under the hero pair
    ellipse(512, 928, 360, 52, (90, 52, 30), alpha=0.34, soft=0.85)


LOAF_PARTS = [
    # (cx, cy, rx, ry, rot) - left dome high, right side drooping low
    (322, 352, 212, 178, -0.10),
    (540, 372, 330, 205, 0.10),
    (796, 486, 178, 158, 0.42),
    (884, 560, 104, 92, 0.55),
]


def loaf_color(x, y):
    """One light for the whole loaf: golden top-left, deep toast below."""
    t = (y - 150) / 520.0 + (x - 512) / 2600.0
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    if t < 0.45:
        return mix(CRUST_LIGHT, CRUST, t / 0.45)
    return mix(CRUST, CRUST_DARK, (t - 0.45) / 0.55)


def paint_loaf():
    # dark silhouette first, slightly larger, so the loaf pops off the wall
    for cx, cy, rx, ry, rot in LOAF_PARTS:
        ellipse(cx, cy + 6, rx + 11, ry + 11, (104, 54, 24), rot=rot)
    for cx, cy, rx, ry, rot in LOAF_PARTS:
        ellipse(cx, cy, rx, ry, CRUST, rot=rot, gfn=loaf_color)
    # warm sheen along the high left dome
    ellipse(372, 262, 190, 74, (255, 214, 140), rot=-0.16, alpha=0.5, soft=0.9)
    ellipse(640, 300, 200, 66, (255, 205, 128), rot=0.10, alpha=0.38, soft=0.9)
    # scored slashes opening to pale crumb, following the sag
    slashes = [(330, 272, -0.5), (502, 292, -0.25), (668, 346, 0.05), (806, 446, 0.5)]
    for sx, sy, tilt in slashes:
        # tapered chain of soft dabs: a curved cut opening to pale crumb,
        # widest in the middle, pinching shut at both ends
        for i in range(25):
            t = i / 24
            along = (t - 0.5) * 168
            bow = math.sin(t * math.pi) * 16
            px = sx + math.cos(tilt) * along - math.sin(tilt) * bow
            py = sy + math.sin(tilt) * along + math.cos(tilt) * bow
            wide = 4 + 13 * math.sin(t * math.pi) ** 0.7
            ellipse(px, py + 7, wide * 1.7, wide * 0.62, CRUST_DARK, rot=tilt, alpha=0.5)
            ellipse(px, py, wide * 1.7, wide * 0.62, CRUMB, rot=tilt)
            ellipse(px, py - wide * 0.28, wide * 1.25, wide * 0.34, (255, 244, 214), rot=tilt, alpha=0.9)
    # flour dusting settled on top
    rng = Rng(20261217)
    for _ in range(46):
        fx = rng.between(190, 900)
        fy = 210 + (fx - 190) * 0.34 + rng.between(-46, 60)
        ellipse(fx, fy, rng.between(14, 52), rng.between(6, 18), FLOUR,
                rot=rng.between(-0.4, 0.4), alpha=rng.between(0.16, 0.42), soft=0.9)
    # crust speckle: hundreds of toasted flecks for a baked texture
    for _ in range(1500):
        cx, cy, rx, ry, rot = LOAF_PARTS[int(rng.next() * len(LOAF_PARTS))]
        a = rng.next() * math.tau
        rr = math.sqrt(rng.next()) * 0.96
        lx, ly = math.cos(a) * rr, math.sin(a) * rr
        ca, sa = math.cos(rot), math.sin(rot)
        x = cx + (lx * rx) * ca - (ly * ry) * sa
        y = cy + (lx * rx) * sa + (ly * ry) * ca
        tone = rng.next()
        c = (150, 82, 34) if tone < 0.5 else (232, 164, 84) if tone < 0.85 else (255, 230, 180)
        ellipse(x, y, rng.between(1.6, 4.6), rng.between(1.2, 3.2), c, alpha=0.55)
    # steam curls rising off the fresh crust
    for sx, phase in ((360, 0.0), (560, 1.4), (740, 2.6)):
        prev = None
        for i in range(41):
            t = i / 40
            x = sx + math.sin(t * 5.2 + phase) * 26 * t
            y = 168 - t * 118
            if prev:
                capsule(prev[0], prev[1], x, y, 7 - 4 * t, FLOUR, alpha=0.30 * (1 - t) + 0.05)
            prev = (x, y)


def paint_robot():
    lean = -0.16  # whole body tips left, against the loaf's rightward sag
    # braced little legs and boots, feet planted wide
    capsule(392, 838, 330, 912, 21, STEEL_DARK)
    capsule(462, 838, 522, 906, 21, STEEL_DARK)
    ellipse(316, 922, 52, 24, RED, rot=0.08)
    ellipse(316, 912, 52, 20, lambda u, v: shade(RED, (248, 150, 132), (150, 48, 40), u, v), rot=0.08)
    ellipse(540, 916, 52, 24, RED, rot=-0.06)
    ellipse(540, 906, 52, 20, lambda u, v: shade(RED, (248, 150, 132), (150, 48, 40), u, v), rot=-0.06)
    # arms stretched up, palms flat under the loaf
    arm = lambda t, e: shade(STEEL, STEEL_LIGHT, STEEL_DARK, e - 0.4, t - 0.5)
    # palms press into the crust: soft dents where the load rests
    ellipse(284, 536, 58, 26, CRUST_DARK, alpha=0.45, soft=0.8)
    ellipse(594, 562, 62, 28, CRUST_DARK, alpha=0.45, soft=0.8)
    capsule(356, 742, 288, 546, 24, STEEL_DARK)
    capsule(356, 742, 288, 546, 19, arm)
    capsule(478, 730, 590, 560, 24, STEEL_DARK)
    capsule(478, 730, 590, 560, 19, arm)
    for hx, hy in ((286, 536), (592, 550)):
        ellipse(hx, hy, 34, 26, STEEL_DARK)
        ellipse(hx, hy - 4, 31, 23, lambda u, v: shade(STEEL, STEEL_LIGHT, STEEL_DARK, u, v))
        for fx in (-18, 0, 18):
            capsule(hx + fx, hy - 16, hx + fx * 1.25, hy - 34, 7, STEEL)
    # round body in a cream apron, tipped against the load
    ellipse(418, 790, 104, 102, STEEL_DARK, rot=lean)
    ellipse(418, 786, 97, 95, lambda u, v: shade(TEAL, (126, 206, 198), (34, 102, 104), u, v), rot=lean)
    ellipse(414, 812, 72, 66, lambda u, v: shade((250, 240, 220), FLOUR, (206, 188, 152), u, v), rot=lean)
    capsule(366, 742, 462, 742, 9, (206, 188, 152))
    ellipse(414, 840, 32, 22, (240, 228, 202))
    arc(414, 826, 32, 20, 0.15 * math.pi, 0.85 * math.pi, 4, (196, 174, 138))
    # glowing heart-light on the chest, above the apron bib
    ellipse(418, 726, 17, 17, (255, 120, 104))
    ellipse(412, 720, 6, 6, (255, 220, 205))
    # head: big, earnest, dusted white on top
    ellipse(402, 648, 118, 104, STEEL_DARK, rot=lean)
    ellipse(402, 644, 111, 97, lambda u, v: shade(STEEL, STEEL_LIGHT, STEEL_DARK, u, v), rot=lean)
    ellipse(286, 652, 22, 34, RED)
    ellipse(520, 636, 22, 34, RED)
    ellipse(286, 652, 11, 20, (248, 150, 132))
    ellipse(520, 636, 11, 20, (248, 150, 132))
    # flour cap and a proud little antenna
    ellipse(392, 566, 88, 34, FLOUR, rot=lean - 0.05, alpha=0.92, soft=0.55)
    ellipse(330, 592, 40, 22, FLOUR, alpha=0.8, soft=0.7)
    capsule(470, 566, 512, 496, 8, STEEL_DARK)
    ellipse(518, 488, 19, 19, (255, 196, 72))
    ellipse(511, 481, 7, 7, (255, 240, 196))
    # face screen
    ellipse(402, 656, 88, 72, lambda u, v: shade((58, 66, 84), (92, 104, 128), (34, 40, 56), u, v), rot=lean)
    # huge sparkling eyes gazing up at the loaf
    for ex, ey in ((362, 638), (442, 630)):
        ellipse(ex, ey, 27, 34, FLOUR)
        ellipse(ex + 3, ey - 8, 15, 20, INK)
        ellipse(ex + 8, ey - 16, 6, 8, FLOUR)
        ellipse(ex - 5, ey + 2, 3.4, 3.4, FLOUR)
    # raised proud brows
    arc(362, 612, 30, 20, math.pi * 1.12, math.pi * 1.88, 6, FLOUR)
    arc(442, 604, 30, 20, math.pi * 1.12, math.pi * 1.88, 6, FLOUR)
    # open delighted smile with one proud little tooth
    ellipse(402, 692, 32, 24, (120, 44, 40))
    ellipse(402, 704, 21, 12, (244, 130, 120))
    ellipse(390, 676, 11, 8, FLOUR)
    arc(402, 688, 34, 26, 0.08 * math.pi, 0.92 * math.pi, 5, FLOUR, alpha=0.9)
    # effort drops flying off: proud, but this loaf is heavy
    for dx, dy, dr in ((252, 596, 11), (228, 646, 8), (556, 600, 9)):
        ellipse(dx, dy, dr * 0.72, dr, (140, 206, 232), rot=0.5)
        ellipse(dx - 3, dy - 4, dr * 0.3, dr * 0.42, FLOUR, rot=0.5)
    # rosy cheeks, one smudged with flour
    ellipse(322, 686, 24, 15, PINK, alpha=0.85, soft=0.6)
    ellipse(484, 676, 24, 15, PINK, alpha=0.85, soft=0.6)
    ellipse(488, 668, 18, 10, FLOUR, alpha=0.75, soft=0.7)
    # flour splatters across body and boots
    rng = Rng(777)
    for _ in range(90):
        a = rng.next() * math.tau
        rr = math.sqrt(rng.next())
        x = 414 + math.cos(a) * rr * 88
        y = 796 + math.sin(a) * rr * 84
        ellipse(x, y, rng.between(2, 9), rng.between(1.5, 6), FLOUR, alpha=rng.between(0.25, 0.7), soft=0.6)


def paint_foreground():
    rng = Rng(4242)
    # flour drifts and footprints on the counter
    for _ in range(60):
        x = rng.between(40, 984)
        y = rng.between(868, 1006)
        ellipse(x, y, rng.between(10, 54), rng.between(3, 10), FLOUR,
                alpha=rng.between(0.08, 0.30), soft=0.9)
    ellipse(150, 946, 74, 26, FLOUR, alpha=0.9, soft=0.5)
    ellipse(150, 928, 44, 22, FLOUR, alpha=0.95, soft=0.5)
    # rolling pin resting at the right, small and out of the way
    capsule(742, 952, 934, 928, 26, (222, 178, 124))
    capsule(742, 952, 934, 928, 26, lambda t, e: shade((222, 178, 124), (246, 214, 164), (170, 124, 78), e - 0.4, t - 0.5))
    capsule(706, 958, 748, 950, 11, WOOD_DARK)
    capsule(930, 928, 972, 922, 11, WOOD_DARK)
    # drifting flour motes in the window light
    for _ in range(260):
        x = rng.between(60, 980)
        y = rng.between(60, 900)
        ellipse(x, y, rng.between(1.2, 3.4), rng.between(1.2, 3.4), FLOUR,
                alpha=rng.between(0.10, 0.42))
    # a small wooden scoop resting in the flour pile
    capsule(196, 934, 258, 898, 10, WOOD_DARK)
    ellipse(178, 940, 34, 20, lambda u, v: shade(WOOD, (210, 156, 102), WOOD_DARK, u, v), rot=0.4)
    ellipse(172, 934, 24, 13, FLOUR, rot=0.4)


def grain_pass():
    """Fine deterministic grain so flat areas keep a baked, printed feel."""
    b = buf
    for y in range(H):
        row = y * W * 3
        seed_y = y * 668265263
        for x in range(W):
            h = (x * 374761393 + seed_y) & 0xFFFFFFFF
            h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
            # triangular -2..2 grain: visible texture, modest entropy
            n = ((h >> 16) & 1) + ((h >> 17) & 1) + ((h >> 18) & 1) + ((h >> 19) & 1) - 2
            if n:
                i = row + x * 3
                v = b[i] + n
                b[i] = 0 if v < 0 else 255 if v > 255 else v
                v = b[i + 1] + n
                b[i + 1] = 0 if v < 0 else 255 if v > 255 else v
                v = b[i + 2] + n
                b[i + 2] = 0 if v < 0 else 255 if v > 255 else v


def write_png(path):
    raw = bytearray()
    stride = W * 3
    prev = bytes(stride)
    for y in range(H):
        row = bytes(buf[y * stride:(y + 1) * stride])
        # pick the row filter (none / sub / up) with the smallest
        # sum of absolute signed residuals, the usual PNG heuristic
        sub = bytearray(stride)
        up = bytearray(stride)
        for i in range(stride):
            left = row[i - 3] if i >= 3 else 0
            sub[i] = (row[i] - left) & 0xFF
            up[i] = (row[i] - prev[i]) & 0xFF

        def cost(data):
            # sampled estimate: same winner, a fraction of the work
            return sum(b if b < 128 else 256 - b for b in data[::12])

        best = min(((cost(row), 0, row), (cost(sub), 1, sub), (cost(up), 2, up)))
        raw.append(best[1])
        raw += best[2]
        prev = row

    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        return out + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    paint_background()
    paint_loaf()
    paint_robot()
    paint_foreground()
    grain_pass()
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png")
    print("wrote /output/entry.png", W, "x", H, size, "bytes")


if __name__ == "__main__":
    main()
