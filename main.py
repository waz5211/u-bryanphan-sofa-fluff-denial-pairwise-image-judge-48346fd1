#!/usr/bin/env python3
"""Proud golden retriever amid exploded sofa cushion fluff.

Pure standard library. Renders at 2x supersampling with hand-rolled
scanline rasterizers, box-downsamples to 1024x1024, encodes PNG via
zlib + struct.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
RW, RH = W * SS, H * SS


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(RW * RH * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= RH:
            return
        x0 = max(0, int(x0))
        x1 = min(RW - 1, int(x1))
        if x1 < x0:
            return
        i = (y * RW + x0) * 3
        n = x1 - x0 + 1
        self.px[i:i + n * 3] = bytes(col) * n

    def span_alpha(self, y, x0, x1, col, alpha):
        if y < 0 or y >= RH:
            return
        x0 = max(0, int(x0))
        x1 = min(RW - 1, int(x1))
        px = self.px
        ia = 1.0 - alpha
        r, g, b = col
        i = (y * RW + x0) * 3
        for _ in range(x0, x1 + 1):
            px[i] = int(px[i] * ia + r * alpha)
            px[i + 1] = int(px[i + 1] * ia + g * alpha)
            px[i + 2] = int(px[i + 2] * ia + b * alpha)
            i += 3

    def rect(self, x, y, w, h, col):
        x0, x1 = x * SS, (x + w) * SS - 1
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(yy, x0, x1, col)

    def ellipse(self, cx, cy, rx, ry, col, alpha=None):
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0, y1 = int(cy - ry), int(cy + ry)
        for y in range(y0, y1 + 1):
            t = (y - cy) / ry
            if t < -1 or t > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            if alpha is None:
                self.span(y, cx - dx, cx + dx, col)
            else:
                self.span_alpha(y, cx - dx, cx + dx, col, alpha)

    def circle(self, cx, cy, r, col, alpha=None):
        self.ellipse(cx, cy, r, r, col, alpha)

    def poly(self, pts, col, alpha=None):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if y1p == y2p:
                    continue
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                if alpha is None:
                    self.span(y, xs[i], xs[i + 1], col)
                else:
                    self.span_alpha(y, xs[i], xs[i + 1], col, alpha)

    def ellipse_rot(self, cx, cy, rx, ry, deg, col, alpha=None):
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(48):
            t = 2 * math.pi * i / 48
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
        self.poly(pts, col, alpha)

    def rrect(self, x, y, w, h, r, col):
        self.rect(x + r, y, w - 2 * r, h, col)
        self.rect(x, y + r, w, h - 2 * r, col)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, col)

    def capsule(self, x1, y1, x2, y2, r, col, alpha=None):
        dx, dy = x2 - x1, y2 - y1
        ln = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / ln * r, dx / ln * r
        self.poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                   (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
        self.circle(x1, y1, r, col, alpha)
        self.circle(x2, y2, r, col, alpha)

    def polyline(self, pts, r, col, alpha=None, closed=False):
        seq = list(pts) + ([pts[0]] if closed else [])
        for i in range(len(seq) - 1):
            self.capsule(seq[i][0], seq[i][1], seq[i + 1][0], seq[i + 1][1],
                         r, col, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, r, col, alpha=None):
        steps = max(8, int(abs(a1 - a0) / 6))
        pts = []
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.polyline(pts, r, col, alpha)


# palette
INK = C("#4a3220")          # warm brown outline
WALL_T, WALL_B = C("#f9ecd4"), C("#f0d9b4")
FLOOR = [C("#c98d5a"), C("#bd814e"), C("#d19866"), C("#b57a47")]
SOFA = C("#4e7d86")
SOFA_D = C("#3c646e")
SOFA_L = C("#63949d")
SOFA_XD = C("#2e4e56")
FUR = C("#e8a94e")
FUR_L = C("#f6c878")
FUR_XL = C("#fbe3ae")
CREAM = C("#fff3d9")
FUR_D = C("#c97f30")
FUR_XD = C("#a8641f")
FLUFF = C("#ffffff")
FLUFF_SH = C("#d9e2ea")
FLUFF_MD = C("#eef3f7")
RED = C("#c94f42")


def fluff(cv, cx, cy, s, flip=1, squash=1.0):
    """A cloud-like puff of cushion stuffing."""
    blobs = [(dx * flip, dy * squash, r) for dx, dy, r in
             [(0, 0, 1.0), (-0.75, 0.18, 0.72), (0.78, 0.15, 0.75),
              (-0.38, -0.42, 0.66), (0.42, -0.4, 0.7), (0.02, 0.38, 0.8),
              (-1.15, 0.42, 0.5), (1.18, 0.4, 0.52)]]
    for dx, dy, r in blobs:
        cv.circle(cx + dx * s, cy + dy * s + s * 0.16, r * s, FLUFF_SH)
    for dx, dy, r in blobs:
        cv.circle(cx + dx * s, cy + dy * s, r * s, FLUFF)
    for dx, dy, r in blobs[:5]:
        cv.circle(cx + dx * s - r * s * 0.25, cy + dy * s - r * s * 0.3,
                  r * s * 0.55, FLUFF_MD)
    cv.arc(cx - 0.3 * s, cy + 0.28 * s, 0.42 * s, 0.3 * s, 15, 150,
           max(1.6, s * 0.07), FLUFF_SH)
    cv.arc(cx + 0.45 * s, cy + 0.34 * s, 0.34 * s, 0.24 * s, 20, 145,
           max(1.6, s * 0.07), FLUFF_SH)


def feather(cv, cx, cy, ln, deg):
    cv.ellipse_rot(cx, cy, ln, ln * 0.34, deg, FLUFF)
    cv.ellipse_rot(cx, cy, ln * 0.82, ln * 0.2, deg, FLUFF_MD)
    a = math.radians(deg)
    cv.capsule(cx - ln * math.cos(a), cy - ln * math.sin(a),
               cx + ln * 1.15 * math.cos(a), cy + ln * 1.15 * math.sin(a),
               1.8, C("#c8b490"))


def draw(cv):
    # ---- wall with warm gradient + subtle vertical stripes
    for y in range(0, 748):
        t = y / 748
        cv.rect(0, y, W, 1, mix(WALL_T, WALL_B, t))
    for x in range(40, W, 92):
        cv.rect(x, 0, 26, 748, C("#f4e2c2"))
    # baseboard
    cv.rect(0, 716, W, 34, C("#e6cda3"))
    cv.rect(0, 716, W, 5, C("#d9ba8a"))

    # ---- crooked picture frame (right), knocked askew by the blast
    def frame(cx, cy, w, h, deg, inner):
        a = math.radians(deg)
        ca, sa = math.cos(a), math.sin(a)
        def P(dx, dy):
            return (cx + dx * ca - dy * sa, cy + dx * sa + dy * ca)
        cv.poly([P(-w/2+6, -h/2+10), P(w/2+6, -h/2+10),
                 P(w/2+6, h/2+10), P(-w/2+6, h/2+10)], C("#000000"), alpha=0.10)
        cv.poly([P(-w/2, -h/2), P(w/2, -h/2), P(w/2, h/2), P(-w/2, h/2)],
                C("#8a5a33"))
        cv.poly([P(-w/2+13, -h/2+13), P(w/2-13, -h/2+13),
                 P(w/2-13, h/2-13), P(-w/2+13, h/2-13)], inner)
        return P
    P = frame(806, 168, 252, 196, 7, C("#bfe0e8"))
    # little landscape inside: sun + hills + house
    sx, sy = P(-62, -42)
    cv.circle(sx, sy, 26, C("#f7c948"))
    cv.poly([P(-113, 84), P(-40, -6), P(30, 84)], C("#7fb069"))
    cv.poly([P(-10, 84), P(62, 4), P(113, 84)], C("#5d9153"))
    hx, hy = P(38, 30)
    cv.rect(hx - 24, hy, 48, 40, C("#fff6e3"))
    cv.poly([(hx - 30, hy + 2), (hx, hy - 26), (hx + 30, hy + 2)], RED)
    # small straight frame left with a bone portrait
    P2 = frame(196, 150, 168, 140, -3, C("#fdf3dd"))
    bx, by = P2(0, 0)
    cv.capsule(bx - 34, by + 16, bx + 34, by - 16, 11, C("#e8d9b8"))
    for dx, dy in ((-40, 8), (-34, 26), (40, -8), (34, -26)):
        cv.circle(bx + dx, by + dy, 14, C("#e8d9b8"))
    cv.capsule(bx - 34, by + 16, bx + 34, by - 16, 3, C("#d9c49a"))

    # ---- floor: warm planks
    bands = [(748, 800), (800, 858), (858, 924), (924, 1024)]
    for i, (y0, y1) in enumerate(bands):
        cv.rect(0, y0, W, y1 - y0, FLOOR[i % len(FLOOR)])
        cv.rect(0, y0, W, 4, C("#9a6538"))
        for j, x in enumerate(range((i * 173) % 300 - 60, W, 300)):
            cv.rect(x, y0 + 4, 4, y1 - y0 - 4, C("#a56f3e"))
        for gx in range(30 + i * 61, W, 210):
            cv.capsule(gx, (y0 + y1) // 2 + 8, gx + 90,
                       (y0 + y1) // 2 + 4, 2.2, C("#b57a47"), alpha=0.55)

    # ---- rug
    cv.ellipse(512, 912, 448, 104, C("#a8574a"))
    cv.ellipse(512, 912, 420, 92, C("#c06a58"))
    cv.ellipse(512, 912, 356, 72, C("#cf7d68"))
    cv.ellipse(512, 912, 356, 72, C("#000000"), alpha=0.0)
    for ang in range(0, 360, 24):
        a = math.radians(ang)
        x, y = 512 + 388 * math.cos(a), 912 + 82 * math.sin(a)
        cv.circle(x, y, 7, C("#e8b48c"))

    # ---- floor lamp, left, shade knocked crooked
    cv.ellipse(84, 806, 62, 15, C("#000000"), alpha=0.14)
    cv.capsule(84, 800, 84, 470, 7, C("#7a5a3a"))
    cv.ellipse(84, 802, 46, 12, C("#8a6a44"))
    cv.poly([(34, 492), (134, 466), (116, 376), (54, 392)], C("#f2c879"))
    cv.poly([(34, 492), (134, 466), (128, 438), (42, 462)], C("#e0aa52"))
    cv.ellipse(84, 478, 52, 14, C("#ffe9b0"), alpha=0.75)

    # ================= SOFA =================
    cv.ellipse(512, 806, 452, 40, C("#000000"), alpha=0.16)
    # backrest
    cv.rrect(128, 372, 768, 268, 56, SOFA_D)
    cv.rrect(142, 384, 740, 244, 48, SOFA)
    cv.rrect(142, 384, 740, 60, 30, SOFA_L)
    # back cushions
    for cx in (322, 512, 702):
        cv.rrect(cx - 110, 402, 220, 200, 38, SOFA_XD)
        cv.rrect(cx - 104, 408, 208, 188, 36, SOFA_L)
        cv.rrect(cx - 92, 420, 184, 164, 30, mix(SOFA_L, C("#ffffff"), 0.16))
        cv.circle(cx, 500, 9, SOFA_D)
        cv.arc(cx, 500, 66, 52, 200, 340, 4, SOFA_D, alpha=0.5)
    # arms
    for x in (96, 824):
        cv.rrect(x, 486, 104, 268, 44, SOFA_D)
        cv.rrect(x + 10, 496, 84, 248, 36, SOFA)
        cv.ellipse(x + 52, 512, 44, 26, SOFA_L)
    for x in (96, 824):
        cv.capsule(x + 52, 560, x + 52, 724, 4, SOFA_D, alpha=0.65)
    # seat base
    cv.rrect(168, 606, 688, 150, 30, SOFA_D)
    # left seat cushion (intact, slightly askew)
    cv.poly([(196, 640), (496, 628), (500, 716), (200, 724)], SOFA_L)
    cv.poly([(210, 648), (484, 638), (486, 706), (214, 712)],
            mix(SOFA_L, C("#ffffff"), 0.14))
    cv.polyline([(196, 640), (496, 628), (500, 716), (200, 724)], 5,
                SOFA_XD, closed=True)
    cv.capsule(214, 652, 478, 642, 5, C("#ffffff"), alpha=0.35)
    # right seat cushion: EXPLODED
    cv.poly([(524, 628), (828, 640), (824, 724), (520, 716)], SOFA_L)
    cv.polyline([(524, 628), (828, 640), (824, 724), (520, 716)], 5,
                SOFA_XD, closed=True)
    # jagged tear hole
    hole = [(586, 646), (640, 626), (672, 654), (726, 634), (754, 668),
            (806, 658), (796, 702), (740, 696), (714, 722), (662, 702),
            (628, 720), (598, 690), (560, 694), (574, 662)]
    cv.poly(hole, C("#27414a"))
    cv.poly([(x, y + 7) for x, y in hole], C("#16282f"))
    # stuffing bursting up out of the tear
    fluff(cv, 688, 622, 56)
    fluff(cv, 600, 648, 40, flip=-1)
    fluff(cv, 780, 646, 42)
    fluff(cv, 690, 578, 36, flip=-1)
    # jagged torn rim + fabric flaps peeled back over the stuffing
    cv.polyline(hole, 6, SOFA_XD, closed=True)
    cv.poly([(586, 646), (640, 626), (618, 596), (562, 610)], SOFA_D)
    cv.poly([(754, 668), (806, 658), (836, 612), (784, 606)], SOFA_D)
    cv.poly([(714, 722), (740, 696), (776, 732), (728, 748)], SOFA_D)
    cv.poly([(598, 690), (628, 720), (592, 742), (566, 712)], SOFA_D)
    for fx, fy in ((600, 620), (812, 634), (750, 724)):
        cv.capsule(fx, fy, fx + 14, fy - 16, 3, SOFA_L)
    # a spring poking out, boinging
    pts = []
    for i in range(51):
        t = i / 50
        pts.append((756 + 62 * t, 648 - 96 * t + 16 * math.sin(t * 24)))
    cv.polyline(pts, 5.5, C("#8b99a5"))
    cv.polyline(pts, 2.2, C("#e2e9ef"))
    # sofa feet
    for x in (150, 830):
        cv.rect(x, 748, 34, 34, C("#6e4a2c"))
    # throw pillow knocked onto the floor
    cv.ellipse(196, 828, 96, 24, C("#000000"), alpha=0.14)
    cv.poly([(128, 772), (252, 748), (282, 824), (158, 848)], C("#e0a458"))
    cv.poly([(146, 780), (244, 760), (266, 818), (168, 836)], C("#ecb56e"))
    cv.circle(206, 798, 10, C("#c98a3e"))

    # fluff on sofa + arms
    fluff(cv, 250, 664, 30)
    fluff(cv, 430, 612, 26)
    fluff(cv, 862, 520, 30)
    fluff(cv, 150, 512, 26)
    fluff(cv, 512, 442, 24)

    # ================= DOG =================
    # soft shadow
    cv.ellipse(512, 928, 252, 46, C("#000000"), alpha=0.20)
    # tail sweeping out to the right, mid-wag, with motion arcs
    cv.arc(748, 818, 132, 108, -76, -6, 5, C("#c49a72"))
    cv.arc(748, 818, 162, 134, -70, -14, 5, C("#d3ae85"))
    tail = [(632, 850), (700, 886), (772, 884), (828, 840), (852, 778),
            (844, 722), (812, 700), (784, 736), (756, 792), (706, 830),
            (648, 822)]
    cv.poly(tail, FUR_D)
    tail2 = [(644, 844), (704, 872), (766, 868), (814, 830), (836, 776),
             (830, 730), (810, 716), (788, 748), (760, 798), (708, 826),
             (654, 818)]
    cv.poly(tail2, FUR)
    cv.poly([(784, 736), (812, 700), (844, 722), (852, 778), (828, 824),
             (800, 792), (788, 762)], FUR_L)
    cv.poly([(800, 726), (818, 712), (836, 738), (834, 776), (812, 766)],
            FUR_XL)
    for i in range(4):
        cv.capsule(700 + i * 30, 852 - i * 12, 742 + i * 28, 818 - i * 22,
                   4, FUR_D, alpha=0.55)

    # haunches (sitting base)
    cv.ellipse(372, 838, 128, 104, FUR_D)
    cv.ellipse(652, 838, 128, 104, FUR_D)
    cv.ellipse(380, 830, 112, 94, FUR)
    cv.ellipse(644, 830, 112, 94, FUR)
    cv.ellipse(356, 796, 66, 52, FUR_L)
    cv.ellipse(668, 796, 66, 52, FUR_L)
    cv.arc(386, 842, 92, 78, 96, 196, 5, FUR_D, alpha=0.6)
    cv.arc(638, 842, 92, 78, -16, 84, 5, FUR_D, alpha=0.6)
    # hind paws peeking out front
    for cx in (322, 702):
        cv.ellipse(cx, 926, 66, 30, INK)
        cv.ellipse(cx, 922, 62, 27, FUR_L)
        for dx in (-24, 0, 24):
            cv.capsule(cx + dx, 912, cx + dx, 928, 3.2, FUR_XD)
    # torso: proud upright chest
    torso = [(398, 902), (402, 716), (428, 596), (470, 540), (554, 540),
             (596, 596), (622, 716), (626, 902)]
    cv.poly([(x + (10 if x > 512 else -10), y) for x, y in torso], FUR_D)
    cv.poly(torso, FUR)
    # cream chest bib with jagged fur edge
    bib = [(512, 560), (566, 612), (578, 700), (556, 760), (574, 812),
           (536, 852), (548, 896), (512, 916), (476, 896), (488, 852),
           (450, 812), (468, 760), (446, 700), (458, 612)]
    cv.poly(bib, CREAM)
    cv.poly([(x, y) for x, y in bib[:7]] + [(512, 700)], C("#ffffff"),
            alpha=0.35)
    # chest fur strokes
    for x, y in [(512, 668), (496, 736), (528, 800)]:
        cv.poly([(x - 20, y), (x + 20, y), (x, y + 34)], C("#f3dfb4"))
    # side shading + highlight strokes on torso
    cv.poly([(402, 716), (428, 596), (462, 560), (452, 760), (436, 902),
             (398, 902)], FUR_D, alpha=0.55)
    cv.poly([(622, 716), (596, 596), (562, 560), (572, 760), (588, 902),
             (626, 902)], FUR_D, alpha=0.55)
    for x, y in ((440, 640), (448, 720), (584, 640), (576, 720)):
        cv.capsule(x, y, x + (8 if x < 512 else -8), y + 44, 5, FUR_L,
                    alpha=0.8)

    # front legs straight and prim
    for cx in (452, 572):
        cv.rrect(cx - 40, 700, 80, 208, 34, FUR_D)
        cv.rrect(cx - 34, 700, 68, 208, 30, FUR_L)
        cv.rrect(cx - 34, 700, 24, 208, 12, FUR_XL)
        cv.ellipse(cx, 916, 46, 26, INK)
        cv.ellipse(cx, 912, 42, 23, CREAM)
        for dx in (-16, 0, 16):
            cv.capsule(cx + dx, 904, cx + dx, 918, 3.2, FUR_XD)

    # ---- head, held high
    # ears first (long, floppy, darker)
    for sgn in (-1, 1):
        ear = [(512 + sgn * 84, 322), (512 + sgn * 138, 336),
               (512 + sgn * 172, 392), (512 + sgn * 184, 470),
               (512 + sgn * 172, 542), (512 + sgn * 140, 590),
               (512 + sgn * 108, 572), (512 + sgn * 92, 500),
               (512 + sgn * 86, 412)]
        cv.poly(ear, FUR_XD)
        ear2 = [(512 + sgn * 96, 348), (512 + sgn * 140, 364),
                (512 + sgn * 164, 410), (512 + sgn * 172, 476),
                (512 + sgn * 160, 536), (512 + sgn * 136, 570),
                (512 + sgn * 110, 548), (512 + sgn * 100, 484),
                (512 + sgn * 96, 414)]
        cv.poly(ear2, FUR_D)
        for i in range(3):
            cv.capsule(512 + sgn * (116 + i * 16), 400 + i * 8,
                       512 + sgn * (124 + i * 14), 520, 5, FUR_XD, alpha=0.55)
        cv.capsule(512 + sgn * 104, 380, 512 + sgn * 112, 500, 6, FUR_L,
                   alpha=0.7)
    # skull / cheeks
    cv.ellipse(512, 428, 148, 142, FUR_D)
    cv.ellipse(512, 420, 140, 136, FUR)
    cv.ellipse(512, 372, 104, 84, FUR_L)
    cv.ellipse(430, 492, 62, 58, FUR_L)
    cv.ellipse(594, 492, 62, 58, FUR_L)
    # cheek fur tufts
    for sgn in (-1, 1):
        cv.poly([(512 + sgn * 128, 470), (512 + sgn * 168, 512),
                 (512 + sgn * 120, 528)], FUR)
        cv.poly([(512 + sgn * 118, 528), (512 + sgn * 152, 566),
                 (512 + sgn * 104, 572)], FUR_L)
    # forehead highlight + a few fur strokes
    cv.ellipse(488, 336, 62, 34, FUR_XL, alpha=0.8)
    for x, y in ((470, 318), (512, 306), (554, 318)):
        cv.capsule(x, y, x + 4, y + 22, 4.5, FUR_D, alpha=0.5)
    # muzzle
    cv.ellipse(512, 508, 86, 64, FUR_XL)
    cv.ellipse(512, 496, 74, 52, CREAM)
    cv.ellipse(468, 528, 34, 26, C("#ffffff"), alpha=0.6)
    # nose
    cv.ellipse(512, 472, 34, 25, C("#3a2a22"))
    cv.ellipse(500, 463, 13, 8, C("#7a6258"))
    cv.ellipse(524, 480, 8, 6, C("#241a15"))
    cv.ellipse(500, 480, 8, 6, C("#241a15"))
    # philtrum + smug sideways smirk
    cv.capsule(512, 494, 512, 516, 4, INK)
    cv.arc(488, 508, 30, 22, 18, 128, 5, INK)          # left mouth curve
    cv.arc(534, 504, 34, 24, 30, 150, 5, INK)          # right, lifted smirk
    cv.capsule(564, 516, 580, 502, 5, INK)             # smirk flick
    # whisker dots
    for dx, dy in ((-44, 500), (-56, 514), (-40, 520), (44, 500),
                   (56, 514), (40, 520)):
        cv.circle(512 + dx, dy, 3, C("#c9a06a"))
    # eyes glancing innocently up-left, brows raised
    for cx in (452, 572):
        cv.ellipse(cx, 414, 27, 31, C("#ffffff"))
        cv.ellipse(cx, 414, 27, 31, C("#000000"), alpha=0.0)
        cv.circle(cx - 12, 401, 16, C("#5a3a1e"))       # iris, shifted left/up
        cv.circle(cx - 12, 401, 9, C("#241407"))
        cv.circle(cx - 18, 394, 5.5, C("#ffffff"))
        cv.circle(cx - 6, 409, 3, C("#ffffff"), alpha=0.85)
        cv.arc(cx, 412, 28, 32, 195, 345, 6, INK)      # upper lid line
        cv.arc(cx, 420, 27, 30, 25, 130, 3.5, FUR_XD, alpha=0.7)
    cv.arc(452, 362, 34, 20, 200, 330, 7, FUR_XD)      # raised brows
    cv.arc(572, 362, 34, 20, 210, 340, 7, FUR_XD)
    # blush of innocence
    cv.ellipse(414, 478, 26, 15, C("#f0a868"), alpha=0.55)
    cv.ellipse(610, 478, 26, 15, C("#f0a868"), alpha=0.55)

    # collar with tag (partly buried in chest fur)
    cv.arc(512, 540, 96, 58, 18, 162, 17, RED)
    cv.arc(512, 540, 96, 58, 18, 162, 6, C("#e07a6a"))
    cv.circle(512, 606, 17, C("#c9973f"))
    cv.circle(512, 606, 13, C("#f2c14e"))
    cv.circle(512, 600, 4, C("#8a6420"))
    cv.poly([(504, 612), (520, 612), (512, 622)], C("#c9973f"))

    # innocent halo, slightly tilted
    cv.ellipse_rot(512, 252, 86, 24, -6, C("#f7c948"), alpha=0.35)
    cv.arc(512, 252, 86, 24, 0, 360, 9, C("#f2b93c"))
    cv.arc(512, 248, 86, 24, 180, 360, 4, C("#ffe08a"))
    for x, y, s in ((392, 238, 13), (636, 226, 16), (664, 300, 11),
                    (366, 322, 10)):
        cv.poly([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
                 (x + s * 0.28, y + s * 0.28), (x, y + s),
                 (x - s * 0.28, y + s * 0.28), (x - s, y),
                 (x - s * 0.28, y - s * 0.28)], C("#f7c948"))

    # fluff stuck on the dog: head, ear, nose-side, chest, paw
    fluff(cv, 584, 306, 30)
    fluff(cv, 376, 520, 24)
    fluff(cv, 470, 640, 26)
    fluff(cv, 596, 884, 28)

    # ================= FLUFF EVERYWHERE =================
    # floating in the air
    for cx, cy, s, fl in ((238, 300, 30, -1), (760, 250, 34, 1),
                          (872, 392, 28, -1), (150, 420, 22, 1),
                          (664, 150, 24, -1), (330, 176, 22, 1),
                          (916, 560, 24, 1), (96, 620, 24, -1)):
        fluff(cv, cx, cy, s, flip=fl)
    for cx, cy, ln, deg in ((300, 250, 30, 24), (820, 330, 34, -30),
                            (700, 420, 26, 48), (210, 520, 28, -18),
                            (896, 470, 26, 36), (560, 180, 24, -44)):
        feather(cv, cx, cy, ln, deg)
    # drifts on the floor / rug
    for cx, cy, s, fl, sq in ((222, 910, 46, 1, 0.9), (824, 924, 44, -1, 0.85),
                              (348, 964, 38, -1, 0.8), (682, 968, 40, 1, 0.82),
                              (128, 972, 34, 1, 0.8), (912, 978, 34, -1, 0.8),
                              (516, 982, 34, -1, 0.78), (252, 820, 30, -1, 0.9)):
        fluff(cv, cx, cy, s, flip=fl, squash=sq)
    for cx, cy, ln, deg in ((420, 950, 30, 12), (612, 936, 28, -22),
                            (180, 880, 26, 40), (856, 862, 28, -8)):
        feather(cv, cx, cy, ln, deg)
    # torn-off fabric scrap + forgotten toy ball on the rug
    cv.poly([(150, 884), (216, 866), (238, 900), (196, 922), (158, 912)],
            SOFA_D)
    cv.poly([(166, 886), (210, 874), (224, 898), (196, 912), (170, 904)],
            SOFA)
    fluff(cv, 196, 892, 20, flip=-1, squash=0.8)
    cv.ellipse(884, 892, 40, 12, C("#000000"), alpha=0.16)
    cv.circle(884, 862, 34, RED)
    cv.arc(884, 862, 34, 34, -50, 130, 7, C("#ffffff"), alpha=0.85)
    cv.circle(872, 848, 9, C("#ffffff"), alpha=0.7)
    # stray single puffs
    for cx, cy, r in ((430, 196, 12), (612, 332, 11), (286, 612, 14),
                      (858, 700, 13), (176, 700, 12), (730, 540, 12)):
        cv.circle(cx, cy + 3, r, FLUFF_SH)
        cv.circle(cx, cy, r, FLUFF)


def downsample(cv):
    src = cv.px
    out = bytearray(W * H * 3)
    stride = RW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i = r0 + x * 6
            j = r1 + x * 6
            out[o] = (src[i] + src[i + 3] + src[j] + src[j + 3] + 2) >> 2
            out[o + 1] = (src[i + 1] + src[i + 4] + src[j + 1] + src[j + 4] + 2) >> 2
            out[o + 2] = (src[i + 2] + src[i + 5] + src[j + 2] + src[j + 5] + 2) >> 2
            o += 3
    return out


def write_png(path, rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    cv = Canvas()
    draw(cv)
    rgb = downsample(cv)
    os.makedirs("/output", exist_ok=True)
    n = write_png("/output/entry.png", rgb)
    print("wrote /output/entry.png", n, "bytes")


if __name__ == "__main__":
    main()
