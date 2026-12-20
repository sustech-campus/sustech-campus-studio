# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Phase II. Rebuild the elevated walk and its square in V27 coordinates.
The plan and the voxel model agree on the orthogonal returns. Heights
interpolate between the existing overpass finish and dormitory thresholds.
"""
import bpy
import numpy as np
from math import ceil
from mathutils import Vector
from north19 import coords, remove_islands, paint
from core19 import grade
from residence20 import Shop

GROUP = '二期书院 · 天街和树德广场复核'
PANO = 'https://720yun.com/t/e7vkOhpy5fy?scene_id='
START = (-365, 197, 0)
TANGENT = (1, 0.2014)


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    o = scene.objects['二期书院 · 二层天街']
    q = coords(o).reshape(-1, 8, 3)
    # Keep the existing clear spans, the west group and 15–17 undisturbed.
    # Guard the island ranges against changes in the source model.
    assert q.shape == (1908, 8, 3)
    for i, p in [(484, (-357.5, 198)), (808, (-316, 184)), (1394, (-263, 202.5)), (1632, (-195.5, 227))]:
        assert np.linalg.norm(q[i, :, :2].mean(0) - p) < 0.01
    mask = np.zeros(len(q), bool)
    mask[484:1632] = True
    # The final 7→8 span ran through the west wing and continued
    # 9 m beyond the exterior. The preceding span is already inside 8.
    assert np.allclose(q[142, :, :2].mean(0), [-559, 157.5])
    mask[142:188] = True
    remove_islands(o.data, np.repeat(mask, 8))
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    dark = paint('书院廊桥钢梁', (0.074, 0.084, 0.098), 'metal')
    wood = paint('书院木纹格栅', (0.32, 0.122, 0.042), 'wooddeck')
    top = paint('平台浅灰板', (0.514, 0.515, 0.504), 'concrete')
    stone = paint('树德广场花岗石', (0.391, 0.407, 0.425), 'courtyard')
    seam = paint('树德嵌条', (0.176, 0.188, 0.205), 'streetBrick')
    floor = grade(scene)

    def frame(tag):
        return Shop(group, '二期书院 · ' + tag, '686,270', START, TANGENT)

    f = frame('树德广场')

    def pave(f, a, b, c, d, offset=0.041):
        # Sample the existing slope without moving fixed lights.
        # Move only planting affected by the new paving below.
        grid = np.linspace(a, b, ceil((b - a) / 0.72) + 1)
        ac = np.linspace(c, d, ceil((d - c) / 0.67) + 1)

        def point(x, y):
            p = f.point(x, 0, y)
            p.z = floor(p) + offset
            return p

        before = [point(x, c) for x in grid]
        for k, y in enumerate(ac[1:]):
            row = [point(x, y) for x in grid]
            for j in range(len(grid) - 1):
                f.mesh.add(
                    [before[j], row[j], row[j + 1], before[j + 1]],
                    [(0, 1, 2), (0, 2, 3)],
                    f.slot(seam if k % 12 == 4 else stone),
                )
            before = row

    pave(f, -2.6, 65, -8.45, 23.7)
    pave(f, 65, 84, -1.5, 24.8)
    f.ref = PANO + '57354089'
    f.flush('沿坡铺地与深色导带')['streetStructure'] = True
    f = frame('天街')

    def pos(x, y, h):
        return f.point(x, h, -y)

    def box(m, x, y, h, w, d, H):
        f.part(m, x, h, -y, w, H, d)

    def pier(x, y, h, w=0.25, m=None):
        low = floor(pos(x, y, 0)) - 0.11
        box(m or dark, x, y, (h + low) / 2, w, w, h - low)

    def edge(x, y, h, X, Y, H, fascia=True):
        # Handrails stop at the landings and never span an entrance.
        a = pos(x, y, h)
        b = pos(X, Y, H)
        r = b - a
        n = Vector((-r.y, r.x, 0)).normalized()
        if fascia:
            f.mesh.box((a + b) / 2 - f.z * 0.293, r / 2, n * 0.058, f.z * 0.30, f.slot(dark))
        for z in (0.102, 1.05):
            f.mesh.box((a + b) / 2 + f.z * z, r / 2, n * 0.030, f.z * 0.027, f.slot(dark))
        total = ceil(r.length / 0.156)
        for j in range(total + 1):
            size = 0.026 if j % 7 == 0 else 0.012
            f.mesh.box(a.lerp(b, j / total) + f.z * 0.53, f.u * size, f.n * size, f.z * 0.53, f.slot(dark))

    def deck(x, y, h, X, Y, H, w=3.8):
        a, b = pos(x, y, h), pos(X, Y, H)
        r = b - a
        n = Vector((-r.y, r.x, 0)).normalized()
        for z, width, height, m in [(-0.243, w, 0.39, dark), (-0.024, w - 0.01, 0.048, top)]:
            f.mesh.box((a + b) / 2 + f.z * z, r / 2, n * (width / 2), f.z * (height / 2), f.slot(m))

    # The 2022 node686 and official scene 48 show the exposed crossing,
    # an open stair and the timber screen farther east, not a covered bridge.
    deck(0, 0, 49.292, 16, 0, 48.64)
    deck(16, 0, 48.64, 24, 0, 48.13)
    deck(24, 0, 48.13, 68.9, 0, 48.13)
    for y in (-1.87, 1.87):
        for a, b in [(0, 16)] if y < 0 else [(0, 11.9), (14.4, 16)]:
            edge(a, y, 49.292 - a * 0.04075, b, y, 49.292 - b * 0.04075)
        edge(16, y, 48.64, 24, y, 48.13)
        if y < 0:
            edge(24, y, 48.13, 68.87, y, 48.13)
        else:
            edge(32, y, 48.13, 65.13, y, 48.13)
    deck(28, 1.9, 48.13, 28, 9.9, 48.13, 8)
    for x in (24, 32):
        edge(x, 1.9, 48.13, x, 9.48, 48.13)
    for x in (1.2, 10.5, 17, 25, 31, 39, 47, 55, 63, 68):
        for y in (-1.42, 1.42):
            pier(x, y, 49.292 - min(x, 16) * 0.04075 - max(0, min(x - 16, 8)) * 0.06375 - 0.4)
    for x in np.arange(18, 65, 0.91):
        h = 48.13 + max(0, 24 - x) * 0.06375 - 0.4
        pier(x, -1.69, h, 0.165, wood)
    # Turn alongside 11, go behind the court, then turn into 12.
    deck(67, 1.9, 48.13, 67, 25.3, 49.58)
    deck(67, 25.3, 49.58, 67, 29.1, 49.58)
    deck(68.9, 27.2, 49.58, 90.1, 27.2, 50.26)
    deck(90.1, 27.2, 50.26, 93.9, 27.2, 50.26)
    deck(92, 29.1, 50.26, 92, 50.6, 51.13)
    for x in (65.13, 68.87):
        end = 29.07 if x < 67 else 25.33
        edge(x, 1.87, 48.13, x, 25.33, 49.58)
        if x < 67:
            edge(x, 25.33, 49.58, x, end, 49.58)
        else:
            edge(x, -1.87, 48.13, x, 1.87, 48.13)
    for y in (25.33, 29.07):
        end = 93.87 if y < 27 else 90.13
        edge(68.87, y, 49.58, 90.13, y, 50.26)
        if y < 27:
            edge(90.13, y, 50.26, end, y, 50.26)
            edge(end, y, 50.26, end, 29.07, 50.26)
        else:
            edge(65.13, y, 49.58, 68.87, y, 49.58)
    for x in (90.13, 93.87):
        edge(x, 29.07, 50.26, x, 50.1, 51.11)
    for side in (-1.45, 1.45):
        for y in (7, 14.5, 22, 27.5):
            pier(67 + side, y, 48.13 + min(23.4, y - 1.9) * 1.45 / 23.4 - 0.4)
        for x in (75, 83, 91):
            pier(x, 27.2 + side, 49.58 + min(21.2, x - 68.9) * 0.68 / 21.2 - 0.4)
        for y in (35, 42, 48):
            pier(92 + side, y, 50.26 + (y - 29.1) * 0.87 / 21.5 - 0.4)
    f.ref = PANO + '57354089'
    f.flush('两次直角回折、分段纵梁与木纹屏')['streetStructure'] = True
    f = frame('11栋西梯')
    foot = floor(pos(1, 3.13, 0)) + 0.04
    high = 49.292 - 13.15 * 0.04075
    rise = (high - foot) / 32
    for j in (0, 1):
        x = 1 + 6.08 * j
        h = foot + j * 16 * rise
        for i in range(16):
            H = h + (i + 1) * rise
            box(top, x + 0.30 * (i + 0.5), 3.13, H - 0.179, 0.30, 2.46, 0.358)
            box(seam, x + 0.30 * i + 0.043, 3.13, H + 0.003, 0.042, 2.28, 0.006)
        for y in (1.95, 4.31):
            a, b = pos(x, y, h - 0.20), pos(x + 4.8, y, h + 16 * rise - 0.20)
            f.mesh.box((a + b) / 2, (b - a) / 2, f.n * 0.062, f.z * 0.19, f.slot(dark))
            edge(x, y, h + rise, x + 4.8, y, h + 16 * rise, False)
            if not j or y > 2:
                edge(x + 4.8, y, h + 16 * rise, x + (6.08 if not j else 7.32), y, h + 16 * rise, False)
            pier(x + 4.91, y, h + 16 * rise - 0.25, 0.14)
        length = 1.28 if not j else 2.52
        box(top, x + 4.8 + length * 0.5, 3.13, h + 16 * rise - 0.156, length, 2.46, 0.312)
    edge(14.4, 1.95, high, 14.4, 4.31, high, False)
    for y in (1.71, 6.72):
        for x in (0.8, 7.6, 14.4):
            pier(x, y, 53.14, 0.16)
        box(dark, 7.6, y, 53.15, 13.8, 0.136, 0.19)
    for x in np.linspace(0.8, 14.4, 15):
        box(dark, x, 4.215, 53.15, 0.076, 5.03, 0.094)
    f.flush('分段直跑梯、平台、扶手及透空顶架')['streetStructure'] = True
    # 14 is served by a low canopy at grade, not a diagonal upper deck.
    f = Shop(group, '二期书院 · 14栋低廊', '687,270', (-277, 190.14, 0), (1, 0.231))
    f.ref = PANO + '57354089'
    pave(f, -1.42, 45.7, -10.2, 1.6, 0.059)
    # The open-sided covered return toward 15, visible from the northeast
    # end of 14. Both the floor and roof follow the site's uphill grade.
    pave(f, 36, 45.7, -25.6, -10.2, 0.059)
    rise_heights = [floor(f.point(43.5, 0, d)) + 3.58 for d in np.linspace(-1.38, -25.6, 7)]
    for i in range(6):
        a = f.point(43.5, rise_heights[i], -1.38 - i * 24.22 / 6)
        b = f.point(43.5, rise_heights[i + 1], -1.38 - (i + 1) * 24.22 / 6)
        f.mesh.box((a + b) / 2 + f.z * 0.055, f.u * 1.37, f.z * 0.044, (a - b) / 2, f.slot(dark))
        for side in (-1.31, 1.31):
            f.mesh.box((a + b) / 2 + side * f.u, f.u * 0.066, f.z * 0.09, (a - b) / 2, f.slot(dark))
            pier(43.5 + side, 1.38 + (i + 1) * 24.22 / 6, rise_heights[i + 1], 0.115)
    heights = [floor(f.point(x, 0, 0)) + 3.59 for x in np.linspace(0, 45, 11)]
    for i in range(10):
        a = f.point(4.5 * i, heights[i], 0)
        b = f.point(4.5 * (i + 1), heights[i + 1], 0)
        for d in (-1.39, 1.39):
            f.mesh.box((a + b) / 2 + f.n * d, (b - a) / 2, f.z * 0.09, f.n * 0.067, f.slot(dark))
        f.mesh.box((a + b) / 2 + f.z * 0.055, (b - a) / 2, f.z * 0.044, f.n * 1.36, f.slot(dark))
    for x, h in zip(np.linspace(0, 45, 11), heights):
        for y in (-1.31, 1.31):
            pier(x, y, h, 0.115)
        box(dark, x, 0, h - 0.092, 0.12, 2.79, 0.113)
    f.flush('贴楼雨廊及分缝前庭')['streetStructure'] = True
    # Covered crossing of the west courts (#46 left). The long exit
    # slab stays in place. No new pier in the carriageway.
    f = Shop(group, '二期书院 · 8至9栋', '686,270', (-503, 187, 47.14), (1, 0))
    f.ref = PANO + '57354084'
    for y in (-1.81, 1.81):
        for x in (1, 4, 7, 10, 11.7):
            box(dark, x, y, 1.92 + x * 0.0366, 0.082, 0.09, 1.92)
        f.mesh.box(pos(6, y, 3.08), f.u * 6 + f.z * 0.22, f.n * 0.082, f.z * 0.093, f.slot(dark))
        f.mesh.box(pos(6, y * 1.063, -0.29), f.u * 6 + f.z * 0.22, f.n * 0.061, f.z * 0.214, f.slot(top))
    f.mesh.box(pos(6, 0, 3.19), f.u * 6 + f.z * 0.22, f.n * 2.116, f.z * 0.054, f.slot(dark))
    for x in np.linspace(0.35, 11.65, 14):
        box(dark, x, 0, 2.854 + x * 0.0366, 0.068, 4.23, 0.102)
    f.flush('内院连廊遮阳顶与双侧挑檐')['streetStructure'] = True

    def move(scene, f, name, mask, target):
        ob = scene.objects[name]
        v = coords(ob) - np.asarray(f.o)
        ids = np.flatnonzero(mask(v @ np.asarray(f.u), v @ np.asarray(f.n)))
        inv = ob.matrix_world.inverted()
        new = [inv @ target(i, len(ids)) for i in range(len(ids))]
        for idx, p in zip(ids, new):
            ob.data.vertices[int(idx)].co = p
        ob.data.update()
        return len(ids)

    base = frame('树德广场')

    def hit(x, d):
        return (
            ((x > -2.7) & (x < 65) & (d > -8.5) & (d < 23.85))
            | ((x > 64.8) & (x < 84.2) & (d > -1.7) & (d < 25))
            | ((x > 83.9) & (x < 130.5) & (d > 11.3) & (d < 26.2))
            | ((x > 119.5) & (x < 130.5) & (d > -3) & (d < 13))
            | ((x > 63) & (x < 71) & (d > -30) & (d < 0))
            | ((x > 65) & (x < 95) & (d > -30) & (d < -24))
            | ((x > 88) & (x < 96) & (d > -50) & (d < -27))
        )

    rng = np.random.default_rng(11427)

    def target(i, n):
        p = base.point(rng.uniform(85, 115), 0, rng.uniform(0.1, 10.2))
        p.z = floor(p) - 0.017
        return p

    def trees(i, n):
        p = base.point(86 + 6 * (i % 6), 0, 0.1 + 5.35 * (i // 6))
        p.z = floor(p) - 0.018
        return p

    group['调整树木'] = move(scene, base, '行道树 · 4128', hit, trees)
    group['调整草簇'] = sum(move(scene, base, label, hit, target) for label in ('草坡 · 草地', '草坪 · 校园坡地与步道边缘'))
    bpy.context.view_layer.update()
