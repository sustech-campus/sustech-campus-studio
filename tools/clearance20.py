# SPDX-FileCopyrightText: 2026 SUSTech Campus Studio contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Correct planting and pedestrian clearance on the original campus scene.

Blender 4.0. Import and call apply(scene), or run in memory with
blender -b model/SUSTech-Campus.blend --python-exit-code 1 -P tools/clearance20.py
Positions are in metres, east / north / elevation.
"""
import bpy
from mathutils import Vector


def local_move(obj, delta):
    # Preserve any scale and shear inherited from the parent.
    frame = obj.parent.matrix_world @ obj.matrix_parent_inverse if obj.parent else None
    obj.location += frame.to_3x3().inverted() @ delta if frame else delta


def move_vertices(obj, selected, delta):
    if obj.data.users != 1:
        raise ValueError('Shared mesh: ' + obj.name)
    offset = obj.matrix_world.to_3x3().inverted() @ delta
    for i in selected:
        obj.data.vertices[i].co += offset
    obj.data.update()


def grass(scene, x, y, z):
    terrain = scene.objects['01  山地与草坪']
    inv = terrain.matrix_world.inverted()
    hit, co, _, face = terrain.ray_cast(
        inv @ Vector((x, y, z + 1)), inv.to_3x3() @ Vector((0, 0, -1)), distance=2
    )
    if not hit or not terrain.data.materials[terrain.data.polygons[face].material_index].name.endswith('grass'):
        raise ValueError(f'Check verge at {x}, {y}')
    return terrain.matrix_world @ co


def lake_path(scene):
    # Mirror nodes 539–543 and the older block model show a tree line
    # in grass. Preserve the existing walking trail, curb and canopy shapes.
    row = scene.objects['行道树 · 4128']
    inverse = row.matrix_world.inverted()
    for i, x, y, north in (
        (936, -89.931, 1.151, 2.500),
        (937, -98.296, 0.050, 1.550),
        (938, -107.504, -0.830, 0.670),
        (939, -116.712, -1.711, -0.360),
        (940, -125.695, -2.349, -0.360),
    ):
        v = row.data.vertices[i]
        p = row.matrix_world @ v.co
        if abs(p.x - x) + abs(p.y - y) > .02:
            raise ValueError('Check lakeside tree row')
        ground = grass(scene, p.x, north, p.z)
        ground.z -= .085
        v.co = inverse @ ground
    row.data.update()


def teaching_street(scene):
    # Way 1019088580 has layer=-1. Its projected surface duplicates the
    # teaching street across the SE planting strip. Official scene 88047868
    # shows lawn on both sides of the patterned pavers. Leave the actual
    # pavers, grilles, trees, braces, plaza and both cross paths untouched.
    start = Vector((-239.053691, -493.714519))
    axis = Vector((52.245321, 69.421203)).normalized()
    side = Vector((axis.y, -axis.x))
    for name in ('03  路网与铺装', '校界 · 地表拼接衬层'):
        obj = scene.objects[name]
        mesh = obj.data
        path = {i for i, m in enumerate(mesh.materials) if m.name == 'SUSTech · path'}
        lawn = mesh.materials.find('SUSTech · grass')
        if lawn == -1:
            raise ValueError('Missing grass material on ' + name)
        points = [(obj.matrix_world @ v.co).xy - start for v in mesh.vertices]
        chosen = []
        for face in mesh.polygons:
            if face.material_index not in path:
                continue
            # Retain the original triangulation and its seamless edge heights.
            if all(7.0 <= points[i].dot(axis) <= 78.2 and abs(points[i].dot(side)) < 1.37
                   for i in face.vertices):
                chosen.append(face.index)
        if not 25 <= len(chosen) <= 65:
            raise ValueError(f'Check underground footprint on {name}: {len(chosen)}')
        for i in chosen:
            mesh.polygons[i].material_index = lawn
        mesh.update()
        print('Teaching lawn:', name, len(chosen))


def science(scene):
    # Official scene 3, planted bed alongside the approach to the underpass.
    # Move the complete small planting island, including the three poles,
    # both ties and all thirteen shrubs. Fit the shrubs inside the lawn.
    root = scene.objects['理学绿带 · 小乔木']
    p = root.matrix_world.translation.copy()
    if (p - Vector((-316.616, -682.695, 29.176))).length > .04:
        raise ValueError('Check science planting')
    centre = grass(scene, -318.62, -681.11, p.z)
    centre.z -= .024
    delta = centre - p
    plants = [o for o in scene.objects if o.name.startswith('理学绿带 · 地被')
              and (o.matrix_world.translation - p).length < 1.8]
    if len(plants) != 13:
        raise ValueError('Check shrubs around the science tree')
    for shrub in plants:
        old = shrub.matrix_world.translation.copy()
        point = centre + (old - p) * .61
        target = grass(scene, *point)
        target.z -= .017
        local_move(shrub, target - old)
    support = scene.objects['理学院 · 护树、压边、雨口与草坪侧树池']
    selected = {v.index for v in support.data.vertices
                if (support.matrix_world @ v.co - p).xy.length < 1.1}
    # Guard against dragging any adjacent connected mesh into the lawn.
    if len(selected) != 90 or any((e.vertices[0] in selected) != (e.vertices[1] in selected)
                                  for e in support.data.edges):
        raise ValueError(f'Check tree stakes: {len(selected)}')
    move_vertices(support, selected, delta)
    local_move(root, delta)


def garden_lights(scene):
    # #8 through the Lynn footbridge, #268 at the curb cut opposite
    # the science arcade. Move the complete fixtures with their emitters.
    group = scene.objects['庭园灯 · 立杆和灯罩']
    for i, x, y, east, north in (
        (8, -437.051, -596.159, -440.52, -593.73),
        (268, -431.597, -683.341, -434.30, -684.20),
    ):
        first = i * 48
        vertices = [group.matrix_world @ group.data.vertices[k].co for k in range(first, first + 48)]
        base = sum(vertices[:8], Vector()) / 8
        base.z = min(v.z for v in vertices)
        matches = [o for o in scene.objects if o.type == 'LIGHT' and o.name.startswith('步道 · ')
                   and (o.matrix_world.translation - base).xy.length < .1]
        if abs(base.x - x) + abs(base.y - y) > .02 or len(matches) != 1:
            raise ValueError('Check garden fixture ' + str(i))
        target = grass(scene, east, north, base.z)
        target.z -= .035
        move_vertices(group, range(first, first + 48), target - base)
        local_move(matches[0], target - base)


def apply(scene):
    if scene.get('clearance20'):
        return
    bpy.context.view_layer.update()
    lake_path(scene)
    teaching_street(scene)
    science(scene)
    garden_lights(scene)
    bpy.context.view_layer.update()
    scene['clearance20'] = True
    print('Clearance 20: six trees, thirteen shrubs, two complete garden lamps and teaching street turf')


if __name__ == '__main__':
    apply(bpy.context.scene)
