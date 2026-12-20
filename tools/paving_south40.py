# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Science west cycle court, calibrated to mirror panorama nodes 366–371.

Sight lines establish two rows of contrasting pavers. The survey track
crosses the shifted building footprint, so use the wall and kerb to set the
lateral datum. Keep the existing verge trees on the road side.
"""
from math import atan2

import bpy
import bmesh
import numpy as np
from mathutils import Vector
from north19 import coords, paint, MIRROR
from plaza38 import GROUND, Z
from check_roads34 import surface

O = Vector((-349.38, -601.82, 0))
U = Vector((0.624, 0.7815, 0)).normalized()
V = Vector((-U.y, U.x, 0))
REF = MIRROR + '368,180,0,90,0'


def pt(u, v):
    return O + U * u + V * v


def recut(ob, red, buff):
    # Split only original terrain triangles, carrying slope across the joints.
    mesh = ob.data
    slots = mesh.materials
    use = {i for i, m in enumerate(slots) if m.name.endswith((' · grass', ' · meadow', ' · courtyard', ' · lawn'))}
    slots.append(red)
    slots.append(buff)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bm.verts.index_update()
    pos = coords(ob) - np.array(O)
    u, v = pos @ U, pos @ V
    near = set(np.flatnonzero((u > -38) & (u < 74) & (v > -18) & (v < 39)))
    active = [f for f in bm.faces if f.material_index in use and any(p.index in near for p in f.verts)]
    w = ob.matrix_world
    inv = w.inverted()
    for axis, cuts in [(U, (-12, -8, -3, 42, 48, 55)), (V, (2.8, 5.5, 8.5, 9.3, 11.3, 14.6, 16.1))]:
        normal = w.to_3x3().transposed() @ axis
        for d in cuts:
            origin = inv @ (O + axis * d)
            selected = []
            for f in active:
                offsets = [(p.co - origin).dot(normal) for p in f.verts]
                if min(offsets) < -0.0002 and max(offsets) > 0.0002:
                    selected.append(f)
            if not selected:
                continue
            edges = {e for f in selected for e in f.edges}
            result = bmesh.ops.bisect_plane(
                bm, geom=[*selected, *edges, *{p for e in edges for p in e.verts}],
                dist=0.0001, plane_co=origin, plane_no=normal,
            )
            active = list({f for f in active if f.is_valid} | {
                f for f in result['geom'] if isinstance(f, bmesh.types.BMFace) and f.is_valid
            })
    area = 0
    for f in active:
        delta = w @ f.calc_center_median() - O
        x, y = delta.dot(U), delta.dot(V)
        if not (-12 < x < 55 and 2.8 < y < 16.1):
            continue
        if x > 48 and y > 9.3:
            continue
        if x < -8 and y < 5.5:
            continue
        main = 5.5 < y < 8.5 or (x < -8 and y > 5.5)
        secondary = 11.3 < y < 14.6 or (x < -3 and y > 9.3) or (x > 42 and y > 9.3)
        f.material_index = len(slots) - (2 if main or secondary else 1)
        area += f.calc_area()
    changed = [f for f in active if len(f.verts) > 3]
    if changed:
        bmesh.ops.triangulate(bm, faces=changed)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    print('Science cycle court', ob.name, area)
    return area


def course(label, color):
    # The web exporter reads the brick node's dimensions and rotation.
    mat = paint(label, color, 'paver', 0.83)
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    direction = nodes.new('ShaderNodeVectorRotate')
    direction.rotation_type = 'Z_AXIS'
    direction.inputs['Angle'].default_value = -atan2(U.y, U.x)
    brick = nodes.new('ShaderNodeTexBrick')
    for key, value in [('Scale', 1), ('Brick Width', 0.21), ('Row Height', 0.105), ('Mortar Size', 0.002)]:
        brick.inputs[key].default_value = value
    for key, scale in [('Color1', 1), ('Color2', 0.88), ('Mortar', 0.42)]:
        brick.inputs[key].default_value = (*[channel * scale for channel in color], 1.0)
    links.new(nodes.new('ShaderNodeNewGeometry').outputs['Position'], direction.inputs['Vector'])
    links.new(direction.outputs['Vector'], brick.inputs['Vector'])
    links.new(brick.outputs['Color'], nodes['Principled BSDF'].inputs['Base Color'])
    return mat


def apply(scene):
    red = course('理学西庭红砖', (0.32, 0.136, 0.108))
    buff = course('理学西庭浅黄砖', (0.55, 0.395, 0.229))
    area = sum(recut(scene.objects[k], red, buff) for k in GROUND)
    assert 620 < area < 870, area
    bpy.context.view_layer.update()
    shelters(scene)


def shelters(scene):
    from residence20 import Shop

    group = bpy.data.collections.new('理学院 · 西庭单车泊位')
    scene.collection.children.link(group)
    rack = Shop(group, '理学院西庭', '368,180', O, U)
    rack.ref = REF
    bar = paint('单车架炭钢', (0.054, 0.070, 0.074), 'metal', 0.4)
    canopy = paint('单车棚夹胶玻璃', (0.28, 0.423, 0.443), 'glass', 0.27)
    glass = canopy.node_tree.nodes['Principled BSDF']
    glass.inputs['Transmission Weight'].default_value = 0.65
    grade = surface([scene.objects[k] for k in GROUND])

    def h(u, v):
        return grade(pt(u, v) + 31 * Z)[0]

    for v, a, bays in [(3.54, -2.5, 14), (10.23, -2.5, 14), (15.38, 7.5, 11)]:
        for i in range(bays + 1):
            u = a + 3.2 * i
            base = h(u, v)
            rack.part(bar, u, base + 1.17, -v, 0.065, 2.39, 0.065)
            rack.part(bar, u, base + 2.32, -v, 0.054, 0.08, 1.96)
            if i == bays:
                continue
            level = (base + h(u + 3.2, v)) * 0.5
            for dv in (-0.96, 0.96):
                rack.part(bar, u + 1.6, level + 2.35, -v + dv, 3.2, 0.07, 0.042)
            for j in range(2):
                rack.part(canopy, u + 0.8 + j * 1.6, level + 2.385, -v, 1.59, 0.024, 1.9)
            for dh in (0.19, 0.47, 1.76, 2.05):
                rack.part(bar, u + 1.6, level + dh, -v, 3.2, 0.028, 0.03)
            for j in range(5):
                x = u + j * 0.64 + 0.32
                z = h(x, v)
                rack.part(bar, x, z + 0.09, -v, 0.035, 0.048, 1.26)
    rack.flush('双排砖道、玻璃雨篷与车架')['streetStructure'] = True
