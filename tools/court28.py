# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Phase II east courts. V27 → V28. All local y coordinates point uphill.
The plan and the reference model give topology, not absolute elevations.
Use the Surface terrain and the two existing deck levels as vertical controls.
"""
from math import ceil
import bpy
import numpy as np
from mathutils import Vector
from north19 import coords, paint, remove_islands
from core19 import grade
from residence20 import Materials, Shop
from terrace27 import START, TANGENT, PANO, GROUP as OLD

GROUP = '二期东院 · 广场至东侧雨廊'
O = np.array(START)
axis = np.array([*TANGENT, 0.0])
axis /= np.linalg.norm(axis)
basis = np.array([axis, [-axis[1], axis[0], 0], [0, 0, 1]])


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    f = Shop(group, '二期书院东院', '687,270', START, TANGENT)
    f.ref = PANO + '57354089'
    m = Materials()
    ground = grade(scene)
    rng = np.random.default_rng(281114)
    stone = paint('广场收边麻石', (0.435, 0.431, 0.406), 'courtyard')
    charcoal = paint('磨面黑麻', (0.136, 0.147, 0.151), 'streetBrick')
    concrete = paint('树池浅石', (0.62, 0.606, 0.556), 'concrete')
    steel = paint('深灰方通', (0.062, 0.071, 0.081), 'metal')
    buff = paint('树德洞口挂板', (0.592, 0.507, 0.418), 'wall')
    blade = paint('竖向遮阳片', (0.044, 0.038, 0.031), 'wall')
    red = paint('树德门厅', (0.192, 0.012, 0.058), 'wall')
    pavers = [
        paint('院坪铺石' + str(k), (0.407 * a, 0.418 * a, 0.425 * a), 'courtyard')
        for k, a in enumerate([0.93, 0.978, 1.0, 1.026, 1.067])
    ]
    plants = [
        paint('广场灌木' + str(k), c, 'hedge')
        for k, c in enumerate(
            [(0.031, 0.076, 0.016), (0.069, 0.162, 0.026), (0.136, 0.219, 0.035), (0.195, 0.272, 0.055)]
        )
    ]

    def flush(name):
        f.flush(name)['streetStructure'] = True

    terrace = bpy.data.collections[OLD].objects
    square = next(o for o in terrace if '树德广场' in o.name)
    deck = next(o for o in terrace if '天街' in o.name)
    # Add physical scale joints in Cycles. The WebGL exporter uses the same
    # material role and its metric tile treatment, not a baked aerial image.
    for mat in list(bpy.data.materials):
        if any(key in mat.name for key in ('西院步道', '西院花岗石', '西院分缝', '西院点砖')):
            granite(mat)
    for mat in [*pavers, stone, charcoal, *square.data.materials, deck.data.materials[1]]:
        granite(mat)
    # Open both sides of the rail where the deck widens into the landing.
    # The two high rails of V27 still ran right through the widened part.
    v = ((coords(deck) - O) @ basis.T).reshape(-1, 8, 3)
    trim = np.zeros(len(v), bool)
    for i, panel in enumerate(v):
        x, y, h = panel.mean(0)
        if abs(abs(x - 92) - 1.87) > 0.045 or panel[:, 1].max() <= 44.4:
            continue
        if np.ptp(panel[:, 1]) < 0.08:
            trim[i] = True
            continue
        assert abs(panel[:, 1].min() - 29.07) < 0.03
        for j, (u, w, z) in enumerate(panel):
            if w > 44.4:
                deck.data.vertices[i * 8 + j].co = deck.matrix_world.inverted() @ f.point(
                    u, z - (w - 44.4) * 0.85 / 21.03, -44.4
                )
    assert 65 < trim.sum() < 85
    remove_islands(deck.data, np.repeat(trim, 8))

    def point(x, y, offset=0.0):
        p = f.point(x, 0, -y)
        p.z = ground(p) + offset
        return p

    def tilefield(corners, offset=0.066, edges=True, strip=False):
        # Four corners SW, SE, NE, NW. Interpolate both opposite edges so
        # that the fan in front of 13 ends at its own rotated facade.
        a, b, c, d = np.asarray(corners, float)
        # Reject inverted edges during model generation, before ray tests.
        for v0, v1, v2 in [(a, b, c), (b, c, d), (c, d, a), (d, a, b)]:
            i, j = v1 - v0
            l, k = v2 - v1
            assert i * k - j * l > 1.0e-6, corners
        nx = ceil(max(np.linalg.norm(a - b), np.linalg.norm(d - c)) / 0.71)
        ny = ceil(max(np.linalg.norm(a - d), np.linalg.norm(b - c)) / 0.48)
        prev = None
        for j, u in enumerate(np.linspace(0, 1, ny + 1)):
            row = [
                point(*k, offset) for k in np.linspace(a * (1 - u) + d * u, b * (1 - u) + c * u, nx + 1)
            ]
            if prev is not None:
                for i in range(nx):
                    dark = (edges and i in (0, nx - 1)) or (strip and j in (2, ny - 1))
                    mat = charcoal if dark else pavers[int(rng.integers(5))]
                    f.mesh.add(
                        [prev[i], prev[i + 1], row[i + 1], row[i]], [(0, 1, 2), (0, 2, 3)], f.slot(mat)
                    )
            if prev is not None:
                for k in (0, -1):
                    skirt(f, prev[k], row[k], stone)
            if j in (0, ny):
                for a0, b0 in zip(row, row[1:]):
                    skirt(f, a0, b0, stone)
            prev = row

    def rect(a, b, c, d, **kw):
        tilefield([(a, c), (b, c), (b, d), (a, d)], **kw)

    # The square was drawn as two rectangles stopping several metres
    # short of 13 and 14. Tie the fan to the real diagonal of 13.
    tilefield([(30.2, -26.7), (34.9, -29.5), (34.9, -23.7), (30.2, -23.7)], edges=False)
    tilefield([(34.9, -29.5), (65.0, -47.2), (65.0, -23.7), (34.9, -23.7)], strip=True)
    tilefield([(65.0, -47.2), (76.0, -53.6), (76.0, -24.8), (65.0, -24.8)], strip=True)
    tilefield([(76.0, -53.6), (84.0, -47.8), (84.0, -24.8), (76.0, -24.8)], strip=True)
    rect(84.0, 86.75, -47.8, -24.8, offset=0.085, edges=False)
    tilefield([(84.0, -24.8), (87.0, -24.8), (87.0, -13.6), (84.0, -13.6)], offset=0.087, edges=False)
    rect(84.0, 119.3, -14.25, -11.2, offset=0.088, strip=True)
    rect(119.3, 126.1, -14.25, -6.0, offset=0.091)
    # Central court to the foot of the steps at 12. Preserve the planted
    # island and splayed edge east of 11 visible in the overhead view.
    rect(65.0, 71.3, 1.50, 29.8)
    tilefield([(71.3, 8.0), (99.7, 8.0), (99.7, 29.8), (71.3, 29.8)], strip=True)
    rect(68.5, 100.5, 29.8, 49.6)
    rect(75.2, 80.1, 1.5, 8.0)
    rect(71.3, 99.7, 5.0, 8.0, offset=0.088, edges=False)
    tilefield([(99.7, 5.0), (117.6, 5.0), (117.6, 9.4), (99.7, 9.4)])
    rect(117.6, 121.9, -6.0, 9.4, offset=0.071)
    rect(121.9, 129.1, -1.0, 3.7, offset=0.084)
    # The ground path runs to the north of 15. Do not continue the old
    # high-level diagonal through the building or over to 16.
    # Shared mitre. The turned strip must use the cut as its *west*
    # edge. Using it as a second south edge makes a bow-tie at 15.
    tilefield([(117.6, 9.4), (121.9, 9.4), (132.26, 18.53), (130.21, 22.97)])
    tilefield([(132.26, 18.53), (178.1, 12.9), (178.1, 17.1), (130.21, 22.97)])
    # Close the pocket between the east spur of the low canopy and
    # the diagonal path along 17. Leave the stream-side lawn intact.
    # Fill the outer wedge between the two perpendicular deck cuts.
    tilefield(
        [(238.55, 24.99), (239.71, 25.39), (238.71, 26.82), (238.46, 26.75)], offset=0.075, edges=False
    )
    tilefield([(244.19, 32.89), (247.02, 30.86), (246.78, 41.76), (242.68, 41.47)], offset=0.081)
    rect(180.4, 216.98, 26.6, 30.58, offset=0.077, edges=False)
    rect(178.1, 182.99, 3.9, 26.6)
    rect(215.8, 217.8, 26.6, 30.58, offset=0.085, edges=False)
    rect(182.99, 217.25, 22.7, 26.6)
    # East stair toe, turn and red platform on the river bank.
    tilefield([(172.4, -5.5), (178.1, -2.3), (178.1, 8.5), (172.4, 6.8)], offset=0.080)
    tilefield([(172.4, 6.8), (178.1, 8.5), (178.1, 11.87), (172.4, 10.17)])
    rect(169.6, 172.4, -5.5, 2.4, offset=0.092)
    flush('13栋斜铺、内院与东侧连通步道')

    # V27 left out the terminal width on both landings of the upper deck.
    # The deck is stone, with a thin contrasting metal edging and dark
    # underside. Both vestibules stop at their existing glazed thresholds.
    for x, start, end, z, width in [(28, 9.90, 10.24, 48.13, 8.0), (92, 44.4, 49.5, 51.13, 8.6)]:
        for side in [-1, 1]:
            if x == 92:
                a, b = x + side * 1.9, x + side * width / 2

                def H(y):
                    return 50.26 + (y - 29.1) * 0.87 / 21.5

                A, B = [f.point((a + b) / 2, H(y), -y) for y in [start, end]]
                f.mesh.box(
                    (A + B) / 2 - f.z * 0.247,
                    f.u * (abs(a - b) / 2),
                    (B - A) / 2,
                    f.z * 0.207,
                    f.slot(steel),
                )
                f.mesh.box(
                    (A + B) / 2 - f.z * 0.020,
                    f.u * (abs(a - b) / 2),
                    (B - A) / 2,
                    f.z * 0.020,
                    f.slot(stone),
                )
                for h in (0.096, 1.05):
                    f.bar(steel, a, H(start) + h, -start, b, H(start) + h, -start, 0.032)
                    f.bar(steel, b, H(start) + h, -start, b, H(end) + h, -end, 0.032)
                for t in np.linspace(a, b, 18):
                    f.part(steel, t, H(start) + 0.514, -start, 0.024, 1.039, 0.024)
                for t in np.linspace(start + 0.14, end, 35):
                    f.part(steel, b, H(t) + 0.514, -t, 0.024, 1.039, 0.024)
            else:
                f.part(steel, x + side * 2, z - 0.219, -(start + end) / 2, 4, 0.35, end - start)
                f.part(stone, x + side * 2, z - 0.022, -(start + end) / 2, 4, 0.044, end - start)
        y = end - (0.58 if x == 92 else 0.31)
        for j in range(-4, 5):
            xx = x + j * 0.806
            f.part(steel, xx, z + 1.43, -y, 0.063, 2.86, 0.10)
            if j < 4:
                f.part(m.glass, xx + 0.403, z + 1.41, -(y + 0.064), 0.788, 2.79, 0.057)
        for h in (0.108, 2.39, 2.827):
            f.part(steel, x, z + h, -y, 6.51, 0.072, 0.099)
        for side in [-1, 1]:
            f.bar(
                m.steel,
                x + side * 0.141,
                z + 0.78,
                -y + 0.105,
                x + side * 0.141,
                z + 1.43,
                -y + 0.105,
                0.025,
            )
    flush('11和12栋二层门槛及平台')

    # 51 faces the colour-banded planter steps and double stone lines.
    def planter(x, y, w, d, high, tall=False):
        def edge(a, b, t, depth, mat):
            delta = b - a
            side = Vector((-delta.y, delta.x, 0)).normalized()
            f.mesh.box((a + b) / 2 + f.z * t, delta / 2, side * (depth / 2), f.z * 0.036, f.slot(mat))

        for sign in (-1, 1):
            for ax, ay, bx, by in [
                (x - w / 2, y + sign * d / 2, x + w / 2, y + sign * d / 2),
                (x + sign * w / 2, y - d / 2, x + sign * w / 2, y + d / 2),
            ]:
                n = ceil(np.hypot(bx - ax, by - ay) / 1.08)
                pts = [point(*r, high) for r in np.linspace((ax, ay), (bx, by), n + 1)]
                for a, b in zip(pts, pts[1:]):
                    delta = b - a
                    side = Vector((-delta.y, delta.x, 0)).normalized()
                    f.mesh.box(
                        (a + b) / 2 - f.z * (high / 2 + 0.023),
                        delta / 2,
                        side * 0.069,
                        f.z * (high / 2 + 0.024),
                        f.slot(concrete),
                    )
                    edge(a, b, 0.023, 0.184, stone)
                    edge(a, b, -0.069, 0.140, charcoal)
        for a in np.linspace(x - w / 2 + 0.24, x + w / 2 - 0.24, ceil(w / 0.315)):
            for b in np.linspace(y - d / 2 + 0.21, y + d / 2 - 0.21, ceil(d / 0.294)):
                h = high + (0.71 if tall else 0.105)
                centre = point(a, b, h + rng.uniform(-0.06, 0.055))
                f.mesh.spray(
                    rng,
                    centre - f.z * (0.31 if tall else 0.11),
                    f.u * 0.30,
                    f.n * 0.31,
                    f.z * (0.56 if tall else 0.228),
                    f.slot(plants[0]),
                )
                for j in range(4):
                    v = centre + f.u * rng.uniform(-0.121, 0.121) + f.n * rng.uniform(-0.124, 0.124)
                    f.mesh.spray(
                        rng,
                        v,
                        f.u * 0.139,
                        f.n * 0.157,
                        f.z * rng.uniform(0.12, 0.229),
                        f.slot(plants[rng.integers(1, 4)]),
                    )

    rows = [
        (60.25, -5.0, 6.6, 4, 0.39),
        (67.6, -5.0, 4.9, 4, 0.49),
        (73.75, -5.0, 4.4, 4, 0.58),
        (61.0, -10.0, 5.1, 3.0, 0.45),
        (68.0, -10.0, 5.5, 3.0, 0.47),
        (74.0, -10.0, 4.0, 3.0, 0.51),
        (76.4, -33.6, 6.3, 8.1, 0.30),
        (72.0, -42.4, 5.4, 6.7, 0.34),
        (104.0, 15.4, 5.15, 8.6, 0.31),
        (114.0, 16.1, 4.1, 7.2, 0.35),
    ]
    for row in rows:
        planter(*row)
    planter(84.0, -30.9, 1.27, 8.1, 0.39, True)
    # South edge of the walkway is a clipped hedge with a dark overhead
    # beam. Keep the western mouth unobstructed (scene 51 right).
    planter(96.6, -25.66, 19.9, 0.81, 0.263, True)
    for x, y, w, d, h in rows[:6]:
        for x1, y1 in [(1.14, 0.29), (-0.83, 0.91), (-0.42, -1.03)]:
            z = point(x, y).z
            f.bar(m.wood, x + x1, z + h, -y - y1, x, z + 2.35, -y, 0.045)
    flush('天街花池、绿篱与幼树支撑')
    # Vertical screen at the west end of 14. Existing orange number stays.
    g = Shop(group, '14栋西端', '687,270', (-275.30, 188.22, 41.50), (0.214, -0.977))
    g.ref = f.ref
    for i in range(17):
        for j in range(47):
            h = 1.0 + j * 0.322
            x = 0.32 + i * 0.254
            c = g.point(
                x + rng.uniform(-0.075, 0.075),
                h + rng.uniform(-0.079, 0.076),
                0.462 + rng.uniform(-0.048, 0.045),
            )
            g.mesh.spray(rng, c, g.u * 0.252, g.n * 0.155, g.z * 0.291, g.slot(plants[rng.integers(2)]))
            for j in range(17):
                a = (
                    c
                    + g.u * rng.uniform(-0.145, 0.145)
                    + g.z * rng.uniform(-0.155, 0.218)
                    + g.n * rng.uniform(0.115, 0.177)
                )
                g.mesh.leaf(rng, a, g.u * 1.13, g.n, g.z * 1.17, g.slot(plants[rng.integers(1, 4)]))
    g.part(plants[0], 2.34, 8.38, 0.264, 4.31, 15.46, 0.24)
    g.flush('廊口垂直绿化')['streetStructure'] = True
    # The terrace photo is the *other* side of the WELL cafe on 13.
    # A lined, recessed opening with an inset glazed door. No made-up
    # banners or lettering on the neighbouring grille.
    front = Shop(group, '13栋广场侧', '687,270', (-275.74, 158.33, 41.0), (-1, 0.3454))
    front.ref = f.ref
    b = front.part

    def bottom(x, d):
        return ground(front.point(x, 0, d)) - 41.0

    for x in np.arange(22.5, 46.5, 0.75):
        # Butt joints are modelled individually on the reveals and fascia.
        for j in range(16):
            if 23.25 < x < 41.25 and j < 13:
                continue
            b(buff, x + 0.375, 0.268 + (0.514 * j), 2.94, 0.741, 0.497, 0.231)
    b(blade, 43.774, 4.15, 2.705, 5.21, 8.2, 0.08)
    b(blade, 32.78, 7.37, 2.706, 21.07, 1.56, 0.08)
    for a in (23.25, 31.5, 41.25, 46.5):
        b(buff, a, 3.351, 1.46, 0.452, 6.70, 3.08)
    for x in np.linspace(23.59, 31.19, 31):
        b(blade, x, 3.266, 2.742, 0.154, 6.48, 0.517)
    b(m.dark, 27.39, 3.15, 2.18, 8.19, 6.3, 0.113)
    b(m.cream, 36.35, 6.645, 1.44, 9.38, 0.117, 2.9)
    b(red, 36.35, 5.219, 0.112, 9.37, 0.921, 0.259)
    for x in np.linspace(31.96, 40.87, 15):
        b(steel, x, 6.451, 1.47, 0.099, 0.255, 3.02)
    for x in np.linspace(31.92, 40.81, 9):
        b(steel, x, 2.461, 0.219, 0.066, 4.67, 0.134)
        if x < 40:
            b(m.glass, x + 0.555, 2.417, 0.137, 1.112, 4.72, 0.061)
    for x in np.linspace(32.23, 40.56, 6):
        z = bottom(x, 1.52)
        b(m.steel, x, z + 0.556, 1.52, 0.308, 1.11, 1.25)
        b(m.dark, x, z + 1.125, 1.52, 0.283, 0.056, 1.19)
        b(m.glass, x + 0.484, z + 0.539, 1.48, 0.666, 0.931, 0.048)
    for x in [32.05, 40.62]:
        b(red, x, 2.737, 0.871, 0.679, 5.4, 0.64)
        for y in (0.6, 1.8):
            front.bar(m.steel, x, 0.19, y, x, 1.32, y, 0.036)
        front.bar(m.steel, x, 1.32, 0.6, x, 1.32, 1.8, 0.036)
    # Five looped petals of the college's wall mark, visible on #51.
    for x, h, w, t, angle in [
        (42.81, 5.76, 0.31, 0.17, -0.58),
        (42.98, 6.14, 0.165, 0.331, -0.4),
        (43.41, 5.80, 0.616, 0.193, 0.39),
        (42.74, 5.45, 0.244, 0.107, 0.42),
        (42.94, 5.25, 0.123, 0.193, -0.37),
    ]:
        a = np.linspace(0, np.pi * 2, 25)
        v = w * np.cos(a)
        u = t * np.sin(a)
        ring = np.stack(
            [x + v * np.cos(angle) - u * np.sin(angle), h + v * np.sin(angle) + u * np.cos(angle)], 1
        )
        for (x1, y1), (x2, y2) in zip(ring, ring[1:]):
            front.bar(red, x1, y1, 3.132, x2, y2, 3.132, 0.043)
    front.bar(red, 43.14, 4.62, 3.132, 43.05, 5.68, 3.132, 0.085)
    front.flush('树德书院入口挂板与退入门厅')['streetStructure'] = True
    for text, z, w, h in [
        ('SHUDE', 5.236, 1.73, 0.226),
        ('COLLEGE', 4.894, 2.09, 0.242),
        ('树德书院', 4.465, 2.18, 0.301),
    ]:
        front.letters(text, m.dark, 44.618, z, 3.122, w, h, 0.071)
    # Clear all procedural emitters, not just the avenue layer. V27 left
    # forest proxies inside the timber screen and through the stair.
    replant(scene, group, point, rows, np.random.default_rng(28216))
    bpy.context.view_layer.update()


def replant(scene, group, point, rows, rng):
    # Reuse the same instance IDs so crown species and sizes do not change.
    # Keep a staggered grove on both sides of the central path and planted
    # strips in the garden. Never re-seed a floor that has just been cleared.
    sites = [(x, y, h) for x, y, w, d, h in rows]
    gardens = [
        (84.0, 115.0, -9.0, 2.8),
        (102.0, 120.0, 21.0, 39.0),
        (7.0, 20.0, -34.0, -27.0),
        (137.0, 158.0, 26.0, 34.0),
        (195.0, 211.0, 32.0, 46.0),
        (151.0, 168.0, -33.0, -27.0),
    ]
    for a, b, c, d in gardens:
        for y in np.arange(c, d, 4.42):
            for x in np.arange(a, b, 4.87):
                sites.append((x + rng.uniform(-0.84, 0.84), y + rng.uniform(-0.77, 0.77), 0))
    keys = [
        '行道树 · 4128',
        '花树 · 243',
        '山林阔叶 · 21909',
        '草坡 · 草地',
        '草坪 · 校园坡地与步道边缘',
        '草坡 · 林间',
        '树盘 · 沿路低草与榕荫',
        '草坪 · 随地形栽植',
        '草坡 · 精剪',
        '校道 · 林下绿篱',
    ]
    cursor = 0
    for k, key in enumerate(keys):
        ob = scene.objects[key]
        x, y, _ = ((coords(ob) - O) @ basis.T).T
        hit = (
            ((x > -3.3) & (x < 84.7) & (y > -25.7) & (y < 9.6))
            | ((x > 27) & (x < 87.3) & (y > -10.2 - 0.613 * x) & (y < -24))
            | ((x > 83.0) & (x < 131.8) & (y > -26.2) & (y < -10.3))
            | ((x > 63.1) & (x < 101.6) & (y > -3) & (y < 50))
            | ((x > 99) & (x < 122.7) & (y > 3.9) & (y < 10.7))
            | ((x > 116.9) & (x < 131.0) & (y > -16.0) & (y < 11.9))
            | ((x > 116.8) & (x < 135.2) & (y > x - 114.4) & (y < x - 105.5))
            | ((x > 128.0) & (x < 181.0) & (y > 34.1 - 0.13 * x) & (y < 43.2 - 0.133 * x))
            | ((x > 168.7) & (x < 184.1) & (y > -6.4) & (y < 26.9))
            | ((x > 181.8) & (x < 221.7) & (y > 21.5) & (y < 31.5))
            | ((x > 215.0) & (x < 221.5) & (y > 22.0) & (y < 59.0))
            | ((x > 216.0) & (x < 249.8) & (y > 24.0) & (y < 42.3))
        )
        ids = np.flatnonzero(hit)
        inv = ob.matrix_world.inverted()
        pending = []
        for j in ids:
            if k < 3:
                a, b, h = sites[cursor]
                cursor += 1
            else:
                l, r, p, q = gardens[rng.integers(len(gardens))]
                a, b, h = rng.uniform(l, r), rng.uniform(p, q), 0
            pending.append(inv @ point(a, b, h - 0.028))
        for j, pos in zip(ids, pending):
            ob.data.vertices[int(j)].co = pos
        if len(ids):
            ob.data.update()
            group[key] = len(ids)


def skirt(f, a, b, mat):
    drop = f.z * 0.153
    f.mesh.add([a, b, b - drop, a - drop], [(0, 1, 2), (0, 2, 3)], f.slot(mat))


def granite(mat):
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    bs = nodes.get('Principled BSDF')
    if not bs or bs.inputs['Base Color'].is_linked:
        return

    def new(kind, x, y):
        ob = nodes.new('ShaderNode' + kind)
        ob.location = (x, y)
        return ob

    tx = new('TexCoord', -1190, 50)
    rotate = new('VectorRotate', -985, 260)
    rotate.inputs['Angle'].default_value = -0.19874
    links.new(tx.outputs['Object'], rotate.inputs[0])
    bricks = new('TexBrick', -780, 260)
    links.new(rotate.outputs[0], bricks.inputs[0])
    bricks.offset = 0.0
    tint = np.asarray(mat.diffuse_color)
    for k, v in [('Color1', 0.935), ('Color2', 1.045), ('Mortar', 0.47)]:
        bricks.inputs[k].default_value = (*(v * tint[:3]), 1.0)
    for k, v in [
        ('Scale', 1.0),
        ('Mortar Size', 0.0036),
        ('Mortar Smooth', 0.55),
        ('Brick Width', 0.322),
        ('Row Height', 0.918),
    ]:
        bricks.inputs[k].default_value = v
    noise = new('TexNoise', -763, -223)
    noise.inputs['Scale'].default_value = 121.0
    links.new(tx.outputs['Object'], noise.inputs[0])
    mix = new('MixRGB', -455, 240)
    mix.blend_type = 'OVERLAY'
    mix.inputs[0].default_value = 0.341
    links.new(bricks.outputs[0], mix.inputs[1])
    links.new(noise.outputs[0], mix.inputs[2])
    links.new(mix.outputs[0], bs.inputs['Base Color'])
    bump = new('Bump', -370, -106)
    bump.inputs['Strength'].default_value = 0.21
    bump.inputs['Distance'].default_value = 0.018
    bump.invert = True
    links.new(bricks.outputs[1], bump.inputs['Height'])
    links.new(bump.outputs[0], bs.inputs['Normal'])
