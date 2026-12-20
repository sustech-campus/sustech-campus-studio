# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""West of Lynn Library. Ground observations at panorama stations 102–108."""
from math import atan2
from pathlib import Path
import sys
import bpy
import bmesh
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from north19 import MIRROR
from paving_center40 import cut, paver
from paving_south41 import stone

QUAD = "03  路网与铺装"
OLD = "实景 · 琳恩 · 深灰通行路面"
X, Y, Z = (Vector(row) for row in ((1, 0, 0), (0, 1, 0), (0, 0, 1)))


def edit_ground(scene):
    obj = scene.objects[QUAD]
    mesh = obj.data
    u = Vector((.178, 1, 0)).normalized()
    turn = Vector((.83, 1, 0)).normalized()
    mats = {
        'south': paver('琳恩西径 · 烟灰砖', (.121, .108, .094), -atan2(u.y, u.x)),
        'north': paver('琳恩西径 · 转角灰砖', (.12, .108, .094), -atan2(turn.y, turn.x)),
        'gravel': paver('琳恩西径 · 深灰缘沟', (.092, .082, .069), -atan2(u.y, u.x)),
        'return': stone('琳恩西径 · 广场交接', .428, turn),
        'lawn': bpy.data.materials['SUSTech · grass'],
    }
    slots = {}
    for label, mat in mats.items():
        if mesh.materials.find(mat.name) < 0:
            mesh.materials.append(mat)
        slots[label] = mesh.materials.find(mat.name)

    # A light stone approach at 102–103, a dark interlocking walk around
    # the corner. Do not reach the perpendicular path to the stream.
    def window(x, y):
        return (x > -502) & (x < -430) & (y > -590) & (y < -496)

    def label(p, key):
        x, y, z = p
        if not (-592 < y < -505 and -490 < x < -445 and 28 < z < 29):
            return
        # The last two bays of the approach use the generic street finish
        # rather than the library material. Match the end of the stone apron.
        if -461 < x and -518 < y and x+y > -972.8:
            if key in ('SUSTech · asphalt', 'SUSTech · sidewalk', 'SUSTech · curb'):
                return 'return'
        if key == OLD:
            if x + y > -972.8:
                return 'return'
            return 'south' if y < -536 else 'north'
        # Leave the abutment and the timber entrance landing clear.
        if -549.6 < y < -539.6:
            if key == 'SUSTech · sidewalk' and x < -470.2:
                return 'south'
            return
        flank = x - .178*(y+558)
        bend = x - .87*(y+526)
        if key == 'SUSTech · courtyard':
            if -574.6 < y < -525.5 and -472 < flank < -466.35 and bend > -460.65:
                return 'lawn'
        elif key == 'SUSTech · sidewalk':
            if -580 < y < -549.6 and -474.55 < flank < -470.2:
                return 'gravel' if flank > -473.88 else 'south'
            if -580 < y < -539.6 and -483 < flank < -480.4:
                return 'south'
            if -535 < y < -524 and -472 < bend < -468:
                return 'north'
            if -535 < y < -524 and -461.55 < bend < -458.12:
                return 'gravel' if bend > -460.65 else 'north'

    planes = [(Y*y, Y) for y in (-592, -580, -574.6, -549.6, -539.6, -536, -535, -525.5, -524, -518, -513, -505)]
    planes += [(Vector((-457.4, -515.4, 0)), X+Y)]
    planes += [(Vector((x, -558, 0)), X-.178*Y) for x in (-483, -480.4, -474.55, -473.88, -472, -470.2, -466.35)]
    planes += [(Vector((x, -526, 0)), X-.87*Y) for x in (-472, -468, -461.55, -460.65, -458.12)]
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        bm.verts.index_update()
        results = cut(obj, bm, slots, {OLD, 'SUSTech · sidewalk', 'SUSTech · courtyard',
                                      'SUSTech · asphalt', 'SUSTech · curb'},
                      window, planes, label)
        assert results.keys() == slots.keys(), results
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()
    obj['琳恩西路42'] = MIRROR + '105,180,0,90,0'


def island_corner(scene):
    # Ease the raised corner back from the diagonal approach to 102.
    # Move the sod and its coping together, leaving the bench in place.
    ob = scene.objects['琳恩北庭 · 树岛、桥边坐凳与铸铁方箅']
    mesh = ob.data
    inv = ob.matrix_world.inverted()
    changed = 0
    indices = {i for f in mesh.polygons
               if ' · lawn · ' in mesh.materials[f.material_index].name
               or ' · kerb · ' in mesh.materials[f.material_index].name for i in f.vertices}
    for i in indices:
        v = mesh.vertices[i]
        p = ob.matrix_world @ v.co
        if p.x < -450.5 and p.y > -513.45:
            weight = min(1, (-450.5-p.x)/1.5) * min(1, (p.y+513.45)/2.25)
            v.co = inv @ (p + (.78*X-.51*Y)*weight)
            changed += 1
    assert 0 < changed < 90 and not mesh.validate()
    mesh.update()


def remove_dashes(scene):
    # Drop the dashed car centre marking only. The ochre guide and pale
    # edge courses are part of the old separate western walkway mesh.
    ob = scene.objects['路面标线与斑马线']
    mesh = ob.data
    bm = bmesh.new()
    try:
        bm.from_mesh(mesh)
        chosen = []
        for f in bm.faces:
            x, y, z = ob.matrix_world @ f.calc_center_median()
            if mesh.materials[f.material_index].name != 'SUSTech · mark':
                continue
            c = -475.28 + .178*(y+544) + max(0, y+539)*.605
            if -580 < y < -512.5 and abs(x-c) < 3.3:
                chosen.append(f)
        assert chosen
        print('West car paint removed', len(chosen))
        bmesh.ops.delete(bm, geom=chosen, context='FACES')
        bm.to_mesh(mesh)
    finally:
        bm.free()
    mesh.update()


def apply(scene):
    edit_ground(scene)
    island_corner(scene)
    remove_dashes(scene)
    bpy.context.view_layer.update()
