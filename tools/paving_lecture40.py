# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Lecture Hall 1 walk between the teaching and research buildings.

The transverse courses, ochre guidance strip and alternating lawn setbacks
are visible from 165 through 174. The existing forecourt pavers at the two
ends are left in place. Cut the terrain instead of superimposing a decal.
"""
from math import atan2
import bmesh
import bpy
from mathutils import Vector
from check_roads34 import surface
from plaza39 import PATH, COUNT, bases
from north19 import MIRROR
from paving_center40 import cut, paver
from plaza38 import GROUND

O = Vector((-545.4, -407.6, 0))
U = Vector((-0.563, -0.82645, 0)).normalized()
V = Vector((-U.y, U.x, 0))


def move_light(scene):
    """Put the whole fixture and its night emitter on the east verge."""
    post = scene.objects[PATH]
    i = 189
    foot = Vector(bases(post)[i])
    assert (foot - Vector((-581.654, -455.865, 29.067))).length < .02
    dest = O + U * 59 + V * 3.98
    dest.z = 34
    z, mat = surface(scene.objects[k] for k in GROUND)(dest)
    print('Lecture Hall 1 path light', i, dest.xy, z, mat)
    assert mat.endswith(' · grass')
    dest.z = z - .018
    delta = dest - foot
    local = post.matrix_world.inverted().to_3x3() @ delta
    for j in range(i * COUNT[PATH], (i + 1) * COUNT[PATH]):
        post.data.vertices[j].co += local
    post.data.update()
    light = [o for o in scene.objects if o.type == 'LIGHT' and o.name.partition(' · ')[0] == '步道'][i]
    assert (light.matrix_world.translation - foot).xy.length < 1.6
    light.matrix_world.translation += delta
    bpy.context.view_layer.update()


def label(p, name):
    s, t = (p - O).dot(U), (p - O).dot(V)
    if not -10 < s < 101:
        return
    lo = -2.25 if s < 25 else -9.8
    hi = 1.88 if s < 25 else 3.40 if s < 60 else 2.53 if s < 85 else 1.88
    if not lo < t < hi:
        return
    if 1.08 < t < 1.40:
        return 'guide'
    if hi - t < 0.14 or t - lo < 0.14:
        return 'rim'
    return 'clay' if (s + 10) % 2.5 < 0.62 else 'ash'


def apply(scene):
    angle = atan2(U.x, U.y)
    colors = {
        'ash': ('烟灰', (0.233, 0.226, 0.21)),
        'clay': ('陶红', (0.243, 0.104, 0.083)),
        'guide': ('导向', (0.573, 0.354, 0.096)),
        'rim': ('石边', (0.41, 0.404, 0.38)),
    }
    marks = {k: paver('一教西街' + title, color, angle) for k, (title, color) in colors.items()}
    sections = {-10, 25, 60, 85, 101}
    sections.update(-10 + i * 2.5 + j for i in range(45) for j in (0, 0.62))
    lines = [(O + U * s, U) for s in sorted(sections)]
    lines.extend((O + V * t, V) for t in (-9.8, -9.66, -2.25, -2.11, 1.08, 1.4, 1.74, 1.88, 2.39, 2.53, 3.26, 3.4))
    for key in GROUND:
        obj = scene.objects[key]
        mesh = obj.data
        for m in marks.values():
            mesh.materials.append(m)
        slots = {k: mesh.materials.find(mat.name) for k, mat in marks.items()}
        bm = bmesh.new()
        bm.from_mesh(mesh)
        bm.verts.index_update()
        def window(x, y):
            s = (x - O.x) * U.x + (y - O.y) * U.y
            t = (x - O.x) * V.x + (y - O.y) * V.y
            return (s > -22) & (s < 115) & (t > -18) & (t < 14)
        used = cut(obj, bm, slots, {'SUSTech · ' + n for n in ('grass', 'meadow', 'asphalt',
                   'courtyard', 'path', 'sidewalk', 'curb')}, window, lines, label)
        assert used.get('clay') and used.get('ash'), used
        bm.to_mesh(mesh)
        bm.free()
        mesh.update()
        obj['一教西街'] = MIRROR + '169,180,0,90,0'
        print('Lecture Hall 1', key, used)
    bpy.context.view_layer.update()
