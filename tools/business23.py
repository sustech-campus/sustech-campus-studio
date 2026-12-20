# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""V22 -> V23, School of Business. Call apply(scene) in Blender.

All coordinates are local to the main colonnade. The enclosed corridor
shares its two long edges with the wing returns. Keep the bridge and both
wing entrances fixed. Correct the secondary column line. Locations of balcony
recesses are inferred from the fin bays at campus panorama nodes 425-437.
"""
from math import cos, sin, radians
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from residence20 import Shop
from north19 import place, paint

GROUP = '商学院 · 东立面、后院及教学街核查'
O = Vector((-247.434, -492.887, 0))
U = Vector((cos(radians(38.6)), -sin(radians(38.6)), 0))
V = Vector((-U.y, U.x, 0))
Z = Vector((0, 0, 1))
# axis along elevation, facade plane, extent on facade, sill, head, node
# Local X is to the right for the viewer. On the two north-facing
# elevations this means negative U. The east elevation uses positive V.
BAYS = [
    ('east', 89.0, 57.18, 67.14, 34.22, 38.14, '427'),
    ('east', 90.4, 43.98, 55.38, 38.58, 42.41, '427'),
    ('east', 90.4, 32.51, 43.81, 42.84, 46.66, '426'),
    ('east', 90.4, 21.0, 32.28, 47.13, 51.15, '426'),
    ('end', 79.4, -27.21, -20.91, 42.84, 46.66, '436'),
    ('entry', 78.0, -77.78, -74.68, 29.87, 38.14, '433'),
    ('entry', 78.6, -77.78, -74.68, 38.51, 46.69, '433'),
]


def subtract(loop, limits):
    """Clip one convex shell face to the outside of the opening."""
    for axis, level, sense in limits:
        out, inside = [], []
        for a, b in zip(loop, loop[1:] + loop[:1]):
            m, n = (a[axis] - level) * sense, (b[axis] - level) * sense
            if m <= 0:
                out.append(a)
            if m >= 0:
                inside.append(a)
            if m * n < 0:
                q = a.lerp(b, m / (m - n))
                inside.append(q)
                out.append(q)
        if len(out) >= 3:
            yield out
        if len(inside) < 3:
            return
        loop = inside


def carve(o, minimum=300):
    # The V22 curtain walls include full-length glazing underneath the
    # individual window surrounds. Cut through both layers and the fins.
    bm = bmesh.new()
    bm.from_mesh(o.data)
    bm.verts.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    M = o.matrix_world
    inv = M.inverted()
    local = []
    for v in bm.verts:
        d = M @ v.co - O
        local.append(Vector((d.dot(U), d.dot(V), d.z)))
    remove = []
    parts = []
    boxes = []
    for mode, plane, l, r, low, high, _ in BAYS:
        if mode == 'east':
            bounds = ((plane - 0.51, l, low), (plane + 1.01, r, high))
        else:
            bounds = ((-r, plane - 0.51, low), (-l, plane + 1.01, high))
        lo, hi = bounds
        boxes.append([(axis, p[axis], side) for axis in range(3) for p, side in ((lo, 1), (hi, -1))])
    for face in bm.faces:
        loop = [local[v.index] for v in face.verts]
        if not any(p.y > 74 or p.x > 88 for p in loop):
            continue
        hits = [
            limits for limits in boxes if all(any((p[i] - x) * s > 0 for p in loop) for i, x, s in limits)
        ]
        if not hits:
            continue
        remove.append(face)
        loops = [loop]
        for limits in hits:
            loops = [part for polygon in loops for part in subtract(polygon, limits)]
        parts.extend((verts, face.material_index) for verts in loops)
    if len(remove) < minimum:
        raise ValueError('School of Business shell has changed')
    print('Business recesses', len(remove), len(parts))
    bmesh.ops.delete(bm, geom=remove, context='FACES')
    for vertices, slot in parts:
        points = []
        for p in vertices:
            if not any((p - q).length < 0.0002 for q in points):
                points.append(p)
        if len(points) < 3:
            continue
        verts = [bm.verts.new(inv @ (O + U * p.x + V * p.y + Z * p.z)) for p in points]
        new = bm.faces.new(verts)
        new.material_index = slot
        if new.calc_area() < 1e-7:
            bmesh.ops.delete(bm, geom=verts, context='VERTS')
    bm.normal_update()
    bm.to_mesh(o.data)
    bm.free()
    o.data.update()


def alcove(group, mats, mode, plane, l, r, low, high, node):
    normal, right = (U, V) if mode == 'east' else (V, -U)
    f = Shop(group, '商学院', node + ',270', O + normal * plane + Z * low, right.xy)
    w, h = r - l, high - low
    x = (l + r) / 2
    dark, rail, metal, glazing, glow = mats
    depth = 1.12 if mode == 'entry' else 2.03
    b = f.part
    # Return walls overlap the cut edge by 45 mm. Recess the reflective
    # glazing behind a dark reveal and leave the centre physically open.
    for edge in (l, r):
        b(dark, edge, h / 2, (0.88 - depth) / 2, 0.116, h + 0.08, 0.88 + depth)
    b(dark, x, h - 0.015, (0.86 - depth) / 2, w + 0.09, 0.113, 0.86 + depth)
    b(dark, x, 0.016, (0.86 - depth) / 2, w + 0.09, 0.115, 0.86 + depth)
    b(dark, x, h / 2, -depth - 0.026, w, h, 0.113)
    n = max(3, round(w / 1.28))
    for i in range(n):
        at = l + (i + 0.5) * w / n
        b(glazing, at, h / 2, -depth + 0.056, w / n - 0.067, h - 0.201, 0.042)
        b(rail, at, h * 0.749, -depth + 0.085, w / n - 0.058, 0.043, 0.026)
    if mode == 'entry':
        for edge in (-1, 1):
            b(rail, x + edge * 0.487, h / 2, -0.988, 0.046, h - 0.118, 0.101)
        mid = h / 2
        b(metal, x, mid, -0.51, w, 0.63, 0.82)
        if low < 31:
            b(rail, x, -0.078, 0.811, w + 0.202, 0.132, 1.505)
            b(metal, x, 2.84, -0.78, w, 0.098, 0.38)
            for side in (-1, 1):
                b(metal, x + side * 0.115, 1.29, -0.934, 0.038, 0.77, 0.039)
        f.flush('后院东翼 · 通高凹窗及门洞')['streetStructure'] = True
        return
    b(rail, x, 0.518, 0.344, w - 0.116, 0.968, 0.146)
    b(metal, x, 1.027, 0.344, w - 0.105, 0.052, 0.163)
    for i in range(1, n):
        b(dark, l + i * w / n, 0.526, 0.423, 0.016, 0.89, 0.018)
    for i in range(2):
        b(glow, x + (0.5 - i) * w * 0.47, h - 0.082, -0.588, 0.052, 0.03, 1.907)
    f.flush('四层角廊' if mode == 'end' else '东侧错层露台')['streetStructure'] = True


def nameplate(scene, group, mats):
    # North face at nodes 436/1 and 437/1. Reuse the front nameplate's
    # actual bilingual outlines, including their existing university teal.
    src = scene.objects['商学院 · 广场廊桥中英文楼名']
    data = src.data.copy()
    f = Shop(group, '商学院', '437,270', O + V * 79.4, (-U).xy)
    pts = []
    for v in data.vertices:
        d = src.matrix_world @ v.co - O
        pts.append((d.dot(U), d.z, -d.dot(V)))
    points = np.asarray(pts)
    for mask, pos, dims in [
        (points[:, 0] < 35.86, (-24.64, 52.382, 1.173), (4.09, 1.115, 0.124)),
        (points[:, 0] >= 35.86, (-18.892, 52.053, 1.164), (7.104, 0.49, 0.096)),
    ]:
        selected = points[mask]
        points[mask] = ((selected - selected.min(0)) / np.ptp(selected, 0) - 0.5) * dims + pos
    for v, point in zip(data.vertices, points):
        v.co = f.point(*point)
    data.update()
    place(group, data, '商学院 · 北檐中英文校名牌', f.ref, True)
    for h in (51.943, 52.198):
        f.part(mats[0], -21.04, h, 1.073, 11.276, 0.052, 0.062)
        for i in range(10):
            f.part(mats[0], -26.06 + i * 1.34, h, 0.50, 0.053, 0.044, 1.109)
    f.flush('北檐标牌托架')['streetStructure'] = True


def post_row(scene):
    # Fit four pairs of bases and capitals in official scene 88047869
    # and three in campus mirror node 401. With the existing 4.85 m pitch,
    # the independent estimates are 5.253 and 5.279 m between column axes.
    # Registration constrains the second line, not the elevated roof edge.
    obj = scene.objects['智华教学楼与商学院 · 廊柱、窗槛与金属竖梃']
    M = obj.matrix_world
    inv = M.inverted()
    totals = []
    for x in (-7.275, -2.425, 2.425, 7.275):
        old = O + U * x + V * 0.61
        new = O + U * x - V * 1.915
        moved = 0
        for v in obj.data.vertices:
            delta = M @ v.co - old
            if delta.x**2 + delta.y**2 > 0.499**2:
                continue
            v.co = inv @ (new + Vector((delta.x * 0.79, delta.y * 0.79, delta.z)))
            moved += 1
        totals.append(moved)
    if len(set(totals)) != 1 or totals[0] < 100:
        raise ValueError(('Check bridge post, collars and head', totals))
    obj.data.update()
    print('Rear posts', totals)


def apply(scene):
    if GROUP in bpy.data.collections:
        return
    group = bpy.data.collections.new(GROUP)
    scene.collection.children.link(group)
    o = scene.objects['商学院']
    mats = (
        o.data.materials[15],
        paint('露台花岗岩', (0.208, 0.228, 0.216), 'wall'),
        o.data.materials[2],
        o.data.materials[6],
        scene.objects['商学院 · 跨街连廊'].data.materials[10],
    )
    post_row(scene)
    carve(o)
    carve(scene.objects['智华教学楼与商学院 · 廊柱、窗槛与金属竖梃'], minimum=8)
    for bay in BAYS:
        alcove(group, mats, *bay)
    nameplate(scene, group, mats)
    bpy.context.view_layer.update()
