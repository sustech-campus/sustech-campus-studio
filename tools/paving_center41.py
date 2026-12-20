# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Restore ground connections in sectors 05–07."""
from math import atan
import bmesh
import bpy
import numpy as np
from mathutils import Vector
from north19 import coords
from paving_center40 import cut, paver, X, Y


# Existing break points in the two hedge runs. The opposite rows have different
# offsets and openings. A single line projected across the road misses both.
GAPS = [(-707.5, -702.2, 37.8, 41.6), (-683.5, -675.5, 37.8, 41.6),
        (-651, -645.5, 37.8, 41.6), (-706.2, -701, 53.9, 61.2),
        (-682.3, -677.1, 53.9, 61.2), (-652.5, -647.4, 53.9, 61.2)]


def engineering(p, _):
    d = p.y - 0.139 * (p.x + 700)
    if any(a < p.x < b and s < d < t for a, b, s, t in GAPS):
        return 'brick'


def entrance(p, _):
    # Transverse stripes on the feeder, not on the lakeside through road.
    u = (p.x + 293.7) + 0.32 * (p.y - 81.3)
    v = (p.y - 81.3) - 0.32 * (p.x + 293.7)
    if abs(u) < 1.58 and -3.2 < v < 3.2 and (v + 3.2) % 0.91 < 0.49:
        return 'cross'


def faculty(p, _):
    if -120 < p.y < -32 and 47 < p.x < 100:
        # Red pavers with transverse grey courses. Use a modest bend in
        # the course direction at the terrace outside no. 4.
        d = (p.y + 54) - (p.x - 58) * (0.39 if p.y < -54 else 0.19)
        return 'trim' if d % 3 < .21 else 'red'


def restore_plants(scene):
    for obj in scene.objects:
        foliage = '工学院 · 修球、红叶灌丛与基脚花境' in obj.name
        if not foliage and not obj.name.startswith(('草坡 · 草地', '草坪 · 随地形栽植',
                                                    '树盘 · 沿路低草', '岸边灌丛 ·', '山林阔叶 ·')):
            continue
        if obj.type != 'MESH':
            continue
        p = coords(obj)
        x, y, z = p.T
        d = y - 0.139 * (x + 700)
        if foliage:
            # Correct the 0.015 m/m divergence of the hedge axis from the
            # paving, including the associated leaf instance origins.
            a = (x > -735) & (x < -622) & (d > 38) & (d < 58)
            y[a] += np.where(d[a] < 48, 40.26 - 41.82, 55.31 - 53.64) - 0.015 * (x[a] + 700)
        else:
            # Move only point instances within the six cuts, not their
            # shared source meshes or the crown geometry of adjacent trees.
            a = np.zeros(len(x), dtype=bool)
            for l, r, s, t in GAPS:
                inside = (x > l - .12) & (x < r + .12) & (d > s) & (d < t)
                delta = np.where(x < (l + r) / 2, l - .4, r + .4) - x
                dx = np.where(inside, delta + .16 * (x - (l + r) / 2), 0)
                x += dx
                y += .139 * dx
                a |= inside
        print('Engineering planting', obj.name, a.sum(), flush=True)
        if not a.any():
            continue
        inv = np.asarray(obj.matrix_world.inverted())
        local = np.empty((len(x), 3), np.float32)
        obj.data.vertices.foreach_get('co', local.ravel())
        local[a] = p[a] @ inv[:3, :3].T + inv[:3, 3]
        obj.data.vertices.foreach_set('co', local.ravel())
        obj.data.update()


def apply(scene):
    marks = {'brick': bpy.data.materials['SUSTech · streetBrick'],
             'cross': bpy.data.materials['SUSTech · mark'],
             'red': paver('教工东侧绛砖', (.267, .107, .082), -atan(.39)),
             'trim': paver('教工东侧灰砖', (.171, .159, .144), -atan(.39))}
    edge = Vector((-.139, 1, 0))
    axes = [(X * v, X) for v in sorted({i for a, b, _, _ in GAPS for i in (a, b)})]
    axes += [(Vector((-700, v, 0)), edge) for v in (37.8, 41.6, 53.9, 61.2)]
    e = [(X * v, X) for v in (47, 100)] + [(Y * v, Y) for v in (-120, -54, -32)]
    for m, runs in [(.39, range(-28, 2)), (.19, range(-1, 10))]:
        e += [(Vector((58, -54 + i * 3 + v, 0)), Vector((-m, 1, 0))) for i in runs for v in (0, .21)]
    o = Vector((-293.7, 81.3, 0))
    zebra = [(o + X * u, Vector((1, .32, 0))) for u in (-1.58, 1.58)]
    zebra += [(o + Y * (-3.2 + .91 * i + t), Vector((-.32, 1, 0))) for i in range(7) for t in (0, .49)]
    for key in ('01  山地与草坪', '03  路网与铺装'):
        obj = scene.objects[key]
        mesh = obj.data
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.index_update()
        def patch(mat, region, planes, choose, keys):
            brushes = {}
            for label in keys:
                m = marks[label]
                if mesh.materials.find(m.name) == -1:
                    mesh.materials.append(m)
                brushes[label] = mesh.materials.find(m.name)
            counts = cut(obj, bm, brushes, {'SUSTech · ' + mat}, region, planes, choose)
            assert all(counts.get(k) for k in keys), counts

        if key.startswith('01'):
            patch('grass', lambda x, y: (x > -716) & (x < -635) & (y > 30) & (y < 77),
                  axes, engineering, ['brick'])
        else:
            patch('asphalt', lambda x, y: (x > -303) & (x < -285) & (y > 74) & (y < 90),
                  zebra, entrance, ['cross'])
            patch('sidewalk', lambda x, y: (x > 43) & (x < 104) & (y > -125) & (y < -25),
                  e, faculty, ['red', 'trim'])
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
    restore_plants(scene)
    bpy.context.view_layer.update()
