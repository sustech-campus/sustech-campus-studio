# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Ground-floor repairs in the Lychee Hills and Joy Highland courtyards.

Call apply(scene) on a copy of the original campus scene in Blender 4.0. The photo references
are recorded on the meshes. Dimensions are estimated in the master frame.
"""
from math import sin, cos, pi
import numpy as np

import bpy
from mathutils import Matrix
from north19 import Front, place, Geometry, MIRROR, paint, coords, remove_islands

GROUP = '生活区 · 荔园与欣园街面复核'


class Shop(Front):
    """Right-handed elevation frame, all heights relative to the landing."""

    def __init__(self, group, name, pano, origin, tangent):
        super().__init__(group, name, MIRROR + pano + ',0,90,0', origin[:2], (tangent[1], -tangent[0]))
        self.o.z = origin[2]
        self.mats = []

    def slot(self, m):
        if m not in self.mats:
            self.mats.append(m)
        return self.mats.index(m)

    def part(self, m, x, h, d, w, H, b):
        self.box(self.slot(m), x, h, d, w, H, b)

    def flush(self, tag, sign=False):
        ob = self.mesh.finish(self.group, self.site + ' · ' + tag, self.mats, self.ref)
        if sign:
            ob['campusSign'] = True
        self.mats = []
        self.mesh = Geometry()
        return ob

    def bar(self, m, x, h, d, X, H, D, r=0.02, count=8):
        p = self.point(x, h, d)
        q = self.point(X, H, D)
        u = (q - p).normalized()
        b = u.orthogonal().normalized()
        c = u.cross(b)
        ring = [r * (b * cos(i * 2 * pi / count) + c * sin(i * 2 * pi / count)) for i in range(count)]
        self.mesh.add(
            [v + a for v in (p, q) for a in ring],
            [(j, (j + 1) % count, (j + 1) % count + count, j + count) for j in range(count)]
            + [tuple(reversed(range(count))), tuple(range(count, 2 * count))],
            self.slot(m),
        )


def dining(group, m):
    # 782/2 from the lawn and 783/2 from the path. Photo shows the short
    # flight and landing on the left of the red canopy, followed by the
    # grey door surround. The master previously had identical open bays.
    f = Shop(group, '荔园六栋 · 北门', '783,180', (-270.66, 526.48, 52.70), (-0.9669, 0.2552))
    b = f.part
    # Four generic red shades on this side are embedded in the opposite
    # courtyard object's mesh. Retire their supports too. Existing brick
    # paving and raised planters in that object remain untouched.
    old = bpy.data.objects['生活区 · 荔园 · 七至九栋内院与环路']
    loc = coords(old) - np.array(f.o)
    u, d, h = loc @ f.u, loc @ f.n, loc[:, 2]
    mask = (u > 5.1) & (u < 24.02) & (d > 0.02) & (d < 1.88) & (h > 2.15) & (h < 3.28)
    assert 300 < mask.sum() < 1600
    remove_islands(old.data, mask)
    # A recessed end wall, a screen shielding the stair return and an
    # external flight terminating at the first projecting landing.
    b(m.grey, 3.07, 1.75, 0.039, 5.71, 3.59, 0.168)
    b(m.dark, 1.051, 3.458, 1.93, 1.627, 6.976, 0.117)
    for i in range(26):
        b(m.flint, 0.245 + 0.064 * i, 3.465, 2.016, 0.026, 6.981, 0.118)
    b(m.grey, 1.312, 1.655, 1.067, 0.213, 3.315, 1.716)
    for storey in range(2):
        h = 3.436 * (storey + 1)
        b(m.dark, 2.61, h - 0.098, 1.12, 2.101, 0.212, 2.089)
        for i in range(17):
            b(m.steel, 1.68 + i * 0.122, h + 0.463, 2.118, 0.019, 0.967, 0.023)
        f.bar(m.dark, 1.58, h + 0.946, 2.119, 3.66, h + 0.946, 2.119, 0.028)
        for i in range(11):
            b(m.steel, 3.604, h + 0.463, 0.165 + i * 0.192, 0.027, 0.967, 0.023)
        f.bar(m.dark, 3.604, h + 0.946, 0.154, 3.604, h + 0.946, 2.14, 0.028)
        b(m.dark, 2.628, h + 0.97, 0.151, 1.441, 1.974, 0.102)
        b(m.glass, 2.627, h + 0.961, 0.216, 1.328, 1.849, 0.061)
    # Two half-flights, with a return behind the outer flight.
    for way in (0, 1):
        for i in range(10):
            x = 5.46 - 0.344 * (i + 0.5)
            h = (i + 1) * 0.1718 if not way else 3.436 - 0.1718 * i
            d = 1.638 if not way else 0.75
            b(m.grey, x, h - 0.095, d, 0.344, 0.197, 0.866)
            b(m.steel, x + 0.154, h + 0.006, d, 0.032, 0.014, 0.844)
            if i % 2 == 0:
                f.bar(m.dark, x, h - 0.009, d + 0.4, x, h + 0.94, d + 0.4, 0.018)
        h1, h2 = (0.17, 1.72) if not way else (3.436, 1.89)
        f.bar(m.dark, 5.29, h1 + 0.932, d + 0.4, 2.18, h2 + 0.932, d + 0.4, 0.033)
        f.bar(m.dark, 5.31, h1 - 0.169, d + 0.22, 2.16, h2 - 0.169, d + 0.22, 0.077)
    b(m.grey, 1.666, 1.628, 1.173, 0.775, 0.187, 1.847)
    b(m.grey, 4.618, 3.329, 0.738, 2.065, 0.207, 0.967)
    b(m.dark, 4.621, 3.196, 0.818, 2.225, 0.086, 0.142)
    # Door bay. Mask only the former bare column line at ground level.
    b(m.grey, 11.25, 1.801, 0.068, 11.145, 3.655, 0.226)
    b(m.dark, 10.145, 1.335, 0.212, 7.746, 2.556, 0.124)
    for i in range(8):
        x = 6.835 + i * 0.945
        b(m.glass, x, 1.375, 0.294, 0.90, 2.402, 0.057)
        b(m.green, x, 1.385, 0.333, 0.902, 0.111, 0.026)
        b(m.steel, x - 0.466, 1.34, 0.333, 0.048, 2.534, 0.082)
        b(m.steel, x, 0.379, 0.345, 0.919, 0.058, 0.06)
    b(m.steel, 13.916, 1.34, 0.333, 0.053, 2.534, 0.091)
    b(m.steel, 10.13, 2.588, 0.352, 7.65, 0.089, 0.135)
    for x in (10.033, 10.27):
        f.bar(m.steel, x, 0.862, 0.433, x, 1.63, 0.433, 0.021)
        for h in (0.882, 1.605):
            f.bar(m.steel, x, h, 0.342, x, h, 0.432, 0.016)
    for i in range(16):
        b(m.flint, 10.25, 2.674 + 0.049 * i, 0.254, 8.41, 0.039, 0.104)
    b(m.red, 10.28, 3.563, 0.873, 8.865, 0.24, 1.795)
    b(m.dark, 10.28, 3.421, 0.871, 8.817, 0.059, 1.746)
    for x in (6.447, 8.18, 10.15, 12.10, 14.09):
        b(m.steel, x, 3.423, 0.731, 0.053, 0.08, 1.419)
    # The original AC pairs are outside the fascia's left/right limits.
    b(m.grey, 11.458, 4.19, 0.157, 5.455, 1.034, 0.446)
    b(m.grey, 11.458, 4.19, 0.398, 5.421, 0.982, 0.046)
    b(m.steel, 10.26, 0.033, 0.818, 8.389, 0.157, 1.493)
    b(m.dark, 10.156, 0.114, 0.843, 3.898, 0.021, 0.84)
    f.flush('外梯、金属筛板、红篷与玻璃门')['streetStructure'] = True
    f.letters('荔园餐厅', m.dark, 11.107, 4.337, 0.444, 3.215, 0.531, 0.067)
    f.letters('LYCHEE HILLS DINING HALL', m.dark, 11.108, 3.925, 0.445, 3.244, 0.159, 0.064)
    # Notice case in front of the louvres.
    case(f, m, 1.86, 2.305, 3.266)
    f.flush('入口公告窗')


def case(f, m, x, d, width):
    b = f.part
    b(m.dark, x, 1.325, d, width, 1.408, 0.113)
    for side in [-1, 1]:
        b(m.flint, x + side * (width * 0.5 - 0.073), 1.016, d, 0.134, 2.206, 0.149)
    b(m.dark, x, 2.088, d, width + 0.212, 0.117, 0.512)
    for j, col in enumerate((m.white, m.sky, m.cream, m.white, m.sky, m.cream)):
        u = x + (j - 2.5) * (width - 0.382) / 6
        b(col, u, 1.249, d + 0.068, (width - 0.472) / 6, 0.816, 0.024)
        b(m.red if j % 3 == 0 else m.green, u, 1.584, d + 0.086, (width - 0.49) / 6, 0.118, 0.019)
        for i in range(5):
            b(m.flint, u, 1.428 - i * 0.097, d + 0.085, (width - 0.941) / 6, 0.014, 0.017)


def offices(group, m):
    # The street survey at 779 and 780 shows the college office and
    # mailroom, in that order from east to west, on the same arcade.
    f = Shop(group, '荔园八栋 · 内街', '780,90', (-287.56, 583.74, 52.70), (0.9696, -0.2448))
    b = f.part
    # The ceramic backing is flush at d~.10. Keep lettering above all
    # existing doors and below the low horizontal shade.
    f.letters('荔园邮件收发室', m.oxide, 26.771, 2.728, 0.124, 3.328, 0.374, 0.073)
    f.ref = MIRROR + '779,90,0,90,0'
    f.letters('致新书院', m.dark, 38.214, 2.816, 0.124, 1.219, 0.259, 0.071)
    f.letters('ZHIXIN COLLEGE', m.dark, 38.214, 2.579, 0.122, 1.245, 0.105, 0.068)
    # At 780/3 the left pane by the mail counter is a full-height
    # door. The earlier mesh left brick infill below the sill there.
    b(m.dark, 24.443, 1.232, 0.251, 1.115, 2.217, 0.065)
    b(m.glass, 24.443, 1.229, 0.292, 0.986, 2.097, 0.042)
    for side in (-1, 1):
        b(m.steel, 24.443 + 0.529 * side, 1.237, 0.311, 0.047, 2.204, 0.058)
    for h in (0.206, 2.288):
        b(m.steel, 24.443, h, 0.329, 1.101, 0.052, 0.052)
    b(m.steel, 24.038, 1.176, 0.383, 0.035, 0.439, 0.043)
    for h in (0.981, 1.379):
        b(m.steel, 24.038, h, 0.349, 0.025, 0.027, 0.087)
    # Keep the original recessed poster windows next to both right doors.
    for x in (22.62, 27.426, 31.402):
        b(m.steel, x, 1.575, 0.162, 0.405, 0.911, 0.138)
        b(m.dark, x, 1.575, 0.239, 0.349, 0.843, 0.035)
        b(m.oxide, x, 1.564, 0.264, 0.309, 0.246, 0.028)
    for x in (22.62, 31.42):
        b(m.red, x, 0.427, 0.48, 0.337, 0.561, 0.29)
        b(m.oxide, x, 0.701, 0.48, 0.368, 0.058, 0.329)
        b(m.cream, x, 0.542, 0.638, 0.267, 0.106, 0.021)
    # Paired compact floodlights above each entrance.
    for x in (20.6, 29.6, 36.17, 42.45):
        b(m.steel, x, 2.996, 0.183, 0.277, 0.105, 0.226)
        for i in (-1, 1):
            b(m.dark, x + i * 0.083, 3.051, 0.316, 0.126, 0.109, 0.092)
            b(m.white, x + i * 0.083, 3.051, 0.373, 0.106, 0.085, 0.03)
    f.flush('橱窗、低箱与双头壁灯')
    # 780: the name is split across the cube seam. Face 3 reads
    # "Lychee Hills Ma" and the continuation on face 0 reads "ailroom".
    f.ref = MIRROR + '780,45,0,90,0'
    f.letters('Lychee Hills Mailroom', m.oxide, 29.972, 2.692, 0.125, 2.835, 0.258, 0.065)
    # Parcel and skyline decals printed on the lower panes, seen from
    # either approach. Leave the upper glass clear between the motifs.
    tones = (m.cream, m.sky, m.yellow, m.red, m.white, m.oxide)
    for i, x in enumerate((21.833, 23.358, 25.527, 26.611, 28.264, 29.354, 30.444)):
        b(m.sky, x, 1.112, 0.18, 0.98, 0.067, 0.025)
        for j in range(6):
            u = x + (j - 2.5) * 0.159
            h = (0.17, 0.089, 0.25, 0.19, 0.116, 0.086)[(j + i) % 6]
            b(tones[(j + i) % 6], u, 1.14 + h / 2, 0.184, 0.132, h, 0.034)
            b(m.cream, u, 1.121 + h, 0.208, 0.125, 0.016, 0.022)
            if h > 0.15:
                f.bar(m.white, u, 1.194 + h, 0.164, u, 1.194 + h, 0.197, 0.032)
    for x in (25.527, 28.264):
        f.letters('EXPRESS', m.oxide, x, 1.65, 0.182, 0.565, 0.091, 0.029)
    # Two window vignettes: parcel courier and helmeted rider. These are
    # printed silhouettes. No decorative text is invented for the cards.
    coral = paint('邮递贴花', (0.53, 0.095, 0.198), 'terracotta')
    for x, z in ((26.53, 1.832), (29.27, 1.961), (30.51, 1.787)):
        f.bar(m.cream, x, z, 0.164, x, z, 0.189, 0.068, 16)
        f.bar(m.sky, x, z + 0.061, 0.163, x, z + 0.061, 0.195, 0.077, 16)
        b(m.booth, x - 0.026, z + 0.041, 0.202, 0.152, 0.022, 0.025)
        if x == 29.27:
            f.bar(coral, x, z - 0.073, 0.179, x + 0.227, z - 0.159, 0.179, 0.072)
            f.bar(m.dark, x + 0.263, z - 0.184, 0.179, x + 0.071, z - 0.31, 0.179, 0.059)
            f.bar(m.dark, x + 0.061, z - 0.31, 0.179, x + 0.315, z - 0.394, 0.179, 0.036)
            f.bar(m.yellow, x - 0.167, z - 0.264, 0.167, x - 0.167, z - 0.264, 0.196, 0.117)
            f.bar(m.cream, x, z - 0.079, 0.2, x - 0.117, z - 0.203, 0.20, 0.032)
            continue
        b(coral, x, z - 0.171, 0.179, 0.211, 0.193, 0.031)
        b(m.cream, x + 0.067, z - 0.27, 0.204, 0.264, 0.169, 0.026)
        b(m.steel, x + 0.067, z - 0.27, 0.224, 0.076, 0.049, 0.015)
        f.bar(m.white, x - 0.071, z - 0.126, 0.177, x - 0.264, z + 0.057, 0.177, 0.031)
        for sign in (-1, 1):
            f.bar(m.dark, x + sign * 0.04, z - 0.29, 0.177, x + sign * 0.127, 1.196, 0.177, 0.037)
    f.flush('收发室 · 玻璃下沿彩贴', True)
    f.ref = MIRROR + '779,90,0,90,0'
    # Red diamond on the adjacent door, paired teal cards, red notice
    # case and the yellow leaflet next to the right-hand college door.
    f.mesh.box(f.point(32.455, 1.829, 0.182), (f.u + f.z) * 0.131,
               (f.z - f.u) * 0.131, f.n * 0.016, f.slot(m.hose))
    f.letters('福', m.dark, 32.455, 1.831, 0.206, 0.236, 0.23, 0.025, True)
    for x in (33.251, 33.538):
        b(m.booth, x, 1.982, 0.19, 0.264, 0.287, 0.045)
        for h in (2.061, 2.014):
            b(m.white, x, h, 0.222, 0.217, 0.022, 0.027)
    b(m.red, 33.397, 1.537, 0.188, 0.549, 0.516, 0.042)
    for x in (33.274, 33.518):
        b(m.white, x, 1.484, 0.215, 0.221, 0.331, 0.028)
        for j in range(5):
            b(m.steel, x, 1.59 - j * 0.043, 0.236, 0.163, 0.016, 0.019)
    b(m.yellow, 41.609, 1.501, 0.191, 0.438, 0.398, 0.046)
    for x in (41.521, 41.695):
        f.bar(m.cream, x, 1.52, 0.207, x, 1.52, 0.24, 0.076)
    f.flush('贴福、通知与海报', True)
    # Sweep six plates along the outline traced on the 779/3 crop.
    # Each plate has a separate lip and returns into the backing stone.
    for j, (start, control, tip, half_width) in enumerate((
        ((291, 310), (379, 265), (505, 322), 8),
        ((275, 286), (365, 234), (578, 302), 14),
        ((275, 218), (369, 199), (450, 243), 14),
        ((292, 143), (391, 158), (460, 239), 15),
        ((294, 72), (428, 93), (467, 228), 27),
        ((450, 16), (510, 111), (476, 222), 35),
    )):
        curve = np.array([start, control, tip], dtype=float)
        points = []
        for k in range(15):
            t = k / 14
            p = np.array([(1 - t)**2, 2 * t * (1 - t), t * t]) @ curve
            if j == 1:
                p[1] -= 11 * sin(2 * pi * t)
            dx, dy = np.array([1 - t, t]) @ np.diff(curve, axis=0)
            width = (1.55 + half_width * sin(pi * t)) / (dx * dx + dy * dy)**0.5
            for d in (0.142 + 0.005 * j, 0.088):
                for s in (-width, width):
                    x, y = p + s * np.array([dy, -dx])
                    points.append(f.point(37.591 + (x - 565) * 0.00255, 2.945 - (y - 143) * 0.00261, d))
        sides = [(0, 2, 3, 1), (56, 57, 59, 58)]
        for k in range(0, 56, 4):
            sides.extend(tuple(k + v for v in quad) for quad in
                         ((0, 4, 5, 1), (2, 3, 7, 6), (1, 5, 7, 3), (0, 2, 6, 4)))
        f.mesh.add(points, sides, f.slot(m.oxide if j in (0, 2, 4) else m.yellow))
    f.flush('致新书院 · 叶片徽记', True)


def hydrant(f, m, x, d, z):
    def tube(dx, y, h, X, Y, H, r):
        f.bar(m.hose, x + dx, z + h, d + y, x + X, z + H, d + Y, r, 12)

    tube(0, 0, -0.079, 0, 0, 0.758, 0.069)
    for y, r in [(0.028, 0.122), (0.544, 0.104), (0.686, 0.097), (0.762, 0.063)]:
        tube(0, 0, y, 0, 0, y + 0.045, r)
    tube(-0.15, 0, 0.627, 0.15, 0, 0.627, 0.06)
    for side in (-1, 1):
        tube(side * 0.141, 0, 0.627, side * 0.185, 0, 0.627, 0.074)
    tube(0, 0, 0.562, 0, 0.13, 0.562, 0.081)
    tube(0, 0.128, 0.562, 0, 0.166, 0.562, 0.091)
    tube(0, 0, 0.781, 0, 0, 0.86, 0.019)
    for i in range(12):
        a = i * pi / 6
        b = (i + 1) * pi / 6
        tube(0.092 * cos(a), 0.092 * sin(a), 0.851, 0.092 * cos(b), 0.092 * sin(b), 0.851, 0.009)
    for k in range(3):
        tube(0, 0, 0.851, 0.092 * cos(k * 2 * pi / 3), 0.092 * sin(k * 2 * pi / 3), 0.851, 0.01)


def binpair(f, m, points):
    for x, d, z, color in points:
        f.part(color, x, z + 0.391, d, 0.423, 0.751, 0.369)
        f.part(m.dark, x, z + 0.061, d, 0.432, 0.139, 0.384)
        f.part(color, x, z + 0.783, d, 0.447, 0.098, 0.407)
        f.part(m.dark, x, z + 0.734, d + 0.191, 0.337, 0.046, 0.034)
        f.part(m.white, x, z + 0.595, d + 0.19, 0.168, 0.061, 0.015)


def xinyuan(group, m):
    # The approach is seen from both ends, before and after passing No.1.
    f = Shop(group, '欣园一栋 · 南侧', '857,90', (-3.96, 862.95, 60), (0.7313, -0.682))
    b = f.part
    # Existing planter on the right ends at x=23.11. Align the fixture
    # with the edge of the brick apron, leaving the door opening clear.
    hydrant(f, m, 23.758, 1.07, 0.009)
    b(m.white, 23.75, 1.176, 0.037, 0.182, 0.156, 0.063)
    b(m.hose, 23.75, 1.176, 0.077, 0.052, 0.099, 0.019)
    b(m.hose, 23.75, 1.186, 0.081, 0.115, 0.035, 0.018)
    case(f, m, 16.963, 0.823, 2.929)
    # A compact glazed booth appears in 856/3 and 857/3 beyond the wall.
    # A stepped concrete shoe spans the falling verge. Keep the curb open.
    x = 26.22
    b(m.flint, x, -0.593, 0, 2.471, 1.106, 2.242)
    b(m.steel, x, -0.057, 0, 2.515, 0.143, 2.293)
    b(m.booth, x, 0.471, 0, 2.307, 0.92, 2.086)
    b(m.white, x, 0.11, 0, 2.319, 0.157, 2.102)
    b(m.dark, x, 1.571, 0, 2.289, 1.422, 2.061)
    b(m.glass, x, 1.57, 1.036, 2.299, 1.404, 0.079)
    for side in [-1, 1]:
        b(m.glass, x + 1.146 * side, 1.57, 0, 0.046, 1.412, 2.071)
        b(m.steel, x + 1.165 * side, 1.161, 0, 0.057, 2.345, 0.057)
        for d in (-1.059, 1.059):
            b(m.steel, x + 1.158 * side, 1.161, d, 0.072, 2.342, 0.081)
    for h in (0.899, 2.297):
        b(m.steel, x, h, 0, 2.407, 0.086, 2.214)
    b(m.steel, x, 1.579, 1.086, 0.049, 1.351, 0.052)
    b(m.dark, x, 2.372, 0, 2.58, 0.109, 2.405)
    b(m.grey, x, 2.536, 0, 2.511, 0.285, 2.353)
    b(m.steel, x, 2.695, 0, 2.546, 0.051, 2.396)
    # Reuse the archived sign outlines instead of spelling the logotype
    # in a substitute font. Small-scale print only needs the front face.
    for key, dx, w, h, col in [
        ('torch', -0.743, 0.188, 0.301, m.yellow),
        ('SUSTech', 0.126, 1.391, 0.282, m.white),
    ]:
        src = bpy.data.objects['滨水花台 · ' + key]
        source = bpy.data.meshes.new_from_object(
            src.evaluated_get(bpy.context.evaluated_depsgraph_get())
        )
        source.calc_loop_triangles()
        points = np.array([v.co[:] for v in source.vertices])
        zmax = points[:, 2].max()
        faces = [
            list(face.vertices)
            for face in source.loop_triangles
            if all(points[i, 2] > zmax - 0.0001 for i in face.vertices)
        ]
        idx, faces = np.unique(np.asarray(faces), return_inverse=True)
        assert idx.size > 5
        vertices = points[idx]
        vertices[:, :2] = (vertices[:, :2] - vertices[:, :2].min(0)) / np.ptp(
            vertices[:, :2], axis=0
        ) - 0.5
        vertices[:, 0] *= w
        vertices[:, 1] *= h
        vertices[:, 2] = 0
        mesh = bpy.data.meshes.new('欣园岗亭 · ' + key)
        mesh.from_pydata(vertices.tolist(), [], faces.reshape(-1, 3).tolist())
        mesh.materials.append(col)
        mesh.update()
        bpy.data.meshes.remove(source)
        ob = place(group, mesh, mesh.name, f.ref, True)
        ob.matrix_world = (
            Matrix.Translation(f.point(x + dx, 0.557, 1.058))
            @ Matrix((f.u, f.z, f.n)).transposed().to_4x4()
        )
    side = Shop(group, '欣园一栋 · 岗亭', '857,90', (*f.point(x - 1.154, 0, 0).xy, 60), tuple(f.n.xy))
    side.letters('10', m.white, 0.809, 0.521, 0.009, 0.212, 0.219, 0.026)
    # Small sealed wall boxes with a yellow service pipe and legs on
    # the side nearest the corner. Based on the reverse view in 858/3.
    for j in range(5):
        x = 6.237 + 0.49 * j
        b(m.grey, x, 1.616, 0.215, 0.483, 0.968, 0.261)
        b(m.steel, x, 1.616, 0.359, 0.443, 0.909, 0.032)
        b(m.dark, x + 0.158, 1.59, 0.389, 0.022, 0.079, 0.027)
        b(m.sky, x - 0.092, 1.881, 0.389, 0.126, 0.045, 0.019)
    for h in (0.237, 1.118):
        b(m.oxide, 7.217, h, 0.212, 2.466, 0.047, 0.242)
    for i in range(8):
        b(m.oxide, 6.066 + i * 0.33, 0.554, 0.313, 0.035, 1.212, 0.036)
    f.bar(m.yellow, 6.119, 2.151, 0.219, 8.502, 2.151, 0.219, 0.033)
    f.bar(m.yellow, 8.485, 2.15, 0.219, 8.485, -0.029, 0.219, 0.033)
    b(m.grey, 6.967, -0.032, 0.933, 6.964, 0.088, 1.875)
    hydrant(f, m, 5.518, 0.943, 0)
    binpair(
        f,
        m,
        [(4.827, 0.347 + 0.44 * i, 0.014, c) for i, c in enumerate((m.red, m.green, m.blue, m.dark))],
    )
    f.flush('岗亭、消防设施与公告窗')['streetStructure'] = True


def stop(group, m):
    # Retain the seven modern display cases. Their header line, low timber
    # back panel and the rounded leading edge are visible in node 860/3.
    f = Shop(group, '欣园 · 校巴站', '860,90', (-10.01, 830.76, 59.79), (-0.9375, 0.3481))
    b = f.part
    for j in range(7):
        x = 1.253 + j * 1.701
        b(m.wood, x, 0.283, 0.109, 1.547, 0.597, 0.06)
        for i in range(9):
            b(m.oxide, x + (i - 4) * 0.164, 0.268, 0.147, 0.018, 0.524, 0.024)
    # Shallow arched aluminium capping over the existing roof. Solid edge
    # segments give the canopy a curved profile from both approaches.
    for j in range(12):
        t0, t1 = j * pi / 12, (j + 1) * pi / 12

        def section(t, r):
            return f.point(-0.405, 2.805 + sin(t) * r, 0.886 + 1.277 * cos(t))

        pts = [section(t, r) for t, r in ((t0, 0.32), (t1, 0.32), (t1, 0.274), (t0, 0.274))]
        # Cap thickness at the tips is supplied by the existing white rim.
        if j in (0, 11):
            continue
        f.mesh.add(
            pts + [v + 13.544 * f.u for v in pts],
            [(0, 1, 5, 4), (3, 7, 6, 2), (3, 2, 1, 0), (4, 5, 6, 7)],
            f.slot(m.white),
        )
    b(m.white, 1.697, 2.571, 2.151, 2.656, 0.353, 0.116)
    for x in (0.37, 3.025):
        f.bar(m.white, x, 2.571, 2.093, x, 2.571, 2.209, 0.176, 18)
    for x in (0.766, 2.593):
        b(m.steel, x, 2.759, 2.094, 0.038, 0.23, 0.072)
    f.flush('浅弧挑檐、首排站牌与木裙板')['streetStructure'] = True
    f.letters('SUSTech Bus Stop', m.dark, 1.696, 2.575, 2.223, 2.571, 0.189, 0.034)
    # White railing and retaining wall following the uphill lane behind
    # the stop. The solid foot is set into the existing sloping pavement.
    for i in range(22):
        x = -3.37 + i
        d = -1.207
        z = 0.024 + 0.074 * (x + 3.37)
        b(m.flint, x, z - 0.746, d, 1.0, 1.491, 0.241)
        b(m.grey, x, z, d, 1.0, 0.126, 0.307)
        for q in range(6):
            b(m.white, x - 0.415 + q * 0.166, z + 0.517, d, 0.025, 1.038, 0.031)
        for h in (0.218, 0.896, 1.041):
            f.bar(m.white, x - 0.501, z + h - 0.037, d, x + 0.501, z + h + 0.037, d, 0.025)
    # Pair the coloured bins to the right of the shelter as photographed.
    b(m.grey, 13.597, -0.347, 0.531, 1.071, 0.78, 1.736)
    binpair(f, m, [(13.369, 0.71, 0.043, m.blue), (13.846, 0.71, 0.043, m.dark)])
    f.flush('站台端头')


class Materials:
    def __init__(self):
        entries = [
            ('dark', '深灰炭色', (0.024, 0.028, 0.034), 'ink'),
            ('grey', '浅灰外墙', (0.351, 0.358, 0.363), 'wall'),
            ('white', '烤漆白', (0.802, 0.803, 0.774), 'wall'),
            ('cream', '米白', (0.667, 0.604, 0.453), 'wall'),
            ('sky', '浅青', (0.317, 0.493, 0.606), 'wall'),
            ('blue', '蓝', (0.017, 0.093, 0.226), 'engraving'),
            ('glass', '深蓝玻璃', (0.064, 0.115, 0.135), 'glass'),
            ('steel', '磨砂铝', (0.399, 0.426, 0.429), 'metal'),
            ('flint', '外梯百叶', (0.074, 0.101, 0.118), 'flint'),
            ('wood', '木裙板', (0.211, 0.083, 0.027), 'wood'),
            ('red', '深红雨篷', (0.295, 0.012, 0.025), 'redFlag'),
            ('oxide', '赤陶', (0.491, 0.096, 0.043), 'terracotta'),
            ('yellow', '管线黄', (0.595, 0.343, 0.035), 'flagGold'),
            ('booth', '青绿面板', (0.006, 0.122, 0.094), 'jade'),
            ('green', '绿带', (0.103, 0.232, 0.023), 'hedge'),
            ('hose', '消防红', (0.627, 0.018, 0.016), 'redFlag'),
        ]
        for key, name, rgb, role in entries:
            setattr(self, key, paint('生活区' + name, rgb, role, 0.26 if key == 'glass' else 0.58))
        glass = self.glass.node_tree.nodes.get('Principled BSDF')
        glass.inputs['Metallic'].default_value = 0.31


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    m = Materials()
    dining(group, m)
    offices(group, m)
    xinyuan(group, m)
    stop(group, m)
    bpy.context.view_layer.update()


if __name__ == '__main__':
    apply(bpy.context.scene)
