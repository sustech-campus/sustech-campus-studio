# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Restore the two long walks at Future Plaza, in the original campus scene.

2022 mirror faces 378/1, 379/1, 380/2 and 391/3 show the split bench,
lettered castings and gravel channels. Use the existing trees and subdivide
the edge courses to follow the actual changes in paving elevation. Retain
the later interrupted transverse pavers visible in the university's film.
"""
from functools import lru_cache
from math import pi, cos, sin
from random import Random

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from clearance20 import move_vertices
from east19 import Geometry
from north19 import coords, place, MIRROR

GROUP = '未来广场 · 林荫道与树池'
ORIGIN = Vector((-277, -520, 0))
U = Vector((0.784, -0.621, 0))
V = Vector((0.621, 0.784, 0))
Z = Vector((0, 0, 1))
REF = MIRROR + '379,270,0,90,0'


def at(u, v, h=0):
    return ORIGIN + (U * u + V * v) / U.length_squared + Z * h


def plane(p):
    return (p[:, :2] - np.asarray(ORIGIN.xy)) @ np.array([U.xy, V.xy]).T


def grade(scene):
    # BVH only across the walks. Avoid sampling the old skylights, people,
    # lamps and tree canopies as paving. Coordinates remain in world metres.
    slabs = []
    for name in ('01  山地与草坪', '03  路网与铺装', '石材与透水砖 · 贴地铺装', '未来广场 · 三色铺地与横向排水沟', '智华教学楼 · 西侧棋盘石铺地'):
        obj = scene.objects[name]
        p = coords(obj)
        m = obj.data
        m.calc_loop_triangles()
        faces = np.empty((len(m.loop_triangles), 3), 'i')
        m.loop_triangles.foreach_get('vertices', faces.ravel())
        q = p[faces]
        u, v = plane(p).T
        keep = (u > -160) & (u < 125) & (abs(v + 12) < 70) & (abs(p[:, 2] - 29.4) < 1.2)
        slabs.extend(q[keep[faces].any(1) & (q[:, :, 2].max(1) < 30.45)])
    vv = np.array(slabs).reshape(-1, 3)
    bvh = BVHTree.FromPolygons(
        vv.tolist(), np.arange(len(vv)).reshape(-1, 3).tolist(), all_triangles=True
    )

    @lru_cache(None)
    def height(u, v):
        p, _, _, _ = bvh.ray_cast(at(u, v, 30.48), -Z, 2.1)
        if p is None:
            raise ValueError(('No pavement', u, v))
        return p.z

    return height


def transplant(scene, h):
    obj = scene.objects['行道树 · 4128']
    xy = plane(coords(obj))
    inverse = obj.matrix_world.inverted()
    # Generated avenue trees overlap the detailed plaza specimens at the
    # skylights. Close the two empty bays to the west; set the rest back
    # from the walkway on the turf, as seen in 378/3 and 390/1.
    for old, u, v in (
        ((-23.89, 21.49), -105.48, -48.28),
        ((-7.48, 21.59), -113.68, -48.34),
        ((0.72, 21.65), -80.30, -40.02),
        ((17.13, 21.75), -95.35, -40.25),
        ((-82.96, 30.06), -111.46, 14.09),
        ((25.33, 21.8), -95.40, 14.03),
    ):
        hits = np.where(np.linalg.norm(xy - old, axis=1) < 0.055)[0]
        if len(hits) != 1:
            raise ValueError(('Avenue row changed', old))
        obj.data.vertices[int(hits[0])].co = inverse @ at(u, v, h(u, v) - 0.095)
    obj.data.update()


def straighten(scene, h):
    fixture = scene.objects['庭园灯 · 立杆和灯罩']
    points = coords(fixture)
    # Do not leave a lamp in a bench bay or on a casting. Two of the
    # housings were less than half a metre from their tree centre.
    for num, u, v in [
        (176, -101.4, -48.23),
        (174, -68.56, -48.03),
        (172, -35.75, -47.92),
        (245, -118.21, 20.89),
        (247, -93.55, 21.02),
        (249, -60.89, 21.28),
        (251, -20.94, 23.16),
    ]:
        light = scene.objects['步道 · 照明.' + str(num)]
        loc = light.matrix_world.translation
        selected = np.flatnonzero(np.linalg.norm(points[:, :2] - np.array(loc.xy), axis=1) < 0.32)
        if len(selected) != 48:
            raise ValueError(('Lamp geometry', num, len(selected)))
        delta = at(u, v, h(u, v) + 3.74) - loc
        move_vertices(fixture, selected, delta)
        m = light.matrix_world.copy()
        m.translation += delta
        light.matrix_world = m
    # Four walkers were still standing on the erased grass axis; two were
    # beside the red inlay instead of on it. Keep whole animated assemblies.
    for i, u, v in [
        (14, 6.94, 0.17),
        (15, 5.75, -0.81),
        (32, -54.22, -50.45),
        (33, -112.27, -45.73),
        (37, -79.95, -3.55),
        (38, -79.25, -4.29),
    ]:
        o = next(o for o in scene.objects if o.name.startswith(f'学生 {i:03d} · '))
        z = 29.323 if i in (37, 38) else h(u, v)
        m = o.matrix_world.copy()
        m.translation = at(u, v, z - 0.003)
        o.matrix_world = m


def paint(key, rgba, role):
    m = bpy.data.materials.new('广场 · ' + key + ' · ' + role)
    m.use_nodes = True
    m.diffuse_color = (*rgba, 1)
    b = m.node_tree.nodes.get('Principled BSDF')
    b.inputs['Base Color'].default_value = m.diffuse_color
    b.inputs['Roughness'].default_value = 0.61
    if role == 'metal':
        b.inputs['Metallic'].default_value = 0.37
    return m


class Bay(Geometry):
    def __init__(self, p, flip=1):
        super().__init__(p, U.xy * flip)

    def build(self, group, tag, ref=REF):
        m = bpy.data.meshes.new(tag)
        m.from_pydata(self.vertices, [], self.faces)
        mats = list(dict.fromkeys(self.materials))
        for a in mats:
            m.materials.append(a)
        m.polygons.foreach_set('material_index', [mats.index(a) for a in self.materials])
        m.update()
        return place(group, m, tag, ref)


def benches(group, h, wood, stone, edge):
    # Backs point to opposite sides on a common concrete base. The timber
    # seat returns down the front edge in six separate courses.
    rng = Random(379)
    for j, u in enumerate((-93.16, -84.96, -76.76, -60.36, -43.96)):
        v = -47.59 + 0.00635 * u
        f = Bay(at(u, v, h(u, v)))
        f.box(edge, 0, 0, -0.092, 3.06, 0.902, 0.165)
        for side in (-1, 1):
            # Node 379, looking at Lynn: the left half faces the lawn.
            x = -side * 0.8
            f.box(stone, x, 0, -0.051, 1.593, 1.007, 0.397)
            f.box(stone, x, -side * 0.241, 0.129, 1.593, 0.519, 0.22)
            for k in range(7):
                f.box(rng.choice(wood), x, side * (0.052 + 0.071 * k), 0.394, 1.576, 0.064, 0.046)
            for k in range(5):
                f.box(rng.choice(wood), x, side * 0.489, 0.147 + k * 0.051, 1.576, 0.041, 0.044)
            for d in (-0.686, 0.686):
                f.box(edge, x + d, -side * 0.034, 0.13, 0.045, 0.043, 0.696)
            for k in range(6):
                f.box(
                    rng.choice(wood),
                    x,
                    -side * (0.011 + 0.009 * k),
                    0.461 + k * 0.063,
                    1.563,
                    0.039,
                    0.055,
                )
            for d in (-0.693, 0.693):
                f.rod(edge, (x + d, side * 0.018, 0.461), (x + d, side * 0.022, 0.461), 0.009, 6)
        f.build(group, '卓越路 · 双面木座 ' + str(j + 1))


def castings(scene, group, h, iron, edge):
    # Reuse the eight earlier grates' measured lettering. Only copy their
    # upward-facing contours; the casting itself supplies the dark backing.
    source = scene.objects['智华教学楼与商学院 · 铸铁树池校名 1']
    m = source.data
    xyz = coords(source)
    xy = plane(xyz)
    xy -= 0.5 * (xy.min(0) + xy.max(0))
    zmax = xyz[:, 2].max()
    top = [p for p in m.polygons if p.normal.z > 0.94]
    rows = []
    for i in range(14):
        u = -113.68 + 8.202 * i
        rows.append((u, -47.582 + 0.00638 * u, 1))
    for i in range(12):
        u = -130.52 + 8.202 * i
        rows.append((u, 21.643 + 0.00639 * u, -1))
    for i, (u, v, s) in enumerate(rows):
        # Attach to the local paving plane. A level plate floats at one
        # edge of the ramp and disappears into its opposite edge.
        z = h(u, v)
        du = (h(u + 0.72, v) - h(u - 0.72, v)) / 1.44
        dv = (h(u, v + 0.72) - h(u, v - 0.72)) / 1.44

        def point(a, b, c):
            return at(u + a, v + b, z + du * a + dv * b + c)

        base = Bay(at(u, v, z))
        for j in range(32):

            def corner(k, inner):
                t = k * pi / 16
                r = 0.207 if inner else 0.791 / max(abs(cos(t)), abs(sin(t)))
                return point(r * cos(t), r * sin(t), 0.028)

            base.add(
                iron,
                [corner(j, True), corner(j, False), corner(j + 1, False), corner(j + 1, True)],
                [(0, 1, 2, 3)],
            )
        for j in range(4):
            a, b, c, d = [
                (-0.79, -0.79, 0.79, -0.79),
                (0.79, -0.79, 0.79, 0.79),
                (0.79, 0.79, -0.79, 0.79),
                (-0.79, 0.79, -0.79, -0.79),
            ][j]
            base.add(
                edge,
                [point(a, b, -0.061), point(c, d, -0.061), point(c, d, 0.028), point(a, b, 0.028)],
                [(0, 1, 2, 3)],
            )
        # Transform the relief, not the whole original mesh or its tree.
        for face in top:
            vertices = [
                point(*(xy[k] * s), 0.032 + max(0, xyz[k, 2] - zmax + 0.006))
                for k in face.vertices
            ]
            base.add(m.materials[face.material_index], vertices, [tuple(range(len(vertices)))])
        base.build(
            group,
            '卓越路 · 铸铁树围 ' + str(i + 1),
            MIRROR + ('378,270,0,90,0' if s == 1 else '391,90,0,90,0'),
        )


def drains(group, h, stone, gravel, shadow, *, sides=(-1, 1), spans=None, reference=None):
    if spans is None:
        spans = [(-129.8, -80.42), (-78.82, -36.2), (-34.6, 2.93)]
    # One narrow gravel course and two pale edge stones at each turf edge.
    # Leave gaps for the transverse walk and existing stepping stones.
    rng = Random(391)
    for side in sides:
        for start, end in spans:
            f = Bay(ORIGIN)

            def pt(x, y, dz):
                v = (
                    16.18 + 0.0064 * (x + 134) if side == 1 else -43.18 + 0.0064 * (x + 134)
                ) + side * y
                return at(x, v, h(x, v) + dz)

            n = int((end - start) / 0.68) + 1
            for k in range(n):
                left = start + (end - start) * k / n
                right = start + (end - start) * (k + 1) / n
                for low, high, mat, d in [
                    (0, 0.066, stone, 0.035),
                    (0.066, 0.45, shadow, 0.017),
                    (0.45, 0.52, stone, 0.034),
                ]:
                    a, b = left + 0.0017, right - 0.0017
                    ids = (0, 1, 2, 3) if side > 0 else (3, 2, 1, 0)
                    if low == 0.066:
                        a, b = left, right
                    vp = [pt(i, j, d) for i, j in ((a, low), (b, low), (b, high), (a, high))]
                    f.add(
                        mat,
                        vp + [p - Z * 0.075 for p in vp],
                        [ids]
                        + [(ids[i], ids[i - 1], ids[i - 1] + 4, ids[i] + 4) for i in range(4)],
                    )
                # Five facets per chip. Per-piece tone and asymmetric outline
                # keep the drain readable at street level without a texture.
                for row in range(4):
                    for j in range(5):
                        a = left + (0.103 + j * 0.12) + rng.uniform(-0.018, 0.018)
                        b = 0.113 + 0.096 * row + rng.uniform(-0.009, 0.009)
                        c = pt(a, b, rng.uniform(0.017, 0.022))
                        alpha = rng.random() * pi
                        vs = [
                            c
                            + U * (0.072 * cos(alpha + i * pi * 0.4))
                            + V * (0.053 * sin(alpha + i * pi * 0.4))
                            for i in range(5)
                        ]
                        f.add(
                            rng.choice(gravel),
                            vs + [c + Z * rng.uniform(0.011, 0.029)],
                            [(i, (i + 1) % 5, 5) for i in range(5)],
                        )
            f.build(group, '未来广场 · 洗石排水带', reference or MIRROR + '391,90,0,90,0')


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    h = grade(scene)
    stone = paint('浅灰压顶', (0.48, 0.47, 0.445), 'slab')
    iron = paint('铸铁树池', (0.084, 0.090, 0.094), 'metal')
    wood = [paint('南侧木条', (0.266 * k, 0.113 * k, 0.055 * k), 'wood') for k in (0.89, 1, 1.12)]
    gravel = [
        paint('石粒', (k * 0.98, k, k * 0.96), 'paver')
        for k in (0.092, 0.126, 0.16, 0.217, 0.283, 0.37)
    ]
    edge = paint('接缝', (0.036, 0.041, 0.045), 'metal')
    transplant(scene, h)
    straighten(scene, h)
    benches(group, h, wood, stone, edge)
    castings(scene, group, h, iron, edge)
    drains(group, h, stone, gravel, edge)
    bpy.context.view_layer.update()
    print('West and east walks', len(group.objects), 'objects')
