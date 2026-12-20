# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Office entry and medical residence court."""
from math import atan2, floor
import bpy
import bmesh
import numpy as np
from mathutils import Vector

from north19 import coords, Geometry
from random import Random
from paving_center40 import cut
from plaza38 import GROUND, slab
from surface40 import keep_points, WOODY

OFFICE = Vector((-74, -243.5, 0))
COURT = Vector((469, 73, 0))
A = Vector((.88, .475, 0)).normalized()
B = Vector((.84, -.54, 0)).normalized()
APRON = '石材与透水砖 · 贴地铺装'


def normal(axis):
    return Vector((-axis.y, axis.x, 0))


def stones(name, axis):
    mats = {}
    for i, value in enumerate((.505, .376, .444)):
        mat = slab(' · ' + name + str(i), value)
        rotate = next(n for n in mat.node_tree.nodes if n.type == 'VECTOR_ROTATE')
        rotate.inputs["Angle"].default_value = -atan2(axis.y, axis.x)
        mats[i] = mat
    return mats


def inlay(ob, base, axis, bounds, names, mats, pick):
    """Split the sloped surface itself. Use the same clipping planes for markings."""
    u, v = bounds
    side = normal(axis)
    def region(x, y):
        p = (x-base.x)*axis.x + (y-base.y)*axis.y
        q = (x-base.x)*side.x + (y-base.y)*side.y
        return (p > min(u)-18) & (p < max(u)+18) & (q > min(v)-18) & (q < max(v)+18)

    mesh = ob.data
    slots = {}
    for key, mat in mats.items():
        if mesh.materials.find(mat.name) < 0:
            mesh.materials.append(mat)
        slots[str(key)] = mesh.materials.find(mat.name)
    edit = bmesh.new()
    try:
        edit.from_mesh(mesh)
        edit.verts.index_update()
        def choose(p, name):
            label = pick((p-base).dot(axis), (p-base).dot(side))
            return str(label) if label is not None else None
        planes = [(base + n*d, n) for n, values in [(axis,u), (side,v)] for d in values]
        if mats:
            changed = cut(ob, edit, slots, names, region, planes, choose)
            assert changed, ob.name
        else:
            # Split continuous edge paint before removing the centre and verges.
            cut(ob, edit, {}, names, region, planes, lambda *_: None)
            omit = [f for f in edit.faces if mesh.materials[f.material_index].name in names
                    and choose(ob.matrix_world @ f.calc_center_median(), '') is not None]
            assert omit, ob.name
            bmesh.ops.delete(edit, geom=omit, context="FACES")
        edit.to_mesh(mesh)
    finally:
        edit.free()
    mesh.update()


def office(u, v):
    if -18 < u < 14 and -7.2 < v < 12.6:
        return (0, 2, 1, 0, 1, 2)[floor((v+7.2)/.6) % 6]


def medical(u, v):
    # Keep the existing main diagonal, exercise pads and the seats. Join
    # the two shaded building frontages at two points either side of the lawn.
    if not (-10 < u < 52 and -16.6 < v < 14):
        return
    across = (1 < u < 4 or 27 < u < 30 or 49.5 < u < 52)
    if v < -10.5 or (u > 7.5 and v > 9.6) or (across and (u > 7.5 or v < 0)):
        if -10.85 < v < -10.5 or 9.6 < v < 9.95 or (across and (u < 1.28 or 27 < u < 27.28 or u > 51.72)):
            return 1
        return 0
    if -3.6 < v < 2.1:
        return 2


def apply(scene):
    road = scene.objects[GROUND[1]]
    front = stones('办公楼前条石', A)
    bands = ([-18,14], [-7.2 + .6*i for i in range(34)])
    inlay(road, OFFICE, A, bands,
          {'SUSTech · ' + n for n in ('asphalt','sidewalk','curb','courtyard','path')}, front, office)
    for key in (APRON, APRON + '.002'):
        inlay(scene.objects[key], OFFICE, A, bands, {'实景 · 浅灰石板','实景 · 麻石错缝'}, front, office)
    for key in ('路面标线与斑马线','工学院红砖步道 · 路缘 · 盲道及车行边线'):
        inlay(scene.objects[key], OFFICE, A, ([-18,14],[2.5,11]), {
            'SUSTech · mark', 'SUSTech · ochre', '校道 · 白色漆', '校道 · 黄色漆'
        }, {}, lambda u,v: 1 if -18 < u < 14 and 2.5 < v < 11 else None)

    walk = stones('医学院生活庭院', B)
    edges = ([-10, 1, 1.28, 4, 7.5, 27, 27.28, 30, 49.5, 51.72, 52],
             [-16.6, -10.85, -10.5, -3.6, 0, 2.1, 9.6, 9.95, 14])
    inlay(scene.objects[GROUND[0]], COURT, B, edges, {'SUSTech · grass'}, walk,
          lambda u,v: medical(u,v) if medical(u,v) != 2 else None)
    inlay(road, COURT, B, edges, {'SUSTech · path','SUSTech · courtyard'}, walk, medical)

    for ob in scene.objects:
        if ob.type != 'MESH' or not ob.name.startswith(WOODY[:4]) or ob.data.polygons or ob.hide_render:
            continue
        p = coords(ob)
        u, v = (p-OFFICE) @ A, (p-OFFICE) @ normal(A)
        remove = (u > -18) & (u < 14) & (v > -7.2) & (v < 13.25)
        s, t = (p-COURT) @ B, (p-COURT) @ normal(B)
        for k in np.flatnonzero((s > -10) & (s < 52) & (abs(t)<17)):
            if medical(s[k], t[k]) in (0,1):
                remove[k] = True
        if remove.any():
            print('East entrances', ob.name, p[remove].round(2))
            keep_points(ob, p, remove)
    bpy.context.view_layer.update()
    hedges(scene)
    under_deck(scene)


def hedges(scene):
    terrain = scene.objects[GROUND[0]]
    up, side = Vector((0, 0, 1)), normal(B)
    geo, rng = Geometry(), Random(41012)
    green = [bpy.data.materials['北景 · 灌木' + str(i) + ' · hedge'] for i in range(5)]
    # Both longitudinal walks face a low planted border. Terminate the
    # hedge before the lateral paths and keep the existing exercise strip open.
    for v in (-10.08, 9.18):
        for start, end in ((8 if v > 0 else 4.45, 26.51), (30.42, 49.02)):
            for s in np.arange(start, end, .19):
                origin = terrain.matrix_world.inverted() @ (COURT + float(s)*B + v*side + up*85)
                hit, foot, _, index = terrain.ray_cast(origin, -up)
                if not hit or terrain.data.materials[terrain.data.polygons[index].material_index].name != 'SUSTech · grass':
                    continue
                q = terrain.matrix_world @ foot + up*rng.uniform(.15, .22)
                geo.spray(rng, q, B*.22, side*.324, up*.24, rng.choice((0, 1, 2)))
                for d in (-.17, 0, .17):
                    t = q + up*rng.uniform(.09,.16) + side*d
                    geo.spray(rng, t, B*.17, side*.143, up*.105, rng.choice((1, 2, 2, 3)))
                    geo.leaf(rng, t + up*.124, B, side, up, rng.choice((2, 3, 4)))
    assert geo.faces
    geo.finish(scene.collection, '医学院宿舍区 · 草坪两侧矮篱', green,
               'https://www.thepaper.cn/newsDetail_forward_34102859')
    bpy.context.view_layer.update()


def under_deck(scene):
    """Cut the sheltered concourse out of the hillside grass, at its own level.

    This inset follows the outline of the common deck at 38.65. The open
    well at 30.22 and the roof gardens are separate, untouched meshes.
    """
    terrain = scene.objects[GROUND[0]]
    corners = [
        (421, -166), (424, -111), (446, -108), (466, -89), (477, -90),
        (495, -127), (509, -132), (496, -171), (456, -182), (424, -170)
    ]
    edges = list(zip(corners, corners[1:] + corners[:1]))
    axes = [(Vector((x, y, 0)), Vector((b-y, x-a, 0)).normalized()) for (x, y), (a, b) in edges]
    brush = stones('医学院平台下灰石', Vector((.989, -.148, 0)))[2]
    mesh = terrain.data
    mesh.materials.append(brush)
    def paved(p, _name):
        if not 32 < p.z < 35.5 or (p.x-465.65)**2 + (p.y+135.36)**2 < 12.0**2:
            return
        # The east return of the platform is concave.
        crossings = sum(1 for (x, y), (a, b) in edges if (y > p.y) != (b > p.y)
                        and p.x < x + (p.y-y)*(a-x)/(b-y))
        if crossings % 2:
            return 'stone'

    edit = bmesh.new()
    try:
        edit.from_mesh(mesh)
        edit.verts.index_update()
        changed = cut(terrain, edit, {'stone': mesh.materials.find(brush.name)}, {'SUSTech · grass'},
                      lambda x, y: (x > 394) & (x < 536) & (y > -202) & (y < -66), axes, paved)
        assert changed, 'Missing medical concourse'
        edit.to_mesh(mesh)
    finally:
        edit.free()
    mesh.update()
    bpy.context.view_layer.update()
