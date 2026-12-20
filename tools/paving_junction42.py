# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Science / Lynn fork. Use the grade on the plaza side as a fixed datum."""
import bmesh
import bpy
import numpy as np
from mathutils import Vector

from north19 import Geometry, MIRROR, coords, paint
from paving_center40 import cut
from paving_south41 import stone
from plaza38 import GROUND
from surface40 import keep_points

U = Vector((.642, .767, 0)).normalized()
V = Vector((-U.y, U.x, 0))
Z = Vector((0, 0, 1))
O = Vector((-359.8, -573., 0)) - V*1.67
END = 37.62
REF = MIRROR + '373,90,0,90,0'


def at(s, t, z=0):
    return O + U*s + V*t + Z*z


def level(s):
    # Use an eased landing at each end. This is an estimated profile,
    # not a measured elevation or a model of the full garage beyond.
    return float(np.interp(s, [9., 12., 16., 31., 35., END],
                           [28.74, 28.65, 28.15, 26.13, 25.69, 25.58]))


def approach(obj, mats, lining=False):
    mesh = obj.data
    edit = bmesh.new()
    edit.from_mesh(mesh)
    edit.verts.index_update()
    indices = {}
    for label, mat in mats.items():
        if mesh.materials.find(mat.name) == -1:
            mesh.materials.append(mat)
        indices[label] = mesh.materials.find(mat.name)
    def window(x, y):
        return (x > -406) & (x < -298) & (y > -607) & (y < -490)
    # Cut all coincident skins with the same profile, including the fallback
    # skin seen at distant angles. Leave both rows of pavement tree pits alone.
    sides = [-10, -8.25, -4.55, -3.03, -2.78, -2.69, -2.39, -2.26,
             2.26, 2.39, 2.69, 2.78, 3.03, 4.52]
    along = [6.5, 9., 12., 16., 26., 31., 35., END, END+.14, 42.95]
    planes = [(at(0,t), V) for t in sides] + [(at(s,0), U) for s in along]

    def finish(p, name):
        s, t = (p-O).dot(U), (p-O).dot(V)
        if not (6.5 < s < 42.95 and -10 < t < 4.52):
            return
        if s < END and abs(t) < 2.78:
            if abs(t) > 2.69:
                return 'wall'
            if 2.26 < abs(t) < 2.39:
                return 'edge'
            return 'drive'
        if lining:
            return
        if s >= END and (abs(t) < 3.03 or name.endswith(('asphalt','sidewalk','curb'))):
            return 'plaza'
        # Keep the planted median on the Lynn side. The Science paving
        # returns around the retaining wall to meet both cycle shelters.
        if -10 < t < -2.78 and s > 31 and name.endswith(('grass','sidewalk','curb','asphalt')):
            return 'plaza'
        if s > 12 and 2.78 < abs(t) < 4.52 and name.endswith(('sidewalk','curb','asphalt')):
            return 'verge'

    names = {m.name for m in mesh.materials if m.name.startswith('SUSTech · ')}
    cut(obj, edit, indices, names, window, planes, finish)
    inv = obj.matrix_world.inverted()
    for vert in edit.verts:
        p = obj.matrix_world @ vert.co
        if p.x < -370 or p.x > -320 or p.y < -585 or p.y > -528:
            continue
        s, t = (p-O).dot(U), (p-O).dot(V)
        if 9.002 < s < END+.003 and abs(t) < 2.693 and 28 < p.z < 30:
            p.z = level(s) - (.12 if lining else 0.)
            vert.co = inv @ p
    edit.to_mesh(mesh)
    edit.free()
    mesh.update()


def walls(scene, wall):
    g = Geometry()
    cap = paint('西庭压顶', (.42,.433,.40), 'slate', .65)
    reveal = paint('西庭分缝', (.056,.065,.062), 'joint', .86)
    recess = paint('西庭背阴', (.015,.019,.023), 'wall', .94)
    for sign in (-1, 1):
        # The top of the retaining wall follows the surrounding ground.
        # The curb starts low at the mouth, leaving a clear sight triangle.
        for a,b in zip(np.linspace(10,END,29)[:-1],np.linspace(10,END,29)[1:]):
            a, b = float(a), float(b)
            height = 28.88 + .84*min(1,(a-10)/6)
            floor = level(b)-.17
            m = (a+b)*.5
            g.box(at(m,sign*2.74,(height+floor)/2), U*((b-a)/2), V*.177, Z*((height-floor)/2),0)
            g.box(at(m,sign*2.74,height+.027), U*((b-a)/2-.005), V*.191, Z*.029,1)
            for d in (2.561,2.919):
                g.box(at(a,sign*d,(height+floor)/2), U*.007, V*.004, Z*((height-floor)/2),2)
            g.box(at(m,sign*2.505,level(m)+.063),
                  U*((b-a)/2)+Z*((level(b)-level(a))/2), V*.077, Z*.11,1)
    for j in range(6):
        g.box(at(END-.06,(j-2.5)*.97,29.23), U*.135, V*.481, Z*.50,0)
    g.box(at(END-.06,0,29.76),U*.154,V*2.92,Z*.035,1)
    # Only the visible mouth is represented. The dark return conceals the
    # end of the mesh, which is below the public plaza.
    g.box(at(END-.07,0,27.12),U*.054,V*2.563,Z*1.624,3)
    for s in (10.1,35.4):
        g.box(at(s,0,level(s)+.013),U*.109,V*2.428,Z*.018,2)
        for i in range(-36,37):
            g.box(at(s,i*.066,level(s)+.033),U*.098,V*.012,Z*.009,0)
    ob = g.finish(scene.collection, '理学院西庭 · 下沉坡道挡边、压顶和截水沟',
                  [wall,cap,reveal,recess], REF)
    ob['streetStructure'] = True


def apply(scene):
    wall = paint('西庭深灰花岗石', (.157,.173,.169), 'wall', .85)
    mats = {'wall':wall, 'plaza':stone('理学院西北坡头浅石',.46,V),
            'drive':paint('西庭坡道',(.10,.102,.099),'asphalt',.91),
            'edge':paint('西庭坡缘',(.64,.628,.562),'line',.79),
            'verge':stone('西庭压边灰板',.31,U)}
    for name in (*GROUND, '校界 · 地表拼接衬层'):
        approach(scene.objects[name], mats, name.startswith('校界'))
    walls(scene, wall)
    # The existing row continues through the new paving. End at the
    # shelters. Keep the original street specimens and tree wells on the plaza.
    trees = scene.objects['行道树 · 4128']
    pts = coords(trees)
    s, t = (pts-O) @ U, (pts-O) @ V
    omit = (s > 31) & (s < 38.5) & (t < -3.5) & (t > -9)
    print('Slope entrance', pts[omit])
    assert omit.sum() == 1
    keep_points(trees, pts, omit)
    bpy.context.view_layer.update()
