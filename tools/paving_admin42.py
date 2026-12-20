# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Administration building, courtyard through to the two library crossings."""
from math import atan2
import bpy
import numpy as np
from mathutils import Vector

from north19 import coords
from paving_center40 import paver
from paving_south41 import courses, stone
from plaza38 import GROUND
from surface40 import keep_points

SOUTH = Vector((-492.7, -634.4, 0))
S = Vector((.8, -.602, 0)).normalized()
EAST = Vector((-443, -672, 0))
E = Vector((.734, .679, 0)).normalized()
WEST = Vector((-480, -593, 0))
W = Vector((-.182, -.983, 0)).normalized()
N = Vector((.99, -.145, 0)).normalized()


def terrace(scene, key, base, direction, top):
    """Retain the beds, the underside, the stairs, and all drainage joints."""
    ob = scene.objects[key]
    me = ob.data
    face = me.materials.find('南科 · 铺装')
    me.materials.append(stone(base, .471, direction))
    dest = len(me.materials) - 1
    n = 0
    for f in me.polygons:
        if f.material_index != face:
            continue
        z = [(ob.matrix_world @ me.vertices[i].co).z for i in f.vertices]
        if max(z) - min(z) < .002 and abs(min(z) - top) < .004:
            f.material_index = dest
            n += 1
    assert n, key
    me.update()
    print('Admin stone slabs', key, n)


def apply(scene):
    hill, road = [scene.objects[key] for key in GROUND]
    # The terrace, its six circular beds and the bridge all shared a
    # generic courtyard material. Replace the two upper traffic surfaces.
    terrace(scene, '行政楼 · 庭院 · 花池与首层门厅', '行政楼内院浅灰板', S, 28.765)
    terrace(scene, '行政楼 · 连续步桥', '行政楼上层连桥灰板', N, 33.8)

    def brushes(name, axis):
        return {
            'brick': paver(name + '陶砖', (.175, .157, .146), -atan2(axis.y, axis.x)),
            'edge': stone(name + '浅色嵌条', .435, axis)
        }

    # West entrance (109–113). Keep the existing double sill and the
    # layer under the portico. Carry the brick across the asphalt strip.
    west = brushes('行政楼西路', W)
    courses(road, WEST, W, [-12, 6.5, 6.81, 18, 18.31, 46.5], [-13, -1, -.76, 4],
            ['asphalt', 'sidewalk'], west,
            lambda u, v: 'edge' if -1 < v < -.76 else 'brick')
    # The lower library path already has a fine drainage strip in the
    # centre. Finish both sides of that strip and the remaining east reach.
    north = brushes('行政楼北连廊', N)
    courses(road, Vector((-477.6, -590.55, 0)), N,
            [-3.2, 62, 62.31, 72, 72.31, 88.8], [-4.6, 1.32, 1.56, 1.99],
            ['path'], north,
            lambda u, v: 'edge' if 1.32 < v < 1.56 or 62 < u < 62.31 or 72 < u < 72.31 else 'brick')

    # Southwest (112, 113) and southeast (359–361). Cross courses are
    # inlaid into the same sloping terrain on both sides of each mesh seam.
    south = brushes('行政楼南侧', S)
    east = brushes('行政楼东侧', E)

    def south_colour(u, v):
        if -9.01 < v < -8.77 or -3.92 < v < -3.59 or any(0 < u - k < .31 for k in (6, 19, 32, 45)):
            return 'edge'
        return 'brick'

    def east_colour(u, v):
        if v > -4.74 and not (12 < u < 16 or 39 < u < 43):
            return None
        if -10.87 < v < -10.64 or -5.04 < v < -4.74 or any(0 < u-k < .31 for k in (13, 27, 40, 53)):
            return 'edge'
        return 'brick'

    for ob, names in [(hill, ['grass']), (road, ['path','courtyard'])]:
        courses(ob, SOUTH, S, [1, 6, 6.31, 19, 19.31, 32, 32.31, 45, 45.31, 55],
                [-9.01, -8.77, -3.92, -3.59, -.2], names, south, south_colour)
        courses(ob, EAST, E, [-3.6, 12, 13, 13.31, 16, 27, 27.31, 39, 40, 40.31, 43, 53, 53.31, 57],
                [-10.87, -10.64, -5.04, -4.74, 8.3], names, east, east_colour)

    # Exclude only the two field trees and one street seed superimposed
    # on the inner terrace, plus one field seed in the new southeast walk.
    for key, roots in [
        ('山林阔叶 · 21909', [(-437.93, -636.88), (-416.36, -628.2), (-428, -668.4)]),
        ('行道树 · 4128', [(-455.72, -641.04)]),
    ]:
        ob = scene.objects[key]
        pts = coords(ob)
        drop = np.zeros(len(pts), bool)
        for point in roots:
            drop |= np.linalg.norm(pts[:, :2] - point, axis=1) < .12
        assert drop.sum() == len(roots), key
        keep_points(ob, pts, drop)
    bpy.context.view_layer.update()
