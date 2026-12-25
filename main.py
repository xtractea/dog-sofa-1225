#!/usr/bin/env python3
"""It was already like that when he got here.

A golden retriever sits bolt upright in the middle of a sofa that has
clearly exploded, wearing one tuft of cushion stuffing like a hat and
studying something fascinating off to the left.  Pure standard library:
signed-distance brushes give anti-aliased edges with no imaging package,
and the picture is deterministic -- no randomness, no clock.
"""

import math
import os
import struct
import zlib

SIZE = 1024


def _unit(v):
    return 0.0 if v < 0.0 else 1.0 if v > 1.0 else v


class Easel:
    """RGB pixel buffer painted through soft signed-distance shapes."""

    def __init__(self, size):
        self.size = size
        self.buf = bytearray(size * size * 3)

    def _paint_box(self, x0, y0, x1, y1, rgb, alpha, dist, feather=1.8):
        lo_x = max(0, int(x0))
        hi_x = min(self.size - 1, int(x1) + 1)
        lo_y = max(0, int(y0))
        hi_y = min(self.size - 1, int(y1) + 1)
        buf, size = self.buf, self.size
        r, g, b = rgb
        half = feather * 0.5
        scale = 1.0 / feather
        for y in range(lo_y, hi_y + 1):
            cy = y + 0.5
            row = y * size * 3
            for x in range(lo_x, hi_x + 1):
                d = dist(x + 0.5, cy)
                if d >= half:
                    continue
                cover = 0.5 - d * scale
                if cover > 1.0:
                    cover = 1.0
                a = alpha * cover
                i = row + x * 3
                if a >= 1.0:
                    buf[i] = r
                    buf[i + 1] = g
                    buf[i + 2] = b
                elif a > 0.0:
                    keep = 1.0 - a
                    buf[i] = int(buf[i] * keep + r * a + 0.5)
                    buf[i + 1] = int(buf[i + 1] * keep + g * a + 0.5)
                    buf[i + 2] = int(buf[i + 2] * keep + b * a + 0.5)

    def gradient(self, top, bottom, y0=0, y1=None):
        y1 = self.size if y1 is None else y1
        span = max(1, y1 - y0 - 1)
        for y in range(y0, y1):
            t = (y - y0) / span
            row = bytes(int(top[c] + (bottom[c] - top[c]) * t + 0.5)
                        for c in range(3)) * self.size
            i = y * self.size * 3
            self.buf[i:i + self.size * 3] = row

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0, tilt=0.0):
        ct, st = math.cos(tilt), math.sin(tilt)
        reach = max(rx, ry) + 3
        soft = min(rx, ry)

        def dist(x, y):
            dx, dy = x - cx, y - cy
            u = (dx * ct + dy * st) / rx
            v = (-dx * st + dy * ct) / ry
            return (math.hypot(u, v) - 1.0) * soft

        self._paint_box(cx - reach, cy - reach, cx + reach, cy + reach,
                        rgb, alpha, dist)

    def capsule(self, ax, ay, bx, by, width, rgb, alpha=1.0):
        vx, vy = bx - ax, by - ay
        len2 = vx * vx + vy * vy or 1.0
        pad = width * 0.5 + 3

        def dist(x, y):
            t = _unit(((x - ax) * vx + (y - ay) * vy) / len2)
            return math.hypot(x - ax - vx * t, y - ay - vy * t) - width * 0.5

        self._paint_box(min(ax, bx) - pad, min(ay, by) - pad,
                        max(ax, bx) + pad, max(ay, by) + pad, rgb, alpha, dist)

    def poly(self, points, rgb, alpha=1.0):
        edges = list(zip(points, points[1:] + points[:1]))

        def dist(x, y):
            inside = False
            nearest = 1e9
            for (ax, ay), (bx, by) in edges:
                if (ay > y) != (by > y) and x < ax + (y - ay) * (bx - ax) / (by - ay):
                    inside = not inside
                vx, vy = bx - ax, by - ay
                t = _unit(((x - ax) * vx + (y - ay) * vy) / (vx * vx + vy * vy or 1.0))
                d = math.hypot(x - ax - vx * t, y - ay - vy * t)
                if d < nearest:
                    nearest = d
            return -nearest if inside else nearest

        xs = [p[0] for p in points]
        ys = [p[1] for p in points]
        self._paint_box(min(xs) - 3, min(ys) - 3, max(xs) + 3, max(ys) + 3,
                        rgb, alpha, dist)

    def curve(self, points, width, rgb, alpha=1.0):
        """Smooth stroke: Catmull-Rom through the points, drawn as capsules."""
        pts = [points[0]] + list(points) + [points[-1]]
        for i in range(1, len(pts) - 2):
            p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
            steps = max(4, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / 16))
            prev = p1
            for s in range(1, steps + 1):
                t = s / steps
                t2, t3 = t * t, t * t * t
                cur = tuple(
                    0.5 * (2 * p1[c] + (-p0[c] + p2[c]) * t
                           + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * t2
                           + (-p0[c] + 3 * p1[c] - 3 * p2[c] + p3[c]) * t3)
                    for c in range(2))
                self.capsule(prev[0], prev[1], cur[0], cur[1], width, rgb, alpha)
                prev = cur

    def png(self):
        raw = bytearray()
        stride = self.size * 3
        for y in range(self.size):
            raw.append(0)
            raw += self.buf[y * stride:(y + 1) * stride]

        def chunk(kind, data):
            return (struct.pack(">I", len(data)) + kind + data
                    + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", self.size, self.size, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# Palette ------------------------------------------------------------------
WALL_T, WALL_B = (238, 226, 205), (214, 196, 168)
FLOOR_T, FLOOR_B = (176, 128, 84), (132, 92, 56)
SOFA, SOFA_D, SOFA_L = (74, 122, 128), (52, 92, 100), (104, 154, 158)
GOLD, GOLD_D, GOLD_L = (226, 168, 92), (188, 126, 58), (246, 204, 138)
CREAM = (252, 240, 216)
FLUFF, FLUFF_S = (250, 248, 242), (214, 210, 200)
INK = (56, 40, 30)
PINK = (238, 150, 150)


def fluff_cloud(e, cx, cy, scale, alpha=1.0):
    """One puff of escaped cushion stuffing: overlapping soft lobes."""
    for dx, dy, rx, ry in [(0, 0, 52, 38), (-42, 8, 36, 28), (42, 6, 38, 30),
                           (-18, -22, 34, 26), (22, -20, 32, 24), (0, 18, 44, 26)]:
        e.ellipse(cx + dx * scale, cy + dy * scale, rx * scale, ry * scale,
                  FLUFF_S, alpha)
    for dx, dy, rx, ry in [(0, -6, 48, 34), (-38, 2, 32, 24), (38, 0, 34, 26),
                           (-14, -26, 30, 22), (20, -24, 28, 20)]:
        e.ellipse(cx + dx * scale, cy + dy * scale, rx * scale, ry * scale,
                  FLUFF, alpha)


def paint_room(e):
    e.gradient(WALL_T, WALL_B)
    # Crooked picture frame: even the wall art gave up.
    e.poly([(96, 96), (300, 78), (312, 252), (108, 272)], (150, 104, 64))
    e.poly([(116, 116), (282, 100), (292, 234), (126, 252)], (196, 222, 226))
    e.ellipse(204, 168, 44, 44, (250, 216, 120))
    e.ellipse(160, 226, 70, 26, (140, 186, 140))
    e.ellipse(256, 232, 56, 22, (116, 168, 122))
    # Floor and a rug that is now mostly stuffing storage.
    e.gradient(FLOOR_T, FLOOR_B, y0=800)
    e.capsule(0, 802, SIZE, 802, 6, (196, 148, 98))
    e.ellipse(512, 946, 430, 86, (176, 92, 84))
    e.ellipse(512, 946, 372, 66, (196, 116, 102))
    e.ellipse(512, 946, 300, 48, (176, 92, 84))


def paint_sofa(e):
    # Back cushions, one already sagging open.
    e.ellipse(512, 560, 470, 300, SOFA_D)
    e.ellipse(268, 470, 238, 190, SOFA, tilt=0.06)
    e.ellipse(756, 470, 238, 190, SOFA, tilt=-0.06)
    e.ellipse(268, 440, 200, 150, SOFA_L, 0.5, tilt=0.06)
    e.ellipse(756, 440, 200, 150, SOFA_L, 0.5, tilt=-0.06)
    # The great tear behind the dog: dark rip, stuffing boiling out.
    e.poly([(392, 330), (512, 286), (640, 336), (606, 470), (512, 512),
            (420, 466)], (36, 58, 64))
    fluff_cloud(e, 452, 372, 1.15)
    fluff_cloud(e, 580, 360, 1.0)
    fluff_cloud(e, 512, 306, 0.9)
    # Seat cushions, chewed corners.
    e.ellipse(300, 724, 252, 104, SOFA)
    e.ellipse(724, 724, 252, 104, SOFA)
    e.ellipse(300, 700, 216, 76, SOFA_L, 0.55)
    e.ellipse(724, 700, 216, 76, SOFA_L, 0.55)
    e.poly([(120, 680), (196, 656), (214, 724), (140, 756)], (36, 58, 64))
    fluff_cloud(e, 168, 706, 0.85)
    e.poly([(820, 664), (902, 690), (884, 762), (806, 730)], (36, 58, 64))
    fluff_cloud(e, 856, 714, 0.85)
    # Armrests like two guilty bookends.
    e.ellipse(96, 640, 92, 190, SOFA_D)
    e.ellipse(928, 640, 92, 190, SOFA_D)
    e.ellipse(96, 560, 84, 96, SOFA)
    e.ellipse(928, 560, 84, 96, SOFA)
    e.ellipse(84, 530, 56, 56, SOFA_L, 0.6)
    e.ellipse(940, 530, 56, 56, SOFA_L, 0.6)
    # Base shadow line.
    e.ellipse(512, 838, 460, 44, (0, 0, 0), 0.18)


def paint_dog(e):
    # Tail thumping innocently against the wreckage.
    e.curve([(648, 760), (770, 800), (856, 770), (884, 700)], 58, GOLD)
    e.ellipse(884, 700, 40, 34, CREAM, tilt=-0.5)
    # Sitting body, chest out, posture of a dog with nothing to hide.
    e.ellipse(512, 716, 196, 168, GOLD)
    e.ellipse(512, 742, 132, 140, CREAM)
    e.ellipse(512, 700, 104, 104, (255, 248, 230), 0.8)
    # Front legs planted neatly side by side.
    for cx in (440, 584):
        e.capsule(cx, 742, cx, 862, 74, GOLD)
        e.ellipse(cx, 884, 56, 34, CREAM)
        for dx in (-20, 0, 20):
            e.capsule(cx + dx, 868, cx + dx, 896, 6, GOLD_D, 0.6)
    # Haunches.
    e.ellipse(348, 812, 84, 96, GOLD, tilt=0.35)
    e.ellipse(676, 812, 84, 96, GOLD, tilt=-0.35)
    e.ellipse(330, 898, 62, 30, CREAM)
    e.ellipse(694, 898, 62, 30, CREAM)
    # Floppy ears first, then the enormous head over them.
    e.ellipse(322, 430, 74, 168, GOLD_D, tilt=0.28)
    e.ellipse(702, 430, 74, 168, GOLD_D, tilt=-0.28)
    e.ellipse(330, 452, 46, 128, (204, 146, 74), 0.8, tilt=0.28)
    e.ellipse(694, 452, 46, 128, (204, 146, 74), 0.8, tilt=-0.28)
    e.ellipse(512, 428, 216, 196, GOLD)
    e.ellipse(512, 382, 188, 150, GOLD_L, 0.55)
    # Muzzle: cream, closed, saying nothing.
    e.ellipse(512, 540, 128, 92, CREAM)
    e.ellipse(512, 512, 84, 58, (255, 248, 230), 0.85)
    e.ellipse(512, 492, 46, 32, INK)                      # nose
    e.ellipse(496, 480, 16, 10, (255, 255, 255), 0.75, tilt=-0.4)
    e.capsule(512, 522, 512, 552, 7, INK, 0.8)
    # Flat, unbothered mouth -- slightly off-centre, like his story.
    e.curve([(512, 552), (478, 566), (446, 558)], 9, INK, 0.9)
    e.curve([(512, 552), (544, 562), (572, 552)], 9, INK, 0.9)
    # Eyes sliding hard to the left, away from the evidence.
    for cx in (424, 600):
        e.ellipse(cx, 420, 52, 58, (255, 252, 244))
        e.ellipse(cx - 26, 424, 30, 36, (96, 58, 34))     # iris at the edge
        e.ellipse(cx - 30, 426, 17, 22, (30, 22, 18))
        e.ellipse(cx - 38, 410, 8, 8, (255, 255, 255))
        e.curve([(cx - 54, 408), (cx - 20, 362), (cx + 34, 366),
                 (cx + 54, 406)], 13, INK)
    # Brows raised in the middle: who, me?
    e.curve([(368, 336), (424, 310), (478, 330)], 14, GOLD_D, 0.95)
    e.curve([(546, 330), (600, 310), (656, 336)], 14, GOLD_D, 0.95)
    e.ellipse(356, 522, 44, 26, PINK, 0.4, tilt=-0.3)
    e.ellipse(668, 522, 44, 26, PINK, 0.4, tilt=0.3)
    # Collar with a tag, worn by an upstanding citizen.
    e.curve([(404, 622), (512, 664), (620, 622)], 30, (196, 72, 72))
    e.ellipse(512, 668, 22, 22, (246, 204, 96))
    e.ellipse(512, 668, 13, 13, (226, 172, 64))


def paint_stuffing_everywhere(e):
    # Airborne evidence, frozen mid-explosion.
    for cx, cy, s in [(150, 300, 0.55), (872, 268, 0.6), (770, 150, 0.45),
                      (238, 168, 0.4), (930, 430, 0.5), (88, 470, 0.45),
                      (660, 196, 0.38), (356, 120, 0.36)]:
        fluff_cloud(e, cx, cy, s, 0.96)
    # Drifts on the seat, floor and rug.
    for cx, cy, s in [(196, 800, 0.9), (830, 806, 0.95), (512, 928, 1.0),
                      (238, 936, 0.8), (792, 940, 0.85), (96, 902, 0.6),
                      (928, 898, 0.62), (404, 850, 0.55), (628, 852, 0.55)]:
        fluff_cloud(e, cx, cy, s)
    # One heroic tuft perched on his head like a tiny chef hat.
    fluff_cloud(e, 512, 216, 0.95)
    fluff_cloud(e, 448, 248, 0.55)
    fluff_cloud(e, 578, 244, 0.5)
    # A single strand dangling from his ear.  Coincidence, surely.
    e.curve([(316, 560), (300, 616), (322, 664)], 16, FLUFF)
    fluff_cloud(e, 326, 682, 0.42)


def paint_final_details(e):
    """Loose threads, drifting feathers and one very telling paw print."""
    # Threads still connecting the tear to the escaped stuffing.
    for pts in [[(176, 692), (128, 640), (84, 652)],
                [(850, 700), (904, 648), (950, 664)],
                [(392, 332), (330, 292), (268, 306)],
                [(632, 332), (696, 292), (756, 306)]]:
        e.curve(pts, 4, (240, 238, 228), 0.85)
    # A few feathers escaping upward, because the sofa was feather-filled.
    for cx, cy, tilt in [(286, 252, -0.6), (742, 220, 0.5), (640, 120, -0.3),
                         (384, 108, 0.4), (896, 352, 0.8), (128, 392, -0.8)]:
        e.ellipse(cx, cy, 13, 34, FLUFF, 0.95, tilt=tilt)
        e.capsule(cx, cy - 30, cx, cy + 34, 3, FLUFF_S, 0.9)
    # Paw print pressed into the fluff drift in front of him.  Not his,
    # obviously -- his paws are right there, being innocent.
    e.ellipse(512, 962, 30, 22, FLUFF_S, 0.9)
    for dx in (-34, -12, 12, 34):
        e.ellipse(512 + dx, 932, 10, 13, FLUFF_S, 0.9)
    # One cushion button that survived, sitting on the rug like evidence.
    e.ellipse(856, 946, 17, 17, SOFA_D)
    e.ellipse(856, 946, 10, 10, SOFA)
    for dx, dy in [(-4, -4), (4, -4), (-4, 4), (4, 4)]:
        e.ellipse(856 + dx, 946 + dy, 2.5, 2.5, INK, 0.8)
    # A single bead of sweat: the only crack in the performance.
    e.ellipse(700, 356, 11, 17, (168, 214, 238), 0.92, tilt=0.25)
    e.ellipse(696, 348, 4, 6, (255, 255, 255), 0.95, tilt=0.25)


def main():
    e = Easel(SIZE)
    paint_room(e)
    paint_sofa(e)
    paint_dog(e)
    paint_stuffing_everywhere(e)
    paint_final_details(e)
    data = e.png()
    # Best-effort write wherever the runner allows; never raise.
    candidates = ["/output/entry.png", "entry.png", "/tmp/entry.png"]
    env_out = os.environ.get("OUTPUT_DIR") or os.environ.get("OUTPUT_PATH")
    if env_out:
        candidates.insert(0, env_out if env_out.endswith(".png")
                          else os.path.join(env_out, "entry.png"))
    written = []
    for path in candidates:
        try:
            os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
            written.append(path)
        except OSError:
            continue
    print(f"wrote {', '.join(written) or 'nowhere'} ({len(data)} bytes, {SIZE}x{SIZE})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
