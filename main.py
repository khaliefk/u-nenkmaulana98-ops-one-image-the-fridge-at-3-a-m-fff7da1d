#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

A flat vector-style illustration drawn with the Python standard library
only. The secret night party inside the fridge freezes mid-dance the
moment the door swings open: in the dark interior, lit by the one
warm bulb and the light spilling in, a leaning milk carton, a pickle
shaking maracas and a shrugging cake all stare at whoever caught them.

Writes one 1024x1024 PNG to /output/entry.png (falling back to
./entry.png when /output does not exist, e.g. a local test run).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for anti-aliased edges


class Canvas:
    """Tiny scanline rasterizer over an RGB bytearray at SS resolution."""

    def __init__(self, w, h, bg):
        self.w, self.h = w * SS, h * SS
        self.px = bytearray(bytes(bg) * (self.w * self.h))

    def _span(self, y, x0, x1, color, alpha=255):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 255:
            self.px[i:i + n * 3] = bytes(color) * n
        else:
            a = alpha / 255.0
            ia = 1.0 - a
            r, g, b = color
            px = self.px
            for j in range(i, i + n * 3, 3):
                px[j] = int(r * a + px[j] * ia)
                px[j + 1] = int(g * a + px[j + 1] * ia)
                px[j + 2] = int(b * a + px[j + 2] * ia)

    def rect(self, x, y, w, h, color, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._span(yy, x * SS, (x + w) * SS - 1, color, alpha)

    def vgrad(self, x, y, w, h, top, bottom):
        steps = int(h * SS)
        for k in range(steps):
            t = k / max(1, steps - 1)
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self._span(int(y * SS) + k, x * SS, (x + w) * SS - 1, c)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        for yy in range(int(cy - ry), int(cy + ry) + 1):
            t = (yy - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self._span(yy, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def poly(self, pts, color, alpha=255):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            xs = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= yy < max(y0, y1):
                    xs.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, xs[i], xs[i + 1], color, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, color, alpha)
        self.rect(x, y + r, w, h - 2 * r, color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color, alpha)

    def line(self, x0, y0, x1, y1, width, color, alpha=255):
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(2, int(dist * SS / max(1.0, width * SS * 0.4)))
        for k in range(steps + 1):
            t = k / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color, alpha)

    def arc(self, cx, cy, r, a0, a1, width, color, alpha=255):
        steps = max(4, int(abs(a1 - a0) * r * SS / 4))
        for k in range(steps + 1):
            a = a0 + (a1 - a0) * k / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width / 2, color, alpha)

    def outline_poly(self, pts, width, color):
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            self.line(x0, y0, x1, y1, width, color)

    def to_png_bytes(self):
        # Box-downsample SS x SS blocks to the final size.
        w, h, px = self.w, self.h, self.px
        ow, oh = w // SS, h // SS
        raw = bytearray()
        area = SS * SS
        for oy in range(oh):
            raw.append(0)
            base = oy * SS * w * 3
            for ox in range(ow):
                r = g = b = 0
                for dy in range(SS):
                    i = base + dy * w * 3 + ox * SS * 3
                    for dx in range(SS):
                        j = i + dx * 3
                        r += px[j]
                        g += px[j + 1]
                        b += px[j + 2]
                raw += bytes((r // area, g // area, b // area))

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

        ihdr = struct.pack(">IIBBBBB", ow, oh, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
                + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
                + chunk(b"IEND", b""))


# ---------------------------------------------------------------- palette
INK = (18, 24, 52)
NIGHT = (4, 6, 20)
FRAME = (172, 192, 214)
FRAME_D = (88, 108, 138)
WALL_T = (14, 26, 68)
WALL_B = (36, 60, 114)
SHELF = (210, 228, 246)
SHELF_D = (96, 128, 172)
WARM = (255, 214, 110)
WHITE = (252, 253, 255)
BLUE = (43, 108, 208)
GREEN = (62, 176, 76)
GREEN_D = (32, 122, 50)
GREEN_L = (158, 224, 146)
PINK = (252, 158, 190)
PINK_D = (234, 100, 146)
CREAM = (255, 242, 216)
CHOC = (110, 62, 40)
RED = (232, 52, 68)
YELLOW = (255, 200, 48)
PURPLE = (146, 92, 226)
TEAL = (36, 198, 198)
ORANGE = (250, 134, 48)
SHADOW = (6, 10, 34)


def eyes(c, x1, x2, y, r=29, look=(0, 0)):
    """Wide caught-in-the-act eyes, pupils staring at the viewer."""
    for x in (x1, x2):
        c.circle(x, y, r + 5, INK)
        c.circle(x, y, r, WHITE)
        c.circle(x + look[0], y + look[1], r * 0.44, INK)
        c.circle(x + look[0] - r * 0.15, y + look[1] - r * 0.17,
                 r * 0.16, WHITE)
    c.arc(x1, y - r - 8, r * 0.85, math.pi * 1.12, math.pi * 1.88, 10, INK)
    c.arc(x2, y - r - 8, r * 0.85, math.pi * 1.12, math.pi * 1.88, 10, INK)


def o_mouth(c, x, y, rx=15, ry=21):
    c.ellipse(x, y, rx + 4, ry + 4, INK)
    c.ellipse(x, y, rx, ry, (92, 30, 46))


def cheeks(c, x1, x2, y):
    c.ellipse(x1, y, 23, 13, (255, 140, 160), 140)
    c.ellipse(x2, y, 23, 13, (255, 140, 160), 140)


def rellipse(c, cx, cy, rx, ry, angle, color, alpha=255):
    pts = []
    for k in range(56):
        t = 2 * math.pi * k / 56
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * math.cos(angle) - ey * math.sin(angle),
                    cy + ex * math.sin(angle) + ey * math.cos(angle)))
    c.poly(pts, color, alpha)


def party_hat(c, x, y, tilt, color, stripe):
    tip = (x + tilt, y - 112)
    c.poly([(x - 48, y), (x + 48, y), tip], INK)
    c.poly([(x - 41, y - 4), (x + 41, y - 4), tip], color)
    for t in (0.34, 0.62):
        bx, by = x + tilt * t, y - 112 * t
        half = 41 * (1 - t)
        c.line(bx - half, by, bx + half, by, 15, stripe)
    c.circle(tip[0], tip[1], 19, INK)
    c.circle(tip[0], tip[1], 16, WHITE)


def maraca(c, hx, hy, bx, by, color, stripe):
    """Ball on a thick visible handle, gripped at (hx, hy), motion arcs."""
    for r, a0, a1 in ((64, math.pi * 1.02, math.pi * 1.5),
                      (80, math.pi * 1.1, math.pi * 1.42),
                      (64, -math.pi * 0.5, -math.pi * 0.02),
                      (80, -math.pi * 0.42, -math.pi * 0.1)):
        c.arc(bx, by, r, a0, a1, 7, stripe, 170)
    c.line(hx, hy, bx, by, 30, INK)
    c.line(hx, hy, bx, by, 19, (196, 138, 82))
    ang = math.atan2(by - hy, bx - hx)
    rellipse(c, bx, by, 50, 42, ang, INK)
    rellipse(c, bx, by, 45, 37, ang, color)
    # painted bands across the ball
    for off in (-20, 0, 20):
        px = bx + off * math.cos(ang)
        py = by + off * math.sin(ang)
        qx, qy = -math.sin(ang), math.cos(ang)
        half = 34 * math.sqrt(max(0.05, 1 - (off / 45) ** 2))
        c.line(px - qx * half, py - qy * half,
               px + qx * half, py + qy * half, 11, stripe)
    c.circle(bx - 16, by - 18, 9, WHITE, 220)


def zzz(c, x, y, s, alpha=210):
    c.line(x, y, x + s, y, 8, WHITE, alpha)
    c.line(x + s, y, x, y + s, 8, WHITE, alpha)
    c.line(x, y + s, x + s, y + s, 8, WHITE, alpha)


def note(c, x, y, col):
    c.ellipse(x, y, 22, 16, col)
    c.line(x + 19, y - 3, x + 19, y - 68, 10, col)
    c.poly([(x + 19, y - 68), (x + 54, y - 52), (x + 19, y - 34)], col)


def arm(c, x0, y0, x1, y1, color, hand_r=24):
    c.line(x0, y0, x1, y1, 36, INK)
    c.line(x0, y0, x1, y1, 25, color)
    c.circle(x1, y1, hand_r + 5, INK)
    c.circle(x1, y1, hand_r, color)


def draw():
    import random
    rng = random.Random(3)
    c = Canvas(W, H, NIGHT)

    # --- thin fridge frame, deep-night interior -------------------------
    c.rrect(24, 18, 976, 988, 36, FRAME_D)
    c.rrect(32, 26, 960, 972, 32, FRAME)
    c.rrect(58, 52, 908, 924, 22, WALL_B)
    c.vgrad(64, 58, 896, 912, WALL_T, WALL_B)
    # side walls falling into darkness
    c.poly([(58, 52), (122, 112), (122, 918), (58, 976)], SHADOW, 120)
    c.poly([(966, 52), (902, 112), (902, 918), (966, 976)], SHADOW, 120)
    c.rect(122, 112, 780, 806, (86, 128, 196), 34)
    # vignette: corners and edges sink into the night
    for i in range(8):
        a = 92 - i * 11
        c.rect(58 + i * 16, 52, 16, 924, SHADOW, a)
        c.rect(950 - i * 16, 52, 16, 924, SHADOW, a)
        c.rect(58, 52 + i * 14, 908, 14, SHADOW, a - 14)
        c.rect(58, 962 - i * 14, 908, 14, SHADOW, a - 20)

    # --- open door swung toward the viewer, right foreground ------------
    c.poly([(928, 52), (1024, 118), (1024, 928), (928, 976)],
           (30, 44, 80))
    c.poly([(944, 86), (1008, 134), (1008, 896), (944, 942)],
           (44, 62, 104))
    for yy in (300, 520, 740):  # door shelves, dim jars asleep on them
        c.line(948, yy, 1004, yy + 26, 10, (120, 148, 190))
        c.rrect(962, yy - 62, 34, 62, 8, (70, 92, 140))
        c.rrect(962, yy - 74, 34, 16, 6, (96, 118, 160))
    c.line(928, 52, 928, 976, 9, WARM, 200)   # lit door edge
    c.rrect(986, 430, 16, 190, 8, (150, 172, 200))  # handle

    # --- bulb: the one warm light in the dark ---------------------------
    for r, a in ((330, 20), (260, 28), (196, 38), (140, 50), (92, 64)):
        c.circle(512, 122, r, WARM, a)
    c.poly([(512, 138), (150, 812), (874, 812)], WARM, 44)
    c.poly([(512, 138), (300, 812), (724, 812)], WARM, 40)
    c.ellipse(512, 616, 440, 300, WARM, 30)  # halo behind the trio
    c.line(512, 52, 512, 92, 9, INK)
    c.rrect(492, 88, 40, 30, 7, INK)
    c.circle(512, 146, 36, INK)
    c.circle(512, 146, 31, (255, 230, 150))
    c.circle(500, 134, 10, WHITE)
    # light spilling in from the viewer's side, across the shelf front
    c.poly([(210, 1024), (820, 1024), (740, 812), (290, 812)], WARM, 30)

    # --- clock, big and glowing: exactly 3:00 ---------------------------
    c.circle(184, 196, 84, WARM, 60)
    c.circle(184, 196, 70, INK)
    c.circle(184, 196, 63, (255, 246, 220))
    for k in range(12):
        a = k * math.pi / 6
        c.line(184 + 49 * math.cos(a), 196 + 49 * math.sin(a),
               184 + 57 * math.cos(a), 196 + 57 * math.sin(a), 7, INK)
    c.line(184, 196, 184, 152, 12, INK)
    c.line(184, 196, 222, 196, 15, INK)
    c.circle(184, 196, 10, RED)

    # --- top shelf: dim sleepy jars, no faces to misread ----------------
    c.rect(122, 302, 780, 15, SHELF_D)
    c.rect(122, 302, 780, 7, SHELF)
    c.rrect(352, 212, 104, 90, 15, (86, 104, 150))
    c.rrect(361, 221, 86, 72, 12, (150, 62, 84))
    c.rrect(344, 194, 120, 26, 9, (168, 44, 58))
    for x in (386, 422):  # jam asleep
        c.arc(x, 248, 14, math.pi * 0.15, math.pi * 0.85, 7, INK)
    zzz(c, 282, 168, 27)
    zzz(c, 322, 128, 36, 160)
    # ketchup + mustard: plain labels, asleep, dimmed into the night
    c.poly([(622, 302), (634, 218), (654, 188), (682, 188), (702, 218),
            (714, 302)], (146, 48, 54))
    c.rrect(652, 162, 32, 30, 7, (210, 216, 226))
    c.rrect(640, 240, 56, 42, 9, (226, 210, 178))
    c.circle(668, 261, 11, (178, 52, 58))
    c.poly([(748, 302), (758, 226), (774, 198), (800, 198), (816, 226),
            (826, 302)], (178, 134, 42))
    c.rrect(772, 172, 30, 30, 7, INK)
    c.rrect(762, 246, 50, 38, 9, (226, 210, 178))
    c.circle(787, 265, 10, (190, 140, 40))

    # --- main shelf + long shadows thrown back by the door light --------
    c.rect(104, 812, 820, 20, SHELF_D)
    c.rect(104, 812, 820, 9, SHELF)
    # cast shadows on the back wall, stretched up-left
    c.poly([(128, 800), (140, 500), (338, 478), (356, 800)], SHADOW, 105)
    rellipse(c, 472, 578, 96, 222, -0.10, SHADOW, 105)
    c.poly([(618, 800), (640, 540), (862, 524), (868, 800)], SHADOW, 105)
    for x, rx in ((272, 150), (512, 132), (778, 158)):
        c.ellipse(x, 820, rx, 18, SHADOW, 130)
    c.ellipse(232, 818, 82, 14, WHITE, 215)  # spilled milk
    c.ellipse(168, 824, 34, 9, WHITE, 190)

    # ================= MILK (left, leaning, one foot kicked up) ==========
    arm(c, 178, 628, 102, 500, WHITE, 25)
    c.line(344, 790, 400, 742, 34, INK)      # lifted dance leg
    c.line(344, 790, 400, 742, 23, WHITE)
    rellipse(c, 404, 730, 37, 16, -0.5, INK)  # foot frozen mid-kick
    c.ellipse(222, 822, 40, 16, INK)          # standing foot
    c.poly([(168, 812), (146, 512), (376, 492), (398, 812)], INK)
    c.poly([(178, 804), (157, 521), (367, 502), (388, 804)], WHITE)
    c.poly([(146, 512), (262, 404), (376, 492)], INK)   # gable roof
    c.poly([(160, 504), (262, 422), (362, 488)], BLUE)
    c.poly([(262, 422), (362, 488), (262, 496)], (32, 84, 176))
    c.poly([(172, 692), (392, 682), (396, 756), (176, 764)], BLUE)
    c.ellipse(240, 722, 34, 21, WHITE)
    c.ellipse(330, 712, 25, 16, WHITE)
    c.ellipse(296, 742, 18, 12, WHITE)
    eyes(c, 226, 306, 592, 30)
    o_mouth(c, 266, 656, 14, 19)
    cheeks(c, 192, 340, 636)
    party_hat(c, 234, 468, -42, PURPLE, YELLOW)

    # ================= PICKLE (centre, leaning, maracas flying) ==========
    c.line(568, 786, 596, 810, 34, INK)       # toe-tap dance step
    c.line(568, 786, 596, 810, 23, GREEN)
    rellipse(c, 614, 814, 36, 15, -0.3, INK)
    c.line(458, 782, 450, 812, 34, INK)
    c.line(458, 782, 450, 812, 23, GREEN)
    c.ellipse(448, 822, 39, 16, INK)
    arm(c, 442, 572, 366, 472, GREEN, 23)
    arm(c, 584, 562, 668, 468, GREEN, 23)
    maraca(c, 366, 472, 322, 386, RED, YELLOW)
    maraca(c, 668, 468, 714, 384, TEAL, YELLOW)
    rellipse(c, 512, 600, 94, 218, -0.10, INK)
    rellipse(c, 512, 600, 87, 211, -0.10, GREEN)
    rellipse(c, 512, 632, 52, 150, -0.10, GREEN_L)
    c.ellipse(512, 632, 52, 150, GREEN_L, 90)
    for x, y in ((448, 512), (440, 606), (452, 700), (580, 500),
                 (588, 596), (576, 692)):
        c.circle(x, y, 10, GREEN_D, 180)
    eyes(c, 472, 552, 522, 30)
    o_mouth(c, 512, 588, 16, 22)
    cheeks(c, 446, 578, 566)
    c.poly([(512, 650), (456, 622), (456, 678)], INK)   # bow tie
    c.poly([(512, 650), (568, 622), (568, 678)], INK)
    c.poly([(512, 650), (464, 630), (464, 670)], RED)
    c.poly([(512, 650), (560, 630), (560, 670)], RED)
    c.circle(512, 650, 15, INK)
    c.circle(512, 650, 11, (190, 30, 48))
    party_hat(c, 528, 402, 34, YELLOW, PURPLE)

    # ================= CAKE (right, big shrug: "who, me?") ===============
    arm(c, 672, 686, 592, 606, PINK, 28)
    arm(c, 896, 672, 908, 572, PINK, 28)
    for px, py, s in ((592, 606, -1), (908, 572, 1)):  # open palms
        for dx, dy in ((-16, -26), (0, -32), (16, -26)):
            c.line(px, py - 8, px + dx * s, py + dy, 11, INK)
            c.line(px, py - 8, px + dx * s, py + dy, 7, PINK)
    c.ellipse(716, 822, 40, 16, INK)
    c.ellipse(842, 822, 40, 16, INK)
    c.poly([(655, 812), (676, 560), (902, 544), (906, 812)], INK)
    c.poly([(665, 804), (685, 569), (893, 554), (897, 804)], PINK)
    c.poly([(661, 700), (898, 692), (900, 726), (663, 732)], CREAM)
    c.poly([(663, 732), (900, 726), (902, 758), (664, 762)], CHOC)
    c.poly([(664, 762), (902, 758), (904, 804), (665, 804)], PINK_D)
    # frosting cap: short drips, face left clean below it
    c.ellipse(789, 556, 122, 38, INK)
    c.ellipse(789, 551, 115, 33, CREAM)
    for x, ln in ((706, 30), (760, 42), (818, 32), (866, 44)):
        c.rrect(x - 14, 551, 28, ln, 14, CREAM)
    c.line(852, 474, 876, 446, 8, GREEN_D)
    c.ellipse(884, 442, 15, 8, GREEN_D)
    c.circle(852, 502, 36, INK)
    c.circle(852, 502, 32, RED)
    c.circle(838, 488, 10, WHITE)
    eyes(c, 738, 820, 648, 29, look=(-11, -3))
    c.ellipse(874, 676, 22, 14, CREAM)   # one guilty smear, on the cheek
    c.ellipse(858, 664, 12, 8, CREAM)
    c.arc(779, 700, 17, math.pi * 1.08, math.pi * 1.92, 9, INK)  # wince
    cheeks(c, 706, 786, 686)

    # --- sparse confetti + two big notes, kept off the faces ------------
    confetti = [RED, YELLOW, TEAL, PURPLE, ORANGE, PINK_D]
    spots = [(108, 352), (150, 700), (116, 772), (196, 348), (420, 348),
             (596, 344), (846, 352), (896, 470), (92, 640), (420, 440),
             (612, 452), (160, 452), (640, 356), (380, 356),
             (96, 420), (700, 330), (250, 332)]
    for i, (x, y) in enumerate(spots):
        a = rng.uniform(0, math.pi)
        ln, wd = rng.uniform(24, 34), 12
        dx, dy = math.cos(a) * ln / 2, math.sin(a) * ln / 2
        px_, py_ = -math.sin(a) * wd / 2, math.cos(a) * wd / 2
        c.poly([(x - dx - px_, y - dy - py_), (x + dx - px_, y + dy - py_),
                (x + dx + px_, y + dy + py_), (x - dx + px_, y - dy + py_)],
               confetti[i % len(confetti)])
    note(c, 118, 438, PURPLE)
    note(c, 880, 396, TEAL)
    # --- bottom shelf: one big annoyed egg, sleepy cheese block ---------
    for cx, cy, rx, ry in ((218, 916, 58, 62), (512, 916, 58, 62)):
        c.ellipse(cx, cy, rx + 5, ry + 5, INK)
        c.ellipse(cx, cy, rx, ry, (255, 248, 232))
        for ex in (cx - 22, cx + 22):
            c.arc(ex, cy - 20, 15, math.pi * 0.15, math.pi * 0.85, 8, INK)
    c.ellipse(365, 904, 72, 78, INK)          # the annoyed egg, biggest
    c.ellipse(365, 904, 66, 72, (255, 248, 232))
    c.line(318, 866, 352, 884, 13, INK)       # heavy angled brows
    c.line(412, 866, 378, 884, 13, INK)
    c.circle(340, 902, 9, INK)
    c.circle(390, 902, 9, INK)
    c.arc(365, 948, 20, math.pi * 1.08, math.pi * 1.92, 10, INK)
    c.poly([(140, 976), (162, 922), (568, 922), (590, 976)], INK)
    c.poly([(150, 970), (170, 930), (560, 930), (580, 970)],
           (206, 168, 122))
    for x in (262, 365, 468):
        c.line(x, 936, x, 964, 8, (168, 132, 90))
    # cheese block with big holes, fast asleep
    c.rrect(632, 868, 272, 108, 18, INK)
    c.rrect(641, 877, 254, 90, 14, YELLOW)
    c.rect(641, 877, 254, 20, ORANGE)
    for x, y, r in ((700, 936, 21), (812, 944, 16), (862, 922, 13),
                    (756, 918, 12)):
        c.circle(x, y, r, (226, 158, 32))
    for ex in (726, 778):
        c.arc(ex, 912, 16, math.pi * 0.15, math.pi * 0.85, 8, INK)
    zzz(c, 856, 838, 26)
    return c


def main():
    png = draw().to_png_bytes()
    out = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    with open(out, "wb") as f:
        f.write(png)
    print(f"wrote {out} ({len(png)} bytes)")


if __name__ == "__main__":
    main()
