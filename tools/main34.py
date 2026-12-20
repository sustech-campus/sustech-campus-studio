# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Main gate frontage and two adjoining side streets. Coordinates are in local metres.

The split entrance to Maidi and the Tangyuan centre lines follow OSM ways
973194537, 973194538, 535403495 and 535403489 (GeoData.zip). Recover the
approaches cut by the city/campus seam. Widths, fillet radii, road paint
and grades are approximations from the aerial and the existing abutments.
"""
from math import ceil
from functools import lru_cache

import bpy
from mathutils import Vector
from lynn30 import Site, Z
from north19 import paint

GROUP = "主校门外 · 学苑大道与支路34"
GATE = "https://newshub.sustech.edu.cn/html/202312/44713.html"
O = Vector((-72.21, -703.72, 0))
U = Vector((1, 0.7058, 0)).normalized()
R = Z.cross(U)


def world(u, r):
    return O + U * u + R * r


def sample_mesh(scene):
    casts = []
    for key in ("03  路网与铺装", "01  山地与草坪", "南山 · 远山", "深圳 · 路网与边线"):
        o = scene.objects[key]
        inv = o.matrix_world.inverted()
        casts.append((o, inv, inv.to_3x3() @ -Z))

    @lru_cache(None)
    def at(u, r):
        p = world(u, r) + Z * 46
        heights = []
        for o, inv, down in casts:
            hit, q, _, i = o.ray_cast(inv @ p, down)
            if hit:
                heights.append((o.matrix_world @ q).z)
        assert heights, (u, r)
        return max(heights)

    return at


def gate(scene, f, at, m):
    # A skew corner of the podium used to cross the kerb, covering
    # part of the first lane. Fold its underside below the sidewalk.
    apron = scene.objects["主校门 · 广场条石铺面"]
    inv = apron.matrix_world.inverted()
    for v in apron.data.vertices:
        p = apron.matrix_world @ v.co
        u, r = (p - O).dot(U), (p - O).dot(R)
        if r < 5.1 and p.z < 27.25:
            p.z = min(p.z, at(u, r) - 0.035 + 0.092 * (r - 3.91))
            v.co = inv @ p
    apron.data.update()

    def patch(u0, u1, r0, r1, material, lift=0.022):
        # Subdivide long stripes so each end follows the camber.
        nu = ceil((u1 - u0) / 1.1)
        nr = ceil((r1 - r0) / 1.1)
        prev = None
        for j in range(nr + 1):
            r = r0 + j * (r1 - r0) / nr
            row = []
            for i in range(nu + 1):
                u = u0 + i * (u1 - u0) / nu
                row.append(world(u, r) + Z * (at(u, r) + lift))
            if prev:
                for a, b, c, d in zip(prev, prev[1:], row[1:], row):
                    f.quad(material, a, b, c, d)
            prev = row

    # The aerial places a pedestrian crossing east of the gate. A second
    # set of stripes spans the split approach, perpendicular to foot traffic.
    for k in range(16):
        r = -11.18 + 0.95 * k
        patch(15.7, 19.75, r, r + 0.46, m["stripe"])
    patch(13.8, 14.15, -11.22, -4.11, m["stripe"])
    patch(21.2, 21.55, -3.69, 3.63, m["stripe"])
    for r1, r2 in [(3.46, 3.57), (-11.21, -11.10)]:
        intervals = [(-173, -83.8), (-56.7, 14.7), (20.6, 71.4), (94.8, 166)]
        if r1 > 0:
            intervals = [(-173, -10.8), (6.7, 14.7), (20.6, 166)]
        for start, end in intervals:
            patch(start, end, r1, r2, m["stripe"], 0.019)
    # Tactile warning and flush landing at the park side of the crossing.
    for a, b in [(3.9, 4.38), (-12.02, -11.55)]:
        patch(15.7, 19.75, a, b, m["yellow"], 0.034)
    f.finish_part("校门过街、路缘线与人行道收口", GATE)


def trunk_clearance(scene, at):
    # Ground the existing GN points again. Preserve specimen identity and
    # count while opening the two curved kerbs and the east zebra crossing.
    for objname, moves in [
        (
            "棕榈 · 304",
            [
                (-76.92, -85.1, -16.83),
                (-67.67, -55.25, -16.97),
                (80.32, 72.13, -16.92),
                (89.57, 96.12, -16.95),
                (15.58, 12.18, -14.77),
                (19.95, 23.55, 6.44),
            ],
        ),
    ]:
        obj = scene.objects[objname]
        inv = obj.matrix_world.inverted()
        for point in obj.data.vertices:
            p = obj.matrix_world @ point.co
            u, r = (p - O).dot(U), (p - O).dot(R)
            for source, target, lateral in moves:
                if abs(u - source) < 0.07 and abs(r - (6.2 if lateral > 0 else -13.9)) < 0.48:
                    point.co = inv @ (world(target, lateral) + Z * (at(target, lateral) - 0.077))
        obj.data.update()


def alignment(west):
    # Positive d points away from Xueyuan Avenue, towards the urban layer.
    # Limit the carriageway cover to the side street's own corridor.
    if west:
        steps = [
            (10.94, -70.38, 12.54),
            (11.4, -70.38, 10.84),
            (12.3, -70.38, 9.54),
            (13.6, -70.38, 8.23),
            (14.81, -70.13, 7.12),
            (18.47, -70.01, 4.69),
            (20.8, -70.48, 3.95),
            (24.2, -71.1, 3.47),
            (180.2, -106.51, 3.47),
        ]
        source = "https://www.openstreetmap.org/way/535403495"
    else:
        steps = [
            (10.94, 83.18, 10.44),
            (11.6, 83.42, 8.45),
            (12.6, 83.74, 6.93),
            (14, 84.07, 5.62),
            (15.7, 84.36, 4.42),
            (18.63, 84.87, 3.23),
            (119.87, 108.52, 2.82),
            (199.67, 116.78, 2.82),
            (254, 120.22, 2.82),
        ]
        source = "https://www.openstreetmap.org/way/535403489"
    return steps, source


def link(f, at, m, west):
    steps, source = alignment(west)
    # An outer pavement, upstand and a thin painted line frame each side.
    rows = []
    station = 0
    for (d0, c0, w0), (d1, c1, w1) in zip(steps, steps[1:]):
        count = ceil((d1 - d0) / (0.46 if d0 < 25 else 1.22))
        for i in range(int(bool(rows)), count + 1):
            k = i / count
            d, c, w = d0 + (d1 - d0) * k, c0 + (c1 - c0) * k, w0 + (w1 - w0) * k
            if rows:
                station += (d1 - d0) / count
            up = 0.10 * min(1, max(0, (d - 11.5) / 2.3))
            offsets = [
                -w - 1.22,
                -w - 0.21,
                -w,
                -w,
                -w + 0.24,
                -w + 0.35,
                -0.06,
                0.06,
                w - 0.35,
                w - 0.24,
                w,
                w,
                w + 0.21,
                w + 1.22,
            ]
            widths = [-w, -w * 0.5, 0, w * 0.5, w]
            # Match the upper surface across the original seam. The old
            # city road had steep edge lips, so carry its crossfall over
            # the new shoulders and fill down the outside of the slab.
            # At the campus border the two old terrains separate vertically
            # by nearly a metre. Sample across the gap and apply a two-way
            # grade envelope to span it without a sudden dip on either side.
            heights = [at(c + dw, -d) for dw in widths]
            fall = max(-0.036, min(0.036, (heights[-1] - heights[0]) / (2 * w)))
            fall *= min(1, max(0, (d - 23) / 7))
            h = max(zh - dw * fall for zh, dw in zip(heights, widths)) + 0.042
            h = max(h, max(at(c + dw, -d) - dw * fall for dw in offsets) + 0.027)
            if 15.5 < d < 22.5:
                h = max(h, max(at(c + dw, -18.16) for dw in widths) + 0.064 - abs(d - 18.5) * 0.047)
            rows.append([d, c, station, fall, up, offsets, h])
    for sequence in (rows, rows[::-1]):
        for a, b in zip(sequence, sequence[1:]):
            b[-1] = max(b[-1], a[-1] - 0.112 * abs(b[0] - a[0]))
    prev = None
    for index, (d, c, station, fall, up, offsets, h) in enumerate(rows):
        row = []
        for j, t in enumerate(offsets):
            v = h + t * fall
            if j <= 2 or j >= 11:
                v += max(0.006, up)
            row.append(world(c + t, -d) + Z * v)
        if index == 0 or index == len(rows) - 1:
            for j, (a, b) in enumerate(zip(row, row[1:])):
                if j not in (2, 10):
                    f.quad(m["road"], a, b, b - Z * 0.7, a - Z * 0.7)
        if prev:
            for j, (a, b, e, g) in enumerate(zip(prev, prev[1:], row[1:], row)):
                key = "side" if j in (0, 12) else "curb" if j in (1, 2, 10, 11) else "road"
                if j in (4, 8) and d > 20:
                    key = "stripe"
                if j == 6 and (22 < d < 31 or (d > 31 and station % 7.8 < 3.2)):
                    key = "yellow"
                f.quad(m[key], g, e, b, a)
            # Park path across the throat of Maidi, on the same
            # longitudinal grade as the adjoining road triangles.
            if west and 19.8 <= d <= 22.7:

                def point(r, t):
                    return r[3].lerp(r[10], t) + Z * 0.022

                for k in range(8):
                    a = 0.046 + 0.117 * k
                    b = a + 0.056
                    f.quad(m["stripe"], point(row, a), point(row, b), point(prev, b), point(prev, a))
            for j in (0, -1):
                a, b = prev[j], row[j]
                f.quad(m["curb"], a, b, b - Z * 1.4, a - Z * 1.4)
        prev = row
    f.finish_part("麦地巷路分岔与西口铺装" if west else "塘源路东口与弯道铺装", source)


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    f = Site(group)
    f.site = "学苑南岸"
    at = sample_mesh(scene)
    mat = bpy.data.materials
    m = dict(
        road=mat["SUSTech · asphalt"],
        side=mat["SUSTech · sidewalk"],
        curb=mat["SUSTech · curb"],
        stripe=paint("路面热熔白", (0.83, 0.81, 0.72), "line", 0.76),
        yellow=paint("中心黄线", (0.73, 0.45, 0.049), "line", 0.72),
    )
    gate(scene, f, at, m)
    trunk_clearance(scene, at)
    for west in (True, False):
        link(f, at, m, west)
    bpy.context.view_layer.update()
