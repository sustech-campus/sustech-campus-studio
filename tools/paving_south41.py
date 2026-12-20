# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Southern approaches to campus buildings."""
from math import atan2
from pathlib import Path
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import business23
from north19 import coords, MIRROR
from paving_center40 import cut, paver
from plaza38 import GROUND, slab
from surface40 import keep_points


def courses(obj, start, axis, stations, edges, finishes, paints, layout):
    """Split the original graded faces at stations along a local baseline."""
    a = axis.normalized()
    b = Vector((-a.y, a.x, 0))
    mesh = obj.data
    indices = {}
    for label, mat in paints.items():
        if mesh.materials.find(mat.name) < 0:
            mesh.materials.append(mat)
        indices[label] = mesh.materials.find(mat.name)
    lo, hi = min(stations), max(stations)
    left, right = min(edges), max(edges)

    def window(x, y):
        dx, dy = x - start.x, y - start.y
        s, t = dx * a.x + dy * a.y, dx * b.x + dy * b.y
        return (s > lo - 10) & (s < hi + 10) & (t > left - 10) & (t < right + 10)

    def finish(p, _):
        s, t = (p - start).dot(a), (p - start).dot(b)
        if lo < s < hi and left < t < right:
            return layout(s, t)

    cuts = [(start + b * t, b) for t in edges] + [(start + a * s, a) for s in stations]
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    counts = cut(obj, bm, indices, {'SUSTech · ' + key for key in finishes}, window, cuts, finish)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    assert set(counts) == set(paints), (obj.name, start, counts)
    return counts


def stone(name, level, axis):
    m = slab(name, level)
    turn = next(n for n in m.node_tree.nodes if n.type == 'VECTOR_ROTATE')
    turn.inputs['Angle'].default_value = -atan2(axis.y, axis.x)
    return m


def apply(scene):
    grade, road = [scene.objects[name] for name in GROUND]
    # 400/401. Two rows of columns, then an open forecourt. Stop before
    # the first pair of purpose-built planting bays at station 15.
    o, u = business23.O, business23.V
    courses(grade, o, u, [-8, 11.5], [-9.1, 9.1], ['grass'],
            {'stone': stone('教学街柱下浅灰石', .405, u)}, lambda s, t: 'stone')
    grade['教学街柱廊41'] = MIRROR + '401,90,0,90,0'

    # 179-182. Reconnect the fired-brick courses in research20.streets
    # across the junction. Leave the driveway to the west alone.
    v = Vector((-.0815, -.9967, 0))
    bands = ('red', 'grey', 'grey', 'brown', 'grey', 'red',
             'red', 'grey', 'brown', 'grey', 'grey', 'brown')
    courses(road, Vector((-636.15, -559.2, 0)), v,
            [.345 * i for i in range(-4, 94)], [-3.58, 3.58],
            ['asphalt', 'rosePath', 'sidewalk', 'curb'],
            {key: bpy.data.materials['实景 · 二研 · 烧结砖 ' + str(index)]
             for key, index in [('red', 0), ('grey', 8), ('brown', 6)]},
            lambda s, t: bands[int(s // .345) % len(bands)])
    road['台州楼街口41'] = MIRROR + '180,180,0,90,0'

    # 74-77. Light clay-grey paving, a narrow longitudinal grey course
    # and the darker stone flooring under the overhang. No new level.
    a = Vector((.924, -.382, 0))
    courses(road, Vector((-474, -231.5, 0)), a, [0, 65.8],
            [-6.5, -5.4, -4.95, -3.8, -3.3, -.92, -.65, 4.6],
            ['asphalt', 'sidewalk', 'curb', 'courtyard'],
            {'pale': paver('一丹北口浅灰砖', (.417, .39, .342), -atan2(a.y, a.x)),
             'ash': stone('一丹北廊灰石', .275, a),
             'charcoal': stone('一丹北廊深灰分带', .183, a)},
            lambda s, t: 'charcoal' if (-5.4 < t < -4.95 or -3.8 < t < -3.3 or -.92 < t < -.65)
            else 'ash' if t < -3.3 else 'pale')
    road['一丹北廊41'] = MIRROR + '75,180,0,90,0'

    # 160/161. At the south-west forecourt, keep the actual tree beds
    # along the building and only change the strip labelled as asphalt.
    a = Vector((-.924, .382, 0))
    courses(road, Vector((-485.22, -410.39, 0)), a, [0, 33.6],
            [-4.15, 4.15], ['asphalt'],
            {'pale': paver('南科大中心西南口浅褐砖', (.364, .327, .271), -atan2(a.y, a.x))},
            lambda s, t: 'pale')
    road['南科大中心西南口41'] = MIRROR + '161,180,0,90,0'

    # Leave explicit tree grates and both ends of the lawn intact.
    # Only delete individual scatter roots, never trees by crown extent.
    removed = {}
    for ob in scene.objects:
        if ob.type != 'MESH' or ob.data.polygons or not ob.name.startswith(('草坡 · ', '山林阔叶 · ', '行道树 · ')):
            continue
        points = coords(ob)
        x, y, z = points.T
        if ob.name.startswith('草坡'):
            s, t = (points - o) @ u, (points - o) @ business23.U
            mask = (s > -8) & (s < 11.5) & (abs(t) < 9.1) & (abs(z - 29.75) < .3)
        elif ob.name.startswith('山林'):
            mask = (x + 230.65)**2 + (y + 475.44)**2 < .04
        else:
            edge = (y > -597) & (y < -544) & (abs(x + 631.39 - .0817 * (y + 564.23)) < .2)
            portico = ((x + 641.03)**2 + (y + 570.93)**2 < .04) | ((x + 643.06)**2 + (y + 581.83)**2 < .04)
            mask = edge | portico
        if mask.any():
            removed[ob.name] = int(mask.sum())
            keep_points(ob, points, mask)
    print('Southern roots removed', removed)
    bpy.context.view_layer.update()
    return removed


if __name__ == '__main__':
    apply(bpy.context.scene)
