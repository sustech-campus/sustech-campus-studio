# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Retain the planted tree pits, open the parking bays and conference verges."""
from math import atan2
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from north19 import coords, MIRROR
from paving_center40 import paver
from paving_south41 import courses
from surface40 import keep_points

# Select the scatter roots by position. Do not touch the row across the
# street, ornamental planters or any of the five conference tree grates.
PARKING = [
    (-208.57, 513.01), (-214.69, 514.77), (-223.65, 517.10),
    (-232.60, 519.43), (-241.55, 521.76), (-250.50, 524.10),
]
NORTH_WING = [
    (-602.96, -753.58), (-596.46, -760.16), (-590.36, -766.63),
    (-584.22, -773.54), (-578.09, -780.46), (-565.81, -794.30),
]
SOUTH_WING = [
    (-538.59, -829.55), (-533.86, -837.73), (-529.14, -845.69),
    (-524.42, -853.64), (-519.70, -861.60),
]
RIVER_WALK = [(-531.52, -815.07)]


def sidewalk(road, label, anchor, heading, s0, s1, t0, t1, rgb):
    # Width bounds isolate a single side of the carriageway. The existing
    # edges define the actual width, including tapers at the junctions.
    start = Vector((*anchor, 0))
    axis = Vector((*heading, 0))
    mat = paver(label, rgb, -atan2(axis.y, axis.x))
    return courses(road, start, axis, [s0, s1], [t0, t1], ['sidewalk'],
                   {'brick': mat}, lambda s, t: 'brick')


def apply(scene):
    road = scene.objects['03  路网与铺装']
    # 769/770/771: the continuous walk below the retaining wall.
    sidewalk(road, '荔园北街墙下红砖', (-250.5, 524.1), (.967, -.252),
             -1.5, 43, 6, 10.5, (.369, .179, .12))
    # 855-858: the opposite side already has its own red paving. Stop at
    # the apron of the first hall and leave the bus loading area clear.
    sidewalk(road, '欣园一栋坡下红砖', (23, 821), (-.41, .91),
             -23, 0, -10, -5, (.303, .122, .081))
    sidewalk(road, '欣园一栋转角红砖', (23, 821), (-.76, .65),
             -4, 18, -13, -5, (.303, .122, .081))
    # 226-231: warm grey modular paving on the building side only. Keep
    # the granite entrance apron, grated drain and lakeside path as built.
    sidewalk(road, '会议中心西翼步砖', (-579, -780), (.66, -.75),
             -30, 19.5, -.5, 4, (.31, .241, .195))
    sidewalk(road, '会议中心东翼步砖', (-535, -836), (.512, -.859),
             -10, 31, -.5, 4, (.31, .241, .195))
    road['生活区与会议中心步砖41'] = ' '.join(
        MIRROR + f'{n},{yaw},0,90,0' for n, yaw in ((770, 90), (856, 90), (226, 270), (231, 270)))

    removed = {}
    for ob in scene.objects:
        if ob.type != 'MESH' or ob.data.polygons or not ob.name.startswith('行道树 · '):
            continue
        pos = coords(ob)
        x, y, z = pos.T
        mask = np.zeros(len(pos), dtype=bool)
        for x0, y0 in PARKING + NORTH_WING + SOUTH_WING + RIVER_WALK:
            mask |= ((x - x0)**2 + (y - y0)**2 < .12**2) & (abs(z - (53 if y0 > 0 else 27)) < 2)
        if mask.any():
            removed[ob.name] = int(mask.sum())
            keep_points(ob, pos, mask)
    print('Residence and conference roots removed', removed)
    bpy.context.view_layer.update()
    return removed


if __name__ == '__main__':
    apply(bpy.context.scene)
