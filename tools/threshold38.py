# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Future Plaza forecourt at the main gate. Coordinates are in Blender metres.

2022 nodes 418/1–3 show pale staggered stone courses, uninterrupted dark
bands and a grated channel. Follow the existing model’s diagonal road
edge; the entrance bridge, later than those frames, is a separate span.
All panel dimensions are fitted, not as-built survey values.
"""
from functools import lru_cache
from random import Random

import bpy
import numpy as np

from court20 import at, plane, Z
from lynn30 import Site
from north19 import coords, paint, remove_islands, MIRROR

GROUP = "未来广场 · 南口路缘与坡道38"
OLD = "主校门 · 中轴石桥和步行道"
PHOTO = MIRROR + "418,180,0,90,0"
V0, V1 = -40.80, 15.20
LEFT = 99.5


def outside(v):
    # Front edge of the road from the 03 asphalt vertices:
    # (115.21,-42.88), (115.48,-39.43), ... (116.56,-25.63).
    # Leave 8 cm of kerb and smoothly meet the inside of the crossing.
    return min(116.38, 115.21 + (v + 42.88) * 0.07805 - 0.08)


def sample(objects):
    rays = []
    for ob in objects:
        inv = ob.matrix_world.inverted()
        rays.append((ob, inv, inv.to_3x3() @ -Z))

    @lru_cache(None)
    def height(u, v):
        a = at(u, v, 32)
        heights = []
        for ob, inv, down in rays:
            ok, hit, _, _ = ob.ray_cast(inv @ a, down)
            if ok:
                heights.append((ob.matrix_world @ hit).z)
        assert heights, (u, v)
        return max(heights)

    return height


def ground(scene):
    return sample([scene.objects[k] for k in ("01  山地与草坪", "03  路网与铺装")])


def apply(scene):
    if GROUP in bpy.data.collections:
        raise ValueError("South threshold has already been applied")
    # gate_approach._landing consists of separate 4-vertex faces, with a
    # clear gap to all other geometry on this mesh. Remove only these.
    old = scene.objects[OLD]
    u, v = plane(coords(old)).T
    mask = (u > 99.49) & (u < 116.40) & (v > V0 - 0.01) & (v < V1 + 0.01)
    assert mask.sum() == 2240
    remove_islands(old.data, mask)
    bpy.context.view_layer.update()
    g = bpy.data.collections.new(GROUP)
    scene.collection.children.link(g)
    site = Site(g)
    site.site = "未来广场南口"
    h = ground(scene)
    rng = Random(418)
    grey = paint("南端通长灰石", (0.206, 0.208, 0.202), "flint")
    pale = [
        paint("芝麻浅灰" + str(i), (c, c * 0.98, c * 0.927), "pearl")
        for i, c in enumerate((0.39, 0.413, 0.429, 0.447))
    ]
    gap = paint("南口板缝", (0.161, 0.146, 0.124), "flint")
    edge = paint("南口压边", (0.277, 0.268, 0.246), "curb")
    iron = paint("路侧铸铁", (0.078, 0.093, 0.102), "metal", 0.41)
    slots = paint("排水暗槽", (0.026, 0.036, 0.043), "joint")

    # Slope follows both the plaza and kerb elevations. A single plane
    # across the 56 m frontage previously left a 20 cm lip on one side.
    def pos(u, v):
        return at(u, v, h(u, v) + 0.021)

    def joint(m, a, b, w):
        # A flush inlay needs only its upper face, even at low view angles.
        side = Z.cross(b - a).normalized() * (w * 0.5)
        site.quad(m, a - side, b - side, b + side, a + side)

    def seal(a, b):
        site.quad(edge, a, a - Z * 0.123, b - Z * 0.123, b)

    # Station across the gradient, courses parallel to the street.
    # The last bay tapers before reaching the slanting kerb. Adjacent rows
    # share their full edge, avoiding cracks on the compound slope.
    def row(v):
        drain = outside(v) - 0.38
        start = (LEFT, 101.90, 102.35, 105.85, 106.28, 110.30, 110.75, drain)
        pts = []
        for i, count in enumerate((7, 1, 10, 1, 12, 1, 14)):
            for u in np.linspace(start[i], start[i + 1], count, endpoint=False):
                pts.append(pos(u, v))
        pts.append(pos(drain, v))
        return pts

    a = row(V0)
    for j, v in enumerate(np.linspace(V0, V1, 141)[1:]):
        b = row(v)
        for i in range(len(a) - 1):
            band = i in (7, 18, 31)
            site.quad(grey if band else rng.choice(pale), a[i], a[i + 1], b[i + 1], b[i])
            if j == 0:
                seal(a[i], a[i + 1])
            if j == 139:
                seal(b[i + 1], b[i])
            if i % 3 == j % 3:
                joint(gap, b[i] + Z * 0.006, b[i + 1] + Z * 0.006, 0.008)
            joint(gap, a[i] + Z * 0.006, b[i] + Z * 0.006, 0.007)
        seal(b[0], a[0])
        a = b
        if j in (34, 69, 104, 139):
            site.finish_part("分仓条石及错缝 " + str((j + 1) // 35), PHOTO)

    # The old grate passed over a metre into the carriageway at the west
    # corner. Bed the channel along the clipped curve and support both ends.
    def channel(v):
        u = outside(v)
        return [pos(u + x, v) for x in (-0.38, -0.335, -0.206, -0.174, -0.045, 0.0)]

    a = channel(V0)
    for j, v in enumerate(np.linspace(V0, V1, 281)[1:]):
        b = channel(v)
        for i in range(5):
            site.quad(iron if i % 2 == 0 else slots, a[i], a[i + 1], b[i + 1], b[i])
            if j == 0:
                seal(a[i], a[i + 1])
            if j == 279:
                seal(b[i + 1], b[i])
        for ratio in (0.0, 0.5):
            x, y = [a[k].lerp(b[k], ratio) + Z * 0.003 for k in (1, 4)]
            site.beam(iron, x, y, 0.032 if ratio or j % 4 else 0.055, 0.006)
        # The grate is split into two half-courses along v. Close the
        # slight chord mismatch between the taper and the larger pavers.
        seal(b[0], a[0])
        seal(a[-1], b[-1])
        a = b
    site.finish_part("沿街排水沟、短筋与双列格栅", MIRROR + "418,270,0,90,0")
    bpy.context.view_layer.update()


def verify(scene):
    objs = list(bpy.data.collections[GROUP].objects)
    assert len(objs) == 5 and all(o.get("streetStructure") for o in objs)
    assert min(plane(coords(scene.objects[OLD]))[:, 0]) > 125.95
    base = ground(scene)
    top = sample(objs)
    # A rectangular grate used to extend across the oblique road edge at
    # the western end. Include end bars in this clearance test.
    cover = next(o for o in objs if "沿街排水沟" in o.name)
    u, v = plane(coords(cover)).T
    clearance = 115.21 + (v + 42.88) * 0.07805 - u
    assert clearance.min() > 0.075 and u.max() < 116.381
    values = []
    for v in np.linspace(V0 + 0.04, V1 - 0.04, 77):
        for u in (*np.linspace(LEFT + 0.02, outside(v) - 0.40, 82), outside(v) - 0.29, outside(v) - 0.014):
            values.append(top(u, v) - base(u, v))
    print("South apron relative to grade:", len(values), min(values), max(values))
    assert min(values) > 0.001 and max(values) < 0.069
