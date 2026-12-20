# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Gate One / Xueyuan Avenue / Tangkai Road. Apply once to the original gate layout.
The 19-level satellite photo shows four crossings and a median to the
south. Extend the two OSM carriageways to the existing junction, keeping
the old gate, signals, hatched box and bridge. All widths are estimates.
"""
import numpy as np
import bpy
from mathutils import Vector
from lynn30 import Site, Z
from north19 import coords, paint

GROUP = "一号门外 · 塘开路与学苑大道34"
REF = "https://www.openstreetmap.org/way/973194546"
C = Vector((-285.75, -858.03, 0))
E = Vector((0.834, 0.552, 0)).normalized()
N = Z.cross(E)
T = Vector((0.3385, -0.94099, 0)).normalized()
B = Z.cross(T)


def centre(s):
    # Shift from the mouth to the midpoint of the two OSM lanes.
    return C + T * s - B * (1.80 * max(0, min(1, s / 43)))


def height(s):
    # Smooth envelope above the independently triangulated city roads.
    return float(
        np.interp(
            s,
            [0, 10, 25, 40, 45, 54, 60, 76, 87, 94, 107, 119, 126, 134, 143],
            [
                27.565,
                27.573,
                27.616,
                27.814,
                27.938,
                27.866,
                27.659,
                27.868,
                28.056,
                28.070,
                27.89,
                27.612,
                27.52,
                27.365,
                27.27,
            ],
        )
    )


def pt(s, b, h=0):
    return centre(s) + B * b + Z * (height(s) + h)


def shift_seeds(scene):
    # Restore the three obstructing trees on the verge just behind the kerb.
    for name, old, s, b in [
        ("山林阔叶 · 21909", (-279.9985, -892.6364), 34, 14.45),
        ("行道树 · 4128", (-286.1353, -882.5787), 25, -14.15),
        ("棕榈 · 304", (-294.0294, -876.0837), 18, -15.8),
    ]:
        obj = scene.objects[name]
        p = coords(obj)
        ids = np.flatnonzero(np.linalg.norm(p[:, :2] - old, axis=1) < 0.10)
        assert len(ids) == 1, (name, ids)
        q = pt(s, b)
        q.z = 27.405
        obj.data.vertices[int(ids[0])].co = obj.matrix_world.inverted() @ q
        obj.data.update()


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    shift_seeds(scene)
    f = Site(group)
    f.site = "塘开路口"
    asphalt = bpy.data.materials["SUSTech · asphalt"]
    sidewalk = bpy.data.materials["SUSTech · sidewalk"]
    kerb = bpy.data.materials["SUSTech · curb"]
    white = paint("塘开反光白", (0.76, 0.742, 0.67), "line")
    gold = paint("塘开双黄", (0.76, 0.44, 0.07), "line")
    hedge = paint("塘开分车绿带", (0.071, 0.139, 0.023), "hedge")
    metal = paint("塘开信号钢管", (0.222, 0.251, 0.263), "metal")
    shell = paint("塘开灯罩", (0.024, 0.028, 0.031), "metal")
    red = paint("塘开停车灯", (0.849, 0.032, 0.006), "metal")
    green = paint("塘开通行灯", (0.014, 0.426, 0.183), "metal")
    # The old median nose shares edges with the through lanes. Keep that
    # triangulation and end the island one paving bay before the turn.
    road_mesh = scene.objects["03  路网与铺装"]
    mesh = road_mesh.data
    slot = mesh.materials.find(asphalt.name)
    assert slot >= 0
    for face in mesh.polygons:
        if mesh.materials[face.material_index] not in (sidewalk, kerb):
            continue
        p = road_mesh.matrix_world @ face.center - C
        if abs(p.dot(E)) < 17.95 and -0.85 < p.dot(N) < 1.5 and abs(p.z - 27.55) < 0.02:
            face.material_index = slot
    mesh.update()
    # Preserve the existing Xueyuan surface on either side of the throat.
    # Lower only the residual sidewalk across the southern branch. The
    # same original faces carry the urban edge; do not edit the whole grid.
    for name in ("03  路网与铺装", "校界 · 地表拼接衬层"):
        o = scene.objects[name]
        inv = o.matrix_world.inverted()
        p = coords(o)
        pick = np.flatnonzero((p[:, 0] > -305) & (p[:, 0] < -262) & (p[:, 1] > -884) & (p[:, 1] < -857))
        for i in pick:
            q = Vector(p[i])
            s = (q - C).dot(T)
            b = (q - centre(s)).dot(B)
            if 6.5 < s < 18 and abs(b) < 11.25 and 27.55 < q.z < 27.90:
                q.z = 27.53
                o.data.vertices[int(i)].co = inv @ q
        o.data.update()

    # Double carriageway with rounded returns into the south kerb.
    def width(s):
        d = max(0, min(1, (17.5 - s) / 9.8))
        return 9.95 + 5.3 * (1 - (1 - d * d) ** 0.5)

    prev = None
    for s in np.linspace(4, 143, 279):
        w = width(s)
        row = [pt(s, b) for b in (-w, 0, w)]
        if prev:
            for a, b, c, d in zip(prev, row, row[1:], prev[1:]):
                f.quad(asphalt, a, b, c, d)
            for i in (0, -1):
                a, b = prev[i], row[i]
                f.quad(asphalt, a, b, b - Z * 0.83, a - Z * 0.83)
        prev = row
    # Rounded kerb, flush at crossing, raised along the rest of the block.
    for sign in (-1, 1):
        prev = None
        # The west corner meets the skewed avenue further south. The
        # former symmetrical return crossed the last stripe of the zebra.
        for s in np.linspace(11.65 if sign < 0 else 4.55, 143, 272):
            w = width(s)
            k = min(1, max(0, (s - 21) / 2, (15 - s) / 2))
            # Retain the city side-street opening at the next junction.
            k *= min(1, max(0, (abs(s - 124.42) - 7) / 3))
            taper = min(1, (143 - s) / 8)
            k *= taper
            y = 0.015 + 0.113 * k
            row = [
                pt(s, sign * (w + b), z)
                for b, z in [
                    (0, 0),
                    (0, y),
                    (0.19, y),
                    (0.19, y - 0.008),
                    (1.01 + 1.92 * taper, y - 0.014),
                    (1.01 + 1.92 * taper, -0.93),
                ]
            ]
            if prev and not 117.5 < s < 131.5:
                for j, (a, b, c, d) in enumerate(zip(prev, row, row[1:], prev[1:])):
                    f.quad(sidewalk if j >= 3 else kerb, *([a, b, c, d] if sign > 0 else [d, c, b, a]))
            prev = row
    # City way 995989163 crosses Tangkai at station 124.4. Ease the
    # height difference over the mouth instead of leaving exposed cut ends.
    cross = scene.objects["深圳 · 路网与边线"]
    inv = cross.matrix_world.inverted()
    for sign in (-1, 1):
        prev = None
        for dist in np.linspace(0, 10, 26):
            b = sign * (9.95 + dist)
            axis = 124.43 + b * 0.018
            radius = 3.23 + 3.76 * max(0, 1 - dist / 5) ** 2
            row = []
            for i in range(9):
                q = pt(axis + radius * (i / 4 - 1), b)
                ok, p, _, _ = cross.ray_cast(inv @ (q + Z * 4), inv.to_3x3() @ -Z)
                if ok:
                    z = (cross.matrix_world @ p).z
                    q.z += (z - q.z + 0.009) * dist / 10
                row.append(q)
            if prev:
                for a, b0, c, d in zip(prev, prev[1:], row[1:], row):
                    f.quad(asphalt, *([a, b0, c, d] if sign > 0 else [d, c, b0, a]))
            prev = row
    ob = f.finish_part("双幅沥青、路缘和人行道", REF)
    ob["北行"] = "https://www.openstreetmap.org/way/973194530"

    # Road paint follows the vertical curve every two metres.
    def stripe(a, b, w, m=white):
        f.beam(m, a, b, w, 0.008)

    def longitudinal(s, t, b, w, m=white):
        n = max(1, int((t - s) / 2) + 1)
        for j in range(n):
            a = s + (t - s) * j / n
            c = s + (t - s) * (j + 1) / n
            stripe(pt(a, b, 0.018), pt(c, b, 0.018), w, m)

    for sign in (-1, 1):
        longitudinal(20, 105, sign * 9.67, 0.136)
        longitudinal(21, 105, sign * 0.827, 0.135, gold)
        for b in (3.75, 6.74):
            for s in range(24, 102, 7):
                longitudinal(s, s + 3.45, b * sign, 0.114)
        for s in range(22, 104, 2):
            a, b = pt(s, 0.625 * sign, 0.077), pt(s + 2, 0.625 * sign, 0.077)
            f.beam(kerb, a, b, 0.155, 0.164)
    for s in range(22, 104, 2):
        f.beam(hedge, pt(s, 0, 0.221), pt(s + 2, 0, 0.221), 1.12, 0.431)
    # South and lateral crossings perpendicular to each leg. The gate
    # has a dedicated zebra crossing before the guard booths.
    for b in range(-9, 10):
        stripe(pt(15.8, b, 0.022), pt(19.55, b, 0.022), 0.5)
    stripe(pt(21, 0.38, 0.021), pt(21, 9.65, 0.021), 0.33)

    def road(u, v, h=0):
        return C + E * u + N * v + Z * (27.585 + h)

    for sign in (-1, 1):
        u = sign * 15.4
        for j in range(-7, 8):
            stripe(road(u - 1.68, j), road(u + 1.68, j), 0.473)
        stripe(road(u + sign * 3, 0.89 * sign), road(u + sign * 3, 7.5 * sign), 0.311)
    f.finish_part("斑马线、分车岛与停止线", REF)
    # Approach arrows, recessed drain gratings and signal heads.
    for b in (2.29, 5.23, 8.22):
        longitudinal(25.8, 30.7, b, 0.20)
        a = pt(25.8, b, 0.026)
        for k in (-1, 1):
            stripe(a, pt(27.0, b + 0.52 * k, 0.026), 0.18)
    for sign in (-1, 1):
        for s in (23, 41, 60, 79, 98):
            p = pt(s, 9.43 * sign, 0.017)
            f.mesh.box(p, T * 0.37, B * 0.158, Z * 0.01, f.slot(shell))
            for i in range(-5, 6):
                a = p + T * (i * 0.064) + Z * 0.015
                stripe(a - B * 0.149, a + B * 0.149, 0.025, metal)
        p = pt(20.22, sign * 10.9, 0.064)
        f.rod(metal, p, p + Z * 4.02, 0.068, 10)
        f.rod(metal, p, p + Z * 0.35, 0.127, 10)
        for h in (2.48, 3.45):
            q = p + Z * h
            f.mesh.box(q, B * 0.168, T * 0.086, Z * 0.383, f.slot(shell))
            for j in (-1, 0, 1):
                c = q + Z * (j * 0.202)
                direction = B * sign if h < 3 else T * sign
                mat = (green if h < 3 else red) if j == (-1 if h < 3 else 1) else metal
                f.rod(mat, c + direction * 0.063, c + direction * 0.205, 0.077, 10)
    f.finish_part("过街灯与进水篦", REF)
    bpy.context.view_layer.update()
