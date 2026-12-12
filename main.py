"""Day Five: the leftovers hold a support group at 3 a.m.

Writes one 1024x1024 PNG using only the standard library.
"""
import math
import os
import struct
import zlib

W = 1024
H = 1024
INK = (23, 42, 66)
WHITE = (255, 255, 255)
_BLEND_TABLES = {}


def blend(dst, src, a):
    return tuple(int(dst[i] * (1 - a) + src[i] * a) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def set(self, x, y, c):
        if 0 <= x < W and 0 <= y < H:
            i = (y * W + x) * 3
            self.px[i:i + 3] = bytes(c)

    def span(self, y, x0, x1, c, a=1.0):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0))
        x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        if a >= 1.0:
            i = (y * W + x0) * 3
            self.px[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)
        else:
            # Constant-colour blend via per-channel lookup tables.
            key = (c, round(a, 3))
            tables = _BLEND_TABLES.get(key)
            if tables is None:
                tables = [bytes(int(v * (1 - a) + c[ch] * a)
                                for v in range(256)) for ch in range(3)]
                _BLEND_TABLES[key] = tables
            i = (y * W + x0) * 3
            seg = bytes(self.px[i:i + (x1 - x0 + 1) * 3])
            out = bytearray(len(seg))
            for ch in range(3):
                out[ch::3] = seg[ch::3].translate(tables[ch])
            self.px[i:i + len(seg)] = out

    def rect(self, x0, y0, x1, y1, c, a=1.0):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, c, a)

    def ellipse(self, cx, cy, rx, ry, c, a=1.0):
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, cx - dx, cx + dx, c, a)

    def ring(self, cx, cy, rx, ry, c, inner, width=7):
        self.ellipse(cx, cy, rx, ry, c)
        self.ellipse(cx, cy, rx - width, ry - width, inner)

    def rrect(self, x0, y0, x1, y1, r, c, a=1.0):
        self.rect(x0 + r, y0, x1 - r, y1, c, a)
        self.rect(x0, y0 + r, x1, y1 - r, c, a)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, c, a)

    def polygon(self, pts, c, a=1.0):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if y0 == y1:
                    continue
                if min(y0, y1) <= y < max(y0, y1):
                    nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, nodes[i], nodes[i + 1], c, a)

    def line(self, x0, y0, x1, y1, c, width=7, a=1.0):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) / 3))
        r = width / 2
        for i in range(steps + 1):
            t = i / steps
            self.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, r, c, a)

    def polyline(self, pts, c, width=7, a=1.0):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                      c, width, a)

    def arc(self, cx, cy, rx, ry, a0, a1, c, width=6):
        pts = []
        n = 40
        for i in range(n + 1):
            t = a0 + (a1 - a0) * i / n
            pts.append((cx + rx * math.cos(t), cy + ry * math.sin(t)))
        self.polyline(pts, c, width)


FONT = {
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "3": ["####.", "....#", "....#", ".###.", "....#", "....#", "####."],
    "0": [".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    " ": ["....."] * 7,
}


def text(cv, s, cx, cy, scale, c):
    w = len(s) * 6 * scale - scale
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "#":
                    cv.rect(x + gx * scale, cy + gy * scale,
                            x + gx * scale + scale - 1,
                            cy + gy * scale + scale - 1, c)
        x += 6 * scale


def eye(cv, cx, cy, rx, ry, look=0, sad=False):
    cv.ellipse(cx, cy, rx, ry, WHITE)
    cv.ring(cx, cy, rx, ry, INK, WHITE, 4)
    cv.ellipse(cx + look, cy + 3, rx * 0.42, ry * 0.48, INK)
    cv.ellipse(cx + look - 3, cy - 3, 4, 5, WHITE)
    if sad:
        # Droopy upper lid instead of a brow: reads sad, never angry.
        cv.arc(cx, cy - ry * 0.25, rx, ry * 0.8, math.pi * 1.08,
               math.pi * 1.92, INK, 5)


def mouth_wobble(cv, cx, cy, w=34):
    pts = [(cx - w + i * w / 4, cy + (7 if i % 2 else -7)) for i in range(9)]
    cv.polyline(pts, INK, 6)


def tear(cv, cx, cy, s=1.0):
    cv.polygon([(cx, cy - 26 * s), (cx - 13 * s, cy + 8 * s),
                (cx + 13 * s, cy + 8 * s)], (84, 178, 240))
    cv.ellipse(cx, cy + 10 * s, 14 * s, 15 * s, (84, 178, 240))
    cv.ellipse(cx - 5 * s, cy + 6 * s, 4 * s, 6 * s, WHITE)


def heart(cv, cx, cy, s, c):
    cv.ellipse(cx - 13 * s, cy - 6 * s, 15 * s, 14 * s, c)
    cv.ellipse(cx + 13 * s, cy - 6 * s, 15 * s, 14 * s, c)
    cv.polygon([(cx - 26 * s, cy), (cx + 26 * s, cy), (cx, cy + 34 * s)], c)


def draw():
    cv = Canvas()
    # Night kitchen around the open fridge.
    for y in range(H):
        t = y / H
        cv.span(y, 0, W - 1, blend((10, 18, 44), (24, 38, 78), t))
    for sx, sy, sr in ((70, 90, 4), (950, 70, 5), (120, 220, 3),
                       (920, 260, 4), (60, 520, 3), (965, 560, 3)):
        cv.ellipse(sx, sy, sr, sr, (190, 220, 255))
    # Fridge shell and glowing cavity.
    cv.rrect(86, 46, 938, 978, 46, (196, 222, 236))
    cv.rrect(86, 46, 938, 978, 46, INK, 0.0)
    for y in range(78, 950):
        t = (y - 78) / 872
        cv.span(y, 118, 906, blend((232, 250, 255), (168, 216, 238), t))
    cv.rrect(104, 64, 920, 960, 34, INK, 0.0)
    cv.polyline([(104, 98), (104, 926), (138, 960), (886, 960),
                 (920, 926), (920, 98), (886, 64), (138, 64), (104, 98)],
                INK, 8)
    # Warm pool of light from the bulb.
    for i in range(5, 0, -1):
        cv.ellipse(512, 500, 110 + i * 62, 90 + i * 56,
                   (255, 240, 190), 0.07)
    # Fridge light: a caged bulb in the top corner, not a sun.
    cv.rrect(150, 92, 236, 138, 16, (255, 236, 160))
    cv.polyline([(162, 104), (224, 104), (224, 126), (162, 126),
                 (162, 104)], INK, 5)
    cv.line(180, 104, 180, 126, INK, 4)
    cv.line(206, 104, 206, 126, INK, 4)
    # Digital clock reading.
    cv.rrect(742, 92, 884, 150, 12, INK)
    text(cv, "3:00", 813, 104, 5, (120, 255, 210))
    # Top shelf with sleeping eggs and a jam jar.
    cv.rect(140, 318, 884, 334, (140, 190, 214))
    cv.rect(140, 318, 884, 324, WHITE)
    cv.polygon([(168, 318), (190, 252), (392, 252), (414, 318)],
               (196, 150, 105))
    cv.polyline([(168, 318), (190, 252), (392, 252), (414, 318)], INK, 6)
    for ex in (232, 292, 352):
        cv.ellipse(ex, 252, 30, 40, (255, 246, 226))
        cv.ring(ex, 252, 30, 40, INK, (255, 246, 226), 4)
        cv.arc(ex - 11, 252, 9, 6, 0.15, math.pi - 0.15, INK, 4)
        cv.arc(ex + 11, 252, 9, 6, 0.15, math.pi - 0.15, INK, 4)
    text(cv, "Z", 430, 196, 5, (90, 140, 190))
    text(cv, "Z", 462, 164, 7, (90, 140, 190))
    cv.rrect(690, 226, 782, 318, 18, (214, 64, 92))
    cv.rect(682, 206, 790, 232, (240, 190, 70))
    cv.polyline([(690, 244), (690, 300), (708, 318), (764, 318),
                 (782, 300), (782, 244)], INK, 6)
    cv.arc(722, 272, 10, 7, 0.15, math.pi - 0.15, INK, 4)
    cv.arc(752, 272, 10, 7, 0.15, math.pi - 0.15, INK, 4)
    cv.ellipse(737, 292, 7, 9, (120, 20, 44))
    # Flip chart behind the circle.
    cv.line(238, 560, 206, 700, INK, 9)
    cv.line(386, 560, 418, 700, INK, 9)
    cv.rrect(196, 384, 428, 566, 14, WHITE)
    cv.polyline([(210, 398), (414, 398), (414, 552), (210, 552),
                 (210, 398)], INK, 7)
    text(cv, "DAY 5", 312, 420, 6, (214, 64, 92))
    cv.line(244, 540, 380, 540, (250, 190, 70), 9)
    # Five tally marks: someone has been counting the days.
    for tx in (272, 296, 320, 344):
        cv.line(tx, 488, tx, 524, INK, 7)
    cv.line(262, 522, 354, 490, (214, 64, 92), 7)
    # Mid shelf on the right: a yogurt cup asleep through it all.
    cv.rect(560, 520, 884, 534, (140, 190, 214))
    cv.rect(560, 520, 884, 526, WHITE)
    cv.polygon([(640, 520), (652, 448), (742, 448), (754, 520)],
               (250, 240, 250))
    cv.polyline([(640, 520), (652, 448), (742, 448), (754, 520)], INK, 6)
    cv.rect(644, 430, 750, 452, (170, 120, 220))
    cv.arc(678, 486, 10, 7, 0.15, math.pi - 0.15, INK, 4)
    cv.arc(712, 486, 10, 7, 0.15, math.pi - 0.15, INK, 4)
    cv.ellipse(695, 504, 8, 6, (120, 80, 170))
    text(cv, "Z", 772, 420, 5, (90, 140, 190))
    # A cheese wedge snoring beside it.
    cv.polygon([(800, 520), (884, 520), (884, 452)], (250, 205, 80))
    cv.polyline([(800, 520), (884, 520), (884, 452), (800, 520)], INK, 6)
    for hx, hy, hr in ((852, 500, 13), (868, 472, 9), (828, 508, 8)):
        cv.ellipse(hx, hy, hr, hr, (232, 170, 50))
    cv.arc(856, 492, 9, 6, 0.15, math.pi - 0.15, INK, 4)
    # Rug and floor shadows.
    cv.ellipse(512, 884, 372, 74, (96, 150, 190))
    cv.ellipse(512, 878, 340, 62, (126, 184, 220))
    for sx in (212, 372, 512, 664, 822):
        cv.ellipse(sx, 902, 82, 20, (70, 120, 160), 0.55)

    # --- Broccoli facilitator with clipboard (left) ---
    cv.polygon([(196, 884), (214, 736), (252, 736), (272, 884)],
               (126, 196, 110))
    cv.polyline([(196, 884), (214, 736), (252, 736), (272, 884)], INK, 6)
    for bx, by, br in ((188, 690, 52), (234, 646, 62), (282, 690, 52),
                       (212, 724, 46), (260, 724, 46)):
        cv.ellipse(bx, by, br, br * 0.88, (52, 160, 84))
    for bx, by, br in ((188, 690, 52), (234, 646, 62), (282, 690, 52)):
        cv.arc(bx, by, br, br * 0.88, math.pi, 2 * math.pi, INK, 5)
    eye(cv, 214, 700, 17, 21, look=6)
    eye(cv, 256, 700, 17, 21, look=6)
    cv.arc(235, 724, 20, 13, 0.2, math.pi - 0.2, INK, 6)
    cv.rrect(262, 764, 348, 884, 10, (170, 116, 72))
    cv.rrect(276, 780, 334, 868, 6, WHITE)
    cv.rect(292, 752, 318, 776, (120, 130, 145))
    for ly in (800, 824, 848):
        cv.line(286, ly, 324, ly, (150, 170, 195), 5)
    cv.line(258, 790, 300, 822, (52, 160, 84), 15)
    cv.ellipse(304, 824, 15, 13, (52, 160, 84))

    # --- Pizza slice, patting the guest of honour ---
    cv.polygon([(372, 884), (306, 646), (438, 646)], (250, 198, 92))
    cv.polyline([(372, 884), (306, 646), (438, 646), (372, 884)], INK, 7)
    cv.rrect(292, 612, 452, 664, 26, (222, 146, 74))
    cv.polyline([(306, 638), (438, 638)], INK, 5)
    for px, py in ((330, 770), (404, 796), (366, 838)):
        cv.ellipse(px, py, 25, 25, (196, 58, 58))
        cv.ring(px, py, 25, 25, (150, 40, 44), (205, 70, 66), 4)
    eye(cv, 350, 690, 16, 20, look=7, sad=True)
    eye(cv, 394, 690, 16, 20, look=7, sad=True)
    cv.arc(372, 748, 18, 12, math.pi + 0.3, 2 * math.pi - 0.3, INK, 6)
    cv.line(414, 760, 478, 724, (222, 146, 74), 16)
    cv.ellipse(484, 722, 17, 14, (222, 146, 74))

    # --- The forgotten container, centre stage ---
    cv.polygon([(420, 896), (448, 690), (580, 690), (608, 896)],
               (240, 244, 248))
    cv.polyline([(420, 896), (448, 690), (580, 690), (608, 896)], INK, 8)
    cv.polygon([(448, 690), (580, 690), (596, 896), (432, 896)],
               (214, 232, 242), 0.65)
    # Peeling date sticker.
    cv.polygon([(548, 800), (592, 788), (596, 830), (552, 842)],
               (244, 114, 152))
    cv.line(556, 812, 588, 804, WHITE, 5)
    cv.line(558, 826, 586, 818, WHITE, 5)
    # Lid tipped back, mold hair spilling out.
    cv.polygon([(430, 692), (452, 620), (586, 606), (600, 690)],
               (150, 205, 228))
    cv.polyline([(430, 692), (452, 620), (586, 606), (600, 690)], INK, 7)
    for mx, my, mr in ((470, 648, 24), (514, 632, 30), (556, 648, 24),
                       (492, 664, 20), (538, 664, 20)):
        cv.ellipse(mx, my, mr, mr * 0.75, (120, 205, 120))
    for mx, my in ((486, 640), (528, 626), (552, 654), (500, 660)):
        cv.ellipse(mx, my, 7, 6, (52, 140, 70))
    # Big teary eyes and a wobbling mouth.
    eye(cv, 482, 742, 27, 34, sad=True)
    eye(cv, 548, 742, 27, 34, sad=True)
    cv.ellipse(482, 762, 24, 13, (170, 220, 250), 0.8)
    cv.ellipse(548, 762, 24, 13, (170, 220, 250), 0.8)
    mouth_wobble(cv, 515, 812, 36)
    tear(cv, 446, 786, 1.0)
    tear(cv, 586, 800, 0.85)
    cv.ellipse(452, 792, 18, 11, (250, 170, 180), 0.75)
    cv.ellipse(578, 792, 18, 11, (250, 170, 180), 0.75)
    # One arm clutching a tissue.
    cv.line(446, 812, 404, 856, (150, 205, 228), 16)
    for tx, ty, tr in ((392, 838, 24), (416, 826, 20), (404, 858, 22)):
        cv.ellipse(tx, ty, tr, tr * 0.8, WHITE)
    cv.arc(404, 840, 26, 20, math.pi * 0.9, math.pi * 1.7, INK, 4)
    # A tiny fly doing laps.
    for fx, fy in ((596, 590), (618, 576), (642, 570)):
        cv.ellipse(fx, fy, 4, 4, (120, 150, 180))
    cv.ellipse(664, 574, 10, 8, INK)
    cv.ellipse(656, 563, 11, 5, WHITE, 0.9)
    cv.ellipse(672, 563, 11, 5, WHITE, 0.9)

    # --- Milk carton offering a fresh tissue ---
    cv.polygon([(618, 896), (618, 700), (664, 640), (714, 700),
                (714, 896)], (250, 252, 255))
    cv.polyline([(618, 896), (618, 700), (664, 640), (714, 700),
                 (714, 896)], INK, 7)
    cv.polygon([(618, 700), (714, 700), (714, 896), (618, 896)],
               (96, 170, 230), 0.30)
    cv.polygon([(618, 700), (664, 640), (664, 700)], (170, 215, 245))
    cv.line(664, 640, 664, 896, INK, 4)
    cv.rect(618, 786, 714, 830, (64, 140, 220))
    cv.ellipse(666, 808, 20, 16, WHITE)
    cv.ellipse(640, 862, 16, 11, (64, 140, 220))
    cv.ellipse(692, 852, 12, 9, (64, 140, 220))
    eye(cv, 646, 736, 16, 20, look=-7, sad=True)
    eye(cv, 688, 736, 16, 20, look=-7, sad=True)
    cv.arc(667, 772, 16, 10, math.pi + 0.3, 2 * math.pi - 0.3, INK, 6)
    cv.line(624, 800, 574, 786, (96, 170, 230), 16)
    for tx, ty, tr in ((562, 772, 23), (586, 760, 19), (574, 790, 21)):
        cv.ellipse(tx, ty, tr, tr * 0.8, WHITE)
    cv.arc(574, 774, 25, 19, math.pi * 0.9, math.pi * 1.7, INK, 4)

    # --- Pickle jar, quietly holding the tissue box ---
    cv.rrect(748, 648, 896, 896, 30, (190, 232, 210))
    cv.polyline([(762, 664), (882, 664), (896, 700), (896, 862),
                 (862, 896), (782, 896), (748, 862), (748, 700),
                 (762, 664)], INK, 7)
    cv.rect(742, 612, 902, 652, (214, 64, 92))
    cv.polyline([(742, 632), (902, 632)], INK, 5)
    for px, py, tilt in ((792, 760, -14), (842, 748, 12), (818, 828, 4)):
        cv.ellipse(px, py, 30, 62, (74, 170, 92))
        cv.ellipse(px - 8, py - 18, 8, 22, (140, 215, 150))
        for dy in (-30, 0, 30):
            cv.ellipse(px + 10, py + dy, 5, 5, (52, 140, 70))
    eye(cv, 796, 706, 16, 20, look=-7, sad=True)
    eye(cv, 842, 706, 16, 20, look=-7, sad=True)
    cv.arc(819, 744, 17, 11, math.pi + 0.3, 2 * math.pi - 0.3, INK, 6)
    cv.rrect(726, 824, 852, 892, 10, (244, 170, 196))
    cv.polyline([(726, 838), (852, 838), (852, 892), (726, 892),
                 (726, 838)], INK, 6)
    for tx, ty, tr in ((778, 806, 22), (802, 792, 20), (792, 820, 24)):
        cv.ellipse(tx, ty, tr, tr * 0.85, WHITE)
    cv.arc(792, 804, 26, 21, math.pi * 0.95, math.pi * 1.8, INK, 4)
    cv.line(752, 800, 728, 848, (74, 170, 92), 15)

    # Crumpled tissues and a steaming mug on the rug.
    for tx, ty in ((330, 922), (612, 930), (700, 916)):
        cv.ellipse(tx, ty, 26, 15, WHITE)
        cv.arc(tx, ty - 4, 18, 10, math.pi, 2 * math.pi, (170, 195, 215), 4)
    cv.rrect(238, 912, 296, 952, 8, (250, 190, 70))
    cv.arc(306, 932, 14, 13, -1.2, 1.2, (250, 190, 70), 8)
    cv.polyline([(256, 900), (248, 882), (260, 866)], (150, 190, 220), 5)
    cv.polyline([(278, 900), (270, 882), (282, 866)], (150, 190, 220), 5)
    heart(cv, 512, 556, 0.7, (244, 114, 152))
    return cv


def png_bytes(cv):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(cv.px[y * W * 3:(y + 1) * W * 3])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    data = png_bytes(draw())
    targets = []
    env = os.environ.get("ENTRY_OUT")
    if env:
        targets.append(env if env.endswith(".png")
                       else os.path.join(env, "entry.png"))
    targets.extend(["/output/entry.png", "output/entry.png", "entry.png"])
    for path in targets:
        try:
            folder = os.path.dirname(path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(path, "wb") as fh:
                fh.write(data)
            os.chmod(path, 0o644)
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
