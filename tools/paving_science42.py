# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Science south street and north passage, calibrated on the axes of the model."""
from math import atan2
from random import Random

import bpy
import numpy as np
from mathutils import Vector

from north19 import Geometry, MIRROR, coords, paint
from paving_center40 import paver
from paving_south40 import O as RACK, U as RACK_AXIS
from paving_south41 import courses, stone
from plaza38 import GROUND
from surface40 import keep_points

U = Vector((.784, -.621, 0)).normalized()
V = Vector((-U.y, U.x, 0))
Z = Vector((0, 0, 1))
SOUTH = Vector((-452, -716, 0))
DOOR = Vector((-274, -610, 0))


def south(scene, terrain):
    # 201–204: dark red inside a narrower band of ochre brick. Stop short
    # of the turning vehicle entry. The line of existing palms stays intact.
    turn = -atan2(U.y, U.x)
    red = paver('理学院西南透水红砖', (.348, .118, .084), turn)
    sand = paver('理学院西南透水黄砖', (.545, .328, .138), turn)

    def finish(s, t):
        if s > 57.6 and t < -1.99:
            return
        if 23 < s < 29.2 and t > -.3:
            return 'red'
        if s > 57.6:
            return 'sand' if t < -1.66 or t > .89 else 'red'
        return 'sand' if t < -2.52 or t > .89 else 'red'

    courses(terrain, SOUTH, U, [-1.9, 23, 29.2, 57.6, 65.2],
            [-2.88, -2.52, -1.99, -1.66, -.3, .89, 1.59],
            ['grass'], {'red': red, 'sand': sand}, finish)
    terrain['理学院西南步道'] = MIRROR + '202,90,0,90,0'

    for name in ['行道树 · 4128', '山林阔叶 · 21909']:
        ob = scene.objects[name]
        p = coords(ob)
        s, t = (p - SOUTH) @ U, (p - SOUTH) @ V
        mask = (s > -1.9) & (s < 57.6) & (t > -3.38) & (t < 1.59)
        print('Science south roots', name, p[mask].round(2))
        keep_points(ob, p, mask)


def north(scene, road):
    # Use the opening and columns as the datum, rather than the panoramic
    # capture coordinates, which fall inside the existing building footprint.
    pale = stone('理学北庭浅灰板', .471, U)
    grey = stone('理学北庭中灰板', .352, V)
    threshold = stone('理学北庭压边石', .292, U)

    def finish(s, t):
        if 9.86 < t < 10.15 or (t < 9.86 and (abs(s + 2) < .22 or abs(s-10) < .22)):
            return 'edge'
        if t < 9.86 and -14.1 < s < 13.9:
            return 'grey' if -2 < s < 10 else 'pale'
        return 'pale' if t > 9.86 else None

    courses(road, DOOR, U, [-56, -14.1, -2.22, -1.78, 9.78, 10.22, 13.9, 44],
            [-22.5, 9.86, 10.15, 14.45], ['courtyard'],
            {'pale': pale, 'grey': grey, 'edge': threshold}, finish)
    road['理学院北穿堂'] = MIRROR + '412,270,0,90,0'

    # The geometric strip in the passage is 0.10 m above the base courtyard.
    # Keep the flower bed clear of both walk-through routes along the sides.
    rng = Random(412)
    soil = paint('理学穿堂花池土', (.056, .033, .015), 'flint', .94)
    plants = [bpy.data.materials['北景 · 灌木' + str(i) + ' · hedge'] for i in range(5)]
    plants.extend([paint('理学穿堂红叶' + str(i), rgb, 'hedge', .79)
                   for i, rgb in enumerate([(.185, .012, .016), (.31, .019, .028), (.466, .043, .047)])])
    g, bed = Geometry(), Geometry()
    for s, width, base in [(4, 1.23, 29.30), (.32, .41, 29.20), (7.68, .41, 29.20)]:
        p = DOOR + U*s - V*3.5 + Z*base
        bed.box(p, U*(width+.074), V*9.58, Z*.05, 0)
        bed.box(p+Z*.047, U*width, V*9.50, Z*.012, 1)
        for i in range(94):
            for j in range(round(width*10)):
                x = (j+.5)*.20 - width
                y = .2*i - 9.3
                mid = s == 4 and abs(x) < .87 and abs(y) < 8.55
                cluster = p + U*(x+rng.uniform(-.038,.038)) + V*y + Z*rng.uniform(.15,.21)
                color = rng.choice((5,6,7)) if mid else rng.choice((0,1,1,2,2,3))
                g.spray(rng, cluster, U*.198, V*.189, Z*(.214 if mid else .166), color)
                for _ in range(3):
                    bud = cluster + U*rng.uniform(-.10,.10) + V*rng.uniform(-.09,.09)
                    g.leaf(rng, bud + Z*(.20 if mid else .164), U, V, Z, min(7, color+1))
    ref = MIRROR + '412,270,0,90,0'
    bed.finish(scene.collection, '理学院北穿堂 · 地植槽与灰石边', [threshold, soil], ref)
    g.finish(scene.collection, '理学院北穿堂 · 红叶与两侧绿篱', plants, ref)


def entries(road):
    # 361–363: a stone approach from the west kerb, with narrow dark
    # transverse joints at the first risers. Reuse the existing path grade.
    axis = Vector((.34, -.94, 0)).normalized()
    courses(road, Vector((-388.35, -654.45, 0)), axis,
            [-1.1, .31, .395, .75, .835, 1.19, 1.275, 8.6],
            [-4, 4], ['path'],
            {'approach': stone('理学西口浅石板', .46, axis),
             'joint': stone('理学西口压边', .255, axis)},
            lambda s, t: 'joint' if .31 < s < 1.275 and (s-.31) % .44 < .085 else 'approach')

    # 371–373: the cycle court opens into a continuous granite forecourt.
    # Bring the narrow older path material into the same grid as the apron.
    courses(road, Vector((-337, -574, 0)), U, [5.2, 37.2], [3.3, 16.4],
            ['path', 'courtyard'],
            {'apron': stone('理学车棚北口浅灰板', .471, U)}, lambda s, t: 'apron')
    road['理学院西口'] = MIRROR + '362,270,0,90,0'
    road['理学院西北口'] = MIRROR + '371,180,0,90,0'


def cycle_corner(terrain):
    # The two staggered ends of the ochre band stop before the red course.
    # Return the edging around its end to the kerb without widening the bays.
    buff = bpy.data.materials['北景 · 理学西庭浅黄砖 · paver']
    courses(terrain, RACK, RACK_AXIS, [-12.93, -12, -8], [4.58, 5.5, 12.5],
            ['grass'], {'buff': buff},
            lambda u, v: 'buff' if u < -12 or v < 5.5 else None)
    terrain['理学院车棚转角'] = MIRROR + '366,180,0,90,0'


def apply(scene):
    if scene.get('science42'):
        raise ValueError('Science ground already applied')
    terrain, road = (scene.objects[name] for name in GROUND)
    south(scene, terrain)
    cycle_corner(terrain)
    north(scene, road)
    entries(road)
    scene['science42'] = True
    bpy.context.view_layer.update()
